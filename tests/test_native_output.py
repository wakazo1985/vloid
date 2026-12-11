import asyncio,tempfile,unittest,zipfile
from pathlib import Path
from PIL import Image
from native_output import export_pair,digest,check_vroid,publish_pair,required_expression_presets
from review_fit import VIEWS

class NativeOutputTests(unittest.TestCase):
    def flow(self,wrong_hash=False,bad_inspection=False,existing=False,version=1,missing_preset=False,duplicate_preset=False):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lab=root/"lab";out=root/"job";out.mkdir()
            (lab/"saves").mkdir(parents=True);(lab/"reviews").mkdir()
            png=lab/"reviews/view.png";Image.new("RGB",(32,32),"red").save(png)
            calls=[]
            if existing:(out/"job.vrm").write_bytes(b"keep")
            async def call(name,args):
                calls.append(name);b={"model_token":"t"}
                if name=="get_status":return {**b,"mode":"copy","connected":True,"writes_blocked":False}
                if name=="list_groups":return {**b,"membership_complete":True,"groups":[]}
                if name=="list_hair_groups":return {**b,"groups":[]}
                if name=="list_parameters":return {**b,"domain":args["domain"],"total":0,"next_offset":None,"parameters":[]}
                if name=="capture_review":return {**b,"capture_id":"review","views":VIEWS,"size":640,"images":{v:{"path":str(png),"sha256":digest(png)} for v in VIEWS}}
                if name=="save_as":
                    p=lab/"saves"/args["filename"]
                    with zipfile.ZipFile(p,"w") as z:z.writestr("model",b"fixture model bytes"*20)
                    return {**b,"path":str(p),"bytes":p.stat().st_size,"sha256":"wrong" if wrong_hash else digest(p),"attached_copy":False}
                if name=="export_vrm":
                    self.assertEqual(args["version"],version)
                    p=lab/"saves"/args["filename"];p.write_bytes(b"fixture, not a real VRM"*20)
                    return {**b,"path":str(p),"bytes":p.stat().st_size,"sha256":digest(p),"exported":True,"left_export_screen":True,"self_contained":True,"format":"VRM1" if version==1 else "VRM0"}
                raise AssertionError(name)
            def inspect(p,allow):
                self.assertTrue(allow)
                return {"ok":not bad_inspection,"findings":[],"sha256":digest(p),"size_bytes":p.stat().st_size,"vrm_version":"1.0" if version==1 else "0.0","title":"job","meshes":1,"skins":1,"nodes":1,"materials":1,"images":1,"humanoid":{"missing_required":[],"invalid_references":[]},"expressions":{"preset":sorted(required_expression_presets(version)-({"ou" if version==1 else "u"} if missing_preset else set()))+(["blink"] if duplicate_preset else []),"custom":[]}}
            if wrong_hash or bad_inspection or existing or missing_preset or duplicate_preset:
                with self.assertRaises(RuntimeError):asyncio.run(export_pair(call,out,lab,inspect,version=version))
                self.assertFalse((out/"job.vroid").exists())
                if existing:self.assertEqual((out/"job.vrm").read_bytes(),b"keep")
                else:self.assertFalse((out/"job.vrm").exists())
            else:
                r=asyncio.run(export_pair(call,out,lab,inspect,version=version))
                self.assertEqual(r["status"],"native_pair_verified")
                self.assertEqual(set(r["published"]),{"job.vroid","job.vrm"})
                for p in r["files"]:self.assertEqual(digest(out/p["filename"]),p["sha256"])
            return calls
    def test_pair(self):self.assertIn("export_vrm",self.flow())
    def test_pair_vrm0(self):self.assertIn("export_vrm",self.flow(version=0))
    def test_missing_native_preset(self):
        for version in (0,1):
            with self.subTest(version=version):self.flow(version=version,missing_preset=True)
    def test_duplicate_native_preset(self):self.flow(duplicate_preset=True)
    def test_wrong_hash(self):self.assertNotIn("export_vrm",self.flow(wrong_hash=True))
    def test_inspection_failure(self):self.assertIn("export_vrm",self.flow(bad_inspection=True))
    def test_existing(self):self.assertNotIn("save_as",self.flow(existing=True))
    def test_empty_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.vroid"
            with zipfile.ZipFile(p,"w"):pass
            with self.assertRaises(RuntimeError):check_vroid(p)
    def test_pair_publication_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);out=root/"out";out.mkdir()
            a=root/"a";b=root/"b";a.write_bytes(b"a");b.write_bytes(b"b");(out/"b").write_bytes(b"existing")
            with self.assertRaises(FileExistsError):publish_pair([a,b],out,[{"bytes":1,"sha256":digest(a)},{"bytes":1,"sha256":digest(b)}])
            self.assertFalse((out/"a").exists());self.assertEqual((out/"b").read_bytes(),b"existing")
if __name__=="__main__":unittest.main()
