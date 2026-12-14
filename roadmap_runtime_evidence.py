"""Read only authenticated, exact-revision GitHub CI evidence; never accept caller pass flags."""
import hashlib, io, json, os, urllib.error, urllib.request, zipfile
from urllib.parse import urlparse
import roadmap_gate as gate
from runtime_validation import verify_full_mesh_evidence, verify_collider_quality, verify_mesh_quality, verify_deformation_sweep
MODEL_SHA={0:"237bb02efadf8c13a114af91dd8e860173081457dee87017e51011c448d05dc2",1:"12c2b97e95e700783a6a550dc0eee2d7880aeedccef9ae67bc4c5a2f0f2631a2"}
LIMIT=64*1024*1024
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def download(ident):
    token=os.environ.get("GITHUB_TOKEN")
    if not token:raise ValueError("Read token required for artifact archive")
    req=urllib.request.Request("https://api.github.com/repos/"+gate.REPO+"/actions/artifacts/"+str(ident)+"/zip",headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=30) as response:return response.read(LIMIT+1)
    except urllib.error.HTTPError as exc:
        if exc.code!=302:raise
        url=exc.headers.get("Location","")
        if urlparse(url).scheme!="https" or not urlparse(url).hostname:raise ValueError("Invalid archive redirect")
    # Never forward GitHub credentials to the archive storage endpoint.
    with urllib.request.urlopen(url,timeout=60) as response:return response.read(LIMIT+1)

def read_report(artifact,raw,sha,run_id,version):
    identity=artifact["workflow_run"]
    if identity["head_sha"]!=sha or identity["id"]!=run_id or identity.get("repository_id")!=1492354849 or identity.get("head_repository_id")!=1492354849:
        raise ValueError("Artifact run identity mismatch")
    if artifact.get("expired") is not False or artifact.get("name")!="full-runtime-vrm"+str(version):raise ValueError("Artifact name/expiry mismatch")
    if not 0<len(raw)<=LIMIT or len(raw)!=artifact["size_in_bytes"] or artifact.get("digest")!="sha256:"+hashlib.sha256(raw).hexdigest():raise ValueError("Archive length or hash mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=[x for x in z.infolist() if x.filename=="full-report.json"]
        if len(entries)!=1 or not 0<entries[0].file_size<=LIMIT:raise ValueError("Report absent, duplicate or oversized")
        r=json.loads(z.read(entries[0]))
    if r.get("sha256")!=MODEL_SHA[version] or r.get("mode")!="full" or r.get("engine")!="@pixiv/three-vrm" or r.get("rig",{}).get("version")!=version or r.get("facial",{}).get("version")!=version or r.get("spring",{}).get("version")!=version:raise ValueError("Runtime sample identity differs")
    verify_full_mesh_evidence(r)
    return r

def get_reports(sha):
    wid,filename=gate.WORKFLOWS[49199543210]
    if gate.git_text(sha,".github/workflows/"+filename)!=gate.git_text(gate.BASE,".github/workflows/"+filename):raise ValueError("Runtime workflow altered")
    data=gate.api("/actions/workflows/"+str(wid)+"/runs?head_sha="+sha+"&per_page=20")
    matches=[r for r in data["workflow_runs"] if r.get("head_sha")==sha and r.get("workflow_id")==wid and r.get("name")=="VRM external runtime checks" and r.get("event") in ("push","workflow_dispatch")]
    if not matches:raise ValueError("No current runtime run")
    run=max(matches,key=lambda r:(r.get("run_number",0),r.get("run_attempt",0),r["id"]))
    if gate.verified_run(run["id"],"VRM external runtime checks",sha)[0]!="pass":raise ValueError("Current runtime workflow not successful")
    ar=gate.api("/actions/runs/"+str(run["id"])+"/artifacts?per_page=100")
    if ar.get("total_count")!=len(ar["artifacts"]):raise ValueError("Incomplete artifact list")
    reports={}
    for v in (0,1):
        items=[a for a in ar["artifacts"] if a["name"]=="full-runtime-vrm"+str(v)]
        if len(items)!=1:raise ValueError("Missing or duplicate runtime artifact")
        reports[v]=read_report(items[0],download(items[0]["id"]),sha,run["id"],v)
    return reports,run["id"]

DYNAMIC=("mouth-region-proxy","07-01","07-02","07-04","07-14","07-15","07-16","07-17","07-18","07-21")
def evaluate_reports(reports,run_id):
    out={}
    def record(key,ok,detail):
        out[key]=("pass" if ok else "fail",detail+"; current runtime run "+str(run_id)+"; public sample scope only")
    mouths={"aa","ih","ou","ee","oh","blink","blinkLeft","blinkRight"}
    trial_counts=[];proxy_ok=True
    for v,r in sorted(reports.items()):
        p=r["facial"]["anatomical_proxy"];ts=p["trials"]
        if len(ts)!=8 or {t["name"] for t in ts}!=mouths or any(type(t["passed"]) is not bool for t in ts):raise ValueError("Incomplete face proxy trials")
        count=sum(t["passed"] for t in ts);trial_counts.append(str(v)+":"+str(count)+"/8")
        proxy_ok &= p["status"]=="passed" and count==8
    record("mouth-region-proxy",proxy_ok,"Face proxy "+", ".join(trial_counts))
    record("07-01",all(r["rig"]["passed"] is True and all(t["coverage"]=="all_affected_vertices" and all(x["finite"] is True for x in t["axes"]) for t in r["rig"]["trials"] if t["status"]!="missing") for r in reports.values()),"All affected vertex deformation")
    record("07-02",all(verify_deformation_sweep(r["rig"])["passed"] for r in reports.values()),"Combined pose/deformation sweep")
    record("07-04",all(r["rig"]["skin"]["passed"] is True and r["rig"]["unweighted_required"]==[] and bool(r["rig"]["skin"]["meshes"]) and all(m["invalid_vertices"]==0 for m in r["rig"]["skin"]["meshes"]) for r in reports.values()),"Zero invalid skin weights or unweighted required bones")
    for v,r in reports.items():
        collider=verify_collider_quality(r["spring"])
        if collider["status"] in ("coverage_incomplete","no_springs_declared"):
            out["07-"+str(14+v)]=("unverified","Collider coverage not established for public sample")
        else:record("07-"+str(14+v),collider["passed"] and collider["status"]=="no_penetration_over_1mm_observed","Collider status "+collider["status"])
        mesh=verify_mesh_quality(r["mesh_intersections"])
        record("07-"+str(16+v),mesh["passed"] and not mesh["baseline_contacts"],"Mesh status "+mesh["status"])
    record("07-18",all(not verify_mesh_quality(r["mesh_intersections"])["failed_self_intersections"] for r in reports.values()),"Self-crossing measurements")
    record("07-21",all(verify_full_mesh_evidence(r)["dynamic_frames"]==720 for r in reports.values()),"Complete 720-frame coverage")
    return out

def current_evidence(sha):
    try:
        reports,run=get_reports(sha)
        return evaluate_reports(reports,run)
    except Exception as exc:
        return {i:("unverified","Current runtime evidence rejected: "+repr(exc)) for i in DYNAMIC}
