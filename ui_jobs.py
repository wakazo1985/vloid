"""Local job runner with durable, fail-closed state. Only registered jobs expose files."""
import json,os,threading,subprocess,uuid,re,hashlib,logging,sys
from pathlib import Path
from job_diagnostics import atomic_json,event,utc,failure,append_log
from owned_process import run_owned,Cancelled

STAGES=[("04","画像解析"),("05","顔・体型"),("06","髪型"),("07","衣装・装飾"),("08","テクスチャ"),("09","組み立て"),("10","比較・修正"),("11","VROID・VRM出力"),("12","再読込・動作検証")]
REPORTS={"05":"stage05-fit.json","06":"stage06-hair.json","07":"stage07-outfit.json","08":"stage08-textures.json","09":"stage09-assembly.json","10":"stage10-correction.json","11":"stage11-export.json","12":"stage12-validation.json"}
TERMINAL={"success","failed","interrupted"}
def read_progress(folder):
    p=json.loads((Path(folder)/"progress.json").read_text(encoding="utf8"))
    stages=[k for k,_ in STAGES]
    if p.get("stage") not in stages or not isinstance(p.get("completed"),list) or p["completed"]!=stages[:len(p["completed"])]:raise ValueError("Invalid stage progress")
    return {"stage":p["stage"],"completed":p["completed"]}

