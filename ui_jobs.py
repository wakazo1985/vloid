"""Local job runner. Only registered jobs expose files; no arbitrary filesystem paths."""
import json,os,threading,subprocess,uuid,re,hashlib
from pathlib import Path

STAGES=[("04","画像解析"),("05","顔・体型"),("06","髪型"),("07","衣装・装飾"),("08","テクスチャ"),("09","組み立て"),("10","比較・修正"),("11","VROID・VRM出力"),("12","再読込・動作検証")]
REPORTS={"05":"stage05-fit.json","06":"stage06-hair.json","07":"stage07-outfit.json","08":"stage08-textures.json","09":"stage09-assembly.json","10":"stage10-correction.json","11":"stage11-export.json","12":"stage12-validation.json"}
class Jobs:
    def __init__(self,root,lock,analyze):
        self.root=Path(root);self.lock=lock;self.analyze=analyze
        self.guard=threading.Lock();self.jobs={}
    def start(self,raw,mode,version=1):
        if mode not in ("photo","anime") or type(version)!=int or version not in (0,1):raise ValueError("入力設定が不正です")
        worker=self.root/"runtime/ai-venv/Scripts/python.exe"
        if not worker.is_file():raise RuntimeError("GUIでセットアップを実行してください")
        if not self.lock.acquire(blocking=False):raise RuntimeError("別の処理が実行中です")
        try:
            ident="avatar-"+uuid.uuid4().hex;folder=self.root/"output"/ident;folder.mkdir(parents=True)
            state={"id":ident,"status":"running","stage":"04","completed":[],"mode":mode,"version":version,"error":None}
            with self.guard:self.jobs[ident]=state
            threading.Thread(target=self.run,args=(ident,folder,worker,raw,mode,version),daemon=True).start()
            return ident
        except BaseException:self.lock.release();raise
    def update(self,ident,**fields):
        with self.guard:self.jobs[ident].update(fields)
    def run(self,ident,folder,worker,raw,mode,version):
        try:
            evidence=self.analyze(raw,mode,folder)
            if not isinstance(evidence,dict) or evidence.get("status")=="no_detection" or not (evidence.get("face") or evidence.get("pose")):
                raise RuntimeError("人物の特徴点を検出できません。別の画像を選択してください。")
            self.update(ident,stage="05",completed=["04"])
            with (folder/"generation.log").open("wb") as log:
                p=subprocess.run([str(worker),str(self.root/"auto_generate.py"),"--image",str(folder/"input.png"),"--out",str(folder),"--vrm-version",str(version)],cwd=self.root,stdout=log,stderr=subprocess.STDOUT,timeout=14400)
            if p.returncode:raise RuntimeError("生成処理が停止しました。生成ログを確認してください。")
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
            terminal={"status":"success","stage":"12","completed":[k for k,_ in STAGES]}
        except Exception as e:
            try:
                p=json.loads((folder/"progress.json").read_text(encoding="utf8"))
                if p.get("stage") in dict(STAGES):self.update(ident,stage=p["stage"],completed=p["completed"])
            except (OSError,ValueError,KeyError):pass
            terminal={"status":"failed","error":str(e)}
        finally:self.lock.release()
        self.update(ident,**terminal)
    def get(self,ident):
        with self.guard:
            if ident not in self.jobs:raise KeyError("Unknown job")
            state=dict(self.jobs[ident])
        folder=self.root/"output"/ident
        if state["status"]=="running":
            # Atomic progress file is written by the worker at actual stage entry.
            try:
                p=json.loads((folder/"progress.json").read_text(encoding="utf8"))
                if p.get("stage") in dict(STAGES):state.update(stage=p["stage"],completed=p["completed"])
            except (OSError,ValueError,KeyError):pass
        files=[]
        for p in sorted(folder.iterdir()):
            if p.is_symlink() or not p.is_file():continue
            if p.suffix.lower() in (".png",".json",".jsonl",".log") or (state["status"]=="success" and p.name in (ident+".vroid",ident+".vrm")):
                files.append({"name":p.name,"bytes":p.stat().st_size})
        state["files"]=files
        return state
    def file(self,ident,name):
        state=self.get(ident)
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",name) or name not in {p["name"] for p in state["files"]}:raise KeyError("File unavailable")
        p=self.root/"output"/ident/name
        if p.is_symlink() or not p.resolve().is_relative_to((self.root/"output"/ident).resolve()):raise KeyError("File unavailable")
        return p
