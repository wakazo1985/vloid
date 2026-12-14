"""Run missing exact-revision checks and repeat the gate. No synthetic pass."""
import json, os, re, sys, time, urllib.request
from pathlib import Path
import roadmap_gate as gate

def post_dispatch(workflow_id,branch):
    token=os.environ["GITHUB_TOKEN"]
    req=urllib.request.Request(
        "https://api.github.com/repos/"+gate.REPO+"/actions/workflows/"+str(workflow_id)+"/dispatches",
        data=json.dumps({"ref":branch}).encode("utf8"),method="POST",
        headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","Content-Type":"application/json","X-GitHub-Api-Version":"2022-11-28"})
    with urllib.request.urlopen(req,timeout=30) as r:
        if r.status not in (200,204):raise RuntimeError("Dispatch returned "+str(r.status))

def exact_runs(workflow_id,name,sha):
    r=gate.api("/actions/workflows/"+str(workflow_id)+"/runs?head_sha="+sha+"&per_page=20")
    return [x for x in r.get("workflow_runs",[]) if x.get("head_sha")==sha and x.get("workflow_id")==workflow_id and x.get("name")==name and x.get("event") in ("push","workflow_dispatch")]

def plan(sha,checks,lookup=exact_runs,read=None):
    """Only missing jobs can be repaired automatically by scheduling tests.
    A failed product check is never cleared by retrying unchanged code."""
    read=read or gate.git_text
    tasks={}
    for x in checks:
        if x["status"]!="unverified" or not x["item"].startswith("CURRENT-"):continue
        ident=int(x["item"].split("-",1)[1])
        if ident not in gate.WORKFLOWS:raise ValueError("Unknown workflow")
        wid,filename=gate.WORKFLOWS[ident]
        name=next(n for items in gate.RUNS.values() for i,n in items if i==ident)
        path=".github/workflows/"+filename
        if read(sha,path)!=read(gate.BASE,path):continue
        matches=lookup(wid,name,sha)
        if matches:
            latest=max(matches,key=lambda r:(r.get("run_number",0),r.get("run_attempt",0),r["id"]))
            if latest.get("status")!="completed":tasks[wid]={"name":name,"action":"observe","run_id":latest["id"]}
        else:tasks[wid]={"name":name,"action":"dispatch"}
    return tasks

def branch_sha(branch):
    from urllib.parse import quote
    return gate.api("/git/ref/heads/"+quote(branch,safe="/"))["object"]["sha"]

def persist(folder,record):
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/"controller-state.json"
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf8")
    os.replace(tmp,path)
    with (folder/"controller-events.jsonl").open("a",encoding="utf8") as f:
        f.write(json.dumps(record,ensure_ascii=False)+"\n")
        f.flush()
        os.fsync(f.fileno())

def run(branch,folder,*,audit=gate.run,lookup=exact_runs,dispatch=post_dispatch,head=branch_sha,wait=time.sleep,clock=time.monotonic,deadline_seconds=1500):
    if not re.fullmatch(r"[A-Za-z0-9_./-]+",branch) or ".." in branch:raise ValueError("Invalid branch")
    sha=gate.git_ref("HEAD")
    started=clock()
    record={"schema":1,"sha":sha,"branch":branch,"state":"incomplete","attempt":0,"dispatched":[],"errors":[]}
    sent={}
    persist(folder,record)
    try:
        while True:
            if head(branch)!=sha:raise RuntimeError("Branch advanced; old results cannot authorize new revision")
            record["attempt"]+=1
            report=audit(target="R10",action="complete",output=folder/"gate-report.json")
            if report["candidate_sha"]!=sha:raise RuntimeError("Gate revision mismatch")
            record.update(first_blocked_stage=report["first_blocked_stage"],blocked=report["blocked"],state="complete" if report["allowed"] else "repair_required")
            persist(folder,record)
            if report["allowed"]:return 0
            tasks=plan(sha,report["checks"],lookup)
            pending=False
            for wid,task in tasks.items():
                if task["action"]=="observe":
                    pending=True
                elif wid not in sent:
                    if head(branch)!=sha:raise RuntimeError("Ref changed before dispatch")
                    # Durable record before and after dispatch; one submission per workflow per invocation.
                    sent[wid]=clock()
                    entry={"workflow_id":wid,"name":task["name"],"status":"submitting"}
                    record["dispatched"].append(entry);persist(folder,record)
                    dispatch(wid,branch)
                    entry["status"]="submitted";persist(folder,record)
                    pending=True
                elif clock()-sent[wid]<90:pending=True
            if not pending or clock()-started>=deadline_seconds:
                record["state"]="repair_required";persist(folder,record);return 2
            record["state"]="retesting";persist(folder,record)
            wait(20)
    except BaseException as exc:
        record["state"]="interrupted_or_blocked";record["errors"].append(repr(exc));persist(folder,record)
        raise

if __name__=="__main__":
    try:sys.exit(run(os.environ["GITHUB_REF_NAME"],Path("roadmap-recheck-evidence")))
    except Exception as exc:
        print("RECHECK REFUSED:",repr(exc),file=sys.stderr);sys.exit(2)
