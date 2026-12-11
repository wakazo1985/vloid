import asyncio,tempfile,unittest
from pathlib import Path
from PIL import Image
from cold_validation import raster_snapshot
from native_validation import same
from native_output import digest

class ColdTests(unittest.TestCase):
    def test_pixels_and_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            lab=Path(d);(lab/"reviews").mkdir()
            p=lab/"reviews/a.png";Image.new("RGBA",(16,16),(1,2,3,255)).save(p)
            async def call(name,args):
                b={"model_token":"t"}
                if name=="list_texture_regions":return {**b,"regions":[{"region_id":"r","part":"Tops"}]}
                if name=="list_texture_layers":return {**b,"region_id":"r","layers":[{"layer_id":"l","Name":"test","Opacity":1,"Visibility":True}],"images":[{"image_id":"i","layer_ids":["l"]}]}
                if name=="export_texture_layer":return {**b,"path":str(p),"sha256":digest(p)}
                raise AssertionError(name)
            before=asyncio.run(raster_snapshot(call,"t",lab))
            same(before,asyncio.run(raster_snapshot(call,"t",lab)))
            Image.new("RGBA",(16,16),(1,2,4,255)).save(p)
            with self.assertRaises(RuntimeError):same(before,asyncio.run(raster_snapshot(call,"t",lab)))
    def test_unmapped_layer(self):
        async def call(name,args):
            b={"model_token":"t"}
            if name=="list_texture_regions":return {**b,"regions":[{"region_id":"r","part":"Tops"}]}
            if name=="list_texture_layers":return {**b,"region_id":"r","layers":[{"layer_id":"l"}],"images":[]}
            raise AssertionError(name)
        with self.assertRaisesRegex(RuntimeError,"Unmapped raster layer"):asyncio.run(raster_snapshot(call,"t",Path(".")))
if __name__=="__main__":unittest.main()
