import unittest,asyncio
from copy import deepcopy
from hair_detail import validate_details,validate_materials,detail_fit

def plan(**kw):return {"procedural":[],"clone":[],"new_guides":[],"note":"",**kw}
def matplan(**kw):return {"assign":[],"colors":[],"note":"",**kw}

class DetailsTests(unittest.TestCase):
    def test_procedural_bounds(self):
        groups={"p":{"type":"procedural","configured":{"length":1,"hair_count":20}}}
        self.assertEqual(validate_details(plan(procedural=[{"scope":"p","length":1.5,"hair_count":30}]),groups,{})["procedural"][0]["hair_count"],30)
        for count in (0,41,True):
            with self.assertRaises(ValueError):validate_details(plan(procedural=[{"scope":"p","length":1,"hair_count":count}]),groups,{})
    def test_clone_bounds(self):
        for offset in ([1,0,0],[float("nan"),0,0],[0,0]):
            with self.assertRaises(ValueError):validate_details(plan(clone=[{"scope":"b","offset":offset}]),{"b":{"type":"brush"}},{})
    def test_material_unknown(self):
        with self.assertRaises(ValueError):validate_materials(matplan(assign=[{"anchor_id":"a","material_id":"x"}]),{"a":{"category":"HairFront"}},{"HairFront":{"m"}},{})
    def test_material_overlap(self):
        materials={("m","a"):{"binding_id":"same"},("m","b"):{"binding_id":"same"}}
        with self.assertRaises(ValueError):validate_materials(matplan(colors=[{"material_id":"m","key":k,"rgba":[0,0,0,1]} for k in ("a","b")]),{}, {},materials)
    def extended_flow(self,bad=False):
        state={"length":1.0,"count":10,"clone":False,"guide":False,"draw":False,"color":[.1,.1,.1,1]}
        records=[]
        def groups():
            rows=[{"scope":"p","category":"HairFront","type":"procedural","configured":{"length":state["length"],"hair_count":state["count"]},"strand_count":10},
                  {"scope":"b","category":"HairFront","type":"brush","strand_count":1}]
            if state["clone"]:rows.append({"scope":"b2","category":"HairFront","type":"brush","strand_count":1})
            if state["guide"]:rows.append({"scope":"b3","category":"HairFront","type":"brush","strand_count":int(state["draw"])})
            return rows
        async def call(name,args):
            b={"model_token":"t"}
            if name=="list_hair_groups":return {**b,"groups":groups()}
            if name=="list_hair_nodes":
                nodes=[{"id":"g","parent":None,"kind":"BrushHairGroupNodeViewModel"},{"id":"s","parent":"g","kind":"BrushHairStrandNodeViewModel"}]
                if state["guide"]:nodes.append({"id":"g3","parent":None,"kind":"BrushHairGroupNodeViewModel"})
                if state["draw"]:nodes.append({"id":"s3","parent":"g3","kind":"BrushHairStrandNodeViewModel"})
                return {**b,"nodes":nodes}
            if name=="list_hair_strand_points":return {**b,"points":[{"point":[0,0,0]},{"point":[0,.12 if args["node_id"]=="s3" else .1,0]}]}
            if name=="set_procedural_hair":
                state["length"]=args["length"];state["count"]=args["hair_count"];return {**b,"ok":True,"settled":not bad}
            if name=="clone_brush_hair":state["clone"]=True;return {**b,"ok":True,"settled":True,"new_scope":"b2"}
            if name=="edit_hair_structure":state["guide"]=True;return {**b,"settled":True,"groups":["g","g3"]}
            if name=="list_parameters":
                sc=args["scope"];rows=[{"id":"hair/"+sc+"/guide/"+k,"type":t,"value":v,"editable":True} for k,t,v in (("Position","vector3",[0,0,0]),("Rotation","quaternion",[0,0,0,1]),("Scale","vector3",[1,1,1]))]
                return {**b,"domain":"hair","scope":sc,"parameters":rows,"total":3,"next_offset":None}
            if name=="draw_hair_strand":state["draw"]=True;return {**b,"ok":True,"settled":True,"strand_id":"s3"}
            if name=="list_hair_materials":return {**b,"materials":[{"id":"m","color":[.1,.1,.1,1]}]}
            if name=="inspect_hair_materials":return {**b,"membership_complete":True,"materials":[{"id":"m","colors":[{"key":"main","binding_id":"exact","readback_available":True,"value":state["color"]},{"key":"base:x","binding_id":"base","readback_available":False,"value":None}]}]}
            if name=="set_hair_material":return {**b,"settled":True,"applied":True,"material_id":args["shared_material_id"]}
            if name=="set_hair_material_color":state["color"]=args["color"];return {**b,"readback_verified":True,"after":state["color"]}
            raise AssertionError(name)
        def propose(kind,ctx):
            if kind=="detail":return plan(procedural=[{"scope":"p","length":1.2,"hair_count":15}],clone=[{"scope":"b","offset":[.01,0,0]}],new_guides=[{"anchor_id":"HairFront/s","points":[[0,0,0],[0,.12,0]],"width":.03,"thickness":.02}])
            self.assertEqual(len(ctx["channels"]),1)
            return matplan(assign=[{"anchor_id":"HairFront/s3","material_id":"m"}],colors=[{"material_id":"m","key":"main","rgba":[.3,.2,.1,0]}])
        task=detail_fit(call,propose,"t",lambda n,r:records.append(n))
        if bad:
            with self.assertRaisesRegex(RuntimeError,"unconfirmed"):asyncio.run(task)
            self.assertFalse(state["clone"]);return
        result=asyncio.run(task)
        self.assertEqual(result,{"affected":["HairFront"],"geometry_edits":3,"assignments":1,"color_edits":1})
        self.assertEqual(state["color"],[.3,.2,.1,1])
        self.assertTrue(state["guide"] and state["draw"] and state["clone"])
    def test_extended_flow(self):self.extended_flow()
    def test_procedural_unconfirmed(self):self.extended_flow(True)
if __name__=="__main__":unittest.main()
