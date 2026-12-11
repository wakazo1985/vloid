import asyncio,json,tempfile,unittest
from pathlib import Path
from PIL import Image
from review_fit import features,score,decision,bounded_plan,assert_snapshot,correct,VIEWS
from texture_fit import digest

def pose(scale=1,offset=0,leg=1):
    coords={11:(.4,.2),12:(.6,.2),23:(.43,.5),24:(.57,.5),13:(.35,.35),14:(.65,.35),15:(.3,.48),16:(.7,.48),25:(.43,.65),26:(.57,.65),27:(.43,.65+.12*leg),28:(.57,.65+.12*leg)}
    return {"width":640,"height":640,"face_engine":"MediaPipe","mode":"photo","face":[],
        "pose":[{"x":coords.get(i,(0,0))[0]*scale+offset,"y":coords.get(i,(0,0))[1]*scale+offset,"visibility":1 if i in coords else 0} for i in range(33)]}

class ReviewTests(unittest.TestCase):
    def test_scale_translation_invariant(self):
        a=features(pose(),"body");b=features(pose(.8,.1),"body")
        self.assertAlmostEqual(score(a,b),0,places=10)
        self.assertGreater(score(a,features(pose(leg=.5),"body")),.05)
    def test_missing_points(self):
        p=pose();p["pose"][11]["visibility"]=.1
        self.assertEqual(features(p,"body"),{})
        self.assertIsNone(score({"x":0},{"x":1}))
    def test_improvement_and_regression(self):
        a={"face":.2,"body":.1};noise={"face":.001,"body":.001}
        self.assertTrue(decision(a,{"face":.15,"body":.1},"face",noise))
        self.assertFalse(decision(a,{"face":.199,"body":.1},"face",noise))
        self.assertFalse(decision(a,{"face":.15,"body":.2},"face",noise))
        self.assertFalse(decision(a,{"face":.15,"body":None},"face",noise))
    def test_bounded_trial(self):
        rows={"x":{"value":0,"min":-1,"max":1}}
        self.assertEqual(bounded_plan({"changes":[{"id":"x","value":.2}],"notes":[]},rows,"body")[0]["value"],.2)
        with self.assertRaises(ValueError):bounded_plan({"changes":[{"id":"x","value":.5}],"notes":[]},rows,"body")
    def test_unexpected_change(self):
        before={"face":{"f":0.0},"body":{"b":0.0}}
        with self.assertRaises(RuntimeError):assert_snapshot(before,{"face":{"f":.1},"body":{"b":.2}},"body",[{"id":"b","value":.2}])
    def flow(self,improve):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lab=root/"lab";out=root/"out";(lab/"reviews").mkdir(parents=True);out.mkdir()
            png=lab/"reviews/native.png";Image.new("RGB",(32,32),"red").save(png)
            state={"value":0.0,"capture":0,"writes":[]}
            async def call(name,args):
                b={"model_token":"t"}
                if name=="get_status":return {**b,"mode":"copy","connected":True,"writes_blocked":False}
                if name=="list_groups":return {**b,"membership_complete":True,"groups":[{"id":"b","type":"BodySkin","active":True}]}
                if name=="list_hair_groups":return {**b,"groups":[]}
                if name=="list_parameters":
                    domain=args["domain"]
                    rows=[{"id":"b","type":"float","editable":True,"value":state["value"],"min":-1,"max":1,"name":"Leg length"}] if domain=="body" else []
                    return {**b,"domain":domain,"total":len(rows),"next_offset":None,"parameters":rows}
                if name=="capture_review":
                    state["capture"]+=1
                    return {**b,"capture_id":str(state["capture"]),"views":VIEWS,"size":640,"baseline_id":args.get("baseline_id"),"baseline_same_model_token":True,"images":{v:{"path":str(png),"sha256":digest(png)} for v in VIEWS}}
                if name=="set_parameters":
                    state["value"]=args["changes"][0]["value"];state["writes"].append(state["value"])
                    return {**b,"ok":True,"settled":True,"applied":args["changes"]}
                raise AssertionError(name)
            def detect(path,mode):
                return pose(leg=(1 if improve else .2) if state["value"] else .5)
            def propose(*args):return {"changes":[{"id":"b","value":.2}],"notes":[]}
            r=asyncio.run(correct(call,propose,detect,pose(),out,lab))
            self.assertEqual(r["status"],"correction_reviewed")
            return state,r
    def test_accept_better(self):
        state,r=self.flow(True);self.assertEqual(state["writes"],[.2]);self.assertEqual(r["accepted_trials"],1)
        self.assertLess(r["final_errors"]["body"],r["initial_errors"]["body"])
    def test_reject_and_restore(self):
        state,r=self.flow(False);self.assertEqual(state["writes"],[.2,0.0]);self.assertEqual(r["accepted_trials"],0)
        self.assertEqual(r["trials"][1]["status"],"rejected_restored")
if __name__=="__main__":unittest.main()
