"""Fail-closed roadmap completion gate. Historical reports are not new physical acceptance."""
import argparse, hashlib, json, os, re, subprocess, sys, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE="e57d87916f8c2f2c33a7619754223319bf808fdc"
REPO="wakazo1985/vloid"
ROADMAP="docs/revision-roadmap.md"
ISSUES="docs/R07-issues.md"
PHASES=tuple("R%02d"%n for n in range(1,11))
# Fixed evidence of the actual baseline integration; never accept arbitrary run IDs
# supplied by a caller. These runs establish only their named automated scope.
RUNS={
 "R02":[(49199543194,"R02 durable diagnostics")],
 "R03":[(49199543241,"R03 detailed diagnostics"),(49199543279,"Stage 14 focused checks")],
 "R04":[(49199543239,"R04 diagnostic interface"),(49199543131,"Windows GUI package")],
 "R05":[(49199543490,"R05 source and native contracts"),(49199543188,"VLOID checks")],
 "R06":[(49199543210,"VRM external runtime checks")],
 "R07":[(49199543210,"VRM external runtime checks"),(49199543490,"R05 source and native contracts")],
 "R08":[(49199543210,"VRM external runtime checks"),(49199543188,"VLOID checks"),(49199543131,"Windows GUI package")],
}
def git_text(ref,path):
    return subprocess.check_output(["git","show",ref+":"+path],cwd=ROOT).decode("utf8").replace("\r\n","\n")
def git_ref(ref):
    return subprocess.check_output(["git","rev-parse",ref],cwd=ROOT,text=True).strip()
def read_text(path):return (ROOT/path).read_text(encoding="utf8").replace("\r\n","\n")
def sections(s):
    entries=list(re.finditer(r"^## (R\d\d) .+$",s,re.M))
    if tuple(x.group(1) for x in entries)!=PHASES:raise ValueError("Roadmap phase set/order differs")
    end=s.index("\n## 進捗")
    return {m.group(1):s[m.start():(entries[i+1].start() if i+1<len(entries) else end)].strip() for i,m in enumerate(entries)}
def issue_rows(s):
    rows={}
    for line in s.splitlines():
        m=re.match(r"^\| (07-\d\d) \| (.*?) \| (.*?) \|$",line)
        if m:
            if m[1] in rows:raise ValueError("Duplicate R07 item")
            rows[m[1]]=(m[2],m[3].split(" — ",1)[0].strip())
    if set(rows)!={"07-%02d"%i for i in range(1,31)}:raise ValueError("R07 item coverage differs")
    return rows
def verdict(phase,item,status,detail):
    if status not in ("pass","fail","unverified"):raise ValueError("Unknown gate status")
    return dict(phase=phase,item=item,status=status,detail=detail)
def scope_check(roadmap,original,issues,original_issues):
    # Full document including legacy progress is frozen: completion is only a
    # gate output, not a manually edited progress paragraph.
    if roadmap!=original:raise ValueError("Locked roadmap changed (including manual progress claims)")
    phases=sections(roadmap)
    current=issue_rows(issues);locked=issue_rows(original_issues)
    if {k:v[0] for k,v in current.items()}!={k:v[0] for k,v in locked.items()}:
        raise ValueError("Fixed R07 item names/coverage changed")
    if current!=locked:
        raise ValueError("R07 status changed without an independently implemented evidence validator")
    return phases,locked
def api(path):
    token=os.environ.get("GITHUB_TOKEN","")
    headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"VLOID-roadmap-gate"}
    if token:headers["Authorization"]="Bearer "+token
    request=urllib.request.Request("https://api.github.com/repos/"+REPO+path,headers=headers)
    with urllib.request.urlopen(request,timeout=15) as response:return json.load(response)
def verified_run(run_id,name,sha=BASE):
    try:
        r=api("/actions/runs/"+str(run_id))
        if r.get("id")!=run_id or r.get("name")!=name or r.get("head_sha")!=sha or r.get("repository",{}).get("full_name")!=REPO:
            return "fail","Workflow identity mismatch"
        if r.get("status")!="completed":return "unverified","Workflow not completed"
        if r.get("conclusion")!="success":return "fail","Workflow result "+str(r.get("conclusion"))
        d=api("/actions/runs/"+str(run_id)+"/jobs?per_page=100")
        jobs=d.get("jobs",[])
        if not jobs or d.get("total_count")!=len(jobs):return "unverified","Incomplete job list"
        if any(j.get("status")!="completed" or j.get("conclusion")!="success" for j in jobs):
            return "fail","Nonpassing job present"
        return "pass","Verified CI run "+str(run_id)+" at "+sha+" (automated scope only)"
    except (OSError,ValueError,KeyError,TypeError) as e:
        return "unverified","Cannot independently retrieve CI: "+str(e)
