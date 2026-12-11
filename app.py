"""Local reference analysis and experimental native avatar generation."""
import argparse
import hashlib
import io
import json
import logging
import os
import subprocess
import threading
import sys
import secrets
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
MAX_BYTES = 20 * 1024 * 1024
TOKEN = secrets.token_urlsafe(32)
GENERATE_LOCK = threading.Lock()

def setup_dirs():
    for name in ("models", "output", "logs", "runtime/temp"):
        (ROOT / name).mkdir(parents=True, exist_ok=True)

def detectors():
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    face = vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODELS / "face_landmarker.task")),
        num_faces=2, running_mode=vision.RunningMode.IMAGE)
    pose = vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODELS / "pose_landmarker_full.task")),
        num_poses=2, running_mode=vision.RunningMode.IMAGE)
    return mp, vision, face, pose

def points(items):
    return [{"x": float(p.x), "y": float(p.y), "z": float(p.z),
             **({"visibility": float(p.visibility)} if getattr(p, "visibility", None) is not None else {})}
            for p in items]

def anime_face(image,diagnostic_folder=None):
    worker = ROOT / "runtime/anime-venv/Scripts/python.exe"
    if not worker.is_file():
        raise RuntimeError("Run setup-anime.cmd first")
    env = dict(os.environ, HF_HOME=str(MODELS/"huggingface"),
               TORCH_HOME=str(MODELS/"torch"), HF_HUB_OFFLINE="1",
               HF_HUB_DISABLE_TELEMETRY="1", PYTHONNOUSERSITE="1",
               PYTHONDONTWRITEBYTECODE="1")
    from detail_diagnostics import run_capture
    out = run_capture(diagnostic_folder or ROOT/"logs","anime-worker",[str(worker), str(ROOT/"anime_worker.py")],
                         input=image, env=env,
                         cwd=ROOT, timeout=300)
    if out.returncode:
        logging.error("Anime worker exited with code %s; see anime-worker logs",out.returncode)
        raise RuntimeError("Anime inference failed; see anime-worker logs")
    return json.loads(out.stdout.decode("utf-8").splitlines()[-1])

def analyze(raw, mode="photo", persist=True,diagnostic_folder=None):
    if mode not in ("photo","anime"):
        raise ValueError("Invalid mode")
    import numpy as np
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("PNG", "JPEG", "WEBP"):
            raise ValueError("PNG / JPEG / WebP only")
        if im.width * im.height > 25_000_000:
            raise ValueError("Image too large (25 megapixels maximum)")
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((2048, 2048))
        arr = np.asarray(im)
        width, height = im.size
        encoded = io.BytesIO()
        im.save(encoded, format='PNG')
    mp, vision, face_opts, pose_opts = detectors()
    frame = mp.Image(image_format=mp.ImageFormat.SRGB, data=arr)
    faces = []
    if mode == "photo":
        with vision.FaceLandmarker.create_from_options(face_opts) as d:
            faces = d.detect(frame).face_landmarks
    with vision.PoseLandmarker.create_from_options(pose_opts) as d:
        poses = d.detect(frame).pose_landmarks
    if len(faces) > 1 or len(poses) > 1:
        raise ValueError("Multiple people detected; use one person per image")
    face = anime_face(encoded.getvalue(),diagnostic_folder) if mode == "anime" else (points(faces[0]) if faces else [])
    pose = points(poses[0]) if poses else []
    report = {
        "schema": 1, "status": "analysis_only" if face or pose else "no_detection",
        "image_sha256": hashlib.sha256(raw).hexdigest(),
        "width": width, "height": height,
        "face": face, "pose": pose, "face_engine": "hysts/anime-face-detector@0.1.0" if mode == "anime" else "MediaPipe",
        "warnings": ["Illustration body landmarks from photo-trained MediaPipe are not validated." if mode == "anime" else "Photo mode.",
                     "Depth is estimated by the model, not measured.",
                     "No VROID or VRM file has been generated."],
    }
    if persist:
        name = uuid.uuid4().hex + ".json"
        report["report_file"] = "output/" + name
        dest = ROOT / "output" / name
        atomic_json(dest,report)
    logging.info("Analysis %s: face=%d pose=%d", report.get("report_file","in-memory"), len(face), len(pose))
    return report

def analyze_full(raw,mode,job):
    from PIL import Image, ImageOps
    from reference_pipeline import evidence, visual_evidence
    from photo_parts import segment
    from seethrough_adapter import run as decompose
    if mode not in ("photo","anime"):
        raise ValueError("Invalid mode")
    job=Path(job)
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("PNG","JPEG","WEBP") or im.width*im.height>25_000_000:
            raise ValueError("Unsupported image")
        im=ImageOps.exif_transpose(im).convert("RGBA")
        im.thumbnail((2048,2048))
        im.save(job/"input.png")
    data=evidence(raw,mode,job,lambda raw,mode:analyze(raw,mode,diagnostic_folder=job),decompose,
                  segment_photo=lambda p,j:segment(p,j,MODELS))
    summary,sheets=visual_evidence(job,ROOT)
    data.update(layers=summary["layers"],preview_files=[p.name for p in sheets],
                report_file=(job/"evidence.json").relative_to(ROOT).as_posix(),
                status=data["landmark_status"],job=job.relative_to(ROOT).as_posix())
    atomic_json(job/"evidence.json",data)
    return data

