"""Independent process identity from psutil. Read-only; never kills a process."""
from pathlib import Path
def process_identity(pid):
    import psutil
    p=psutil.Process(pid)
    with p.oneshot():
        identity={"pid":pid,"created":p.create_time(),"exe":p.exe()}
    if not identity["exe"] or not p.is_running():raise RuntimeError("Native process disappeared")
    return identity

def native_identity(pid,lab):
    value=process_identity(pid);exe=Path(value["exe"]).resolve()
    if exe.name.lower()!="vroidstudio.exe" or not exe.is_relative_to((Path(lab)/"app").resolve()):
        raise RuntimeError("Native PID is not the isolated VRoid executable")
    return value

def assert_exited(identity):
    import psutil
    try:p=psutil.Process(identity["pid"])
    except psutil.NoSuchProcess:return
    if p.create_time()!=identity["created"]:return
    try:p.wait(timeout=10)
    except psutil.TimeoutExpired as exc:raise RuntimeError("Old native process still alive") from exc
