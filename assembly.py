"""Stage 09: deterministic assembly of the existing native editing stages."""
import json
from pathlib import Path
from face_body_fit import payload,list_domain,equal_value,save_json

STAGES=(("face","native_values_verified","unchanged"),
        ("hair","native_hair_values_verified"),
        ("outfit","native_outfit_values_verified"),
        ("texture","native_uv_values_verified","unchanged"),
        ("texture_detail","native_uv_values_verified","unchanged"))

async def status(call,token=None):
    r=payload(await call("get_status",{}))
    if r.get("mode")!="copy" or r.get("connected") is not True or r.get("writes_blocked") is not False or not isinstance(r.get("model_token"),str) or not r["model_token"]:
        raise RuntimeError("Dedicated ready native model required")
    if token is not None and r["model_token"]!=token:
        raise RuntimeError("Assembly model identity changed")
    return r

async def inventory(call,token):
    r=payload(await call("list_groups",{"expected_model":token}))
    if r.get("model_token")!=token or r.get("membership_complete") is not True or not isinstance(r.get("groups"),list):
        raise RuntimeError("Incomplete assembly group inventory")
    groups=[g for g in r["groups"] if g.get("active") is True]
    ids=[g.get("id") for g in groups]
    if any(not isinstance(g.get("type"),str) or not g["type"] for g in groups) or any(not isinstance(i,str) or not i for i in ids) or len(set(ids))!=len(ids):
        raise RuntimeError("Ambiguous active group identity")
    return groups

async def shape_values(call,token):
    result={}
    for domain in ("face","body"):
        rows=await list_domain(call,domain,token)
        items=[p for p in rows if p.get("type")=="float" and p.get("editable") is True]
        if not items or len({p["id"] for p in items})!=len(items):
            raise RuntimeError("Incomplete native shape parameters")
        result[domain]={p["id"]:p["value"] for p in items}
    return result

def assert_shape(before,after):
    for domain in ("face","body"):
        if before[domain].keys()!=after[domain].keys():
            raise RuntimeError("Assembly changed native "+domain+" parameter identities")
        if any(not equal_value(v,after[domain][k]) for k,v in before[domain].items()):
            raise RuntimeError("Assembly changed native "+domain+" values")

async def hair_geometry(call,token):
    r=payload(await call("list_hair_groups",{"expected_model":token}))
    if r.get("model_token")!=token or not isinstance(r.get("groups"),list):
        raise RuntimeError("Incomplete hair geometry")
    # Texture conversion may change resource IDs. Compare category and native
    # geometry statistics rather than claiming exact mesh equivalence.
    rows=[]
    for g in r["groups"]:
        if not isinstance(g.get("category"),str) or type(g.get("strand_count"))!=int or g["strand_count"]<0:
            raise RuntimeError("Hair statistics missing")
        rows.append({k:g[k] for k in ("category","type","strand_count","control_point_polyline_length","configured") if k in g})
    return sorted(rows,key=lambda x:json.dumps(x,sort_keys=True))

def type_counts(groups):
    from collections import Counter
    return dict(Counter(g["type"] for g in groups))

async def assemble(call,stages,out,on_verified=None):
    out=Path(out)
    report={"status":"incomplete","stages":[],"limitations":["Native group and shape readback, not visual likeness, collision or save/reopen proof. Hair statistics are not exact mesh equivalence."]}
    def persist():save_json(out/"stage09-assembly.json",report)
    persist()
    try:
        initial=await status(call);token=initial["model_token"];report["model_token"]=token
        async def bound(name,args):
            if "expected_model" in args and args["expected_model"]!=token:
                raise RuntimeError("Foreign native model token")
            r=await call(name,args)
            if isinstance(r,dict) and "model_token" in r and r["model_token"]!=token:
                raise RuntimeError("Foreign native response")
            return r
        base=await inventory(bound,token)
        save_json(out/"stage09-initial-groups.json",base)
        shape=None;hair=None;outfit=None
        for spec in STAGES:
            name,*accepted=spec
            await status(bound,token)
            entry={"stage":name,"status":"running"};report["stages"].append(entry);persist()
            receipt=await stages[name](bound)
            if not isinstance(receipt,dict) or receipt.get("status") not in accepted:
                raise RuntimeError("Assembly stage did not complete: "+name)
            if receipt.get("model_token",token)!=token:
                raise RuntimeError("Foreign stage receipt")
            await status(bound,token)
            groups=await inventory(bound,token)
            current_shape=await shape_values(bound,token)
            if shape is None:shape=current_shape
            else:assert_shape(shape,current_shape)
            if name=="hair":hair=await hair_geometry(bound,token)
            elif hair is not None and hair!=await hair_geometry(bound,token):
                raise RuntimeError("Later assembly stage changed hair geometry statistics")
            counts=type_counts(groups)
            if name=="outfit":outfit=counts
            elif outfit is not None and counts!=outfit:
                raise RuntimeError("Texture stage changed active group type counts")
            save_json(out/("stage09-"+name+"-groups.json"),groups)
            save_json(out/("stage09-"+name+"-shape.json"),current_shape)
            entry.update(status="verified",receipt_status=receipt["status"],group_types=counts)
            persist()
            if on_verified is not None:on_verified(name)
        report.update(status="assembly_readback_verified",active_group_count=len(groups),
                      group_types=type_counts(groups),hair_groups=hair,
                      shape_parameter_counts={k:len(v) for k,v in shape.items()})
        return report
    except Exception as exc:
        report.update(status="failed",error=repr(exc));raise
    finally:persist()
