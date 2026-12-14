"""Stage 14: exercise the same complete local pipeline as the GUI, without mocks."""
import argparse,hashlib,json,math,os,platform,shutil,subprocess,sys,time,threading,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import app
from ui_jobs import Jobs

def digest(raw):return hashlib.sha256(raw).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding="utf8"))

def cases(photos,illustrations):
    result=[];seen=set()
    for mode,paths in (("photo",photos),("anime",illustrations)):
        if len(paths)<2:raise ValueError("写真・イラストを各2枚以上選択してください")
        for p in paths:
            p=Path(p)
            if not p.is_file() or not 0<p.stat().st_size<=app.MAX_BYTES:raise ValueError("入力ファイルが不正です: "+p.name)
            raw=p.read_bytes();h=digest(raw)
            if h in seen:raise ValueError("同じ画像が重複しています: "+p.name)
            seen.add(h);result.append({"mode":mode,"name":p.name,"sha256":h,"raw":raw})
    return result

def assess(folder,state):
    """A successful runtime is not a successful likeness assessment."""
    folder=Path(folder)
    r={"pipeline_status":state["status"],"last_stage":state["stage"],"error":state.get("error"),
       "visual_quality":"not_certified"}
    evidence=folder/"evidence.json"
    if evidence.is_file():
        e=read(evidence);r["detected"]={"face_points":len(e["face"]),"pose_points":len(e["pose"]),"layers":len(e.get("layers",[]))}
    if state["status"]!="success":return r
    for file,key,expected in [
        ("stage09-assembly.json","assembly","assembly_readback_verified"),
        ("stage10-correction.json","shape_review","correction_reviewed"),
        ("stage10-appearance.json","appearance_review","appearance_reviewed"),
        ("stage10-raster.json","raster_review","raster_reviewed"),
        ("stage10-accessory.json","accessory_review","accessory_reviewed"),
        ("stage11-export.json","export","native_pair_verified"),
        ("stage12-validation.json","reedit","native_reopen_and_reedit_verified"),
        ("stage12-cold-reopen.json","cold_reopen","cold_reopen_verified")]:
        value=read(folder/file)
        if value.get("status")!=expected:raise RuntimeError("Missing acceptance receipt: "+file)
        r[key]={"status":value["status"]}
        if "initial_errors" in value:r[key]["initial_errors"]=value["initial_errors"]
        if "final_errors" in value:r[key]["final_errors"]=value["final_errors"]
        if "accepted_trials" in value:r[key]["accepted_trials"]=value["accepted_trials"]
        if key=="accessory_review":r[key]["result"]=value.get("result")
    runtime=read(folder/"stage12-vrm-runtime.json")
    if runtime.get("passed") is not True:raise RuntimeError("External runtime did not pass")
    r["runtime"]={k:runtime.get(k) for k in ("passed","expression_morph_observed","raw_arm_rotation","spring_joints","spring_motion_observed")}
    r["streaming_render"]=runtime.get("streaming_acceptance",{"status":"legacy_unmeasured"})
    r["external_streaming_acceptance"]="R09_unverified"
    r["files"]=read(folder/"stage11-export.json")["files"]
    r["pipeline_status"]="verified"
    r["unmeasured"]=[f"{key}/{name}" for key in ("shape_review","appearance_review","raster_review") for name,val in r[key].get("final_errors",{}).items() if val is None]
    return r

def gpu_sampler(stop,rows):
    exe=shutil.which("nvidia-smi")
    if not exe:return
    start=time.monotonic()
    while not stop.is_set():
        try:
            p=subprocess.run([exe,"--query-gpu=name,driver_version,memory.used,memory.total,utilization.gpu","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=5,check=True)
            rows.append({"seconds":round(time.monotonic()-start,3),"devices":p.stdout.strip().splitlines()})
        except (OSError,subprocess.SubprocessError):break
        stop.wait(2)

def run(photos,illustrations,versions=(1,)):
    from job_diagnostics import workspace_lease
    with workspace_lease(ROOT):
        return _run(photos,illustrations,versions)

def _run(photos,illustrations,versions=(1,)):
    if not versions or any(type(v)!=int or v not in (0,1) for v in versions) or len(set(versions))!=len(versions):raise ValueError("不正なVRM形式")
    selected=cases(photos,illustrations)
    app.setup_dirs()
    suite=ROOT/"output"/("roadmap14-"+uuid.uuid4().hex);suite.mkdir()
    report={"status":"running","platform":platform.platform(),"cases":[],
      "scope":"Actual local generation, not mocked. No ground-truth likeness threshold. GPU samples measure entire device.",
      "versions":list(versions)}
    def save():
        from job_diagnostics import atomic_json
        atomic_json(suite/"results.json",report)
    save()
    jobs=Jobs(ROOT,app.GENERATE_LOCK,app.analyze_full,app.decompose_only,isolated=True)
    for case in selected:
        for version in versions:
            entry={k:v for k,v in case.items() if k!="raw"};entry.update(version=version,status="running")
            report["cases"].append(entry);save()
            stop=threading.Event();samples=[];t=threading.Thread(target=gpu_sampler,args=(stop,samples),daemon=True);t.start()
            begin=time.monotonic();ident=None
            try:
                print("検証開始:",case["name"],case["mode"],"VRM",version,flush=True)
                ident=jobs.start(case["raw"],case["mode"],version);entry["job"]=ident
                stage=None
                while True:
                    state=jobs.get(ident)
                    if state["stage"]!=stage:
                        stage=state["stage"];print(ident,"工程",stage,flush=True)
                    if state["status"]!="running":break
                    time.sleep(1)
                entry.update(assess(ROOT/"output"/ident,state))
                entry["status"]="passed" if entry["pipeline_status"]=="verified" else "failed"
            except Exception as e:entry.update(status="failed",error=repr(e))
            finally:
                stop.set();t.join(timeout=6)
                entry["seconds"]=round(time.monotonic()-begin,3)
                name=f"gpu-{len(report['cases']):02d}.json";(suite/name).write_text(json.dumps(samples,indent=2),encoding="utf8")
                entry["gpu_samples_file"]=name;entry["gpu_sample_count"]=len(samples);save()
            print("検証結果:",entry["status"],flush=True)
    report["status"]="passed" if all(e["status"]=="passed" for e in report["cases"]) else "failed"
    report["visual_quality"]="not_certified"
    report["passed"]=sum(e["status"]=="passed" for e in report["cases"]);report["total"]=len(report["cases"]);save()
    print("総合検証結果:",suite/"results.json",flush=True)
    return 0 if report["status"]=="passed" else 1

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--photo",action="append",required=True);p.add_argument("--anime",action="append",required=True);p.add_argument("--both-versions",action="store_true")
    a=p.parse_args();sys.exit(run(a.photo,a.anime,(1,0) if a.both_versions else (1,)))
