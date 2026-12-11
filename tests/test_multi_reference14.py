"""Actual public-image detector/review smoke, separate from native generation acceptance."""
import hashlib,json,subprocess,sys,tempfile,unittest,urllib.request
from pathlib import Path
import app

class MultiReferenceTests(unittest.TestCase):
    def test_real_public_photos(self):
        app.setup_dirs()
        fixtures=[("portrait.jpg","face",478),("pose.jpg","pose",33)]
        results=[]
        for name,part,expected in fixtures:
            with self.subTest(image=name), tempfile.TemporaryDirectory(dir=app.ROOT/"output") as d:
                folder=Path(d);url="https://storage.googleapis.com/mediapipe-assets/"+name
                with urllib.request.urlopen(url,timeout=60) as response:raw=response.read(app.MAX_BYTES+1)
                self.assertLessEqual(len(raw),app.MAX_BYTES)
                data=app.analyze_full(raw,"photo",folder)
                self.assertEqual(len(data[part]),expected)
                self.assertEqual(sum(p["pixels"] for p in data["photo_parts"]["regions"]),data["width"]*data["height"])
                run=subprocess.run([sys.executable,str(app.ROOT/"review_worker.py"),"--image",str(folder/"input.png"),"--mode","photo"],capture_output=True,text=True,encoding="utf8",cwd=app.ROOT,timeout=180)
                self.assertEqual(run.returncode,0,run.stderr[-4000:])
                review=json.loads(run.stdout.splitlines()[-1])
                self.assertEqual(len(review[part]),expected)
                self.assertIsInstance(review["regions"],dict)
                results.append({"source":url,"sha256":hashlib.sha256(raw).hexdigest(),"face_points":len(data["face"]),"pose_points":len(data["pose"]),"review_regions":list(review["regions"])})
        print("Actual multi-reference analysis:",json.dumps(results))
if __name__=="__main__":unittest.main()