WORKFLOWS={
    49199543194:(449821894,"r02-diagnostics.yml"),
    49199543241:(449842938,"r03-diagnostics.yml"),
    49199543279:(449740887,"stage14-focused.yml"),
    49199543239:(449857130,"r04-diagnostics.yml"),
    49199543131:(449536770,"windows-gui.yml"),
    49199543490:(449878614,"r05-contracts.yml"),
    49199543188:(449499843,"ci.yml"),
    49199543210:(449724013,"vrm-runtime.yml"),
}

def current_run(baseline_id,name,sha):
    try:
        workflow_id,filename=WORKFLOWS[baseline_id]
        path=".github/workflows/"+filename
        if git_text(sha,path)!=git_text(BASE,path):
            return "unverified","Verification workflow changed; independent review of the verifier is required: "+path
        r=api("/actions/workflows/"+str(workflow_id)+"/runs?head_sha="+sha+"&per_page=20")
        matches=[x for x in r.get("workflow_runs",[]) if x.get("head_sha")==sha and x.get("workflow_id")==workflow_id and x.get("name")==name and x.get("event") in ("push","workflow_dispatch")]
        if not matches:return "unverified","No exact-revision workflow result: "+path
        newest=max(matches,key=lambda x:(x.get("run_number",0),x.get("run_attempt",0),x["id"]))
        return verified_run(newest["id"],name,sha)
    except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as exc:
        return "unverified","Current revision CI unavailable: "+str(exc)

def evaluate(phases,locked,check_run=verified_run,research=None,current=None):
    out=[]
    def add(p,i,s,d):out.append(verdict(p,i,s,d))
    research=research if research is not None else git_text(BASE,"docs/R01-research.md")
    for prefix,count in (("N",13),("D",17),("L",16),("P",14),("G",11)):
        missing=[prefix+"%02d"%i for i in range(1,count+1) if not re.search(r"\b"+prefix+"%02d"%i+r"\b",research)]
        add("R01","inventory-"+prefix,"fail" if missing else "pass","Missing "+",".join(missing) if missing else "Baseline research ID coverage "+str(count))
    cache={}
    for phase,items in RUNS.items():
        for run_id,name in items:
            if run_id not in cache:cache[run_id]=check_run(run_id,name)
            status,detail=cache[run_id]
            add(phase,"CI-"+str(run_id),status,detail)
    if current is not None:
        current_cache={}
        for phase,items in RUNS.items():
            for run_id,name in items:
                if run_id not in current_cache:current_cache[run_id]=current_run(run_id,name,current)
                status,detail=current_cache[run_id]
                add(phase,"CURRENT-"+str(run_id),status,detail)
    # The existing proxy failure is not erased by a green runtime exit.
    add("R06","mouth-region-proxy","fail","Baseline R06 report records 0/5 mouth proxy results; separate landmark observations do not certify semantic correctness")
    for ident,(label,status) in locked.items():
        if status=="automated_pass":
            checks=[x for x in out if x["phase"]=="R07" and x["item"].startswith("CI-")]
            v="pass" if checks and all(x["status"]=="pass" for x in checks) else "unverified"
            add("R07",ident,v,label+": historical automated scope only")
        else:
            add("R07",ident,"fail" if status=="sample_failure" else "unverified",label+": "+status)
    # External evidence is not accepted via caller-supplied pass flags or
    # human report templates. Missing independent validators fail closed.
    for item,detail in (
        ("P11","Real camera/mic face, voice, gaze and head/body motions"),
        ("P12","Warudo/VSeeFace and Streamlabs external app actual capture"),
        ("P13","Windows 11 RTX 5070 Ti recording, 60 min, fps, loss, resource measurements"),
        ("P14","Distinct 2 photos and 2 illustrations, both formats, native re-edit/reopen"),
        ("visual","Independent likeness and inferred-part assessment"),
    ):add("R09",item,"unverified",detail+"; no independent full acceptance verifier/evidence")
    for item,detail in (
        ("regression","Final source revision regression and unresolved mandatory items"),
        ("package","Real target machine portable GUI setup, restart and offline operation"),
        ("release","Acceptance-linked ZIP, version, hashes and release metadata"),
    ):add("R10",item,"unverified",detail+"; final acceptance evidence not available")
    if current is not None:
        from roadmap_runtime_evidence import current_evidence
        observed=current_evidence(current)
        for row in out:
            if row["item"] in observed:
                row["status"],row["detail"]=observed[row["item"]]
    return out
