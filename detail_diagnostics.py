"""R03 diagnostic helpers: local, correlated logs with binary/secret exclusion."""
import json,os,re,time,uuid,subprocess,hashlib
from pathlib import Path
def job_dir(default=None):
    return Path(os.environ['VLOID_JOB_DIR']) if 'VLOID_JOB_DIR' in os.environ else default

from job_diagnostics import utc,atomic_json

SECRET=re.compile(r'(?i)^(authorization|api[-_]?key|access[-_]?token|refresh[-_]?token|password|cookie|secret|image_data|base64|data_uri)$')
BLOB=re.compile(r'[A-Za-z0-9+/=_-]{256,}')
def clean(value):
    if hasattr(value,"model_dump"):
        return clean(value.model_dump(by_alias=True,mode="json"))
    if isinstance(value,dict):
        return {str(k):("[excluded]" if SECRET.fullmatch(str(k)) or (str(k).lower() in ("image","images","data") and (isinstance(v,(str,bytes)) or isinstance(v,list) and any(isinstance(x,str) and len(x)>256 for x in v))) else clean(v)) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [clean(v) for v in value]
    if isinstance(value,bytes):return {"excluded_binary_bytes":len(value),"sha256":hashlib.sha256(value).hexdigest()}
    if isinstance(value,str):
        # MCP text content may itself contain a JSON object.
        if value.lstrip().startswith(("{","[")):
            try:return clean(json.loads(value))
            except (ValueError,RecursionError):pass
        value=re.sub(r'(?i)(bearer\s+)[^\s,;]+',r'\1[excluded]',value)
        value=re.sub(r'(?i)((?:api[_-]?key|access[_-]?token|password|authorization|cookie|secret)\s*[:=]\s*)[^\s,;]+',r'\1[excluded]',value)
        return BLOB.sub("[excluded encoded data]",value)
    if value is None or isinstance(value,(bool,int)):return value
    if isinstance(value,float):return value if value==value and abs(value)!=float("inf") else repr(value)
    return {"unsupported_type":type(value).__name__}

def record(path,**fields):
    path=Path(path)
    stage=None
    for source in ('progress.json','job-state.json'):
        try:
            stage=json.loads((path.parent/source).read_text(encoding='utf8')).get('stage')
            if stage is not None:break
        except (OSError,ValueError,AttributeError):pass
    with path.open("a",encoding="utf8") as f:
        f.write(json.dumps({"utc":utc(),"job_id":path.parent.name,"stage":stage,**clean(fields)},ensure_ascii=False,allow_nan=False)+"\n")
        f.flush();os.fsync(f.fileno())

def error(exc):
    from job_diagnostics import failure
    return clean(failure(exc))

def run_capture(folder,label,args,**kwargs):
    """Keep complete textual stdout/stderr, including timeout partial output."""
    folder=Path(folder);ident=uuid.uuid4().hex
    path=folder/(label+"-calls.jsonl")
    start=time.monotonic()
    record(path,call_id=ident,status="started")
    def store(stream,value):
        if isinstance(value,bytes):value=value.decode("utf8",errors="replace")
        if value is not None:
            p=folder/(label+"-"+ident+"-"+stream+".log")
            with p.open("w",encoding="utf8") as f:
                # Preserve textual layout; redact obvious encoded data and credentials.
                for line in value.splitlines(keepends=True):
                    v=clean(line)
                    f.write(v if isinstance(v,str) else json.dumps(v,ensure_ascii=False)+"\n")
                f.flush();os.fsync(f.fileno())
            return p.name
        return None
    try:
        r=subprocess.run(args,capture_output=True,**kwargs)
    except BaseException as exc:
        record(path,call_id=ident,status="failed",seconds=time.monotonic()-start,
               stdout=store("stdout",getattr(exc,"stdout",None)),
               stderr=store("stderr",getattr(exc,"stderr",None)),**error(exc))
        raise
    record(path,call_id=ident,status="returned" if r.returncode==0 else "failed",seconds=time.monotonic()-start,
           returncode=r.returncode,stdout=store("stdout",r.stdout),stderr=store("stderr",r.stderr))
    return r

def native_runs(lab):
    base=Path(lab)/"runs"
    return {p.name for p in base.iterdir() if p.is_dir() and not p.is_symlink()} if base.is_dir() else set()

def collect_native(lab,out,before):
    """Only new run directories of the isolated upstream lab, never global Player.log."""
    lab=Path(lab);out=Path(out);found=[];missing=[];errors=[]
    names=sorted(native_runs(lab)-before)
    for name in names:
        if not re.fullmatch(r'\d{8}-\d{6}-[0-9a-f]{6}',name):continue
        for filename in ("Player.log","bridge.jsonl"):
            src=lab/"runs"/name/filename
            if src.is_symlink() or not src.is_file() or not src.resolve().is_relative_to(lab.resolve()):
                missing.append({"run":name,"file":filename});continue
            dest=out/("native-"+name+"-"+filename)
            try:
                with src.open(encoding="utf8",errors="replace") as reader,dest.open("w",encoding="utf8") as writer:
                    for line in reader:
                        v=clean(line)
                        writer.write(v if isinstance(v,str) else json.dumps(v,ensure_ascii=False)+"\n")
                    writer.flush();os.fsync(writer.fileno())
                found.append(dest.name)
            except OSError as exc:
                errors.append({"run":name,"file":filename,**error(exc)})
    atomic_json(out/"native-log-manifest.json",{"files":found,"missing":missing,"errors":errors,"new_run_count":len(names),"player_log_found":any(x.endswith("Player.log") for x in found),"scope":"new isolated lab runs only"})
    if errors:raise RuntimeError("Native diagnostic collection failed; see native-log-manifest.json")
