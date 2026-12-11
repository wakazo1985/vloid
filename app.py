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

def anime_face(image):
    worker = ROOT / "runtime/anime-venv/Scripts/python.exe"
    if not worker.is_file():
        raise RuntimeError("Run setup-anime.cmd first")
    env = dict(os.environ, HF_HOME=str(MODELS/"huggingface"),
               TORCH_HOME=str(MODELS/"torch"), HF_HUB_OFFLINE="1",
               HF_HUB_DISABLE_TELEMETRY="1", PYTHONNOUSERSITE="1",
               PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([str(worker), str(ROOT/"anime_worker.py")],
                         input=image, capture_output=True, env=env,
                         cwd=ROOT, timeout=300)
    if out.returncode:
        logging.error("Anime worker: %s", out.stderr.decode("utf-8", errors="replace"))
        raise RuntimeError("Anime inference failed; see logs/app.log")
    return json.loads(out.stdout.decode("utf-8").splitlines()[-1])

def analyze(raw, mode="photo", persist=True):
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
    face = anime_face(encoded.getvalue()) if mode == "anime" else (points(faces[0]) if faces else [])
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
        dest.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    logging.info("Analysis %s: face=%d pose=%d", name, len(face), len(pose))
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
    data=evidence(raw,mode,job,analyze,decompose,
                  segment_photo=lambda p,j:segment(p,j,MODELS))
    summary,sheets=visual_evidence(job,ROOT)
    data.update(layers=summary["layers"],preview_files=[p.name for p in sheets],
                report_file=(job/"evidence.json").relative_to(ROOT).as_posix(),
                status=data["landmark_status"],job=job.relative_to(ROOT).as_posix())
    (job/"evidence.json").write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8")
    return data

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
        if not self.allowed() or self.path != "/":
            return self.reply(404, {"error": "Not found"})
        page = (ROOT / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
        self.send_data(200, page.encode(), "text/html; charset=utf-8")
    def do_POST(self):
        if (not self.allowed() or self.path not in ("/analyze", "/decompose", "/generate")
                or self.headers.get("X-Vloid-Token") != TOKEN
                or self.headers.get("Origin") != f"http://127.0.0.1:{self.server.server_port}"):
            return self.reply(403, {"error": "Forbidden"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BYTES:
                raise ValueError("Image must be between 1 byte and 20 MiB")
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Incomplete upload")
            if self.path == "/generate":
                from PIL import Image, ImageOps
                worker = ROOT/"runtime/ai-venv/Scripts/python.exe"
                if not worker.is_file():
                    raise RuntimeError("Run setup-ai.cmd first")
                if not GENERATE_LOCK.acquire(blocking=False):
                    return self.reply(409, {"error":"Generation already running"})
                try:
                    job = ROOT/"output"/("avatar-"+uuid.uuid4().hex)
                    job.mkdir()
                    img = job/"input.png"
                    mode = self.headers.get("X-Vloid-Mode", "photo")
                    analyze_full(raw,mode,job)
                    with (job/"generation.log").open("wb") as log:
                        result = subprocess.run([str(worker), str(ROOT/"auto_generate.py"),
                                                 "--image",str(img),"--out",str(job)],
                                                cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=3600)
                    if result.returncode:
                        raise RuntimeError("Generation failed; see "+str((job/"generation.log").relative_to(ROOT)))
                    files = [job/(job.name+ext) for ext in (".vroid",".vrm")]
                    if not all(p.is_file() and p.stat().st_size>0 for p in files):
                        raise RuntimeError("Native output missing")
                    return self.reply(200,{"status":"draft_exported",
                        "files":[p.relative_to(ROOT).as_posix() for p in files],
                        "warning":"Visual fidelity and native reopen not verified."})
                finally:
                    GENERATE_LOCK.release()
            if self.path == "/decompose":
                from PIL import Image, ImageOps
                from seethrough_adapter import run
                with Image.open(io.BytesIO(raw)) as im:
                    if im.format not in ("PNG", "JPEG", "WEBP") or im.width * im.height > 25_000_000:
                        raise ValueError("Unsupported image")
                    job = ROOT/"output"/uuid.uuid4().hex
                    job.mkdir()
                    img = job/"input.png"
                    ImageOps.exif_transpose(im).convert("RGBA").save(img)
                files = run(img, job)
                return self.reply(200, {"status":"psd_only","files":files})
            mode = self.headers.get("X-Vloid-Mode", "photo")
            if mode not in ("photo", "anime"):
                raise ValueError("Invalid mode")
            if not GENERATE_LOCK.acquire(blocking=False):
                return self.reply(409, {"error":"Analysis or generation already running"})
            try:
                job=ROOT/"output"/("analysis-"+uuid.uuid4().hex)
                job.mkdir()
                self.reply(200,analyze_full(raw,mode,job))
            finally:
                GENERATE_LOCK.release()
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
