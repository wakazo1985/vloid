"""Roadmap 02: test actual published models, with public upstream example images.
No application changes. Results are smoke tests, not a labelled accuracy benchmark.
"""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "output" / "roadmap02"
WORK.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))

URLS = {
    "portrait.jpg": "https://storage.googleapis.com/mediapipe-assets/portrait.jpg",
    "pose.jpg": "https://storage.googleapis.com/mediapipe-assets/pose.jpg",
    "anime.jpg": "https://raw.githubusercontent.com/hysts/anime-face-detector/main/assets/input.jpg",
}

def download(name):
    p = WORK / name
    if not p.exists():
        with urllib.request.urlopen(URLS[name], timeout=60) as response:
            data = response.read(30_000_001)
        if len(data) > 30_000_000:
            raise ValueError("Fixture exceeds size cap")
        p.write_bytes(data)
    return p

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check_points(points, n):
    assert len(points) == n, (len(points), n)
    assert all(math.isfinite(float(p[k])) for p in points for k in ("x", "y"))

def timed(fn):
    values = []
    times = []
    for _ in range(3):
        start = time.perf_counter()
        values.append(fn())
        times.append(round((time.perf_counter()-start)*1000, 2))
    return values, times

def photos():
    import app
    from PIL import Image
    app.setup_dirs()
    results = []
    for name, field, count in [("portrait.jpg", "face", 478), ("pose.jpg", "pose", 33)]:
        p = download(name)
        values, ms = timed(lambda: app.analyze(p.read_bytes(), "photo"))
        for r in values:
            check_points(r[field], count)
        results.append(dict(fixture=name, source=URLS[name], sha256=sha(p),
                            face=len(values[-1]["face"]), pose=len(values[-1]["pose"]),
                            elapsed_ms=ms, median_ms=statistics.median(ms)))
    blank=WORK/"blank.png"
    Image.new("RGB",(256,256),(128,128,128)).save(blank)
    r=app.analyze(blank.read_bytes(),"photo")
    assert r["status"]=="no_detection" and not r["face"] and not r["pose"]
    results.append(dict(fixture="blank.png",sha256=sha(blank),face=0,pose=0))
    return results

def anime():
    import cv2
    import numpy as np
    from anime_face_detector import create_detector
    p=download("anime.jpg")
    image=cv2.imread(str(p))
    assert image is not None
    results=[]
    crop=None
    for model in ("yolov3","faster-rcnn"):
        start=time.perf_counter()
        d=create_detector(model,device="cpu")
        load=round((time.perf_counter()-start)*1000,2)
        predictions,ms=timed(lambda: d(image))
        for preds in predictions:
            assert len(preds)>0, model+" found no face"
            for pred in preds:
                points=np.asarray(pred["keypoints"])
                assert points.shape==(28,3) and np.isfinite(points).all()
        preds=predictions[-1]
        results.append(dict(model=model,fixture=p.name,source=URLS[p.name],sha256=sha(p),
                            faces=len(preds),points_per_face=28,load_ms=load,
                            elapsed_ms=ms,median_ms=statistics.median(ms)))
        if model=="yolov3":
            best=max(preds,key=lambda pred:float(pred["bbox"][4]))
            x1,y1,x2,y2=map(float,best["bbox"][:4])
            h,w=image.shape[:2]
            pad=.30*max(x2-x1,y2-y1)
            crop=image[max(0,int(y1-pad)):min(h,int(y2+pad)),max(0,int(x1-pad)):min(w,int(x2+pad))]
        del d
    assert crop is not None and crop.size
    ok,encoded=cv2.imencode(".png",crop)
    assert ok
    env=dict(os.environ,HF_HUB_OFFLINE="1")
    run=subprocess.run([sys.executable,str(ROOT/"anime_worker.py")],input=encoded.tobytes(),
                       capture_output=True,env=env,cwd=ROOT,timeout=300,check=True)
    points=json.loads(run.stdout.decode("utf8").splitlines()[-1])
    check_points(points,28)
    results.append(dict(model="app anime_worker / YOLOv3",fixture="crop from upstream positive",
                        crop_sha256=hashlib.sha256(encoded.tobytes()).hexdigest(),
                        points=len(points),offline_model_cache=True))
    return results

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("engine",choices=["photo","anime"])
    args=parser.parse_args()
    packages=["mediapipe"] if args.engine=="photo" else ["anime-face-detector","torch","torchvision"]
    result={"engine":args.engine,"platform":platform.platform(),"python":sys.version,
            "packages":{p:importlib.metadata.version(p) for p in packages},"status":"failed"}
    try:
        result["cases"]=(photos if args.engine=="photo" else anime)()
        result["status"]="passed"
    except Exception as e:
        result["error"]=repr(e)
        raise
    finally:
        target=WORK/(args.engine+"-results.json")
        target.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf8")
        print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=="__main__":
    main()