class Jobs:
    def __init__(self,root,lock,analyze,decompose=None,isolated=False):
        self.root=Path(root);self.lock=lock;self.analyze=analyze;self.decompose=decompose
        self.guard=threading.Lock();self.jobs={};self.active=set();self.cancellations={};self.isolated=isolated
    def folder(self,ident):return self.root/"output"/ident
    def persist(self,state):
        atomic_json(self.folder(state["id"])/"job-state.json",state)
    def record(self,ident,stage,name,**fields):
        event(self.folder(ident),ident,stage,name,**fields)
    def recover(self):
        """Call only after acquiring the workspace lease. Never restart an old job."""
        base=self.root/"output"
        if not base.exists():return
        with self.guard:
            for folder in sorted(base.glob("avatar-*")):
                ident=folder.name
                if folder.is_symlink() or not folder.is_dir() or not re.fullmatch(r"avatar-[0-9a-f]{32}",ident):continue
                path=folder/"job-state.json"
                try:
                    if not path.exists():raise ValueError("永続状態がありません（旧版または書込中断）")
                    if path.is_symlink():raise ValueError("Symlink state")
                    state=json.loads(path.read_text(encoding="utf8"))
                    if not isinstance(state,dict) or state.get("schema")!=1 or state.get("id")!=ident or state.get("status") not in TERMINAL|{"running"} or state.get("stage") not in dict(STAGES) or not isinstance(state.get("completed"),list):raise ValueError("Invalid persisted job state")
                    stages=[k for k,_ in STAGES]
                    kind=state.get("kind","generate")
                    if kind not in ("generate","analyze","decompose"):raise ValueError("Invalid saved job kind")
                    expected=stages if kind=="generate" else ["04"]
                    if state["completed"]!=stages[:len(state["completed"])] or (state["status"]=="success" and (state["stage"]!=expected[-1] or state["completed"]!=expected)):raise ValueError("Invalid saved stage completion")
                    if state["status"]=="running":
                        try:state.update(read_progress(folder))
                        except (OSError,ValueError,KeyError):pass
                        state.update(status="interrupted",error="前回の処理は終了前に中断されました。自動再開はしません。",ended_at=utc(),updated_at=utc())
                        self.record(ident,state["stage"],"recovered_interrupted")
                        self.persist(state)
                    elif state["status"]=="success" and kind=="generate":
                        # Never expose an old verified result if its bytes or receipts changed.
                        self.verify_outputs(folder,ident)
                except Exception as exc:
                    logging.exception("Job recovery failed: %s",ident)
                    state={"schema":1,"id":ident,"status":"failed","stage":"04","completed":[],"error":"保存状態の復元に失敗: "+str(exc),"updated_at":utc(),"recovery_error":True}
                    try:self.record(ident,"04","recovery_failed",**failure(exc))
                    except OSError:logging.exception("Recovery event could not be saved: %s",ident)
                    # Preserve original state for diagnosis; do not overwrite corrupted evidence.
                self.jobs[ident]=state
    def start(self,raw,mode,version=1,kind="generate"):
        if kind not in ("generate","analyze","decompose"):raise ValueError("不正な処理種別")
        if mode not in ("photo","anime") or type(version)!=int or version not in (0,1):raise ValueError("入力設定が不正です")
        if not self.lock.acquire(blocking=False):raise RuntimeError("別の処理が実行中です")
        ident=None
        try:
            ident="avatar-"+uuid.uuid4().hex;folder=self.folder(ident);folder.mkdir(parents=True)
            state={"schema":1,"id":ident,"status":"running","stage":"04","completed":[],"mode":mode,"version":version,"kind":kind,"error":None,"created_at":utc(),"updated_at":utc(),"python":sys.version.split()[0],"input_sha256":hashlib.sha256(raw).hexdigest(),"input_bytes":len(raw)}
            with self.guard:self.jobs[ident]=state
            self.persist(state)
            self.record(ident,"04","accepted",mode=mode,vrm_version=version,input_bytes=len(raw),input_sha256=state["input_sha256"],python=state["python"])
            append_log(folder/"generation.log","受付完了・画像解析開始前")
            worker=self.root/"runtime/ai-venv/Scripts/python.exe"
            if kind=="generate" and not worker.is_file():raise RuntimeError("GUIでセットアップを実行してください")
            with self.guard:
                self.active.add(ident);self.cancellations[ident]=threading.Event()
            threading.Thread(target=self.run,args=(ident,folder,worker,raw,mode,version,kind),daemon=True).start()
            return ident
        except Exception as exc:
            if ident in self.jobs:
                self.finish_failure(ident,exc)
            with self.guard:
                self.lock.release();self.active.discard(ident);self.cancellations.pop(ident,None)
            raise
    def update(self,ident,**fields):
        with self.guard:
            if fields.get("status")=="success" and ident in self.cancellations and self.cancellations[ident].is_set():raise Cancelled("処理を中断しました")
            state={**self.jobs[ident],**fields,"updated_at":utc()}
            self.persist(state)
            self.jobs[ident]=state
    def finish_failure(self,ident,exc):
        folder=self.folder(ident)
        stage=self.jobs[ident].get("stage","04")
        logging.error("Job %s failed",ident,exc_info=(type(exc),exc,exc.__traceback__))
        detail=failure(exc)
        try:
            p=read_progress(folder);stage=p["stage"]
        except (OSError,ValueError,KeyError):
            p={"stage":stage,"completed":self.jobs[ident].get("completed",[])}
        fields={**p,"status":"interrupted" if isinstance(exc,Cancelled) else "failed","error":detail["error"],"error_type":detail["error_type"],"ended_at":utc()}
        problems=[]
        for save in (lambda: self.record(ident,stage,"interrupted" if isinstance(exc,Cancelled) else "failed",**detail),lambda:append_log(folder/"generation.log",detail["traceback"])):
            try:save()
            except Exception as log_exc:
                problems.append(str(log_exc));logging.exception("Job %s diagnostic write failed",ident)
        if problems:fields.update(log_error="ログ保存失敗: "+" / ".join(problems))
        try:self.update(ident,**fields)
        except Exception as state_exc:
            logging.exception("Job %s state write failed",ident)
            fields["log_error"]=(fields.get("log_error","")+" 状態保存失敗: "+str(state_exc)).strip()
            with self.guard:self.jobs[ident].update(fields,updated_at=utc())
    @staticmethod
    def verify_outputs(folder,ident):
        export=json.loads((folder/"stage11-export.json").read_text(encoding="utf8"))
        cold=json.loads((folder/"stage12-cold-reopen.json").read_text(encoding="utf8"))
        runtime=json.loads((folder/"stage12-vrm-runtime.json").read_text(encoding="utf8"))
        if export.get("status")!="native_pair_verified" or cold.get("status")!="cold_reopen_verified" or runtime.get("passed") is not True:raise RuntimeError("検証未完了")
        receipts={r["filename"]:r for r in export["files"]}
        for ext in (".vroid",".vrm"):
            p=folder/(ident+ext)
            if p.is_symlink() or not p.is_file() or p.stat().st_size==0:raise RuntimeError("出力ファイル不足")
            with p.open("rb") as stream:sha=hashlib.file_digest(stream,"sha256").hexdigest()
            if sha!=receipts[p.name]["sha256"] or p.stat().st_size!=receipts[p.name]["bytes"]:raise RuntimeError("出力ファイルの整合性が確認できません")
            if ext==".vrm" and runtime.get("sha256")!=sha:raise RuntimeError("VRM検証対象が一致しません")
        # Legacy outputs remain historical; only R08 reports can carry the
        # new render claim. New production jobs require it in runtime_validation.
        if "streaming_render" in runtime or "streaming_acceptance" in runtime:
            from streaming_validation import verify_streaming_evidence
            if runtime.get("streaming_acceptance",{}).get("status")!="observed":
                raise RuntimeError("配信描画検証未完了")
            verify_streaming_evidence(folder,runtime,export["vrm_version_requested"])
    def cancel(self,ident):
        with self.guard:
            if ident not in self.jobs:raise KeyError("Unknown job")
            if ident not in self.cancellations or self.jobs[ident]["status"]!="running":raise ValueError("実行中のジョブではありません")
            if not self.isolated:raise ValueError("この処理は安全な中断に対応していません")
            self.cancellations[ident].set()
        self.record(ident,self.jobs[ident]["stage"],"cancel_requested")
    def run_process(self,ident,folder,args,timeout,cancel):
        with (folder/"generation.log").open("ab") as log:
            result=run_owned(args,cwd=self.root,stdout=log,timeout=timeout,cancel=cancel,
                notify=lambda name,**fields:self.record(ident,self.jobs[ident]["stage"],name,**fields))
            log.flush();os.fsync(log.fileno())
        return result
    def run(self,ident,folder,worker,raw,mode,version,kind="generate"):
        cancel=self.cancellations.get(ident,threading.Event())
        try:
            self.record(ident,"04","analysis_started")
            append_log(folder/"generation.log","画像解析開始")
            if self.isolated:
                upload=folder/"input-upload.bin"
                try:
                    upload.write_bytes(raw)
                    p=self.run_process(ident,folder,[sys.executable,str(self.root/"analysis_task.py"),"--folder",str(folder),"--mode",mode,"--kind",kind],3600,cancel)
                    if p.returncode:raise RuntimeError("画像解析の終了コード: "+str(p.returncode))
                    evidence=json.loads((folder/"analysis-result.json").read_text(encoding="utf8"))
                finally:upload.unlink(missing_ok=True)
            elif kind=="decompose":
                if self.decompose is None:raise RuntimeError("PSD分解処理が未設定です")
                evidence=self.decompose(raw,mode,folder)
            else:evidence=self.analyze(raw,mode,folder)
            if cancel.is_set():raise Cancelled("処理を中断しました")
            if kind!="generate":
                atomic_json(folder/"analysis-result.json",evidence)
                self.record(ident,"04","analysis_finished",kind=kind)
                append_log(folder/"generation.log","解析終了（3D生成なし）")
                self.update(ident,status="success",stage="04",completed=["04"],ended_at=utc())
                return
            if not isinstance(evidence,dict) or evidence.get("status")=="no_detection" or not (evidence.get("face") or evidence.get("pose")):
                raise RuntimeError("人物の特徴点を検出できません。別の画像を選択してください。")
            self.record(ident,"04","analysis_finished",face_count=len(evidence.get("face",[])),pose_count=len(evidence.get("pose",[])))
            self.update(ident,stage="05",completed=["04"])
            self.record(ident,"05","worker_started")
            from detail_diagnostics import native_runs,collect_native
            lab=self.root/"engine/vroid-lab";prior=native_runs(lab)
            try:
                p=self.run_process(ident,folder,[str(worker),str(self.root/"auto_generate.py"),"--image",str(folder/"input.png"),"--out",str(folder),"--vrm-version",str(version)],14400,cancel)
            finally:
                # Forced stop bypasses the native worker's own finally block.
                if not (folder/"native-log-manifest.json").is_file():
                    try:collect_native(lab,folder,prior)
                    except Exception as log_exc:
                        self.record(ident,self.jobs[ident]["stage"],"native_log_collection_failed",**failure(log_exc))
            try:stage=read_progress(folder)["stage"]
            except (OSError,ValueError,KeyError):stage="05"
            self.record(ident,stage,"worker_exited",returncode=p.returncode)
            if p.returncode:raise RuntimeError("生成処理が停止しました。終了コード: "+str(p.returncode))
            self.verify_outputs(folder,ident)
            self.record(ident,"12","verified")
            self.update(ident,status="success",stage="12",completed=[k for k,_ in STAGES],ended_at=utc(),returncode=p.returncode)
        except Exception as exc:self.finish_failure(ident,exc)
        finally:
            with self.guard:
                self.lock.release();self.active.discard(ident)
    def history(self):
        with self.guard:
            rows=[{k:v for k,v in state.items() if k in ("id","status","stage","mode","version","created_at","updated_at","error","kind")} for state in self.jobs.values()]
            for row in rows:
                if row["id"] in self.active and row["status"] in TERMINAL:row["status"]="running"
        return sorted(rows,key=lambda r:r.get("created_at",r.get("updated_at","")),reverse=True)
    def get(self,ident):
        with self.guard:
            if ident not in self.jobs:raise KeyError("Unknown job")
            state=dict(self.jobs[ident])
            if ident in self.active and state["status"] in TERMINAL:state["status"]="running"
            state["cancellable"]=self.isolated and ident in self.cancellations and state["status"]=="running" and not self.cancellations[ident].is_set()
        folder=self.folder(ident)
        if state["status"]=="running":
            try:state.update(read_progress(folder))
            except (OSError,ValueError,KeyError):pass
        files=[]
        for p in sorted(folder.iterdir()):
            if p.is_symlink() or not p.is_file():continue
            if p.suffix.lower() in (".png",".json",".jsonl",".log") or (state["status"]=="success" and state.get("kind","generate")=="generate" and p.name in (ident+".vroid",ident+".vrm")):
                files.append({"name":p.name,"bytes":p.stat().st_size})
        state["files"]=files
        return state
    def file(self,ident,name):
        state=self.get(ident)
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",name) or name not in {p["name"] for p in state["files"]}:raise KeyError("File unavailable")
        p=self.folder(ident)/name
        if p.is_symlink() or not p.resolve().is_relative_to(self.folder(ident).resolve()):raise KeyError("File unavailable")
        return p
