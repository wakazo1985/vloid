"""Invoke local three-vrm runtime and verify its report belongs to the output."""
import json,subprocess
from pathlib import Path
from native_output import digest

def _verify_vrm_runtime(root,out,export_report,env):
    root=Path(root);out=Path(out)
    vrm=out/(out.name+".vrm")
    expected=export_report["vrm_receipt"]["sha256"]
    if digest(vrm)!=expected:raise RuntimeError("Exported VRM hash mismatch")
    dest=root/"runtime/vrm-check";node=root/"runtime/node-v22.16.0-win-x64/node.exe"
    script=dest/"vrm-runtime-check.mjs";report=out/"stage12-vrm-runtime.json"
    if not all(p.is_file() for p in (node,script,dest/"vrm-expression-check.mjs")):raise RuntimeError("Local VRM runtime setup missing")
    if report.exists():raise RuntimeError("Runtime report already exists")
    with (out/"stage12-vrm-runtime.log").open("wb") as log:
        subprocess.run([str(node),str(script),str(vrm),str(report)],cwd=dest,
            env={**env,"PLAYWRIGHT_BROWSERS_PATH":str(dest/"browsers")},stdout=log,stderr=subprocess.STDOUT,timeout=300,check=True)
    r=json.loads(report.read_text(encoding="utf8"))
    if r.get("sha256")!=expected or digest(vrm)!=expected or r.get("passed") is not True:
        raise RuntimeError("VRM runtime report invalid")
    if r.get("facial",{}).get("passed") is not True or r["facial"].get("version")!=export_report["vrm_version_requested"]:
        raise RuntimeError("Required facial expressions or lookAt failed")
    if export_report["inspection"]["spring_bone"]["chains"]>0 and r.get("spring_motion_observed") is not True:
        raise RuntimeError("Exported springs did not move in external runtime")
    return r

def verify_vrm_runtime(root,out,export_report,env):
    from detail_diagnostics import error
    from job_diagnostics import atomic_json
    try:return _verify_vrm_runtime(root,out,export_report,env)
    except Exception as exc:
        atomic_json(Path(out)/"stage12-vrm-runtime-failure.json",{"passed":False,"sha256":export_report.get("vrm_receipt",{}).get("sha256"),**error(exc)})
        raise
