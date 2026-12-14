"""Bounded native hair-physics correction before final VROID/VRM publication.
Every trial is an actual native export; never patch the delivered VRM.
"""
import asyncio,copy,json,subprocess,uuid,time
from pathlib import Path
from assembly import status,hair_geometry,inventory
from face_body_fit import payload,equal_value,save_json,number,list_domain
from outfit_fit import scoped_parameters
from native_output import check_file,digest,check_vroid
from runtime_validation import verify_collider_quality,verify_mesh_quality,physics_export_signature,verify_full_mesh_evidence
from native_validation import collect,same,native_hair_targets,CLOTHING_TYPES

def quality(report):
    if report.get("passed") is not True or report.get("rig",{}).get("passed") is not True:
        return False
    return verify_collider_quality(report["spring"])["passed"] and verify_mesh_quality(report["mesh_intersections"])["passed"]

def motion_preserved(before,after):
    def rows(r):
        return {(j["index"],j["name"],j.get("child")):j for j in r["spring"]["joints"]}
    a,b=rows(before),rows(after)
    if a.keys()!=b.keys():return False
    if not a:return before["spring"].get("motion_status")==after["spring"].get("motion_status")=="no_springs_declared"
    for k,j in a.items():
        q=b[k]
        if q.get("motion")!="observed" or not q.get("settled") or not q.get("finite"):return False
        old,new=j.get("max_rotation"),q.get("max_rotation")
        if not number(old) or not number(new) or new<.5*old:return False
        # Keep actual displacement evidence too when supplied by the runtime.
        before_tail,after_tail=j.get("max_tail_displacement"),q.get("max_tail_displacement")
        if before_tail is not None or after_tail is not None:
            if not number(before_tail) or not number(after_tail) or after_tail<.5*before_tail:return False
        x,y=j.get("drivers"),q.get("drivers")
        if x is not None or y is not None:
            if not isinstance(x,dict) or not isinstance(y,dict) or x.keys()!=y.keys():return False
            for driver,d in x.items():
                e=y[driver]
                if d.get("frames")!=e.get("frames") or not number(e.get("max_final_step")) or e["max_final_step"]>=.01:return False
                for metric,floor in (("max_rotation",.001),("max_tail_displacement",.0001)):
                    a0,b0=d.get(metric),e.get(metric)
                    if not number(a0) or not number(b0) or (a0>floor and b0<.5*a0):return False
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

def native_params(state,option):
    domain=option.get("domain","hair_bones")
    if domain=="general":return state["general"]
    if domain=="accessories":return state["accessories"][option["scope"]]
    if domain=="clothing":return state["shape"]["clothing"] if option.get("geometry_kind")=="morph" else state["clothing_positions"]
    if domain=="hair":return state["hair_guides"][option["scope"]]["parameters"]
    return state["hair_physics"][option["category"]]["parameters"]

# Exact native properties from pinned MCP agent/parameters.js.
GENERAL_SPRING_PREFIX="general/SpringBonePropertyEditor/"
GENERAL_AMPLITUDES={GENERAL_SPRING_PREFIX+name+"/Amplitude" for name in ("ClothingParameterSet","AccessoryParameterSet","BodyParameterSet")}
GENERAL_ERROR_REDUCTION=GENERAL_SPRING_PREFIX+"ErrorReduction"

def general_candidates(rows):
    for p in rows:
        ident=p.get("id")
        if not p.get("editable") or p.get("persistent") is False or p.get("alias_of"):continue
        old=p.get("value")
        if ident==GENERAL_ERROR_REDUCTION and old is False:
            yield {"domain":"general","id":ident,"old":False,"new":True,"property":"error_reduction"}
        if ident not in GENERAL_AMPLITUDES:continue
        lo,hi=p.get("min"),p.get("max")
        if not all(number(v) for v in (old,lo,hi)) or not lo<=old<=hi or hi<=lo:continue
        new=max(lo,old-.1*(hi-lo))
        # Never set a positive amplitude to zero.
        if new>0 and not equal_value(old,new):
            yield {"domain":"general","id":ident,"old":old,"new":new,"property":"amplitude","min":lo,"max":hi}

def native_value_equal(a,b):
    if isinstance(a,bool) or isinstance(b,bool):return type(a) is type(b) and a==b
    return equal_value(a,b)

