import asyncio,tempfile,unittest,json
from pathlib import Path
from PIL import Image
from cold_validation import raster_snapshot,layer_digest,stack_digest,native_pid,verify_cold,prepare_cold
from native_validation import same
from native_output import digest

class ColdTests(unittest.TestCase):
    def test_pixels_and_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            lab=Path(d);(lab/"reviews").mkdir()
            p=lab/"reviews/a.png";Image.new("RGBA",(16,16),(1,2,3,255)).save(p)
            image={"transferable_id":"t1","image_id":"i1"};key=json.dumps(image,separators=(",",":"))
            row={"layer_id":"l","Name":"test","Opacity":1,"Visibility":True,"CompositionMode":"Normal","AlphaLocked":False,"image":image}
            row["state_sha256"]=layer_digest(row)
            async def call(name,args):
                b={"model_token":"t"}
                if name=="list_texture_regions":return {**b,"regions":[{"region_id":"r","part":"Tops","native_type":"Clothing.Tops"}]}
                if name=="list_texture_layers":return {**b,"region_id":"r","layers":[row],"images":[{"image_id":key,"image":image,"order":"bottom_to_top","layer_ids":["l"],"stack_sha256":stack_digest([row])}]}
                if name=="export_texture_layer":return {**b,"path":str(p),"sha256":digest(p),"bytes":p.stat().st_size,"region_id":"r","layer":dict(row)}
                raise AssertionError(name)
            before=asyncio.run(raster_snapshot(call,"t",lab))
            same(before,asyncio.run(raster_snapshot(call,"t",lab)))
            Image.new("RGBA",(16,16),(1,2,4,255)).save(p)
            with self.assertRaises(RuntimeError):same(before,asyncio.run(raster_snapshot(call,"t",lab)))
            row["Opacity"]=.5
            with self.assertRaisesRegex(RuntimeError,"metadata digest"):asyncio.run(raster_snapshot(call,"t",lab))
    def test_unmapped_layer(self):
        async def call(name,args):
            b={"model_token":"t"}
            if name=="list_texture_regions":return {**b,"regions":[{"region_id":"r","part":"Tops","native_type":"Clothing.Tops"}]}
            if name=="list_texture_layers":return {**b,"region_id":"r","layers":[{"layer_id":"l","state_sha256":layer_digest({"layer_id":"l"})}],"images":[]}
            raise AssertionError(name)
        with self.assertRaisesRegex(RuntimeError,"Unmapped raster layer"):asyncio.run(raster_snapshot(call,"t",Path(".")))
    def test_native_pid(self):
        self.assertEqual(native_pid({"pid":123}),123)
        for value in (None,True,0,-1,"123"):
            with self.assertRaises(RuntimeError):native_pid({"pid":value})
    def test_cold_reopen_same_pid_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);out=root/"job";out.mkdir();lab=root/"lab";(lab/"saves").mkdir(parents=True)
            p=lab/"saves/job.vroid";p.write_bytes(b"fixture");(out/p.name).write_bytes(p.read_bytes())
            async def call(name,args):
                self.assertEqual(name,"get_status")
                return {"model_token":"new","mode":"copy","connected":True,"writes_blocked":False,"pid":42}
            with self.assertRaisesRegex(RuntimeError,"different native PID"):asyncio.run(verify_cold(call,out,lab,{},{"pid":42},digest(p)))
            self.assertEqual(json.loads((out/"stage12-cold-reopen.json").read_text())["status"],"failed")
if __name__=="__main__":unittest.main()
