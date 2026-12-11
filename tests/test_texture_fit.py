import asyncio,tempfile,unittest
from pathlib import Path
from PIL import Image
from texture_fit import transfer_patch,box_pixels,fit_textures,digest

class UVTests(unittest.TestCase):
    def test_patch_preserves_alpha_and_other_pixels(self):
        base=Image.new("RGBA",(40,40),(10,20,30,255))
        base.putpixel((0,0),(5,6,7,0))
        source=Image.new("RGBA",(20,20),(230,20,40,255))
        new=transfer_patch(base,source,[0,0,1,1],[.25,.25,.75,.75])
        self.assertEqual(new.getpixel((20,20)),(230,20,40,255))
        self.assertEqual(new.getpixel((0,0)),base.getpixel((0,0)))
        self.assertEqual(new.getpixel((39,39)),base.getpixel((39,39)))
        self.assertEqual(new.getchannel("A").tobytes(),base.getchannel("A").tobytes())
    def test_invalid_box(self):
        for x in ([0,0,2,1],[.5,0,.1,1],[0,0,float("nan"),1],[0,0,True,1]):
            with self.assertRaises(ValueError):box_pixels(x,(20,20))
    def test_refuse_transparent_target(self):
        with self.assertRaises(ValueError):
            transfer_patch(Image.new("RGBA",(20,20)),Image.new("RGBA",(20,20),(255,0,0,255)),[0,0,1,1],[0,0,1,1])
    def test_refuse_empty_source(self):
        with self.assertRaises(ValueError):
            transfer_patch(Image.new("RGBA",(20,20),(255,0,0,255)),Image.new("RGBA",(20,20)),[0,0,1,1],[0,0,1,1])
    def native_fixture(self,action,bad=False):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lab=root/"lab";out=root/"out";out.mkdir()
            (lab/"reviews").mkdir(parents=True);(lab/"saves").mkdir()
            layer=lab/"reviews/layer.png";guide=lab/"reviews/guide.png"
            Image.new("RGBA",(40,40),(10,20,30,255)).save(layer)
            Image.new("RGBA",(40,40),(0,0,0,255)).save(guide)
            Image.new("RGBA",(20,20),(230,20,40,255)).save(out/"clothes.png")
            Image.new("RGB",(20,20),"red").save(out/"reference.png")
            image={"id":"native"}
            row={"layer_id":"l","image":image,"state_sha256":"fixture","Visibility":True}
            stack=[{"image_id":"im","image":image,"layer_ids":["l"],"stack_sha256":"s"}]
            calls=[]
            async def call(name,args):
                calls.append(name);b={"model_token":"t"}
                if name=="get_status":return {**b,"mode":"copy"}
                if name=="list_texture_regions":return {**b,"regions":[{"part":"Tops","region_id":"r","editor_mode":"Clothing","native_type":"native/Tops"}]}
                if name in ("open_texture_editor","close_texture_editor"):return {**b,"settled":True}
                if name=="inspect_texture_canvas":return {**b,"region_id":"r","current_group_type":"native/Tops","images":[{"image_id":"im","image":image}]}
                if name=="list_texture_layers":return {**b,"region_id":"r","layers":[row],"images":stack}
                if name=="export_texture_layer":return {**b,"path":str(layer),"sha256":digest(layer)}
                if name=="export_texture_guide":return {**b,"path":str(guide),"sha256":digest(guide),"current_group_type":"native/Tops"}
                if name=="recolor_texture_layer":
                    self.assertEqual(args["expected_layer_sha256"],digest(layer));self.assertEqual(args["expected_state_sha256"],"fixture")
                    self.assertEqual(args["color"],[.2,.3,.4]);Image.new("RGBA",(40,40),(51,76,102,255)).save(layer)
                    return {**b,"readback_verified":not bad}
                if name=="replace_texture_layer":
                    staged=lab/"saves"/args["filename"]
                    self.assertEqual(digest(staged),args["expected_png_sha256"])
                    self.assertEqual(digest(layer),args["expected_layer_sha256"])
                    self.assertEqual(args["expected_state_sha256"],"fixture")
                    layer.write_bytes(staged.read_bytes())
                    return {**b,"readback_verified":not bad}
                raise AssertionError(name)
            def propose(kind,context,image=None):
                return {"regions":{"ids":["r"],"note":""},"target":{"layer_id":"l","source":"1","note":""},
                    "art":{"action":action,"rgb":[.2,.3,.4],"source_box":[0,0,1,1],"uv_box":[.25,.25,.75,.75],"note":""}}[kind]
            task=fit_textures(call,propose,out,lab,{"layers":[{"number":1,"file":"clothes.png","name":"clothes","source":"visible_photo_mask"}]})
            if bad:
                with self.assertRaisesRegex(RuntimeError,"readback"):asyncio.run(task)
                return
            r=asyncio.run(task)
            self.assertEqual(r["status"],"native_uv_values_verified")
            self.assertEqual(r["edited_layers"],1)
            self.assertEqual(list((lab/"saves").iterdir()),[])
            self.assertEqual(calls[-1],"close_texture_editor")
            with Image.open(layer) as im:self.assertEqual(im.getpixel((20,20)),(230,20,40,255) if action=="patch" else (51,76,102,255))
    def test_native_patch_fixture(self):self.native_fixture("patch")
    def test_native_recolor_fixture(self):self.native_fixture("recolor")
    def test_unconfirmed_patch_rejected(self):self.native_fixture("patch",True)
    def test_unconfirmed_recolor_rejected(self):self.native_fixture("recolor",True)
if __name__=="__main__":unittest.main()