def exported_control_changes(before,after,option):
    if isinstance(option,dict) and option.get("property")=="geometry":
        try:a,b=export_identity(before),export_identity(after)
        except RuntimeError:return []
        if a[0]!=b[0] or a[1].keys()!=b[1].keys():return []
        if joint_mapping_signature(before)!=joint_mapping_signature(after):return []
        changed=[]
        for key,x in a[1].items():
            y=b[1][key]
            if any(x.get(k)!=y.get(k) for k in ("bones","joint_keys","vertices","topology_sha256","skin_sha256")):return []
            if any(x.get(k)!=y.get(k) for k in ("geometry_sha256","rest_world_sha256")):changed.append({"mesh_key":key,"before":x.get("rest_world_sha256"),"after":y.get("rest_world_sha256")})
        return changed
    if not isinstance(option,dict) or option.get("property","stiffness")=="stiffness":
        return exported_stiffness_changes(before,after)
    # VRoid's amplitude/error reduction export mapping is not documented.
    # Require measured exported runtime settings changes; do not assume
    # which joint or parameter will change, and do not accept disappearance.
    def keyed(r):
        rows=r["spring"]["joints"]
        out={(j["index"],j["name"],j.get("child")):j for j in rows}
        if len(out)!=len(rows):raise RuntimeError("Duplicate spring identity")
        return out
    a,b=keyed(before),keyed(after)
    if a.keys()!=b.keys():return []
    out=[]
    for k,j in a.items():
        x,y=j.get("settings",{}),b[k].get("settings",{})
        if not x or x.keys()!=y.keys():return []
        delta={f:{"before":x[f],"after":y[f]} for f in x if x[f]!=y[f]}
        if delta:out.append({"index":k[0],"name":k[1],"child":k[2],"settings":delta})
    return out

def expected_native_state(baseline,option,key):
    expected=copy.deepcopy(baseline)
    params=native_params(expected,option)
    if option["id"] not in params or not native_value_equal(params[option["id"]],option["old"]):
        raise RuntimeError("Native trial target does not match baseline")
    params[option["id"]]=option[key]
    return expected

def hair_mapping_options(state):
    for category,entry in sorted(state.get("hair_physics",{}).items()):
        for gid in sorted(entry["groups"]):
            ident=f"hair_bones/{gid}/Stiffness"
            if ident not in entry["parameters"]:
                yield {"category":category,"id":ident,"group_id":gid,"status":"missing_control"}
                continue
            old=entry["parameters"][ident]
            if not number(old) or not 0<=old<=1:
                yield {"category":category,"id":ident,"group_id":gid,"status":"invalid_control"}
                continue
            new=old+.1 if old<=.9 else old-.1
            yield {"category":category,"id":ident,"group_id":gid,"old":old,"new":new,"property":"stiffness"}

def joint_mapping_signature(report):
    rows=report.get("spring",{}).get("joints",[])
    keys={j["index"]:j["key"] for j in report.get("export_inventory",{}).get("joints",[])}
    result={}
    for j in rows:
        key=keys.get(j["index"],(j["index"],j.get("name"),j.get("child")))
        if key in result:raise RuntimeError("Ambiguous spring mapping signature")
        result[key]=j["settings"]
    return result

async def map_hair_targets(initial,options,apply,measure,restore,record):
    """Causal association on the same native model. Every probe is restored.
    A group may affect several runtime joints; overlapping mappings are retained
    as ambiguous rather than inventing exclusive ownership.
    """
    result=[]
    for i,option in enumerate(options,1):
        row={"category":option["category"],"group_id":option["group_id"],"control":option["id"],"status":option.get("status","unconfirmed"),"joints":[]}
        if "old" not in option:
            result.append(row);record(row);continue
        try:
            await apply(option)
            trial=await measure("map-"+str(i))
            delta=exported_stiffness_changes(initial,trial)
            keys={j["index"]:j["key"] for j in initial.get("export_inventory",{}).get("joints",[])}
            row["joints"]=[{"index":j["index"],"name":j["name"],"child":j["child"],**({"key":keys[j["index"]]} if j["index"] in keys else {})} for j in delta]
            row["status"]="observed_control_response" if delta else "no_isolated_export_response"
        finally:
            await restore(option)
        restored=await measure("restore-"+str(i))
        if joint_mapping_signature(restored)!=joint_mapping_signature(initial):
            raise RuntimeError("Native mapping probe export did not restore original spring settings")
        row["restored_export_verified"]=True
        result.append(row);record(row)
    ownership={}
    for row in result:
        for joint in row["joints"]:
            ownership.setdefault(joint["index"],[]).append([row["category"],row["group_id"]])
    for row in result:
        overlap=[j["index"] for j in row["joints"] if len(ownership[j["index"]])>1]
        row["overlapping_joint_indices"]=overlap
        if overlap:row["status"]="shared_or_ambiguous_control_response"
    return {"status":"all_hair_controls_observed" if all(r["status"]=="observed_control_response" for r in result) else "incomplete",
            "groups":result,"scope":"Reversible isolated native stiffness probes; not proof of every native mesh or static exemption"}

