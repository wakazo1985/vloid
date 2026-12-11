"""R05 remaining contract tests. Native responses are fixtures, not a real VRoid run."""
import asyncio,copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from face_body_fit import list_scoped_domain
from outfit_fit import fit_controls
from appearance_fit import set_one
from raster_review import refine_rasters,PARTS
from review_fit import VIEWS,capture
from cold_validation import compare_rasters,layer_digest
from process_identity import process_identity,assert_exited,native_identity
from texture_fit import digest
from assembly import assemble,STAGES

ROOT=Path(__file__).resolve().parents[1]
CAT={t["name"]:t for t in json.loads((ROOT/"docs/03-tool-catalog.json").read_text(encoding="utf8"))["tools"]}
def guard(name,args):
    parameters=CAT[name]["parameters"]
    assert not set(args)-{p["name"] for p in parameters},(name,args)
    assert {p["name"] for p in parameters if p["required"]}<=set(args),(name,args)

class RemainingTests(unittest.TestCase):
    def test_page_faults(self):
        for fault in ("gap","duplicate","total","scope","token","missing"):
            with self.subTest(fault=fault):
                async def call(name,args):
                    guard(name,args);off=args["offset"]
                    r={"model_token":"t","domain":"hair","scope":"s","total":2,"parameters":[{"id":str(off)}],"next_offset":1 if not off else None}
                    if fault=="gap" and not off:r["next_offset"]=2
                    if fault=="duplicate" and off:r["parameters"]=[{"id":"0"}]
                    if fault=="total" and off:r["total"]=3
                    if fault=="scope":r["scope"]="other"
                    if fault=="token":r["model_token"]="other"
                    if fault=="missing":r["parameters"]=None
                    return r
                with self.assertRaises(RuntimeError):asyncio.run(list_scoped_domain(call,"hair","t","s","HairFront"))
    def test_scoped_and_unscoped_write(self):
        for domain,scope,category in (("clothing",None,None),("accessories","a",None),("hair","s","HairFront"),("colors",None,None)):
            for bad in (False,True):
                with self.subTest(domain=domain,bad=bad):
                    val=[1,1,1] if domain=="hair" else .3
                    new=[1.05,1,1] if domain=="hair" else .4
                    state={"value":val}
                    async def call(name,args):
                        guard(name,args);self.assertEqual(args.get("scope"),scope);self.assertEqual(args.get("category"),category)
                        if name=="list_parameters":return {"model_token":"t","domain":domain,"scope":scope,"total":1,"next_offset":None,"parameters":[{"id":"p","type":"vector3" if domain=="hair" else "float","editable":True,"min":0,"max":2,"value":state["value"]}]}
                        if name=="set_parameters":
                            state["value"]=new
                            return {"model_token":"t","ok":True,"settled":not bad,"applied":args["changes"]}
                        raise AssertionError(name)
                    if domain in ("accessories","clothing"):
                        task=fit_controls(call,lambda *a:{"changes":[{"id":"p","value":new}],"note":""},"t",domain,lambda *a:None,scope)
                    else:
                        task=set_one(call,"t",{"domain":domain,"scope":scope,"category":category},{"id":"p","value":new})
                    if bad:
                        with self.assertRaises(RuntimeError):asyncio.run(task)
                    else:asyncio.run(task)
    def test_raster_id_mapping(self):
        key=lambda t:json.dumps({"transferable_id":t,"image_id":"image"},separators=(",",":"))
        layer={"id":"old","state":{"Name":"original","Opacity":1},"size":[8,8],"rgba_sha256":"same"}
        before={"old-region":{"part":"Tops","native_type":"native.Tops","bindings":[{"native_key":"Main","image_id":"image","native_type":"Raster"}],"images":{key("old-transferable"):[layer]}}}
        after={"new-region":copy.deepcopy(before["old-region"])}
        after["new-region"]["images"]={key("new-transferable"):[{**layer,"id":"new"}]}
        self.assertEqual(len(compare_rasters(before,after)),3)
        broken=copy.deepcopy(after);broken["new-region"]["images"][key("new-transferable")][0]["rgba_sha256"]="different"
        with self.assertRaises(RuntimeError):compare_rasters(before,broken)
        broken=copy.deepcopy(after);broken["new-region"]["bindings"]=[]
        with self.assertRaises(RuntimeError):compare_rasters(before,broken)
    def test_capture_baseline_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            async def call(name,args):
                guard(name,args)
                return {"model_token":"t","capture_id":"x","views":VIEWS,"size":640,"baseline_id":"other","baseline_same_model_token":False}
            with self.assertRaisesRegex(RuntimeError,"baseline mismatch"):
                asyncio.run(capture(call,"t",Path(d),Path(d),"trial","expected"))
    def test_assembly_rejects_foreign_write_before_send(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            async def call(name,args):
                calls.append(name);b={"model_token":"t"}
                if name=="get_status":return {**b,"mode":"copy","connected":True,"writes_blocked":False}
                if name=="list_groups":return {**b,"membership_complete":True,"groups":[]}
                raise AssertionError(name)
            async def stage(bound):
                return await bound("set_parameters",{"expected_model":"foreign","domain":"face","changes":[{"id":"p","value":.2}]})
            with self.assertRaisesRegex(RuntimeError,"Foreign native model token"):
                asyncio.run(assemble(call,{s[0]:stage for s in STAGES},Path(d)))
            self.assertNotIn("set_parameters",calls)
    def test_os_process_identity(self):
        p=subprocess.Popen([sys.executable,"-c","import time;time.sleep(30)"])
        try:
            identity=process_identity(p.pid)
            self.assertEqual(identity["pid"],p.pid)
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(RuntimeError):native_identity(p.pid,Path(d))
        finally:p.terminate();p.wait(timeout=10)
        assert_exited(identity)
    def test_raster_trial_and_rollback(self):
        for target in ("clothes_pattern","clothes_color"):
            for bad in (False,True):
                with self.subTest(target=target,bad=bad),tempfile.TemporaryDirectory() as d:
                    self.raster_flow(Path(d),target,bad)
    def raster_flow(self,root,target,bad):
        lab=root/"lab";out=root/"out";out.mkdir();(lab/"reviews").mkdir(parents=True);(lab/"saves").mkdir()
        p=lab/"reviews/layer.png";Image.new("RGBA",(32,32),(100,80,60,255)).save(p)
        original=p.read_bytes();state={"opacity":1.0,"changed":False};calls=[]
        image={"transferable_id":"t1","image_id":"im1"}
        def row():
            r={"layer_id":"l","Name":"VLOID mapped artwork","Visibility":True,"Opacity":state["opacity"],"CompositionMode":"Normal","AlphaLocked":False,"image":image};r["state_sha256"]=layer_digest(r);return r
        async def call(name,args):
            guard(name,args);calls.append(name);b={"model_token":"t"}
            if name=="get_status":return {**b,"mode":"copy","connected":True,"writes_blocked":False}
            if name=="capture_review":return {**b,"capture_id":"cap","views":VIEWS,"size":640,"baseline_id":args.get("baseline_id"),"baseline_same_model_token":True,"images":{v:{"path":str(p),"sha256":digest(p)} for v in VIEWS}}
            if name=="list_parameters":return {**b,"domain":args["domain"],"scope":args.get("scope"),"total":0,"next_offset":None,"parameters":[]}
            if name=="list_groups":return {**b,"membership_complete":True,"groups":[]}
            if name=="list_hair_groups":return {**b,"groups":[]}
            if name=="list_texture_regions":return {**b,"regions":[{"region_id":"r","part":"Tops","native_type":"native.Tops","editor_mode":"Clothing"}]}
            if name in ("open_texture_editor","close_texture_editor"):return {**b,"settled":True}
            if name=="inspect_texture_canvas":return {**b,"region_id":"r","current_group_type":"native.Tops"}
            if name=="list_texture_layers":return {**b,"region_id":"r","layers":[row()],"images":[{"image_id":"im","layer_ids":["l"]}]}
            if name=="export_texture_layer":return {**b,"path":str(p),"sha256":digest(p)}
            if name=="set_texture_layer_state":
                self.assertEqual(args["expected_state_sha256"],row()["state_sha256"])
                state["opacity"]=args["opacity"];state["changed"]=state["opacity"]!=1
                return {**b,"settled":not bad}
            if name=="recolor_texture_layer":
                self.assertEqual(args["expected_layer_sha256"],digest(p))
                self.assertEqual(args["expected_state_sha256"],row()["state_sha256"])
                Image.new("RGBA",(32,32),(40,50,60,255)).save(p);state["changed"]=True
                return {**b,"readback_verified":not bad}
            if name=="replace_texture_layer":
                self.assertEqual(args["expected_layer_sha256"],digest(p))
                staged=lab/"saves"/args["filename"];self.assertEqual(digest(staged),args["expected_png_sha256"])
                p.write_bytes(staged.read_bytes());state["changed"]=False
                return {**b,"readback_verified":True}
            raise AssertionError(name)
        def propose(*args):return {"region_id":"r","layer_id":"l","rgb":[.2,.3,.4],"opacity":.9,"note":""}
        def scores(*args):return {k:(.8 if state["changed"] else .5) if k==target else None for k in PARTS}
        with patch("raster_review.usable_scores",scores):
            task=refine_rasters(call,propose,lambda *a:{},{"mode":"photo"},out,lab)
            if bad:
                with self.assertRaises(RuntimeError):asyncio.run(task)
                return
            result=asyncio.run(task)
        self.assertEqual(result["status"],"raster_reviewed")
        self.assertIn("rejected_restored",[t["status"] for t in result["trials"]])
        self.assertEqual(p.read_bytes(),original);self.assertEqual(state["opacity"],1.0)
        if target=="clothes_pattern":self.assertEqual(calls.count("set_texture_layer_state"),2)
        else:self.assertIn("replace_texture_layer",calls)

if __name__=="__main__":unittest.main()
