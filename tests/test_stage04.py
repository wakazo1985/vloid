import io
import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import numpy as np
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer
import app
from reference_pipeline import evidence,visual_evidence
from photo_parts import CLASSES

class Stage04(unittest.TestCase):
    def test_real_photo_analysis(self):
        app.setup_dirs()
        with urllib.request.urlopen("https://storage.googleapis.com/mediapipe-assets/portrait.jpg",timeout=60) as response:
            raw=response.read()
        with tempfile.TemporaryDirectory(dir=app.ROOT/"output") as d:
            job=Path(d)
            report=app.analyze_full(raw,"photo",job)
            self.assertEqual(len(report["face"]),478)
            parts=report["photo_parts"]
            self.assertEqual([x["name"] for x in parts["regions"]],list(CLASSES))
            width,height=parts["canvas_size"]
            self.assertEqual(sum(x["pixels"] for x in parts["regions"]),width*height)
            self.assertGreater(next(x["pixels"] for x in parts["regions"] if x["name"]=="hair"),0)
            self.assertGreater(next(x["pixels"] for x in parts["regions"] if x["name"]=="face_skin"),0)
            self.assertGreater(next(x["pixels"] for x in parts["regions"] if x["name"]=="clothes"),0)
            self.assertTrue(report["preview_files"])
            for p in parts["regions"]:
                if p.get("file"):
                    with Image.open(job/p["file"]) as im:
                        self.assertEqual(im.mode,"RGBA")
                        self.assertEqual(im.size,(width,height))
                        self.assertEqual(int((np.asarray(im.getchannel("A"))==255).sum()),p["pixels"])
            persisted=json.loads((job/"evidence.json").read_text(encoding="utf8"))
            self.assertEqual(persisted["layers"],report["layers"])
            print("Photo classes:",[(p["name"],p["pixels"]) for p in parts["regions"]])
    def test_all_psd_layers_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);job=root/"job";job.mkdir()
            psd=PSDImage.new("RGB",(64,64))
            for i in range(35):
                PixelLayer.frompil(Image.new("RGBA",(8,8),(i,20,40,255)),psd,name="layer-"+str(i))
            psd.save(job/"source.psd")
            data=dict(mode="anime",face_engine="fixture",width=64,height=64,face=[],pose=[],
                      landmark_status="analysis_only",warnings=[],psd=["job/source.psd"])
            (job/"evidence.json").write_text(json.dumps(data),encoding="utf8")
            summary,previews=visual_evidence(job,root)
            self.assertEqual(len(summary["layers"]),35)
            self.assertEqual(len(previews),5)
            for layer in summary["layers"]:
                self.assertEqual(layer["canvas_size"],[64,64])
                self.assertTrue((job/layer["file"]).is_file())
    def test_photo_segmentation_failure_not_success(self):
        with tempfile.TemporaryDirectory() as d:
            job=Path(d)
            def analyze(*args):
                return dict(face_engine="test",width=1,height=1,face=[],pose=[],status="no_detection",warnings=[])
            def fail(*args):raise RuntimeError("segmentation failed")
            with self.assertRaisesRegex(RuntimeError,"segmentation failed"):
                evidence(b"x","photo",job,analyze,fail,segment_photo=fail)
            self.assertFalse((job/"evidence.json").exists())
    def test_invalid_mode(self):
        with self.assertRaises(ValueError):app.analyze(b"x","other")
if __name__=="__main__":unittest.main()
