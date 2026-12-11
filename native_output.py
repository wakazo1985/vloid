"""Stage 11 deterministic native save and verified pair publication."""
import asyncio,json,zipfile,subprocess,shutil,uuid,hashlib
from pathlib import Path
from face_body_fit import payload,save_json
from assembly import status,inventory,type_counts,hair_geometry
from review_fit import capture,snapshot,assert_snapshot

def digest(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def check_file(receipt,token,path):
    path=Path(path)
    returned=Path(receipt["path"])
    if receipt.get("model_token")!=token or returned.resolve()!=path.resolve() or path.is_symlink() or not path.is_file():
        raise RuntimeError("Native output identity differs")
    size=path.stat().st_size
    if type(receipt.get("bytes"))!=int or size<100 or receipt["bytes"]!=size or receipt.get("sha256")!=digest(path):
        raise RuntimeError("Native output length/hash mismatch")
    return {"filename":path.name,"bytes":size,"sha256":receipt["sha256"]}

def check_vroid(path):
    with zipfile.ZipFile(path) as z:
        entries=z.infolist()
        if not entries or not any(not p.is_dir() and p.file_size>0 for p in entries):
            raise RuntimeError("Empty native VROID archive")
        if z.testzip() is not None:raise RuntimeError("Native VROID CRC failure")
        return {"entries":len(entries),"crc_verified":True}

def inspect_vrm(path,up,out,env,allow_no_springs=False):
    up=Path(up);out=Path(out)
    py=up/".venv/Scripts/python.exe"
    tool=up/"tools/vrm_inspect.py"
    report=out/"vrm-inspection.json"
    args=[str(py),str(tool),str(path),"--json",str(report)]
    if allow_no_springs:args.append("--allow-no-springs")
    with (out/"vrm-inspection.log").open("wb") as log:
        subprocess.run(args,cwd=up,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
    return json.loads(report.read_text(encoding="utf8"))

def required_expression_presets(version):
    if version==0:return {"a","i","u","e","o","blink","blink_l","blink_r","joy","angry","sorrow","fun"}
    if version==1:return {"aa","ih","ou","ee","oh","blink","blinkLeft","blinkRight","happy","angry","sad","relaxed","surprised"}
    raise ValueError("Unsupported VRM version")

def check_expression_presets(result,version):
    presets=result.get("expressions",{}).get("preset")
    if not isinstance(presets,list) or any(not isinstance(p,str) for p in presets):
        raise RuntimeError("Native expression preset list missing")
    required=required_expression_presets(version)
    missing=sorted(required-set(presets))
    duplicate=sorted({p for p in presets if presets.count(p)>1})
    if missing or duplicate:raise RuntimeError("Native VRM preset definitions invalid: missing="+str(missing)+" duplicate="+str(duplicate))
    return {"required":sorted(required),"present":sorted(presets),"missing":missing,"duplicate":duplicate}

def check_inspection(result,path,title,version):
    if result.get("ok") is not True or result.get("findings")!=[] or result.get("sha256")!=digest(path) or result.get("size_bytes")!=Path(path).stat().st_size or result.get("vrm_version")!=("1.0" if version==1 else "0.0") or result.get("title")!=title:
        raise RuntimeError("Independent VRM inspection failed")
    if any(type(result.get(k))!=int or result[k]<=0 for k in ("meshes","skins","nodes","materials","images")):
        raise RuntimeError("VRM required content missing")
    if result["humanoid"]["missing_required"] or result["humanoid"]["invalid_references"]:
        raise RuntimeError("VRM humanoid invalid")
    return check_expression_presets(result,version)

def publish_pair(paths,out,receipts):
    """Exclusive creation and verify both files; remove only files created here on error."""
    created=[]
    try:
        for p,receipt in zip(paths,receipts):
            dest=Path(out)/p.name
            with p.open("rb") as src,dest.open("xb") as dst:
                created.append(dest);shutil.copyfileobj(src,dst,1024*1024)
            if dest.stat().st_size!=receipt["bytes"] or digest(dest)!=receipt["sha256"]:raise RuntimeError("Published file differs")
        return [p.name for p in created]
    except BaseException:
        for p in created:p.unlink(missing_ok=True)
        raise

async def export_pair(call,out,lab,inspect,version=1):
    out=Path(out).resolve();lab=Path(lab).resolve()
    if type(version)!=int or version not in (0,1):raise ValueError("Unsupported VRM version")
    stem=out.name
    if not stem or len(stem)>100 or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for c in stem):raise ValueError("Invalid job stem")
    report={"status":"incomplete","vrm_version_requested":version,"limitations":["Native archive and container integrity, not cold reopen, engine runtime or visual acceptance."]}
    def persist():save_json(out/"stage11-export.json",report)
    persist()
    try:
        token=(await status(call))["model_token"]
        report["model_token"]=token
        paths=[lab/"saves"/(stem+ext) for ext in (".vroid",".vrm")]
        if not (lab/"saves").is_dir() or any(p.exists() or p.is_symlink() or (out/p.name).exists() or (out/p.name).is_symlink() for p in paths):
            raise RuntimeError("Output already exists or native save folder missing")
        before=await snapshot(call,token);groups=type_counts(await inventory(call,token));hair=await hair_geometry(call,token)
        review,_=await capture(call,token,lab,out,"final-export")
        report["review_id"]=review["capture_id"];persist()
        saved=payload(await call("save_as",{"expected_model":token,"filename":paths[0].name}))
        report["save_receipt"]=saved;persist()
        if saved.get("attached_copy") is not False:raise RuntimeError("Expected dedicated native copy")
        a=check_file(saved,token,paths[0]);a.update(check_vroid(paths[0]))
        await status(call,token)
        vrm=payload(await call("export_vrm",{"expected_model":token,"filename":paths[1].name,"version":version,"title":stem,"leave":True}))
        report["vrm_receipt"]=vrm;persist()
        if vrm.get("exported") is not True or vrm.get("left_export_screen") is not True or vrm.get("self_contained") is not True or vrm.get("format")!=("VRM1" if version==1 else "VRM0"):
            raise RuntimeError("Native VRM export unconfirmed")
        b=check_file(vrm,token,paths[1])
        # Bald or rigid hair can have no springs; expression/humanoid checks remain strict.
        info=await asyncio.to_thread(inspect,paths[1],not hair)
        report["inspection"]=info;persist()
        report['expression_definitions']=check_inspection(info,paths[1],stem,version);persist()
        await status(call,token)
        assert_snapshot(before,await snapshot(call,token))
        if groups!=type_counts(await inventory(call,token)) or hair!=await hair_geometry(call,token):raise RuntimeError("Export altered assembled model statistics")
        check_file(saved,token,paths[0]);check_file(vrm,token,paths[1])
        names=publish_pair(paths,out,[a,b])
        report.update(status="native_pair_verified",files=[a,b],published=names)
        return report
    except Exception as e:
        report.update(status="failed",error=repr(e));raise
    finally:persist()
