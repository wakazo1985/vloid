"""R02: durable local diagnostic primitives, using only the Python standard library."""
import json,logging,os,tempfile,traceback,sys
from datetime import datetime,timezone
from pathlib import Path
from contextlib import contextmanager

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

def atomic_json(path,data):
    path=Path(path)
    # Serialize before touching the previous valid file. The temporary file is
    # on the same volume, fsynced and closed before replace (including Windows).
    payload=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode("utf8")
    fd,tmp=tempfile.mkstemp(prefix=".vloid-",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(payload);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)

def event(folder,ident,stage,name,**fields):
    entry={"utc":utc(),"job_id":ident,"stage":stage,"event":name,**fields}
    with (Path(folder)/"job-events.jsonl").open("a",encoding="utf8") as stream:
        stream.write(json.dumps(entry,ensure_ascii=False,allow_nan=False)+"\n")
        stream.flush();os.fsync(stream.fileno())

def failure(exc):
    return {"error_type":type(exc).__name__,"error":str(exc),
            "traceback":"".join(traceback.format_exception(type(exc),exc,exc.__traceback__))}

def append_log(path,message):
    with Path(path).open("a",encoding="utf8") as f:
        f.write(f"[{utc()}] {message}\n");f.flush();os.fsync(f.fileno())

@contextmanager
def workspace_lease(root):
    """Hold one OS-managed file lock across GUI or suite lifetime, no stale PID guessing."""
    path=Path(root)/"runtime"/"job-owner.lock";path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0,os.SEEK_END)
        if stream.tell()==0:stream.write(b"0");stream.flush()
        stream.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("別のVLOIDプロセスがこのフォルダを使用中です") from exc
        yield
