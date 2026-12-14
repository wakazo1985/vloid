"""R09 human-recorded app acceptance receipts. No invented measurements or app automation."""
import argparse,hashlib,json,math,uuid
from pathlib import Path
from job_diagnostics import atomic_json,utc

APPS={0:("Warudo","VSeeFace"),1:("Warudo",)}
CHECKS=("avatar_load","mouth_a","mouth_i","mouth_u","mouth_e","mouth_o","blink_left","blink_right","blink_both","gaze","expressions","head","upper_body","physics","transparent","chroma_green","streamlabs_capture","audio_sync","restart","no_visible_clipping","no_crash")
def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def read(path):return json.loads(path.read_text(encoding="utf8"))
def new_record(folder):
    folder=Path(folder).resolve()
    export=read(folder/"stage11-export.json")
    runtime=read(folder/"stage12-vrm-runtime.json")
    if export.get("status")!="native_pair_verified" or runtime.get("passed") is not True or runtime.get("streaming_acceptance",{}).get("status")!="observed":
        raise RuntimeError("R08 render-verified output required")
    v=export["vrm_version_requested"];vrm=folder/(folder.name+".vrm")
    h=sha(vrm)
    if v not in APPS or h!=runtime.get("sha256") or h!=export["vrm_receipt"]["sha256"]:raise RuntimeError("Output identity differs")
    record={"schema":1,"created_utc":utc(),"source":"human_recorded_not_independently_verified","job_id":folder.name,"vrm_sha256":h,"vrm_version":v,"apps":[]}
    for name in APPS[v]:
        record["apps"].append({"app":name,"app_version":"","streamlabs_version":"","os":"","gpu":"","driver":"","camera":"","microphone":"","capture_method":"","checks":{k:"unmeasured" for k in CHECKS},"hand_tracking":"unmeasured","full_body_tracking":"unmeasured","resolution":[1920,1080],"target_fps":30,"duration_seconds":None,"average_fps":None,"render_lag_percent":None,"encode_lag_percent":None,"dropped_percent":None,"peak_ram_mib":None,"peak_vram_mib":None,"recording":"","stats_log":"","notes":""})
    return record

def verify_record(folder,record):
    folder=Path(folder).resolve()
    expected=new_record(folder);issues=[];evidence=[]
    for key in ("schema","source","job_id","vrm_sha256","vrm_version"):
        if record.get(key)!=expected[key]:raise RuntimeError("Record identity mismatch: "+key)
    rows=record.get("apps",[])
    if [r.get("app") for r in rows]!=[r["app"] for r in expected["apps"]]:raise RuntimeError("Application coverage mismatch")
    def valid_num(x):return type(x) in (int,float) and math.isfinite(x) and x>=0
    for r in rows:
        app=r["app"]
        for k in ("app_version","streamlabs_version","os","gpu","driver","camera","microphone"):
            if not isinstance(r.get(k),str) or not r[k].strip():issues.append(app+"/"+k)
        if r.get("capture_method") not in ("Spout2","window_chroma"):issues.append(app+"/capture_method")
        for k in CHECKS:
            if r.get("checks",{}).get(k)!="pass":issues.append(app+"/"+k)
        for k in ("hand_tracking","full_body_tracking"):
            if r.get(k) not in ("pass","not_available"):issues.append(app+"/"+k)
        if r.get("resolution")!=[1920,1080] or r.get("target_fps")!=30:issues.append(app+"/settings")
        for k,limit in (("duration_seconds",3600),("average_fps",30)):
            if not valid_num(r.get(k)) or r[k]<limit:issues.append(app+"/"+k)
        rates=[r.get(k) for k in ("render_lag_percent","encode_lag_percent","dropped_percent")]
        if not all(valid_num(x) and x<=100 for x in rates) or sum(rates)>1:issues.append(app+"/frame_loss")
        for k in ("peak_ram_mib","peak_vram_mib"):
            if not valid_num(r.get(k)) or r[k]<=0:issues.append(app+"/"+k)
        for k in ("recording","stats_log"):
            name=r.get(k)
            if not isinstance(name,str) or not name or Path(name).is_absolute():
                issues.append(app+"/"+k);continue
            p=folder/name
            if p.is_symlink() or not p.resolve().is_relative_to(folder) or not p.is_file() or not p.stat().st_size:
                issues.append(app+"/"+k);continue
            if k=="recording" and p.suffix.lower() not in (".mp4",".mkv",".mov",".webm"):issues.append(app+"/"+k);continue
            evidence.append({"app":app,"kind":k,"path":name,"bytes":p.stat().st_size,"sha256":sha(p)})
    if len({e["sha256"] for e in evidence})!=len(evidence):issues.append("duplicate evidence")
    return {"checked_utc":utc(),"job_id":folder.name,"vrm_sha256":expected["vrm_sha256"],"status":"human_report_complete" if not issues else "incomplete","issues":issues,"evidence":evidence,"scope":"Human-reported observations and file identity only; not automated proof of app behavior or video contents."}

def main():
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("action",choices=("create","verify"));a=p.parse_args()
    folder=a.folder.resolve();f=folder/"r09-streaming-record.json"
    if a.action=="create":
        if f.exists():raise RuntimeError("Existing record will not be overwritten")
        atomic_json(f,new_record(folder));print(f);return 0
    result=verify_record(folder,read(f));atomic_json(folder/"r09-streaming-result.json",result)
    print(json.dumps(result,ensure_ascii=False));return 0 if result["status"]=="human_report_complete" else 2
if __name__=="__main__":raise SystemExit(main())
