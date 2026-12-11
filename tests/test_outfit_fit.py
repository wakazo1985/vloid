import asyncio,tempfile,unittest,math
from outfit_fit import ids_plan,unique_rows,changes_plan,fit_outfit,fit_shoes,controls,SHOE_TYPE

class OutfitTests(unittest.TestCase):
    def test_unknown_preset(self):
        with self.assertRaises(ValueError):ids_plan({"ids":["unknown"],"note":""},{"known":{}},8)
    def test_ambiguous_templates(self):
        self.assertEqual(unique_rows([{"id":"a"},{"id":"a"},{"id":"b"}],"id"),{"b":{"id":"b"}})
    def test_native_bounds(self):
        row={"p":{"type":"float","min":-1,"max":1,"value":0}}
        for v in (2,True,float("nan")):
            with self.assertRaises(ValueError):changes_plan({"changes":[{"id":"p","value":v}],"note":""},row)
    def test_enum(self):
        row={"p":{"type":"enum","min":0,"max":2,"value":0,"options":[{"value":0},{"value":2}]}}
        with self.assertRaises(ValueError):changes_plan({"changes":[{"id":"p","value":1}],"note":""},row)
    def test_full_flow(self):
        state={"selected":False,"layer":False,"open":False,"worn":False,"value":0.0}
        async def call(name,args):
            b={"model_token":"t"}
            if name=="get_status":return {**b,"mode":"copy"}
            if name=="list_clothing_presets":return {**b,"area":"clothing","total":1,"next_offset":None,"presets":[{"id":"p","owned":True,"category":"Tops","selected":state["selected"]}]}
            if name=="apply_clothing_preset":
                state["selected"]=True;return {**b,"settled":True,"selected":True}
            if name=="list_groups":return {**b,"membership_complete":True,"groups":[]}
            if name=="list_shoe_templates":return {**b,"templates":[]}
            if name=="list_texture_regions":return {**b,"regions":[{"part":"Tops","region_id":"r","editor_mode":"native"}]}
            if name=="open_texture_editor":
                state["open"]=True;return {**b,"settled":True}
            if name=="list_clothing_templates":
                self.assertTrue(state["open"]);return {**b,"region_id":"r","templates":[{"template_id":"outer"}]}
            if name=="add_clothing_template":
                state["layer"]=True;return {**b,"ok":True,"settled":True,"existing_layers_preserved":True,"added_transferable_ids":["x"],"added_images":[{"image_id":"im"}]}
            if name=="close_texture_editor":
                state["open"]=False;return {**b,"settled":True}
            if name=="list_parameters":
                self.assertFalse(state["open"])
                rows=[{"id":"width","type":"float","value":state["value"],"min":-1,"max":1,"editable":True}] if args["domain"]=="clothing" else []
                return {**b,"domain":args["domain"],"scope":args.get("scope"),"total":len(rows),"next_offset":None,"parameters":rows}
            if name=="set_parameters":
                state["value"]=args["changes"][0]["value"];return {**b,"ok":True,"settled":True,"applied":args["changes"]}
            if name=="list_accessory_templates":return {**b,"templates":[{"id":"glasses"}]}
            if name=="list_accessories":return {**b,"instances":[{"id":"a"}] if state["worn"] else []}
            if name=="edit_accessories":
                state["worn"]=True;return {**b,"settled":True}
            if name=="list_parts":return {**b,"parts":[]}
            raise AssertionError(name)
        def propose(kind,ctx):
            return {"shoe":{"id":"","replace":False,"note":""},"outfit":{"ids":["p"],"note":""},"layers":{"ids":["outer"],"note":""},
                    "fit":{"changes":[{"id":"width","value":.5}],"note":""},
                    "accessory":{"add":["glasses"],"remove":[],"note":""}}[kind]
        with tempfile.TemporaryDirectory() as d:
            result=asyncio.run(fit_outfit(call,propose,d))
        self.assertEqual(result["status"],"native_outfit_values_verified")
        self.assertEqual((result["layer_count"],result["accessory_count"],result["fitted_values"]),(1,1,1))
        self.assertTrue(state["selected"] and state["layer"] and state["worn"])
    def test_local_transform_bounds(self):
        rows=controls([
            {"id":"accessories/a/PartOriginLocalPosition","type":"vector3","units":"meters","value":[0,0,0],"editable":True},
            {"id":"accessories/a/PartOriginLocalRotation","type":"quaternion","value":[0,0,0,1],"editable":True},
            {"id":"accessories/a/PartOriginLocalScale","type":"vector3","value":[1,1,1],"editable":True}
        ],"accessories")
        def edit(suffix,value):
            return changes_plan({"changes":[{"id":"accessories/a/PartOriginLocal"+suffix,"value":value}],"note":""},rows)
        self.assertEqual(len(edit("Position",[.01,0,0])),1)
        self.assertEqual(len(edit("Rotation",[0,math.sin(.1),0,math.cos(.1)])),1)
        self.assertEqual(len(edit("Scale",[1.2,1,1])),1)
        for key,v in (("Position",[.1,0,0]),("Rotation",[1,0,0,1]),("Rotation",[1,0,0,0]),("Scale",[0,1,1]),("Scale",[3,1,1])):
            with self.assertRaises(ValueError):edit(key,v)
    def test_shoe_replacement(self):
        rows=[{"id":"old","type":SHOE_TYPE,"active":True,"removable":True},
              {"id":"face","type":"TransferableGroupType.N00.Level1.FaceSkin","active":True}]
        async def call(name,args):
            b={"model_token":"t"}
            if name=="list_groups":return {**b,"membership_complete":True,"groups":list(rows)}
            if name=="list_shoe_templates":return {**b,"templates":[{"id":"heel","label":"Fixture"}]}
            if name=="remove_items":
                self.assertEqual(args["group"],"old")
                rows[:]=[g for g in rows if g["id"]!="old"]
                return {**b,"ok":True,"outcomes":[{"group_id":"old","removed":True}]}
            if name=="add_shoe_template":
                self.assertEqual(args["template_id"],"heel")
                added={"id":"new","type":SHOE_TYPE,"active":True};rows.append(added)
                return {**b,"ok":True,"settled":True,"confirmation":"native_shoe_group_added","added_groups":[added],"removed_groups":[]}
            raise AssertionError(name)
        r=asyncio.run(fit_shoes(call,lambda *a:{"id":"heel","replace":True,"note":""},"t",lambda *a:None))
        self.assertEqual(r["group_id"],"new")
        self.assertEqual({g["id"] for g in rows},{"face","new"})
    def test_shoe_refuses_nonremovable(self):
        async def call(name,args):
            b={"model_token":"t"}
            if name=="list_groups":return {**b,"membership_complete":True,"groups":[{"id":"old","type":SHOE_TYPE,"active":True,"removable":False}]}
            if name=="list_shoe_templates":return {**b,"templates":[{"id":"heel"}]}
            raise AssertionError(name)
        with self.assertRaisesRegex(RuntimeError,"removable"):
            asyncio.run(fit_shoes(call,lambda *a:{"id":"heel","replace":True,"note":""},"t",lambda *a:None))
if __name__=="__main__":unittest.main()
