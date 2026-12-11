import json
import tempfile
import unittest
from pathlib import Path

class ReferenceFileTests(unittest.TestCase):
    def test_psd_real_file(self):
        from PIL import Image
        from psd_tools import PSDImage
        from psd_tools.api.layers import PixelLayer
        from reference_pipeline import visual_evidence
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            job=root/"output"/"sample"
            job.mkdir(parents=True)
            psd=PSDImage.new("RGB",(64,64))
            PixelLayer.frompil(Image.new("RGBA",(32,32),(120,70,30,255)),
                               psd,name="hair")
            p=job/"input.psd"
            psd.save(p)
            data=dict(mode="anime",face_engine="test",width=64,height=64,
                      face=[dict(x=.3,y=.4)],pose=[],landmark_status="analysis_only",
                      warnings=[],psd=[p.relative_to(root).as_posix()])
            (job/"evidence.json").write_text(json.dumps(data),encoding="utf8")
            summary,images=visual_evidence(job,root)
            self.assertEqual(summary["layers"][0]["name"],"hair")
            self.assertEqual(summary["face_xy"],[[0,.3,.4]])
            self.assertEqual(len(images),1)
            with Image.open(images[0]) as im:
                self.assertEqual(im.size,(1000,250))
    def test_blank_real_mediapipe(self):
        import io
        from PIL import Image
        from app import analyze
        data=io.BytesIO()
        Image.new("RGB",(128,128),(128,128,128)).save(data,format="PNG")
        r=analyze(data.getvalue(),"photo")
        self.assertEqual(r["status"],"no_detection")
        self.assertEqual(r["face"],[])
        self.assertEqual(r["pose"],[])
if __name__=="__main__":
    unittest.main()
