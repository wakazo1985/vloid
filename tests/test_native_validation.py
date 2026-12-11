import asyncio,json,tempfile,unittest,zipfile
from pathlib import Path
from PIL import Image
from native_validation import same,param_values,verify_reopen
from native_output import digest
from review_fit import VIEWS

class NativeValidationTests(unittest.TestCase):
    def test_nested_comparison(self):
        same({"x":[1,.2]},{"x":[1.0,.20000001]})
        with self.assertRaises(RuntimeError):same({"x":[1,.2]},{"x":[1,.3]})
        with self.assertRaises(RuntimeError):same({"x":1},{"y":1})
    def test_persistent_settings(self):
        rows=[{"id":"a","type":"float","value":.5,"min":0,"max":1},
              {"id":"b","type":"int","value":2,"persistent":False}]
        self.assertEqual(param_values(rows,"hair_bones"),{"a":.5})
        with self.assertRaises(RuntimeError):param_values([{"id":"a","type":"float","value":2,"min":0,"max":1}],"hair_bones")
    def run_flow(self,mutate=False,stuck=False):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lab=root/"lab";out=root/"job";out.mkdir()
            (lab/"saves").mkdir(parents=True);(lab/"reviews").mkdir()
            p=lab/"saves/job.vroid"
            with zipfile.ZipFile(p,"w") as z:z.writestr("model",b"fixture"*100)
            (out/p.name).write_bytes(p.read_bytes())
            neutral=lab/"reviews/neutral.png";smile=lab/"reviews/smile.png"
            Image.new("RGB",(32,32),"white").save(neutral);Image.new("RGB",(32,32),"pink").save(smile)
            state={"token":"t","face":.3,"expression":None,"writes":[]}
            async def call(name,args):
                t=state["token"];b={"model_token":t}
                if name=="get_status":return {**b,"mode":"copy","connected":True,"writes_blocked":False}
                if name=="list_expressions":return {**b,"expressions":[{"id":"Happy"}]}
                if name=="list_parameters":
                    domain=args["domain"]
                    rows=[{"id":"face/f","type":"float","editable":True,"value":state["face"],"min":0,"max":1}] if domain=="face" else [{"id":"expressions/Happy/0/0","type":"float","value":.5,"min":0,"max":1}] if domain=="expressions" else []
                    return {**b,"domain":domain,"scope":args.get("scope"),"total":len(rows),"next_offset":None,"parameters":rows}
                if name=="list_texture_regions":return {**b,"regions":[]}
                if name=="list_hair_groups":return {**b,"groups":[]}
                if name=="list_accessories":return {**b,"instances":[]}
                if name=="list_groups":return {**b,"groups":[],"membership_complete":True}
                if name=="preview_expression":
                    state["expression"]=args["expression"];return b
                if name=="capture_review":
                    f=smile if state["expression"] and not stuck else neutral
                    return {**b,"capture_id":args["label"],"views":args["views"],"size":args["size"],"images":{v:{"path":str(f),"sha256":digest(f)} for v in args["views"]}}
                if name=="capture_body_reference":
                    f=lab/"saves"/(args["label"]+".json")
                    f.write_text(json.dumps({**b,"schema":"vroid-body-reference-v1","height_cm":160,"nodes":[{"id":0}],"meshes":[{"name":"Body"}]}),encoding="utf8")
                    return {**b,"captured":True,"schema":"vroid-body-reference-v1","path":str(f),"sha256":digest(f)}
                if name=="open_character":
                    state["token"]="reopened"
                    if mutate:state["face"]=.7
                    return {"model_token":"reopened"}
                if name=="set_parameters":
                    state["face"]=args["changes"][0]["value"];state["writes"].append(state["face"])
                    return {**b,"ok":True,"settled":True,"applied":args["changes"]}
                if name=="save_as":
                    f=lab/"saves"/args["filename"];f.write_bytes(p.read_bytes())
                    return {**b,"path":str(f),"bytes":f.stat().st_size,"sha256":digest(f)}
                raise AssertionError(name)
            export={"status":"native_pair_verified","model_token":"t","save_receipt":{"model_token":"t","path":str(p),"bytes":p.stat().st_size,"sha256":digest(p)}}
            if stuck:
                with self.assertRaisesRegex(RuntimeError,"Native facial preview"):asyncio.run(verify_reopen(call,out,lab,export))
                report=json.loads((out/"stage12-validation.json").read_text(encoding="utf8"))
                self.assertEqual(report["expression_preview"]["recognized_preview_failures"],["Happy"])
                self.assertEqual(state["writes"],[]);self.assertIsNone(state["expression"])
            elif mutate:
                with self.assertRaisesRegex(RuntimeError,"Numeric mismatch"):asyncio.run(verify_reopen(call,out,lab,export))
                self.assertEqual(state["writes"],[])
            else:
                r=asyncio.run(verify_reopen(call,out,lab,export))
                self.assertEqual(r["status"],"native_reopen_and_reedit_verified")
                self.assertTrue(r["expression_preview"]["all_visible_changes_observed"])
                self.assertTrue(r["reedit"]["restored"])
                self.assertFalse(r["dynamic_physics_verified"])
                self.assertEqual(len(state["writes"]),2)
            self.assertEqual(digest(p),digest(out/p.name))
    def test_inactive_recognized_native_expression(self):self.run_flow(stuck=True)
    def test_reopen_and_edit(self):self.run_flow()
    def test_reopen_changed_shape_rejected(self):self.run_flow(True)
if __name__=="__main__":unittest.main()
