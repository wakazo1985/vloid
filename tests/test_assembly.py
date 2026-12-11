import asyncio,json,tempfile,unittest
from pathlib import Path
from assembly import assemble,STAGES

class AssemblyTests(unittest.TestCase):
    def run_case(self,mutation=None):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)
            state={"token":"t","face":.3,"body":.4,"hair":0,"groups":["FaceSkin","BodySkin"],"order":[],"verified":[],"blocked":False}
            async def call(name,args):
                base={"model_token":state["token"]}
                if name=="get_status":return {**base,"mode":"copy","connected":True,"writes_blocked":state["blocked"]}
                if name=="list_groups":return {**base,"membership_complete":True,"groups":[{"id":str(i),"active":True,"type":g} for i,g in enumerate(state["groups"])]}
                if name=="list_parameters":
                    domain=args["domain"];rows=[{"id":domain+"/a","type":"float","editable":True,"value":state[domain]}]
                    return {**base,"domain":domain,"total":len(rows),"next_offset":None,"parameters":rows}
                if name=="list_hair_groups":return {**base,"groups":[{"category":"HairFront","strand_count":state["hair"],"type":"brush"}]}
                raise AssertionError(name)
            def make_stage(name,code):
                async def stage(call):
                    state["order"].append(name)
                    if name=="hair":state["hair"]=10;state["groups"].append("HairFront")
                    if name=="outfit":state["groups"].append("Tops")
                    if mutation:mutation(name,state)
                    return {"status":code}
                return stage
            stages={name:make_stage(name,code) for name,code,*_ in STAGES}
            try:
                r=asyncio.run(assemble(call,stages,out,on_verified=state['verified'].append))
            except RuntimeError as e:
                r=json.loads((out/"stage09-assembly.json").read_text(encoding="utf8"))
                self.assertEqual(r["status"],"failed")
                return state,r,str(e)
            self.assertEqual(r,json.loads((out/"stage09-assembly.json").read_text(encoding="utf8")))
            return state,r,None
    def test_order_and_retention(self):
        state,r,error=self.run_case()
        self.assertIsNone(error);self.assertEqual(r["status"],"assembly_readback_verified")
        self.assertEqual(state["order"],[s[0] for s in STAGES])
        self.assertEqual(state["verified"],state["order"])
        self.assertEqual(r["active_group_count"],4)
    def test_face_change_stops(self):
        def change(name,s):
            if name=="hair":s["face"]=.9
        state,r,error=self.run_case(change)
        self.assertIn("face values",error);self.assertEqual(state["order"],["face","hair"])
        self.assertEqual(state["verified"],["face"])
    def test_token_change_stops(self):
        def change(name,s):
            if name=="outfit":s["token"]="other"
        state,r,error=self.run_case(change)
        self.assertIn("Foreign native response",error)
        self.assertNotIn("texture",state["order"])
    def test_hair_change_stops(self):
        def change(name,s):
            if name=="outfit":s["hair"]=9
        state,r,error=self.run_case(change)
        self.assertIn("hair geometry",error)
    def test_texture_group_loss_stops(self):
        def change(name,s):
            if name=="texture":s["groups"].remove("Tops")
        state,r,error=self.run_case(change)
        self.assertIn("group type counts",error)
        self.assertNotIn("texture_detail",state["order"])
    def test_blocked_stops(self):
        def change(name,s):
            if name=="face":s["blocked"]=True
        state,r,error=self.run_case(change)
        self.assertIn("ready native model",error);self.assertEqual(state["order"],["face"])
if __name__=="__main__":unittest.main()
