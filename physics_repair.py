"""Bounded native hair-physics correction before final VROID/VRM publication.
Every trial is an actual native export; never patch the delivered VRM.
"""
import asyncio,copy,json,subprocess,uuid
from pathlib import Path
from assembly import status,hair_geometry
from face_body_fit import payload,equal_value,save_json,number
from outfit_fit import scoped_parameters
from native_output import check_file,digest
from runtime_validation import verify_collider_quality,verify_mesh_quality
from native_validation import collect,same

def quality(report):
    if report.get("passed") is not True or report.get("rig",{}).get("passed") is not True:
        return False
    return verify_collider_quality(report["spring"])["passed"] and verify_mesh_quality(report["mesh_intersections"])["passed"]

def motion_preserved(before,after):
    def rows(r):
        return {(j["index"],j["name"],j.get("child")):j for j in r["spring"]["joints"]}
    a,b=rows(before),rows(after)
    if a.keys()!=b.keys() or not a:return False
    for k,j in a.items():
        q=b[k]
        if q.get("motion")!="observed" or not q.get("settled") or not q.get("finite"):return False
        old,new=j.get("max_rotation"),q.get("max_rotation")
        if not number(old) or not number(new) or new<.5*old:return False
    return True

def exported_stiffness_changes(before,after):
    """Causal single-control probe: report actual changed exported joint settings.
    A changed joint is not proof of an exclusive native ID mapping.
    """
    def keyed(report):
        rows=report["spring"]["joints"]
        keys=[(j["index"],j["name"],j.get("child")) for j in rows]
        if len(keys)!=len(set(keys)):raise RuntimeError("Ambiguous exported spring identity")
        return dict(zip(keys,rows))
    a,b=keyed(before),keyed(after)
    if a.keys()!=b.keys():return []
    changes=[]
    for k,j in a.items():
        x,y=j.get("settings",{}),b[k].get("settings",{})
        if x.keys()!=y.keys() or not number(x.get("stiffness")) or not number(y.get("stiffness")):return []
        if any(x[v]!=y[v] for v in x if v!="stiffness"):return []
        if not equal_value(x["stiffness"],y["stiffness"]):
            changes.append({"index":k[0],"name":k[1],"child":k[2],"before":x["stiffness"],"after":y["stiffness"]})
    return changes

def expected_native_state(baseline,option,key):
    expected=copy.deepcopy(baseline)
    params=expected["hair_physics"][option["category"]]["parameters"]
    if option["id"] not in params or not equal_value(params[option["id"]],option["old"]):
        raise RuntimeError("Native trial target does not match baseline")
    params[option["id"]]=option[key]
    return expected

def candidates(category,rows):
    for p in rows:
        if not p.get("id","").startswith("hair_bones/") or not p["id"].endswith("/Stiffness"):continue
        if p.get("editable") is not True or p.get("persistent") is False or p.get("alias_of"):continue
        old,lo,hi=(p.get(k) for k in ("value","min","max"))
        if not all(number(v) for v in (old,lo,hi)) or not lo<=old<=hi or hi<=lo:continue
        new=min(hi,old+.1*(hi-lo))
        if not equal_value(old,new):yield {"category":category,"id":p["id"],"old":old,"new":new}

async def bounded_trials(initial,options,apply,measure,restore,record,max_trials=4):
    if quality(initial):return {"status":"not_needed","trials":0}
    for i,option in enumerate(options[:max_trials],1):
        accepted=False
        try:
            await apply(option)
            report=await measure(i)
            changed=exported_stiffness_changes(initial,report)
            accepted=bool(changed) and quality(report) and motion_preserved(initial,report)
            record({"trial":i,"option":option,"accepted":accepted,"runtime_passed":report.get("passed"),"collider":report.get("spring",{}).get("collision_status"),"mesh":report.get("mesh_intersections",{}).get("status"),"exported_stiffness_changes":changed})
            if accepted:return {"status":"candidate_accepted","trials":i,"option":option}
        finally:
            if not accepted:await restore(option)
    return {"status":"unresolved","trials":min(len(options),max_trials)}

