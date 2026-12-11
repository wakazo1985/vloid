"""Run the published See-through inference CLI without changing its inference."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def command(image, output):
    return [str(ROOT/"runtime/seethrough-venv/Scripts/python.exe"),
            "inference/scripts/inference_psd.py",
            "--srcp", str(image), "--save_dir", str(output),
            "--save_to_psd", "--group_offload"]

def run(image, output):
    image = Path(image).resolve()
    output = Path(output).resolve()
    if not output.is_relative_to(ROOT/"output"):
        raise ValueError("Output must be inside output/")
    if not image.is_relative_to(output):
        raise ValueError("Input must be copied into this job directory")
    output.mkdir(parents=True, exist_ok=True)
    up = ROOT/"engine/see-through"
    cmd = command(image, output)
    if not Path(cmd[0]).is_file() or not (up/cmd[1]).is_file():
        raise RuntimeError("Run setup-seethrough.cmd first")
    env = dict(os.environ, HF_HOME=str(ROOT/"models/huggingface"),
               TORCH_HOME=str(ROOT/"models/torch"),
               XDG_CACHE_HOME=str(ROOT/"runtime/cache"),
               TEMP=str(ROOT/"runtime/temp"), TMP=str(ROOT/"runtime/temp"),
               HF_HUB_DISABLE_TELEMETRY="1", PYTHONNOUSERSITE="1",
               PYTHONDONTWRITEBYTECODE="1")
    log = output/"seethrough.log"
    with log.open("wb") as stream:
        subprocess.run(cmd, cwd=up, env=env, stdout=stream,
                       stderr=subprocess.STDOUT, check=True, timeout=3600)
    files = [p for p in output.rglob("*.psd") if p.is_file() and p.stat().st_size>26]
    if not files:
        raise RuntimeError("No PSD generated; see "+str(log.relative_to(ROOT)))
    return [p.relative_to(ROOT).as_posix() for p in files]