def decision(rows,target,action):
    if target not in PHASES or action not in ("complete","advance"):raise ValueError("Invalid phase/action")
    n=PHASES.index(target)
    required=PHASES[:n+1] if action=="complete" else PHASES[:n]
    if not required:return {"allowed":True,"blocked":[],"required":[]}
    blocked=[x for x in rows if x["phase"] in required and x["status"]!="pass"]
    # Empty or omitted entire stage cannot be counted as passing.
    present={x["phase"] for x in rows}
    blocked += [verdict(p,"coverage","unverified","No checks") for p in required if p not in present]
    return {"allowed":not blocked,"blocked":blocked,"required":list(required)}
def progress(rows):
    stage_status={}
    for p in PHASES:
        checks=[x for x in rows if x["phase"]==p]
        stage_status[p]="pass" if checks and all(x["status"]=="pass" for x in checks) else "repair_required"
    blocked=[p for p in PHASES if stage_status[p]!="pass"]
    return {"phase_status":stage_status,"first_blocked_stage":blocked[0] if blocked else None,
            "completed_through":PHASES[PHASES.index(blocked[0])-1] if blocked and blocked[0]!=PHASES[0] else (None if blocked else PHASES[-1])}

def repair_delta(rows,previous):
    old={(x["phase"],x["item"]):x["status"] for x in previous.get("checks",[])}
    new={(x["phase"],x["item"]):x["status"] for x in rows}
    # The previous report can never grant a pass. It is comparison evidence only.
    return {"resolved":[list(k) for k,v in old.items() if v!="pass" and new.get(k)=="pass"],
            "still_blocked":[list(k) for k,v in new.items() if v!="pass" and old.get(k) in ("fail","unverified")],
            "new_blockers":[list(k) for k,v in new.items() if v!="pass" and old.get(k) not in ("fail","unverified")]}
def run(target="R10",action="complete",ref="HEAD",output=None,scope_only=False,previous=None):
    original=git_text(BASE,ROADMAP)
    roadmap=git_text(ref,ROADMAP)
    # Also check working tree to catch uncommitted modifications in local use.
    if ref=="HEAD" and (read_text(ROADMAP)!=roadmap or read_text(ISSUES)!=git_text(ref,ISSUES)):
        raise ValueError("Uncommitted roadmap/evidence edit")
    phases,locked=scope_check(roadmap,original,git_text(ref,ISSUES),git_text(BASE,ISSUES))
    if scope_only:return {"scope":"pass","sha":git_ref(ref)}
    sha=git_ref(ref)
    rows=evaluate(phases,locked,current=sha)
    report={"schema":1,"baseline":BASE,"candidate_sha":git_ref(ref),"scope_sha256":hashlib.sha256(original.encode()).hexdigest(),
            "target":target,"action":action,"conditions":{p:phases[p] for p in PHASES},"checks":rows,**progress(rows),**decision(rows,target,action)}
    if previous is not None:
        old=json.loads(Path(previous).read_text(encoding="utf8"))
        if old.get("baseline")!=BASE or old.get("scope_sha256")!=report["scope_sha256"]:raise ValueError("Previous repair report has another scope")
        report["repair_delta"]=repair_delta(rows,old)
    if output:
        # A report is diagnostic only, not a mutable stage status.
        path=Path(output)
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix(path.suffix+".tmp")
        tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
        os.replace(tmp,path)
    return report
def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("scope","audit","complete","advance"))
    p.add_argument("--stage",choices=PHASES,default="R10")
    p.add_argument("--ref",default="HEAD")
    p.add_argument("--output",type=Path)
    p.add_argument("--previous",type=Path,help="Previous machine report for repair comparison; cannot grant a pass")
    a=p.parse_args()
    try:
        r=run(a.stage,"advance" if a.action=="advance" else "complete",a.ref,a.output,a.action=="scope",a.previous)
        if a.action=="scope":print(json.dumps(r));return 0
        print(json.dumps({"target":r["target"],"action":a.action,"allowed":r["allowed"],"blocked":r["blocked"]},ensure_ascii=True))
        # Audit reports failures but cannot be confused with a successful gate.
        return 0 if r["allowed"] else 2
    except Exception as e:
        print("ROADMAP GATE REFUSED: "+repr(e),file=sys.stderr)
        return 2
if __name__=="__main__":raise SystemExit(main())
