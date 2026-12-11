"""Use upstream batch client for native save/export, not a format writer.
This is a native export smoke test, not image conversion.
"""
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from shutil import copy2

ROOT = Path(__file__).resolve().parent

def batch_for(name):
    return [
        {"name": "list_face_params", "output": "work/vloid-"+name+"/face.json"},
        {"name": "list_body_params", "output": "work/vloid-"+name+"/body.json"},
        {"name": "capture_review", "arguments": {"expected_model": "$model", "label": name,
          "views": ["full_front","full_side","full_back"], "size": 640, "include_images": False},
          "output": "work/vloid-"+name+"/review.json"},
        {"name": "save_as", "arguments": {"expected_model": "$model", "filename": name+".vroid"}},
        {"name": "export_vrm", "arguments": {"expected_model": "$model", "filename": name+".vrm",
          "version": 1, "title": name}},
    ]

def main():
    up = ROOT/"engine/VRoid-Character-MCP"
    lab = ROOT/"engine/vroid-lab"
    py = up/".venv/Scripts/python.exe"
    client = up/"client_repl.py"
    if not all(p.is_file() for p in (py,client,lab/"app/VRoidStudio.exe")):
        raise RuntimeError("Run setup-vroid.cmd first")
    name = "native-check-"+uuid.uuid4().hex
    out = ROOT/"output"/name
    out.mkdir(parents=True)
    plan = out/"batch.json"
    plan.write_text(json.dumps(batch_for(name),indent=2),encoding="utf-8")
    env = dict(os.environ, TEMP=str(ROOT/"runtime/temp"), TMP=str(ROOT/"runtime/temp"),
               PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
    env["PATH"] = str(ROOT/"runtime/node-v22.16.0-win-x64")+os.pathsep+env.get("PATH","")
    with (out/"client.log").open("wb") as log:
        subprocess.run([str(py),str(client),"--lab",str(lab),"--check-save","--batch",str(plan)],
                       cwd=up, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    for ext in (".vroid",".vrm"):
        p = lab/"saves"/(name+ext)
        if not p.is_file() or p.stat().st_size == 0:
            raise RuntimeError("Native export missing: "+p.name)
    vrm = lab/"saves"/(name+".vrm")
    with (out/"vrm-inspection.log").open("wb") as log:
        subprocess.run([str(py),str(up/"tools/vrm_inspect.py"),str(vrm)],
                       cwd=up, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    for ext in (".vroid",".vrm"):
        copy2(lab/"saves"/(name+ext),out)
    print("Native export smoke test output:",out)
    print("Not image conversion; reference fitting and cold-reopen verification are pending.")

if __name__ == "__main__":
    main()
