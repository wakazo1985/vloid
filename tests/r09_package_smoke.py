"""Live Windows package preflight, not native R09 acceptance."""
import hashlib, json, os, re, subprocess, sys, time, urllib.request, urllib.error, zipfile
from pathlib import Path

root=Path(sys.argv[1]).resolve()
evidence_dir=root/"preflight-evidence"
evidence_dir.mkdir(exist_ok=True)
report={"scope":"Real packaged HTTP server and photo inference. No native generation or external streaming acceptance.","photos":[]}
def req(url, token=None, body=None, headers=None, expected=200):
    h=dict(headers or {})
    if token:h["X-Vloid-Token"]=token
    try:
        with urllib.request.urlopen(urllib.request.Request(url,data=body,headers=h),timeout=30) as r:
            assert r.status==expected,(r.status,expected)
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code==expected:return e.read()
        raise
stdout=evidence_dir/"server.stdout.log"
stderr=evidence_dir/"server.stderr.log"
with stdout.open("wb") as out,stderr.open("wb") as err:
    proc=subprocess.Popen([sys.executable,"-u",str(root/"app.py")],cwd=root,stdout=out,stderr=err)
    try:
        origin=None
        for _ in range(120):
            if proc.poll() is not None:raise RuntimeError("Packaged server exited: "+str(proc.returncode))
            match=re.search(r"http://127\.0\.0\.1:\d+/",stdout.read_text(encoding="utf8",errors="replace"))
            if match:origin=match.group().rstrip("/");break
            time.sleep(.5)
        assert origin,"No server URL"
        page=req(origin+"/").decode("utf8")
        token=re.search(r"'X-Vloid-Token':'([^']+)'",page).group(1)
        assert token!="__TOKEN__" and len(token)>=32
        req(origin+"/jobs",expected=403)
        assert isinstance(json.loads(req(origin+"/jobs",token))["jobs"],list)
        req(origin+"/analyze",token,b"",{"Origin":origin},expected=422)
        req(origin+"/analyze",token,b"x",{"Origin":"https://example.invalid"},expected=403)
        for name,part,count in (("portrait.jpg","face",478),("pose.jpg","pose",33)):
            raw=req("https://storage.googleapis.com/mediapipe-assets/"+name)
            submitted=json.loads(req(origin+"/analyze",token,raw,{"Origin":origin,"X-Vloid-Mode":"photo","X-Vloid-VRM-Version":"1","Content-Type":"application/octet-stream"},expected=202))
            ident=submitted["id"]
            for _ in range(240):
                state=json.loads(req(origin+"/jobs/"+ident,token))
                if state["status"]!="running":break
                time.sleep(.5)
            assert state["status"]=="success",state
            assert state["completed"]==["04"],state
            result=json.loads(req(origin+"/jobs/"+ident+"/evidence.json",token))
            assert len(result[part])==count,(name,len(result[part]))
            assert sum(p["pixels"] for p in result["photo_parts"]["regions"])==result["width"]*result["height"]
            live=json.loads(req(origin+"/jobs/"+ident+"/live",token))
            assert "text" in live
            z=evidence_dir/(name+".diagnostics.zip")
            z.write_bytes(req(origin+"/jobs/"+ident+"/diagnostics.zip",token))
            with zipfile.ZipFile(z) as archive:
                assert archive.testzip() is None
                assert archive.namelist()
            (evidence_dir/(name+".evidence.json")).write_text(json.dumps(result,ensure_ascii=False),encoding="utf8")
            report["photos"].append({"source":name,"sha256":hashlib.sha256(raw).hexdigest(),"job":ident,"face":len(result["face"]),"pose":len(result["pose"]),"zip_entries":len(zipfile.ZipFile(z).namelist())})
        assert len(report["photos"])==2
        report["status"]="passed"
        print(json.dumps(report,ensure_ascii=False),flush=True)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        (evidence_dir/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