def export_identity(report):
    inventory=report.get("export_inventory",{})
    def keyed(rows):
        result={}
        for row in rows:
            key=row["key"]
            if key in result or row.get("ambiguous_bone_paths"):raise RuntimeError("Ambiguous exported object path: "+key)
            result[key]={k:v for k,v in row.items() if k!="index"}
        return result
    joints=keyed(inventory.get("joints",[]));meshes=keyed(inventory.get("meshes",[]))
    if not meshes:raise RuntimeError("Missing export mesh inventory")
    return joints,meshes

def removed_target_response(baseline,trial):
    a,b=export_identity(baseline),export_identity(trial)
    if any(not y.keys()<=x.keys() or any(y[k]!=x[k] for k in y) for x,y in zip(a,b)):
        return {"status":"ambiguous_export_changes","joint_keys":[],"mesh_keys":[]}
    joints=sorted(a[0].keys()-b[0].keys());meshes=sorted(a[1].keys()-b[1].keys())
    influenced={j for k in meshes for j in a[1][k]["joint_keys"]}
    remaining_influences={j for row in b[1].values() for j in row["joint_keys"]}
    # Shared spring joints may legitimately remain when just one influenced
    # garment/mesh disappears. Require that every remaining influenced joint
    # is actually used by retained geometry; never infer ownership by names.
    removed=set(joints);shared=influenced-removed
    if not meshes:status="no_isolated_mesh_response"
    elif not removed<=influenced or not shared<=remaining_influences or removed&remaining_influences:status="shared_or_ambiguous_control_response"
    elif shared:status="observed_shared_target"
    elif removed:status="observed_removed_target"
    else:status="static_export_evidence"
    return {"status":status,"joint_keys":sorted(influenced),"removed_joint_keys":joints,"shared_joint_keys":sorted(shared),"mesh_keys":meshes}

async def probe_worn_targets(targets,baseline,remove,measure,reopen,record):
    initial=export_identity(baseline);rows=[]
    for i,target in enumerate(targets):
        row={**target,"status":"unconfirmed","joint_keys":[],"mesh_keys":[]}
        if not target.get("removable"):
            row["status"]="native_removal_not_supported";rows.append(row);record(row);continue
        try:
            await remove(target)
            trial=await measure("item-"+str(i))
            row.update(removed_target_response(baseline,trial))
        finally:
            await reopen()
        restored=await measure("item-restored-"+str(i))
        if export_identity(restored)!=initial:raise RuntimeError("Native checkpoint export identity differs after reopen")
        if joint_mapping_signature(restored)!=joint_mapping_signature(baseline):
            raise RuntimeError("Native checkpoint spring settings differ after reopen")
        row["restored_export_verified"]=True
        rows.append(row);record(row)
    return rows

def geometry_candidates(domain,rows,scope=None,category=None):
    # Exact native transforms and bounded native morphs; no topology edits.
    for p in rows:
        ident=p.get("id","")
        if p.get("editable") is not True or p.get("persistent") is False or p.get("alias_of"):continue
        old=p.get("value")
        position=(domain=="accessories" and ident==f"accessories/{scope}/PartOriginLocalPosition"
                  or domain=="hair" and ident==f"hair/{scope}/guide/Position"
                  or domain=="clothing" and ident.startswith("clothing/") and ident.endswith("/position"))
        scale=(domain=="accessories" and ident==f"accessories/{scope}/PartOriginLocalScale"
               or domain=="hair" and ident==f"hair/{scope}/guide/Scale")
        morph=(domain=="accessories" and ident.startswith(f"accessories/{scope}/shape/") and ident.rsplit("/",1)[-1].isdigit()
               or domain=="clothing" and ident.startswith("clothing/") and p.get("type")=="float")
        option={"domain":domain,"id":ident,"old":copy.deepcopy(old),"property":"geometry"}
        if scope is not None:option["scope"]=scope
        if category is not None:option["category"]=category
        if (position or scale) and p.get("type")=="vector3" and isinstance(old,list) and len(old)==3 and all(number(x) for x in old):
            if position and p.get("units")!="meters":continue
            if scale and not all(0<x<=100 for x in old):continue
            for axis in range(3):
                for direction in (-1,1):
                    new=old.copy();new[axis]+=direction*(.005 if position else old[axis]*.025)
                    if scale and not all(0<x<=100 for x in new):continue
                    yield {**option,"new":new,"geometry_kind":"position" if position else "scale"}
        elif morph and p.get("type")=="float":
            lo,hi=p.get("min"),p.get("max")
            if not all(number(x) for x in (old,lo,hi)) or not lo<=old<=hi or hi<=lo:continue
            for direction in (-1,1):
                new=max(lo,min(hi,old+direction*.025*(hi-lo)))
                if not native_value_equal(old,new):yield {**option,"new":new,"geometry_kind":"morph","min":lo,"max":hi}

