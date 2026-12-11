import asyncio,tempfile,unittest
from pathlib import Path
from PIL import Image
from texture_detail import uv_mask,overlay_patch,validate_marks,extend_textures
from texture_fit import digest

def surface():
    return {"schema":"vroid-native-texture-overlay-v1","uv_origin":"UV coordinates as returned by the native mesh; Unity +V upward",
            "meshes":[{"image":{"id":"a"},"positions":[[0,0,0]]*3,"uv0":[[0,0],[1,0],[0,1]],"submeshes":[{"triangles":[0,1,2]}]}]}
def mark():
    return {"kind":"stamp","points":[[.2,.3]],"radius":.02,"aspect":1,"rotation_deg":0,"hardness":.5,"color":[.8,.2,.3,1],"mirror_x":False}

class ExtendedUVTests(unittest.TestCase):
    def test_native_mask_orientation(self):
        m=uv_mask(surface(),{"id":"a"},(64,64))
        self.assertEqual(m.getpixel((5,58)),255)
        self.assertEqual(m.getpixel((58,5)),0)
        with self.assertRaises(ValueError):uv_mask(surface(),{"id":"b"},(64,64))
    def test_overlay_reject_outside_uv(self):
        m=uv_mask(surface(),{"id":"a"},(64,64))
        im=Image.new("RGBA",(16,16),(250,0,0,255))
        with self.assertRaises(ValueError):overlay_patch(im,m,[0,0,1,1],[.7,0,.9,.2])
        result=overlay_patch(im,m,[0,0,1,1],[.05,.7,.25,.9])
        self.assertEqual(result.getpixel((8,50)),(250,0,0,255))
        self.assertEqual(result.getpixel((55,5)),(0,0,0,0))
    def test_invalid_native_triangles(self):
        s=surface();s["meshes"][0]["submeshes"][0]["triangles"]=[0,1,99]
        with self.assertRaises(ValueError):uv_mask(s,{"id":"a"},(64,64))
    def test_invalid_marks(self):
        self.assertEqual(validate_marks({"marks":[mark()],"note":""}),[mark()])
        for field,value in (("radius",.5),("points",[[2,0]]),("color",[1,0,0,2]),("mirror_x",1)):
            m=mark();m[field]=value
            with self.assertRaises(ValueError):validate_marks({"marks":[m],"note":""})
    def overlay_fixture(self,kind,bad=False):
        part="Cheek" if kind=="makeup" else "BodySkin"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lab=root/"lab";out=root/"out";out.mkdir()
            (lab/"reviews").mkdir(parents=True);(lab/"saves").mkdir()
            mask=lab/"reviews/mask.png";Image.new("RGBA",(32,32),(255,255,255,255)).save(mask)
            png=lab/"saves/preview.png";Image.new("RGBA",(32,32),(200,20,30,100)).save(png)
            exported=lab/"reviews/new.png";exported.write_bytes(png.read_bytes())
            Image.new("RGB",(64,64),"pink").save(out/"reference.png")
            image={"id":"a"};base={"layer_id":"l","state_sha256":"s","Visibility":True,"image":image}
            new={"layer_id":"n","state_sha256":"new","Visibility":True,"image":image}
            state={"painted":False}
            async def call(name,args):
                b={"model_token":"t"}
                if name=="get_status":return {**b,"mode":"copy"}
                if name=="list_texture_regions":return {**b,"regions":[{"region_id":"r","native_type":"native/"+part,"editor_mode":"Face","part":part}]}
                if name=="inspect_hair_materials":return {**b,"membership_complete":True,"materials":[]}
                if name in ("open_texture_editor","close_texture_editor"):return {**b,"settled":True}
                if name=="inspect_texture_canvas":return {**b,"region_id":"r","current_group_type":"native/"+part,"images":[{"image_id":"im","image":image}]}
                if name=="list_texture_layers":return {**b,"region_id":"r","layers":[base,new] if state["painted"] else [base],"images":[{"image_id":"im","layer_ids":["l","n"] if state["painted"] else ["l"]}]}
                if name in ("export_makeup_region_mask","export_body_paint_mask"):return {**b,"mask_id":"m","manifest_sha256":"x","mask_path":str(mask),"mask_png_sha256":digest(mask)}
                if name=="inspect_toenail_targets":return {**b,"separable":True,"targets":[{"id":"nail"}],"map_id":"m","manifest_sha256":"x"}
                if name==("preview_toenail_color" if kind=="toenail" else "preview_"+kind+"_marks"):return {**b,"filename":"preview.png","png_sha256":digest(png)}
                if name==("paint_toenail_color" if kind=="toenail" else "paint_"+kind+"_marks"):
                    state["painted"]=True
                    return {**b,"preview":{"png_sha256":"bad" if bad else digest(png)},"native_import":{**b,"settled":True,"promoted_to_top":True,"layer":new}}
                if name=="export_texture_layer":return {**b,"path":str(exported),"sha256":digest(exported)}
                raise AssertionError(name)
            def propose(operation,ctx,image=None):
                return {"extended":{"regions":["r"],"hair":[],"toenails":kind=="toenail","handnails":False,"note":""},"marks":{"marks":[] if kind=="toenail" else [mark()],"note":""},"nails":{"nails":[{"id":"nail","color":[1,0,0,1]}],"note":""}}[operation]
            task=extend_textures(call,propose,out,lab,{})
            if bad:
                with self.assertRaisesRegex(RuntimeError,"preview"):asyncio.run(task)
                return
            r=asyncio.run(task)
            self.assertEqual(r["status"],"native_uv_values_verified");self.assertEqual(r["edited_layers"],1)
    def test_overlay_import_fixture(self):self.overlay_fixture("makeup")
    def test_body_marks_fixture(self):self.overlay_fixture("body")
    def test_toenail_fixture(self):self.overlay_fixture("toenail")
    def test_mismatched_previews(self):
        for kind in ("makeup","body","toenail"):
            with self.subTest(kind=kind):self.overlay_fixture(kind,True)
if __name__=="__main__":unittest.main()