async def repair_native_physics(call,root,out,lab,env,version):
    root,out,lab=map(Path,(root,out,lab))
    directory=out/"stage11-physics-trials";directory.mkdir(exist_ok=False)
    receipt={"status":"incomplete","trials":[],"limitations":["Bounded empirical native stiffness trials, not a native-to-export ID map. Full runtime and cold reopen still required."]}
    def persist():save_json(directory/"report.json",receipt)
    def record(entry):receipt["trials"].append(entry);persist()
    persist()
    token=(await status(call))["model_token"]
    dest=root/"runtime/vrm-check";node=root/"runtime/node-v22.16.0-win-x64/node.exe"
    async def measure(i):
        await status(call,token)
        trial=directory/("trial-"+str(i));trial.mkdir()
        name="physics-probe-"+uuid.uuid4().hex+".vrm";path=lab/"saves"/name
        if path.exists() or path.is_symlink():raise RuntimeError("Physics probe path already exists")
        r=payload(await call("export_vrm",{"expected_model":token,"filename":name,"version":version,"title":"physics-probe","leave":True}))
        if r.get("exported") is not True or r.get("left_export_screen") is not True or r.get("self_contained") is not True or r.get("format")!=("VRM1" if version==1 else "VRM0"):
            raise RuntimeError("Native physics probe export unconfirmed")
        proof=check_file(r,token,path);save_json(trial/"receipt.json",proof)
        report=trial/"runtime.json"
        def run():
            with (trial/"runtime.log").open("wb") as log:
                return subprocess.run([str(node),str(dest/"vrm-runtime-check.mjs"),str(path),str(report)],cwd=dest,env={**env,"PLAYWRIGHT_BROWSERS_PATH":str(dest/"browsers")},stdout=log,stderr=subprocess.STDOUT,timeout=300,check=False)
        result=await asyncio.to_thread(run)
        data=json.loads(report.read_text(encoding="utf8"))
        if data.get("sha256")!=proof["sha256"] or digest(path)!=proof["sha256"] or result.returncode not in (0,4):
            raise RuntimeError("Physics probe report identity or runtime failure")
        if result.returncode!=0 or data.get("passed") is not True:raise RuntimeError("Physics probe failed structural runtime checks")
        await status(call,token)
        return data
    baseline=await collect(call,token)
    async def write(option,key):
        rows=await scoped_parameters(call,token,"hair_bones",category=option["category"])
        p=next((x for x in rows if x["id"]==option["id"]),None)
        if p is None or p.get("editable") is not True:raise RuntimeError("Physics native control identity lost")
        value=option[key]
        if key=="new":
            same(baseline,await collect(call,token),"physics_before_trial")
            if not equal_value(p.get("value"),option["old"]):raise RuntimeError("Stale native physics candidate")
        if not equal_value(p.get("value"),value):
            r=payload(await call("set_parameters",{"expected_model":token,"domain":"hair_bones","category":option["category"],"changes":[{"id":option["id"],"value":value}]}))
            if r.get("model_token")!=token or r.get("ok") is not True or r.get("settled") is not True or {v.get("id") for v in r.get("applied",[])}!={option["id"]}:raise RuntimeError("Physics native write unconfirmed")
        after=await scoped_parameters(call,token,"hair_bones",category=option["category"])
        if not any(x["id"]==option["id"] and equal_value(x.get("value"),value) for x in after):raise RuntimeError("Physics native readback differs")
        same(expected_native_state(baseline,option,key),await collect(call,token),"physics_after_"+key)
    try:
        initial=await measure(0)
        same(baseline,await collect(call,token),"physics_baseline_export")
        options=[]
        if not quality(initial):
            for cat in sorted({g["category"] for g in await hair_geometry(call,token)}):
                options.extend(candidates(cat,await scoped_parameters(call,token,"hair_bones",category=cat)))
        receipt["initial"]={"collider":initial["spring"].get("collision_status"),"mesh":initial["mesh_intersections"].get("status")}
        receipt["candidate_count"]=len(options)
        result=await bounded_trials(initial,options,lambda o:write(o,"new"),measure,lambda o:write(o,"old"),record)
        receipt["result"]=result;receipt["status"]=result["status"]
        expected=expected_native_state(baseline,result["option"],"new") if result["status"]=="candidate_accepted" else baseline
        same(expected,await collect(call,token),"physics_final_state")
        if result["status"]=="unresolved":raise RuntimeError("Native physics correction unresolved; see stage11-physics-trials/report.json")
        return receipt
    except Exception as exc:
        receipt["error"]=repr(exc)
        if receipt["status"]!="unresolved":receipt["status"]="failed"
        raise
    finally:persist()