def candidate_key(option):
    return (option.get("domain","hair_bones"),option.get("category"),option.get("scope"),option["id"])

def expand_candidates(options):
    """Interleave native control targets before trying finer/coarser steps.
    Candidate targets are absolute values relative to the original state.
    Subsequent trials rebase the reversible old value on the retained state.
    No trial may turn an amplitude off or change topology.
    """
    buckets={}
    for o in options:
        key=candidate_key(o);bucket=buckets.setdefault(key,[])
        if o not in bucket:bucket.append(o)
    for bucket in buckets.values():
        originals=bucket.copy()
        for factor in (.25,2.5):
            for o in originals:
                old,new=o["old"],o["new"]
                if isinstance(old,bool):continue
                if isinstance(old,list):
                    v=[a+(b-a)*factor for a,b in zip(old,new)]
                    if o.get("geometry_kind")=="scale":
                        if any(not 0<b<=100 or abs(b/a-1)>.1 for a,b in zip(old,v)):continue
                    elif sum((a-b)**2 for a,b in zip(old,v))>0.01**2+1e-12:continue
                elif number(old) and number(new):
                    lo,hi=o.get("min"),o.get("max")
                    if not number(lo) or not number(hi):continue
                    v=max(lo,min(hi,old+(new-old)*factor))
                    if o.get("property")=="amplitude" and v<=0:continue
                else:continue
                if native_value_equal(old,v):continue
                proposed={**o,"new":v,"step_factor":factor}
                if any(native_value_equal(x["new"],v) for x in bucket):continue
                bucket.append(proposed)
    result=[]
    for i in range(max(map(len,buckets.values()),default=0)):
        result.extend(bucket[i] for bucket in buckets.values() if i<len(bucket))
    return result

def candidates(category,rows):
    # VRoid's documented hair bounce controls. Do not change BoneCount or
    # SpringRootRate during correction because they can change topology.
    directions={"Stiffness":(1,-1),"Gravity":(-1,1),"ColliderRadius":(1,)}
    for p in rows:
        ident=p.get("id","");prop=ident.rsplit("/",1)[-1]
        if not ident.startswith("hair_bones/") or prop not in directions:continue
        if p.get("editable") is not True or p.get("persistent") is False or p.get("alias_of"):continue
        old,lo,hi=(p.get(k) for k in ("value","min","max"))
        if not all(number(v) for v in (old,lo,hi)) or not lo<=old<=hi or hi<=lo:continue
        for direction in directions[prop]:
            new=max(lo,min(hi,old+direction*.1*(hi-lo)))
            if not equal_value(old,new):yield {"category":category,"id":ident,"old":old,"new":new,"property":prop.lower(),"min":lo,"max":hi}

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

def fault_metrics(report):
    # Compare identical joint and mesh-pair coverage, not an aggregate that
    # could hide a newly introduced collision elsewhere.
    joints={}
    for j in report["spring"]["joints"]:
        k=(j["index"],j["name"],j.get("child"))
        if k in joints:raise RuntimeError("Duplicate spring joint")
        depth=j.get("max_penetration",0)
        count=j.get("penetrating_samples",0)
        samples=j.get("collision_samples",0)
        if not number(depth) or depth<0 or type(count)!=int or type(samples)!=int or not 0<=count<=samples:
            raise RuntimeError("Invalid collider metrics")
        joints[k]=(depth,count,samples)
    pairs={}
    for p in report["mesh_intersections"]["pairs"]:
        k=(p["a"],p["b"])
        if k in pairs:raise RuntimeError("Duplicate mesh pair")
        count=p["new_intersection_samples"];samples=p["samples"]
        if type(count)!=int or type(samples)!=int or not 0<=count<=samples:
            raise RuntimeError("Invalid mesh metrics")
        pairs[k]=(count,samples,p.get("neutral"),p.get("proper_crossing_samples",0),p.get("neutral_crossing",False),p.get("baseline_containment_samples",0),p.get("neutral_containment")=="observed")
    for p in report["mesh_intersections"].get("self_intersections",[]):
        k=("self",p["index"])
        if k in pairs:raise RuntimeError("Duplicate self-intersection mesh")
        count,samples=p["new_intersection_samples"],p["samples"]
        if type(count)!=int or type(samples)!=int or not 0<=count<=samples:raise RuntimeError("Invalid self-intersection metrics")
        pairs[k]=(count,samples,p.get("neutral"),p.get("proper_crossing_samples",0),p.get("neutral_crossing",False),0,False)
    return joints,pairs