from job_diagnostics import atomic_json
from ui_jobs import Jobs
def decompose_only(raw,mode,job):
    from PIL import Image,ImageOps
    from seethrough_adapter import run
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("PNG","JPEG","WEBP") or im.width*im.height>25_000_000:raise ValueError("Unsupported image")
        img=Path(job)/"input.png"
        ImageOps.exif_transpose(im).convert("RGBA").save(img)
    return {"status":"psd_only","files":run(img,job)}

JOBS=Jobs(ROOT,GENERATE_LOCK,analyze_full,decompose_only,isolated=True)

class Handler(BaseHTTPRequestHandler):
    def send_data(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)
    def reply(self, status, data):
        self.send_data(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")
    def allowed(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"
    def do_GET(self):
        if not self.allowed():
            return self.reply(404,{"error":"Not found"})
        if self.path=='/jobs':
            if self.headers.get('X-Vloid-Token') != TOKEN:return self.reply(403,{'error':'Forbidden'})
            return self.reply(200,{"jobs":JOBS.history()})
        if self.path.startswith('/jobs/'):
            if self.headers.get('X-Vloid-Token') != TOKEN:return self.reply(403,{'error':'Forbidden'})
            try:
                parts=self.path.split('/')
                if len(parts)==3:return self.reply(200,JOBS.get(parts[2]))
                if len(parts)==4:
                    if parts[3]=='live':
                        from diagnostic_export import tail
                        JOBS.get(parts[2])
                        return self.reply(200,tail(JOBS.folder(parts[2])))
                    if parts[3]=='diagnostics.zip':
                        from diagnostic_export import archive
                        state=JOBS.get(parts[2])
                        p=archive(ROOT,JOBS.folder(parts[2]),state)
                    else:p=JOBS.file(parts[2],parts[3])
                    typ={'.png':'image/png','.json':'application/json','.log':'text/plain; charset=utf-8'}.get(p.suffix.lower(),'application/octet-stream')
                    self.send_response(200)
                    self.send_header("Content-Type",typ)
                    self.send_header("Content-Length",str(p.stat().st_size))
                    self.send_header("Cache-Control","no-store")
                    self.send_header("X-Content-Type-Options","nosniff")
                    self.end_headers()
                    import shutil
                    with p.open("rb") as f:shutil.copyfileobj(f,self.wfile)
                    return
            except KeyError:return self.reply(404,{'error':'File unavailable'})
            except (OSError,ValueError,RuntimeError) as exc:
                logging.exception('Job retrieval failed')
                return self.reply(422,{'error':str(exc)})
            return self.reply(404,{'error':'Not found'})
        if self.path != "/":
            return self.reply(404, {"error": "Not found"})
        page = (ROOT / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
        self.send_data(200, page.encode(), "text/html; charset=utf-8")
    def do_POST(self):
        if (not self.allowed() or (self.path not in ("/analyze", "/decompose", "/generate", "/ui-event") and not (self.path.startswith("/jobs/") and self.path.endswith("/cancel")))
                or self.headers.get("X-Vloid-Token") != TOKEN
                or self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}"):
            return self.reply(403, {"error": "Forbidden"})
        try:
            if self.path.startswith("/jobs/") and self.path.endswith("/cancel"):
                parts=self.path.split("/")
                if len(parts)!=4:raise ValueError("Invalid cancel path")
                JOBS.cancel(parts[2]);return self.reply(202,{"status":"cancelling"})
            size = int(self.headers.get("Content-Length", "0"))
            if self.path=="/ui-event":
                if not 0<size<=16384:raise ValueError("Invalid UI event size")
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict) or set(data)!={"job","operation","message"} or not all(isinstance(data[k],str) for k in data):raise ValueError("Invalid UI event")
                from detail_diagnostics import record
                folder=ROOT/"logs"
                if data["job"]:
                    try:JOBS.get(data["job"]);folder=JOBS.folder(data["job"])
                    except KeyError:pass
                record(folder/"ui-events.jsonl",status="failed",operation=data["operation"][:100],message=data["message"])
                return self.reply(200,{"saved":True})
            if not 0 < size <= MAX_BYTES:
                raise ValueError("Image must be between 1 byte and 20 MiB")
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Incomplete upload")
            kind={"/generate":"generate","/analyze":"analyze","/decompose":"decompose"}[self.path]
            mode="anime" if kind=="decompose" else self.headers.get("X-Vloid-Mode","photo")
            ident=JOBS.start(raw,mode,int(self.headers.get("X-Vloid-VRM-Version","1")),kind=kind)
            return self.reply(202,{"id":ident,"status":"running"})
        except Exception as exc:
            logging.exception("Analysis failed")
            self.reply(422, {"error": str(exc)})
    def log_message(self, fmt, *args):
        logging.info(fmt, *args)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    setup_dirs()
    logging.basicConfig(filename=ROOT/"logs"/"app.log", encoding="utf-8",
                        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.check:
        from PIL import Image
        mp, vision, face, pose = detectors()
        with vision.FaceLandmarker.create_from_options(face):
            pass
        with vision.PoseLandmarker.create_from_options(pose):
            pass
        print("Model loading OK")
        return
    from job_diagnostics import workspace_lease
    with workspace_lease(ROOT):
        JOBS.recover()
        serve()

def serve():
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == "__main__":
    main()
