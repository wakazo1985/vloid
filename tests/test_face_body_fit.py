import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from face_body_fit import candidates,validate_plan,fit,validate_variant,compact_controls,request_control_plan,PLAN_SCHEMA

def scalar(ident,value=.2):
    return {"id":ident,"name":"Fixture","type":"float","value":value,"min":-1,"max":1,"editable":True}

def color(ident,value=None,**extra):
    return {"id":ident,"type":"color","value":value or [.4,.4,.4,1],"editable":True,**extra}

class Fixture:
    def __init__(self):
        self.domains={"face":[scalar("fixture/face")],"body":[scalar("fixture/body")],
                      "colors":[color("colors/fixture/LeftEye"),color("colors/fixture/RightEye")]}
        self.writes=[];self.partial=False;self.mismatch=False;self.stale=False
    async def call(self,name,args):
        if name=="get_status":return {"mode":"copy","model_token":"fixture-token"}
        domain=args["domain"]
        if name=="list_parameters":
            rows=self.domains[domain];off=args["offset"];page=rows[off:off+1]
            return {"model_token":"changed" if self.stale else "fixture-token","domain":domain,
                "parameters":page,"total":len(rows),"next_offset":off+1 if off+1<len(rows) else None}
        if name=="set_parameters":
            self.writes.append((domain,args))
            applied=[]
            for c in args["changes"]:
                if not self.mismatch:
                    next(p for p in self.domains[domain] if p["id"]==c["id"])["value"]=c["value"]
                applied.append({"id":c["id"]})
            return {"ok":not self.partial,"settled":True,"model_token":"fixture-token","applied":applied}
        raise AssertionError(name)

def propose(domain,rows):
    return {"changes":[{"id":k,"value":[.1,.2,.3,1] if domain=="colors" else .5} for k in rows],"notes":[]}

class FitTests(unittest.TestCase):
    def test_large_catalog_table_preserves_every_native_control(self):
        raw=[{**scalar("face/FaceSet/%03d"%i),"label":"Fixture","category":"Face Sets","semantic_key":"Level2Eye_Negative|Level2Eye_Positive","semantic_bindings":[{"role":"negative","key":"Level2Eye_Negative","path_type":"BoneTransformPath","template":None},{"role":"positive","key":"Level2Eye_Positive","path_type":"BoneTransformPath","template":None}]} for i in range(214)]
        compact=compact_controls({"native_controls":raw})["native_controls"]
        self.assertEqual(len(compact["rows"]),214)
        decoded=[dict(zip(compact["columns"],row)) for row in compact["rows"]]
        for p,q in zip(raw,decoded):
            for key in ("id","label","semantic_key","value","min","max","type"):
                self.assertEqual(p[key],q[key])
        self.assertLess(len(json.dumps(compact,separators=(",",":"))),len(json.dumps(raw,separators=(",",":")))*.5)
        nested=compact_controls({"controls":[{"row":color("colors/a",affected_parameter_ids=["colors/b"]),"domain":"colors","scope":"scope","affected":["colors/a","colors/b"]}]})["controls"]
        q=dict(zip(nested["columns"],nested["rows"][0]))
        self.assertEqual(q["affected_parameter_ids"],["colors/b"])
        self.assertEqual(q["scope"],"scope")
        self.assertEqual(compact_controls({"presets":[{"id":"a"}]}),{"presets":[{"id":"a"}]})
    def test_context_overflow_splits_without_losing_controls(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        raw=[scalar("face/%d"%i) for i in range(214)]
        visited=[];budgets=[]
        def backend(host,model,image,schema,instructions,message):
            rows=message["native_controls"]
            if len(rows)>64:
                e=HTTPError("http://localhost",400,"Bad Request",{},None)
                e.add_note("Ollama response: request (32785 tokens) exceeds the available context size (16384 tokens)")
                raise e
            visited.extend(r["id"] for r in rows)
            budgets.append(schema["properties"]["changes"]["maxItems"])
            return {"changes":[{"id":rows[0]["id"],"value":.5}],"notes":[]}
        with patch("face_body_fit.request_image_json",side_effect=backend):
            plan=request_control_plan("host","model","image",PLAN_SCHEMA,"test",{"native_controls":raw},64)
        self.assertEqual(visited,[r["id"] for r in raw])
        self.assertEqual(sum(budgets),64)
        self.assertEqual(len(plan["changes"]),4)
        with patch("face_body_fit.request_image_json",side_effect=HTTPError("http://localhost",503,"Unavailable",{},None)) as backend:
            with self.assertRaises(HTTPError):request_control_plan("host","model","image",PLAN_SCHEMA,"test",{"native_controls":raw},64)
            self.assertEqual(backend.call_count,1)
        with patch("face_body_fit.request_image_json",return_value={"changes":[{"id":"wrong","value":0}],"notes":[]}):
            with self.assertRaises(ValueError):request_control_plan("host","model","image",PLAN_SCHEMA,"test",{"native_controls":raw},64)
    def test_variants(self):
        for variant in ("F00","M00"):
            self.assertEqual(validate_variant({"variant":variant,"note":"fixture"})["variant"],variant)
        for variant in ("X00","../bad",None):
            with self.assertRaises(ValueError):
                validate_variant({"variant":variant,"note":"fixture"})

    def test_full_flow(self):
        f=Fixture()
        with tempfile.TemporaryDirectory() as d:
            r=asyncio.run(fit(f.call,propose,d,{}))
            self.assertEqual(r["status"],"native_values_verified")
            self.assertEqual([x[0] for x in f.writes],["face","body","colors"])
            self.assertEqual(r["domains"]["colors"]["readback_count"],2)
            self.assertEqual(json.loads((Path(d)/"stage05-fit.json").read_text())["status"],r["status"])
    def test_reject_unknown_and_range(self):
        rows=candidates("face",[scalar("a")])
        for changes in [[{"id":"invented","value":0}],[{"id":"a","value":3}],
                        [{"id":"a","value":True}],[{"id":"a","value":float("nan")}],
                        [{"id":"a","value":.5},{"id":"a","value":.6}]]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                validate_plan({"changes":changes,"notes":[]},rows,"face")
    def test_overlap(self):
        rows=candidates("colors",[color("colors/a",affected_parameter_ids=["colors/b"]),color("colors/b")])
        with self.assertRaises(ValueError):validate_plan(propose("colors",rows),rows,"colors")
    def test_filter(self):
        rows=candidates("colors",[color("colors/Hair/All"),color("colors/a",alias_of="colors/b"),color("colors/b")])
        self.assertEqual(list(rows),["colors/b"])
    def test_no_change(self):
        f=Fixture()
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(asyncio.run(fit(f.call,lambda *_:{"changes":[],"notes":["not visible"]},d,{}))["status"],"unchanged")
            self.assertFalse(f.writes)
    def test_partial_stops(self):
        f=Fixture();f.partial=True
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):asyncio.run(fit(f.call,propose,d,{}))
            self.assertEqual(len(f.writes),1)
            self.assertEqual(json.loads((Path(d)/"stage05-fit.json").read_text())["status"],"failed")
    def test_mismatch_stops(self):
        f=Fixture();f.mismatch=True
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,"readback differs"):asyncio.run(fit(f.call,propose,d,{}))
            self.assertEqual(len(f.writes),1)
    def test_stale_stops(self):
        f=Fixture();f.stale=True
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,"identity changed"):asyncio.run(fit(f.call,propose,d,{}))
            self.assertFalse(f.writes)
if __name__=="__main__":unittest.main()