def improves(current,trial):
    a,b=fault_metrics(current),fault_metrics(trial)
    if a[0].keys()!=b[0].keys() or a[1].keys()!=b[1].keys():return False
    better=False
    for k,(depth,count,samples) in a[0].items():
        d,n,s=b[0][k]
        if s!=samples or n>count or d>depth+1e-6:return False
        better|=(n<count or d<depth-1e-6)
    for k,(count,samples,neutral,cross,neutral_cross,contained,neutral_contained) in a[1].items():
        n,s,v,c,nc,ct,nt=b[1][k]
        # Never trade a collider improvement for worsening mesh contact.
        if s!=samples or (v is True and neutral is not True) or n>count or c>cross or ct>contained or (nc and not neutral_cross) or (nt and not neutral_contained):return False
        better|=n<count or (neutral is True and v is False) or c<cross or ct<contained or (neutral_cross and not nc) or (neutral_contained and not nt)
    return better

async def cumulative_trials(initial,options,apply,measure,restore,record,max_trials=None,deadline=None):
    if quality(initial):return {"status":"not_needed","trials":0,"options":[]}
    current=initial;kept=[];attempted=0;committed=False;skipped=[]
    scheduled=options[:max_trials]
    try:
        for pos,option in enumerate(scheduled):
            if deadline is not None and time.monotonic()>=deadline:
                return {"status":"budget_exhausted","trials":attempted,"options":[],"untried":scheduled[pos:]+options[len(scheduled):],"skipped":skipped}
            if isinstance(option,dict):
                previous=next((k for k in reversed(kept) if isinstance(k,dict) and candidate_key(k)==candidate_key(option)),None)
                if previous is not None:
                    if native_value_equal(previous["new"],option["new"]):
                        skipped.append({"option":option,"reason":"already_at_candidate_value"});continue
                    # Keep the scheduled target absolute; only rebase the old
                    # value for readback, rollback and the ordered receipt.
                    option={**option,"old":copy.deepcopy(previous["new"])}
            attempted+=1;retain=False
            try:
                await apply(option)
                report=await measure(attempted)
                changed=exported_control_changes(current,report,option)
                retain=bool(changed) and motion_preserved(initial,report) and improves(current,report)
                if retain:kept.append(option)
                record({"trial":attempted,"option":option,"retained":retain,"motion_preserved":motion_preserved(initial,report),"exported_control_changes":changed,"collider":report["spring"].get("collision_status"),"mesh":report["mesh_intersections"].get("status")})
                if retain:
                    current=report
                    if quality(current):
                        committed=True
                        return {"status":"candidate_accepted","trials":attempted,"options":kept.copy(),"untried":scheduled[pos+1:]+options[len(scheduled):],"skipped":skipped}
            finally:
                if not retain:await restore(option)
        return {"status":"unresolved","trials":attempted,"options":[],"untried":options[len(scheduled):],"skipped":skipped}
    finally:
        if not committed:
            errors=[]
            for option in reversed(kept):
                try:await restore(option)
                except Exception as exc:errors.append({"option":option,"error":repr(exc)})
            if errors:
                record({"rollback_failures":errors})
                raise RuntimeError("Physics rollback incomplete; see trial report")

