import asyncio,io,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
from hair_fit import validate_edits,validate_shortlist,fit_hair,clear_hair

class HairTests(unittest.TestCase):
    def test_unknown_preset(self):
        with self.assertRaises(ValueError):validate_shortlist({"ids":["unknown"],"note":""},{"p"})
    def test_bad_scale(self):
        for factor in (0,3,float("nan"),True):
            with self.assertRaises(ValueError):validate_edits({"scales":[{"scope":"g","factor":factor}],"draw":[],"note":""},{"g":{"type":"brush"}},{})
    def test_bad_anchor(self):
        anchors={"a":{"points":[[0,0,0],[0,.1,0]]}}
        for points in ([[.1,0,0],[0,.1,0]],[[0,0,0],[0,0,0]],[[0,0,0],[0,3,0]]):
            with self.assertRaises(ValueError):validate_edits({"scales":[],"draw":[{"anchor_id":"a","points":points,"width":.03,"thickness":.02}],"note":""},{},anchors)
    def test_valid_draw(self):
        p={"scales":[],"draw":[{"anchor_id":"a","points":[[0,0,0],[0,.12,0]],"width":.03,"thickness":.02}],"note":""}
        self.assertEqual(validate_edits(p,{},{"a":{"points":[[0,0,0],[0,.1,0]]}}),p)
    def test_native_flow_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);ref=out/"ref.png";Image.new("RGB",(64,64),"brown").save(ref)
            state={"selected":False,"drawn":False,"color":[.1,.1,.1,1]}
            points=[[0,0,0],[0,.1,0]]
            calls=[]
            async def call(name,args):
                calls.append(name);base={"model_token":"fixture-token"}
                if name=="get_status":return {**base,"mode":"copy"}
                if name=="list_hair_presets":return {**base,"presets":[{"id":"p","selected":state["selected"]}],"next_offset":None}
                if name=="preview_presets":return [{"presets":[]},{"preset_id":"p"},SimpleNamespace(media_type="image/png",data=ref.read_bytes())]
                if name=="apply_hair_preset":state["selected"]=True;return base
                if name=="list_hair_groups":return {**base,"groups":[{"scope":"g","category":"HairFront","type":"brush","strand_count":2 if state["drawn"] else 1}]}
                if name=="list_hair_nodes":return {**base,"nodes":[{"id":"s","parent":"g-ui","kind":"BrushHairStrandNodeViewModel"}]}
                if name=="list_hair_strand_points":return {**base,"points":[{"point":p} for p in (points if args["node_id"]=="s" else [[0,0,0],[0,.12,0]])]}
                if name=="draw_hair_strand":state["drawn"]=True;return {**base,"ok":True,"settled":True,"strand_id":"new"}
                if name=="list_parameters":return {**base,"domain":"colors","total":1,"next_offset":None,"parameters":[{"id":"colors/Hair/All","editable":True,"value":state["color"]}]}
                if name=="set_parameters":state["color"]=args["changes"][0]["value"];return {**base,"ok":True,"settled":True}
                if name=="list_hair_materials":return {**base,"materials":[]}
                if name=="inspect_hair_materials":return {**base,"membership_complete":True,"materials":[]}
                if name=="generate_hair_bones":return {**base,"settled":True}
                if name=="list_hair_bone_groups":return {**base,"groups":[{"id":"b"}]}
                raise AssertionError(name)
            def propose(kind,context,image=None):
                return {"style":{"style":"hair","note":""},"shortlist":{"ids":["p"],"note":""},"select":{"id":"p","note":""},
                        "edit":{"scales":[],"draw":[{"anchor_id":"HairFront/s","points":[[0,0,0],[0,.12,0]],"width":.03,"thickness":.02}],"note":""},
                        "color":{"rgba":[.3,.2,.1,0],"note":""},
                        "detail":{"procedural":[],"clone":[],"new_guides":[],"note":""},
                        "material":{"assign":[],"colors":[],"note":""}}[kind]
            report=asyncio.run(fit_hair(call,propose,ref,out))
            self.assertEqual(report["status"],"native_hair_values_verified")
            self.assertEqual(report["custom_geometry_edits"],1)
            self.assertEqual(state["color"],[.3,.2,.1,1])
            self.assertIn("generate_hair_bones",calls)
    def test_bald_exact_group_only(self):
        state=[{"id":"hair","type":"TransferableGroupType.N00.Level1.HairFront","active":True,"removable":True},
               {"id":"face","type":"TransferableGroupType.N00.Level1.FaceSkin","active":True,"removable":True}]
        async def call(name,args):
            base={"model_token":"t"}
            if name=="list_groups":return {**base,"membership_complete":True,"groups":list(state)}
            if name=="remove_items":
                self.assertEqual(args["group"],"hair")
                state[:]=[g for g in state if g["id"]!="hair"]
                return {**base,"ok":True,"outcomes":[{"group_id":"hair","removed":True}]}
            if name=="list_hair_groups":return {**base,"groups":[]}
            raise AssertionError(name)
        r=asyncio.run(clear_hair(call,"t",lambda *a:None))
        self.assertEqual(r["style"],"bald")
        self.assertEqual([g["id"] for g in state],["face"])
    def test_bald_refuse_mandatory(self):
        async def call(name,args):
            self.assertEqual(name,"list_groups")
            return {"model_token":"t","membership_complete":True,"groups":[{"id":"base","type":"TransferableGroupType.N00.Level1.BaseHair","active":True,"removable":False}]}
        with self.assertRaisesRegex(RuntimeError,"removable"):
            asyncio.run(clear_hair(call,"t",lambda *a:None))
    def test_bald_already_empty(self):
        async def call(name,args):
            self.assertIn(name,("list_groups","list_hair_groups"))
            return {"model_token":"t","membership_complete":True,"groups":[]}
        self.assertEqual(asyncio.run(clear_hair(call,"t",lambda *a:None))["groups"],0)
if __name__=="__main__":unittest.main()

class HairPhysicsCoverageTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_unedited_group_generated_existing_preset_preserved(self):
        from hair_fit import ensure_hair_bones
        state={"HairFront":[{"id":"existing"}],"HairBack":[]};writes=[]
        async def call(name,args):
            cat=args["category"]
            if name=="list_hair_bone_groups":return {"model_token":"t","groups":state[cat]}
            if name=="generate_hair_bones":
                self.assertEqual(args["expected_model"],"t");writes.append(cat);state[cat]=[{"id":"new"}];return {"model_token":"t","settled":True}
            raise AssertionError(name)
        r=await ensure_hair_bones(call,"t",[{"category":c,"strand_count":2} for c in state],set(),lambda *a:None)
        self.assertEqual(writes,["HairBack"]);self.assertEqual(r["HairFront"]["groups"],[{"id":"existing"}])
