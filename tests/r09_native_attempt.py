"""Execute one actual photo through the product job path. Not R09 acceptance."""
import hashlib,json,sys,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import app
from job_diagnostics import workspace_lease,atomic_json
from ui_jobs import Jobs

def run():
    folder=ROOT/"native-evidence";folder.mkdir(exist_ok=True)
    app.setup_dirs()
    with urllib.request.urlopen("https://storage.googleapis.com/mediapipe-assets/portrait.jpg",timeout=60) as response:
        raw=response.read(app.MAX_BYTES+1)
    assert 0<len(raw)<=app.MAX_BYTES
    receipt={"source":"public portrait.jpg","input_sha256":hashlib.sha256(raw).hexdigest(),"scope":"Actual single photo, VRM 1.0 only, cloud Windows. No substitute for hardware/streaming acceptance."}
    with workspace_lease(ROOT):
        jobs=Jobs(ROOT,app.GENERATE_LOCK,app.analyze_full,app.decompose_only,isolated=True)
        try:
            ident=jobs.start(raw,"photo",1)
            receipt["job"]=ident
            last=None
            while True:
                state=jobs.get(ident)
                stamp=(state.get("stage"),state.get("status"))
                if stamp!=last:
                    print(json.dumps(state,ensure_ascii=False),flush=True)
                    last=stamp
                    receipt["state"]=state;atomic_json(folder/"generation-attempt.json",receipt)
                if state["status"]!="running":break
                time.sleep(2)
            if state["status"]!="success":raise RuntimeError("Actual generation failed: "+str(state.get("error")))
            jobs.verify_outputs(ROOT/"output"/ident,ident)
            receipt["status"]="actual_native_pair_verified"
            return 0
        except Exception as exc:
            receipt.update(status="failed",error=repr(exc))
            raise
        finally:
            atomic_json(folder/"generation-attempt.json",receipt)
if __name__=="__main__":sys.exit(run())
