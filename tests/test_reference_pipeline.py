import unittest
import tempfile
from pathlib import Path
from reference_pipeline import evidence

class ReferenceTests(unittest.TestCase):
    def report(self,raw,mode):
        return dict(face_engine=mode,width=100,height=200,face=[],pose=[],status="no_detection",warnings=[])
    def test_photo_does_not_call_anime(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            def fail(*args): self.fail("Unexpected PSD call")
            self.assertEqual(evidence(b"x","photo",p,self.report,fail)["psd"],[])
            self.assertTrue((p/"evidence.json").is_file())
    def test_anime_uses_both(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            calls=[]
            def split(image,job):
                calls.append((image,job))
                return ["output/example/input.psd"]
            data=evidence(b"x","anime",p,self.report,split)
            self.assertEqual(calls,[(p/"input.png",p)])
            self.assertEqual(data["face_engine"],"anime")
            self.assertTrue(data["psd"])
    def test_missing_psd_is_not_success(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):
                evidence(b"x","anime",Path(d),self.report,lambda *a:[])
if __name__=="__main__":
    unittest.main()
