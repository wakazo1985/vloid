"""R04: authenticated local diagnostic export and bounded live log viewing."""
import hashlib,json,os,tempfile,zipfile
from pathlib import Path
from job_diagnostics import utc

SUFFIXES={".log",".jsonl",".json",".txt"}
def safe_file(path,base):
    return not path.is_symlink() and path.is_file() and path.resolve().is_relative_to(base.resolve())

def tail(folder,limit=65536):
    folder=Path(folder);path=folder/"generation.log"
    if not safe_file(path,folder):return {"text":"","bytes":0,"truncated":False}
    with path.open("rb") as f:
        end=f.seek(0,os.SEEK_END);start=max(0,end-limit);f.seek(start)
        data=f.read(end-start)
    return {"text":data.decode("utf8",errors="replace"),"bytes":end,"truncated":start>0}

def archive(root,folder,state):
    root=Path(root);folder=Path(folder)
    if state["status"]=="running":raise ValueError("処理終了後にログZIPを取得してください")
    if folder.is_symlink() or not folder.resolve().is_relative_to((root/"output").resolve()):raise ValueError("Invalid job directory")
    files=[];excluded=[];missing=[]
    from detail_diagnostics import clean
    for base,prefix in [(folder,"job"),(root/"logs","shared-logs")]:
        if not base.is_dir() or base.is_symlink():continue
        for directory,dirs,names in os.walk(base,followlinks=False):
            parent=Path(directory)
            dirs[:]=[n for n in dirs if not (parent/n).is_symlink() and (parent/n).resolve().is_relative_to(base.resolve())]
            for name in sorted(names):
                p=parent/name;rel=prefix+"/"+p.relative_to(base).as_posix()
                if p.suffix.lower() not in SUFFIXES or not safe_file(p,base):
                    excluded.append(rel);continue
                files.append((p,rel))
    fd,temp=tempfile.mkstemp(prefix=".diagnostics-",suffix=".zip",dir=folder);os.close(fd)
    manifest={"job_id":state["id"],"status":state["status"],"created_at":utc(),
              "scope":"selected job and shared application logs; shared logs may include other jobs",
              "binary_excluded":True,"redaction":"known credentials and encoded data; not a complete secret detector",
              "files":[],"excluded":excluded,"errors":missing}
    try:
        with zipfile.ZipFile(temp,"w",compression=zipfile.ZIP_DEFLATED,allowZip64=True) as z:
            for p,rel in files:
                try:
                    if not p.is_file():raise FileNotFoundError(p)
                    with p.open("rb") as stream:data=stream.read()
                    text=data.decode("utf8",errors="replace")
                    if p.suffix.lower()==".json":
                        try:scrubbed=json.dumps(clean(json.loads(text)),ensure_ascii=False,indent=2)
                        except ValueError:scrubbed=clean(text)
                    else:
                        parts=[]
                        for line in text.splitlines(keepends=True):
                            v=clean(line);parts.append(v if isinstance(v,str) else json.dumps(v,ensure_ascii=False)+"\n")
                        scrubbed="".join(parts)
                    if not isinstance(scrubbed,str):scrubbed=json.dumps(scrubbed,ensure_ascii=False)
                    payload=scrubbed.encode("utf8")
                except (OSError,ValueError) as exc:
                    missing.append({"file":rel,"error":str(exc)});continue
                z.writestr(rel,payload)
                manifest["files"].append({"name":rel,"source_bytes":len(data),"exported_bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest()})
            z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
        with zipfile.ZipFile(temp) as z:
            if z.testzip() is not None:raise RuntimeError("ZIP CRC failure")
        dest=folder/"diagnostics.zip";os.replace(temp,dest)
        return dest
    finally:Path(temp).unlink(missing_ok=True)
