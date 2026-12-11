"""Physical Windows checks using upstream tools; no model or file-format implementation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
UP = ROOT/"engine/VRoid-Character-MCP"
LAB = ROOT/"engine/vroid-lab"

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def execute(cmd, cwd, log, env, timeout):
    with log.open("wb") as stream:
        subprocess.run([str(x) for x in cmd], cwd=cwd, env=env, stdout=stream,
                       stderr=subprocess.STDOUT, check=True, timeout=timeout)

def native_report_status(report):
    if report.get("schema") != "vroid-native-domains-v1" or report.get("status") != "pass":
        raise RuntimeError("Upstream report did not pass")
    checks = report.get("checks", [])
    expected = {"face-body", "clothing-wear", "texture-makeup", "hair", "vrm"}
    names = [item.get("domain") for item in checks]
    if len(names) != len(expected) or set(names) != expected:
        raise RuntimeError("Missing or duplicate native checks")
    if not report.get("model_token_present"):
        raise RuntimeError("No model token in native report")
    if any(item.get("status") not in ("pass", "skipped") for item in checks):
        raise RuntimeError("Native check failed")
    if any(item.get("status") == "skipped" and item["domain"] != "vrm" for item in checks):
        raise RuntimeError("Required native read-only domain skipped")
    return "partial" if any(item.get("status") == "skipped" for item in checks) else "passed"

def native(job, env):
    py=UP/".venv/Scripts/python.exe"
    doctor=UP/"tools/doctor.py"
    checks=UP/"tools/check_native_domains.py"
    if not all(p.is_file() for p in (py,doctor,checks)) or not LAB.is_dir():
        raise RuntimeError("VRoid setup required")
    execute([py,doctor,"--lab",LAB], UP, job/"doctor.log",env,300)
    report=job/"native-domains.json"
    execute([py,checks,"--lab",LAB,"--json",report],UP,job/"native.log",env,1800)
    if not report.is_file() or not report.stat().st_size:
        raise RuntimeError("No upstream native report")
    payload=json.loads(report.read_text(encoding="utf8"))
    status=native_report_status(payload)
    return {"status":status,"report":report.name,"report_sha256":digest(report),
            "checks":payload["checks"],
            "upstream_commit": (UP/"VLOID_UPSTREAM_COMMIT.txt").read_text().strip()
                if (UP/"VLOID_UPSTREAM_COMMIT.txt").is_file() else "unknown",
            "scope":"Read-only native domains. A passed VRM check inspects an existing file, not a fresh export."}

def gpu(job, env):
    from seethrough_adapter import run
    sample=ROOT/"engine/see-through/assets/test_image.png"
    py=ROOT/"runtime/ai-venv/Scripts/python.exe"
    if not sample.is_file():
        raise RuntimeError("Official See-through sample missing; run setup first")
    if not py.is_file():
        raise RuntimeError("PSD reader environment missing; run setup first")
    img=job/"input.png"
    shutil.copy2(sample,img)
    smi=shutil.which("nvidia-smi")
    if not smi:
        candidate=Path(os.environ.get("ProgramFiles","C:/Program Files"))/"NVIDIA Corporation/NVSMI/nvidia-smi.exe"
        if candidate.is_file(): smi=str(candidate)
    samples=[]
    stopped=threading.Event()
    def monitor():
        if not smi: return
        while not stopped.is_set():
            try:
                result=subprocess.run([smi,"--query-gpu=index,name,memory.used,memory.total",
                    "--format=csv,noheader,nounits"],capture_output=True,text=True,
                    timeout=5,check=True)
                samples.append({"seconds":time.monotonic()-begin,"rows":result.stdout.strip().splitlines()})
            except (OSError,subprocess.SubprocessError):
                break
            stopped.wait(1)
    begin=time.monotonic()
    t=threading.Thread(target=monitor,daemon=True);t.start()
    try:
        outputs=run(img,job)
    finally:
        stopped.set();t.join(timeout=6)
        (job/"gpu-samples.json").write_text(json.dumps(samples,indent=2),encoding="utf8")
    files=[]
    for rel in outputs:
        p=(ROOT/rel).resolve()
        if not p.is_relative_to(job): raise ValueError("PSD outside job")
        files.append({"path":rel,"sha256":digest(p),"bytes":p.stat().st_size})
    result=subprocess.run([str(py),"-c",
        "import json,sys;from psd_tools import PSDImage;"
        "p=PSDImage.open(sys.argv[1]);"
        "layers=[l.name for l in p.descendants() if not l.is_group()];"
        "assert layers;print(json.dumps({'layers':layers,'size':p.size}))",
        str(ROOT/outputs[0])],capture_output=True,text=True,env=env,cwd=ROOT,timeout=120,check=True)
    parsed=json.loads(result.stdout.strip().splitlines()[-1])
    return {"fixture_sha256":digest(img),"files":files,"psd":parsed,
            "gpu_samples":len(samples),"memory_note":"nvidia-smi sampled whole-device VRAM, not process-only memory.",
            "scope":"Official bf16/group-offload pipeline; NF4/blockswap comparison pending."}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("test",choices=["native","gpu","all"])
    args=parser.parse_args()
    job=ROOT/"output"/("roadmap02-hardware-"+uuid.uuid4().hex)
    job.mkdir(parents=True)
    tmp=ROOT/"runtime/temp";tmp.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    env["PATH"]=str(ROOT/"runtime/node-v22.16.0-win-x64")+os.pathsep+env.get("PATH","")
    results={}
    selected=("native","gpu") if args.test=="all" else (args.test,)
    print("Report folder:",job,flush=True)
    for name in selected:
        folder=job/name;folder.mkdir()
        begin=time.monotonic()
        print("Starting",name,flush=True)
        try:
            results[name]={"status":"passed",**globals()[name](folder,env)}
        except Exception as exc:
            results[name]={"status":"failed","error":repr(exc)}
        results[name]["elapsed_seconds"]=round(time.monotonic()-begin,3)
        (job/"results.json").write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding="utf8")
        print(name,results[name]["status"],flush=True)
    return 0 if all(r["status"]=="passed" for r in results.values()) else 1
if __name__=="__main__":
    sys.exit(main())
