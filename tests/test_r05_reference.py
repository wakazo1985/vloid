import hashlib,json,tempfile,unittest
from pathlib import Path
from PIL import Image
from reference_pipeline import coverage,file_hash,verify_reference
from job_diagnostics import atomic_json

class ReferenceContract(unittest.TestCase):
    def fixture(self,root,mode="photo"):
        image=root/"input.png";Image.new("RGBA",(64,32),"red").save(image)
        raw=hashlib.sha256(b"original").hexdigest()
        state={"kind":"generate","mode":mode,"input_sha256":raw}
        e={"mode":mode,"reference_sha256":raw,"normalized_sha256":file_hash(image),"width":64,"height":32,
           "face":[{"x":.5,"y":.5,**({"score":.99} if mode=="anime" else {"z":0.0})}],"pose":[]}
        e["coverage"]=coverage(e)
        atomic_json(root/"job-state.json",state);atomic_json(root/"evidence.json",e)
        return image,e
    def test_one_photo_and_one_anime_reference(self):
        for mode in ("photo","anime"):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                root=Path(d);image,e=self.fixture(root,mode)
                self.assertEqual(verify_reference(image,root),e)
                report=json.loads((root/"stage04-source-verified.json").read_text(encoding="utf8"))
                self.assertEqual(report["coverage"]["source_count"],1)
                self.assertEqual(report["coverage"]["body"],"not_detected")
                self.assertIn("not_observed",report["coverage"]["unseen_surfaces"])
    def test_changed_pixels_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);image,e=self.fixture(root)
            Image.new("RGBA",(64,32),"blue").save(image)
            with self.assertRaisesRegex(RuntimeError,"changed after analysis"):verify_reference(image,root)
            self.assertFalse((root/"stage04-source-verified.json").exists())
    def test_wrong_raw_identity_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);image,e=self.fixture(root);e["reference_sha256"]="wrong"
            atomic_json(root/"evidence.json",e)
            with self.assertRaisesRegex(RuntimeError,"identity mismatch"):verify_reference(image,root)
    def test_empty_landmarks_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);image,e=self.fixture(root);e["face"]=[];e["coverage"]=coverage(e)
            atomic_json(root/"evidence.json",e)
            with self.assertRaisesRegex(RuntimeError,"reference detection"):verify_reference(image,root)
    def test_different_file_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);image,e=self.fixture(root);p=root/"other.png";p.write_bytes(image.read_bytes())
            with self.assertRaisesRegex(RuntimeError,"input.png"):verify_reference(p,root)
if __name__=="__main__":unittest.main()