async def repair_native_physics(call,root,out,lab,env,version):
    root,out,lab=map(Path,(root,out,lab))
    directory=out/"stage11-physics-trials";directory.mkdir(exist_ok=False)
    receipt={"status":"incomplete","trials":[],"mapping_trials":[],"limitations":["Bounded cumulative native spring-property trials, not a full native-to-export ID map. Full runtime and cold reopen still required."]}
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
        mode="mapping" if isinstance(i,str) and i.startswith(("map-","restore-","item-")) else "physics-full"
        started=time.monotonic()
        def run():
            with (trial/"runtime.log").open("wb") as log:
                return subprocess.run([str(node),str(dest/"vrm-runtime-check.mjs"),str(path),str(report),mode],cwd=dest,env={**env,"PLAYWRIGHT_BROWSERS_PATH":str(dest/"browsers")},stdout=log,stderr=subprocess.STDOUT,timeout=1200 if mode=="physics-full" else 300,check=False)
        result=await asyncio.to_thread(run)
        data=json.loads(report.read_text(encoding="utf8"))
        receipt.setdefault("trial_timings",[]).append({"trial":i,"mode":mode,"seconds":round(time.monotonic()-started,3),"engine":data.get("timings",{})});persist()
        if data.get("sha256")!=proof["sha256"] or digest(path)!=proof["sha256"] or result.returncode not in (0,4):
            raise RuntimeError("Physics probe report identity or runtime failure")
        if result.returncode!=0 or data.get("passed") is not True:raise RuntimeError("Physics probe failed structural runtime checks")
        if data.get("mode")!=mode:raise RuntimeError("Physics probe report mode differs")
        if mode=="physics-full":verify_full_mesh_evidence(data)
        await status(call,token)
        # Preserve receipts and reports; remove only our verified probe file,
        # not the user's source or final output.
        if digest(path)!=proof["sha256"]:raise RuntimeError("Probe changed before cleanup")
        path.unlink()
        return data
    baseline=await collect(call,token)
    expected=copy.deepcopy(baseline)
    # A recovery VROID is saved before the first native edit, not after a
    # failure. A killed worker may not execute Python's finally blocks.
    async def checkpoint_save(prefix):
        name=prefix+"-"+uuid.uuid4().hex+".vroid";path=lab/"saves"/name
        if path.exists() or path.is_symlink():raise RuntimeError("Native checkpoint already exists")
        saved=payload(await call("save_as",{"expected_model":token,"filename":name}))
        if saved.get("attached_copy") is not False:raise RuntimeError("Expected dedicated checkpoint")
        proof=check_file(saved,token,path);proof.update(check_vroid(path))
        return path,proof
    recovery_path,recovery_proof=await checkpoint_save("physics-original")
    receipt["original_recovery_checkpoint"]={**recovery_proof,"path":str(recovery_path)}
    persist()
    same(baseline,await collect(call,token),"physics_original_checkpoint")
    async def read_controls(option):
        domain=option.get("domain","hair_bones")
        if domain in ("general","clothing"):return await list_domain(call,domain,token)
        if domain=="accessories":return await scoped_parameters(call,token,domain,scope=option["scope"])
        if domain=="hair":return await scoped_parameters(call,token,domain,scope=option["scope"],category=option["category"])
        return await scoped_parameters(call,token,"hair_bones",category=option["category"])
    async def write(option,key):
        rows=await read_controls(option)
        p=next((x for x in rows if x["id"]==option["id"]),None)
        if p is None or p.get("editable") is not True:raise RuntimeError("Physics native control identity lost")
        value=option[key]
        if key=="new":
            same(expected,await collect(call,token),"physics_before_trial")
            if not native_value_equal(p.get("value"),option["old"]):raise RuntimeError("Stale native physics candidate")
        if not native_value_equal(p.get("value"),value):
            args={"expected_model":token,"domain":option.get("domain","hair_bones"),"changes":[{"id":option["id"],"value":value}]}
            if args["domain"] in ("hair_bones","hair"):args["category"]=option["category"]
            if args["domain"] in ("accessories","hair"):args["scope"]=option["scope"]
            r=payload(await call("set_parameters",args))
            if r.get("model_token")!=token or r.get("ok") is not True or r.get("settled") is not True or {v.get("id") for v in r.get("applied",[])}!={option["id"]}:raise RuntimeError("Physics native write unconfirmed")
        after=await read_controls(option)
        if not any(x["id"]==option["id"] and native_value_equal(x.get("value"),value) for x in after):raise RuntimeError("Physics native readback differs")
        native_params(expected,option)[option["id"]]=value
        same(expected,await collect(call,token),"physics_after_"+key)
    accepted_options=[]
    try:
        initial=await measure(0)
        same(baseline,await collect(call,token),"physics_baseline_export")
        options=[]
        if not quality(initial):
            # General controls are few and must not be starved by the hair list.
            options.extend(general_candidates(await list_domain(call,"general",token)))
            # A pose-control overlap is not necessarily a spring fault; include
            # reversible native garment/accessory placement options as well.
            if baseline.get("clothing_positions") or baseline.get("shape",{}).get("clothing"):options.extend(geometry_candidates("clothing",await list_domain(call,"clothing",token)))
            for ident in sorted(baseline.get("accessories",{})):
                options.extend(geometry_candidates("accessories",await scoped_parameters(call,token,"accessories",scope=ident),ident))
            for scope,guide in sorted(baseline.get("hair_guides",{}).items()):
                options.extend(geometry_candidates("hair",await scoped_parameters(call,token,"hair",scope,guide["category"]),scope,guide["category"]))
            for cat in sorted({g["category"] for g in await hair_geometry(call,token)}):
                options.extend(candidates(cat,await scoped_parameters(call,token,"hair_bones",category=cat)))
        receipt["initial"]={"collider":initial["spring"].get("collision_status"),"mesh":initial["mesh_intersections"].get("status")}
        options=expand_candidates(options)
        receipt["candidate_count"]=len(options)
        receipt["candidate_policy"]={"numeric_step_factors":[1,.25,2.5],"position_limit_m":.01,"scale_relative_limit":.1,"shape_trial_fraction":.025,"motion_rotation_ratio":.5,"motion_tail_ratio":.5,"budget_seconds":900,"ordering":"round_robin_by_exact_control","revisit_retained_controls":True,"budget_scope":"Admission cutoff before each trial; an in-flight native operation and required rollback may exceed it","scope":"Provisional; never claim exhaustive optimization when budget exhausted"}
        result=await cumulative_trials(initial,options,lambda o:write(o,"new"),measure,lambda o:write(o,"old"),record,deadline=time.monotonic()+900)
        receipt["result"]=result;receipt["status"]=result["status"]
        accepted_options=result["options"].copy()
        final_expected=copy.deepcopy(baseline)
        for option in result["options"]:
            final_expected=expected_native_state(final_expected,option,"new")
        same(final_expected,await collect(call,token),"physics_final_state")
        if result["status"] in ("unresolved","budget_exhausted"):raise RuntimeError("Native physics correction "+result["status"]+"; see stage11-physics-trials/report.json")
        # Map each hair group against the final accepted native state, even when
        # the initial model required no correction. Probe values must be current.
        final_state=await collect(call,token)
        # Mapping mode intentionally omits rig, collision and motion evidence.
        # Repeat the full physics measurement before using its inventory for
        # isolated mapping probes; a mapping-only report must never pass quality.
        final_report=await measure("final-physics-baseline")
        if not quality(final_report):raise RuntimeError("Final native physics export failed repeat validation")
        if "export_inventory" in final_report:receipt["final_export_signature"]=physics_export_signature(final_report)
        persist()
        def record_mapping(row):receipt["mapping_trials"].append(copy.deepcopy(row));persist()
        # Rebase the expected state for isolated reversible mapping probes.
        expected.clear();expected.update(copy.deepcopy(final_state))
        receipt["hair_mapping"]=await map_hair_targets(final_report,list(hair_mapping_options(final_state)),
            lambda o:write(o,"new"),measure,lambda o:write(o,"old"),record_mapping)
        same(final_state,await collect(call,token),"physics_mapping_restored")
        worn=await inventory(call,token)
        targets=[{"kind":"clothing","id":g["id"],"native_type":g["type"],"removable":g.get("removable") is True}
                 for g in worn if g.get("active_leaf") is True and g["type"] in CLOTHING_TYPES]
        targets.extend({"kind":"accessory","id":k,"removable":True} for k in sorted(final_state.get("accessories",{})))
        # Upstream hairNodeId joins TransferableId/HairGroupId. Only a unique
        # root UI node whose exact ID equals the enumerated geometry scope
        # is authorized for a temporary diagnostic removal.
        roots={}
        for cat in sorted({g["category"] for g in final_state.get("hair_targets",[])}):
            r=payload(await call("list_hair_nodes",{"category":cat}))
            if r.get("model_token")!=token:raise RuntimeError("Hair node inventory model mismatch")
            roots[cat]=[n["id"] for n in r["nodes"] if n.get("parent") is None]
        for g in final_state.get("hair_targets",[]):
            targets.append({"kind":"hair_geometry","id":g["scope"],"category":g["category"],"transferable_id":g.get("transferable_id"),"removable":roots[g["category"]].count(g["scope"])==1})
        receipt["worn_targets"]=targets
        if targets:
            cp,proof=await checkpoint_save("physics-checkpoint");checkpoint=cp.name
            receipt["checkpoint"]=proof;persist()
            group_ids={g["id"] for g in worn}
            async def remove(target):
                await status(call,token)
                if target["kind"]=="clothing":
                    r=payload(await call("remove_items",{"expected_model":token,"group":target["id"]}))
                    if r.get("model_token")!=token or r.get("ok") is not True or r.get("partial") or not any(x.get("group_id")==target["id"] and x.get("removed") is True for x in r.get("outcomes",[])):
                        raise RuntimeError("Exact clothing removal not confirmed")
                    after={g["id"] for g in await inventory(call,token)}
                    if target["id"] in after or after-group_ids:raise RuntimeError("Unexpected native group changes during probe")
                elif target["kind"]=="hair_geometry":
                    r=payload(await call("edit_hair_structure",{"expected_model":token,"category":target["category"],"action":"remove","node_id":target["id"]}))
                    if r.get("model_token")!=token or r.get("settled") is not True:raise RuntimeError("Hair geometry removal unconfirmed")
                    after={g["scope"] for g in await native_hair_targets(call,token)}
                    if after!={g["scope"] for g in final_state["hair_targets"]}-{target["id"]}:
                        raise RuntimeError("Unexpected hair geometry removal")
                else:
                    r=payload(await call("edit_accessories",{"expected_model":token,"action":"remove","instance_id":target["id"]}))
                    if r.get("model_token")!=token:raise RuntimeError("Accessory removal identity differs")
                    rows=payload(await call("list_accessories",{}))
                    if rows.get("model_token")!=token or {v["id"] for v in rows["instances"]}!=set(final_state["accessories"])-{target["id"]}:
                        raise RuntimeError("Exact accessory removal not confirmed")
            async def reopen():
                nonlocal token
                if digest(cp)!=proof["sha256"]:raise RuntimeError("Native checkpoint hash differs")
                old=token
                r=payload(await call("open_character",{"expected_model":old,"filename":checkpoint,"discard_unsaved":True}))
                token=(await status(call))["model_token"]
                if token==old or r.get("model_token")!=token:raise RuntimeError("Native checkpoint reopen unconfirmed")
                same(final_state,await collect(call,token),"physics_checkpoint_restored")
                if {g["id"] for g in await inventory(call,token)}!=group_ids:raise RuntimeError("Native group identities changed on checkpoint reopen")
            def record_item(row):receipt.setdefault("worn_mapping_trials",[]).append(copy.deepcopy(row));persist()
            receipt["worn_mapping"]=await probe_worn_targets(targets,final_report,remove,measure,reopen,record_item)
            same(final_state,await collect(call,token),"physics_worn_mapping_restored")
        return receipt
    except (Exception,asyncio.CancelledError) as exc:
        receipt["error"]=repr(exc)
        if receipt["status"] not in ("unresolved","budget_exhausted"):receipt["status"]="failed"
        # A later failed mapping or repeat export invalidates the whole
        # correction transaction, not only the most recent mapping write.
        rollback_errors=[]
        for option in reversed(accepted_options):
            try:await write(option,"old")
            except Exception as error:rollback_errors.append({"option":option,"error":repr(error)})
        try:same(baseline,await collect(call,token),"physics_failed_transaction_restore")
        except Exception as error:rollback_errors.append({"error":repr(error)})
        receipt["late_failure_rollback"]={"status":"failed" if rollback_errors else "restored","errors":rollback_errors}
        if rollback_errors:
            receipt["status"]="recovery_required"
            # Do not bypass upstream uncertain/writes_blocked. If reopening
            # is unavailable, the verified original recovery file remains.
            try:
                if digest(recovery_path)!=recovery_proof["sha256"]:raise RuntimeError("Recovery checkpoint hash changed")
                old=(await status(call))["model_token"]
                opened=payload(await call("open_character",{"expected_model":old,"filename":recovery_path.name,"discard_unsaved":True}))
                token=(await status(call))["model_token"]
                if token==old or opened.get("model_token")!=token:raise RuntimeError("Recovery checkpoint reopen unconfirmed")
                same(baseline,await collect(call,token),"physics_original_reopened")
                receipt["checkpoint_recovery"]={"status":"restored","filename":recovery_path.name}
                receipt["status"]="failed_restored"
            except Exception as error:
                receipt["checkpoint_recovery"]={"status":"manual_recovery_required","filename":recovery_path.name,"error":repr(error)}
        raise
    finally:persist()
