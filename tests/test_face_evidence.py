import tempfile,unittest
from pathlib import Path
from PIL import Image
from native_output import digest
from runtime_validation import verify_face_evidence

class FaceEvidenceTests(unittest.TestCase):
    def test_complete_and_tampered_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);folder=out/"stage12-face-evidence";folder.mkdir()
            files=[]
            for name in ("neutral","neutral-repeat","neutral-restored","aa"):
                p=folder/(name+".png");Image.new("RGB",(512,512),"red").save(p)
                files.append({"name":name,"path":"stage12-face-evidence/"+p.name,"sha256":digest(p),"bytes":p.stat().st_size})
            r={"facial":{"required":["aa"]},"face_render":{"status":"captured","files":files}}
            self.assertEqual(verify_face_evidence(out,r)["status"],"captured")
            with self.assertRaisesRegex(RuntimeError,"missing"):verify_face_evidence(out,{**r,"face_render":{"status":"captured","files":files[:-1]}})
            p=folder/"aa.png";p.write_bytes(b"tampered")
            with self.assertRaisesRegex(RuntimeError,"identity mismatch"):verify_face_evidence(out,r)
    def test_wrong_dimensions(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);folder=out/"stage12-face-evidence";folder.mkdir()
            files=[]
            for name in ("neutral","neutral-repeat","neutral-restored"):
                p=folder/(name+".png");Image.new("RGB",(32,32)).save(p)
                files.append({"name":name,"path":"stage12-face-evidence/"+p.name,"sha256":digest(p),"bytes":p.stat().st_size})
            with self.assertRaisesRegex(RuntimeError,"Invalid face evidence"):verify_face_evidence(out,{"facial":{"required":[]},"face_render":{"status":"captured","files":files}})
if __name__=="__main__":unittest.main()
