"""Stage 10 semantic appearance trial edits. Unmeasurable targets are skipped."""
import asyncio
from pathlib import Path
from face_body_fit import list_domain,number,equal_value,payload,save_json,request_image_json,PLAN_SCHEMA
from assembly import status,inventory,type_counts,hair_geometry
from hair_fit import checked,schema,STR,NUM
from outfit_fit import scoped_parameters
from review_fit import capture,snapshot,assert_snapshot,decision,write,proposer as shape_proposer
from review_regions import usable_scores

PLAN=schema({"id":STR,"value":{"anyOf":[NUM,{"type":"array","items":NUM,"minItems":3,"maxItems":4}]},"note":STR})

async def catalog(call,token,target):
    if target=="clothes_shape":
        rows=await list_domain(call,"clothing",token)
        return {p["id"]:{"row":p,"domain":"clothing","scope":None,"category":None} for p in rows if p.get("editable") is True and p.get("type")=="float" and all(number(p.get(k)) for k in ("min","max","value")) and p["min"]<p["max"]}
    if target=="hair_color":
        rows=await list_domain(call,"colors",token)
        # Global hair control is used only when the current value and every
        # affected color can be restored without losing a mixed binding.
        index={p["id"]:p for p in rows}
        p=index.get("colors/Hair/All")
        if p and p.get("editable") is True and not p.get("mixed") and not p.get("alias_of") and isinstance(p.get("value"),list) and len(p["value"])==4:
            affected=set(p.get("affected_parameter_ids",[]))|{p["id"]}
            if all(k in index and equal_value(index[k].get("value"),p["value"]) for k in affected):
                return {p["id"]:{"row":p,"domain":"colors","scope":None,"category":None,"affected":sorted(affected)}}
        return {}
    if target=="hair_shape":
        inv=checked(await call("list_hair_groups",{"expected_model":token}),token)["groups"]
        result={}
        for cat in sorted({g["category"] for g in inv}):
            nodes=checked(await call("list_hair_nodes",{"category":cat}),token)["nodes"]
            for n in nodes:
                if n.get("parent") or n.get("kind") not in ("BrushHairGroupNodeViewModel","ProceduralHairGroupNodeViewModel"):continue
                scope=n["id"]
                for p in await scoped_parameters(call,token,"hair",scope,cat):
                    v=p.get("value")
                    if p.get("editable") is True and p.get("type")=="vector3" and p["id"]=="hair/"+scope+"/guide/Scale" and isinstance(v,list) and len(v)==3 and all(number(x) and x>0 for x in v):
                        result[p["id"]]={"row":p,"domain":"hair","scope":scope,"category":cat}
        return result
    return {}

def validate(plan,rows):
    if not isinstance(plan,dict) or set(plan)!={"id","value","note"} or not isinstance(plan["id"],str) or not isinstance(plan["note"],str):raise ValueError("Invalid appearance trial")
    k=plan["id"]
    if not k:return None
    if k not in rows:raise ValueError("Unknown appearance control")
    entry=rows[k];p=entry["row"];v=plan["value"];old=p["value"]
    if entry["domain"]=="clothing":
        if not number(v) or not p["min"]<=v<=p["max"] or abs(v-old)>.1*(p["max"]-p["min"])+1e-9:raise ValueError("Clothing trial exceeds bounds")
    elif entry["domain"]=="hair":
        if not isinstance(v,list) or len(v)!=3 or not all(number(x) and .9<=x/o<=1.1 for x,o in zip(v,old)):raise ValueError("Hair scale trial exceeds 10 percent")
    else:
        if not isinstance(v,list) or len(v)!=4 or not all(number(x) and 0<=x<=1 for x in v) or v[3]!=old[3] or any(abs(x-y)>.1+1e-9 for x,y in zip(v,old)):raise ValueError("Color trial exceeds bounds or alpha changed")
    if equal_value(v,old):return None
    return entry,{"id":k,"value":v},{"id":k,"value":old}

async def set_one(call,token,entry,change):
    args={"expected_model":token,"domain":entry["domain"],"changes":[change]}
    if entry["scope"] is not None:args.update(scope=entry["scope"],category=entry["category"])
    r=checked(await call("set_parameters",args),token)
    if r.get("ok") is not True or r.get("settled") is not True or {x.get("id") for x in r.get("applied",[])}!={change["id"]}:raise RuntimeError("Appearance change not confirmed")
    if entry["domain"]=="hair":rows=await scoped_parameters(call,token,"hair",entry["scope"],entry["category"])
    else:rows=await list_domain(call,entry["domain"],token)
    values={p["id"]:p.get("value") for p in rows}
    ids=entry.get("affected",[change["id"]])
    if any(not equal_value(values.get(k),change["value"]) for k in ids):raise RuntimeError("Appearance readback differs")
    return r

def proposer(host,model,reference):
    def run(target,rows,review,errors):
        from PIL import Image,ImageOps,ImageDraw
        sheet=Image.new("RGB",(1024,544),"#ddd")
        for i,p in enumerate((reference,review)):
            with Image.open(p) as im:
                im=ImageOps.contain(im.convert("RGB"),(512,512));sheet.paste(im,(i*512+(512-im.width)//2,24))
        ImageDraw.Draw(sheet).text((8,6),"REFERENCE / NATIVE",fill="black")
        path=Path(review).with_name(Path(review).stem+"-appearance.png");sheet.save(path)
        return request_image_json(host,model,path,PLAN,"Choose one exact current control to reduce "+target+" discrepancy. Clothing slider change <=10% of full range. Hair guide scale <=10% per axis relative to current scale. RGBA color change <=0.1 per channel, keep alpha. Return empty id if uncertain; the measured score is only a proxy and pose must be comparable. Do not infer hidden details.",{"controls":list(rows.values()),"errors":errors})
    return run

async def refine(call,propose,detect,reference,out,lab,rounds=2):
    out=Path(out);report={"status":"incomplete","trials":[],"limitations":["Visible semantic masks and median Lab proxy, not exact texture/pattern or accessory correspondence. Photo-trained segmentation may fail on stylized avatars. No collision proof."]}
    def persist():save_json(out/"stage10-appearance.json",report)
    persist()
    try:
        token=(await status(call))["model_token"];mode=reference["mode"]
        source=await asyncio.to_thread(detect,out/"input.png",mode)
        groups=type_counts(await inventory(call,token))
        base,files=await capture(call,token,lab,out,"appearance-baseline")
        first=usable_scores(source,await asyncio.to_thread(detect,files["full_front"],mode))
        repeat,files=await capture(call,token,lab,out,"appearance-repeat",base["capture_id"])
        errors=usable_scores(source,await asyncio.to_thread(detect,files["full_front"],mode))
        # Require both baseline captures to yield the same observable metrics.
        errors={k:v if first[k] is not None else None for k,v in errors.items()}
        noise={k:abs(first[k]-v) if v is not None else 0 for k,v in errors.items()}
        report.update(initial_errors=errors.copy(),repeat_noise=noise,model_token=token)
        if type(rounds)!=int or not 1<=rounds<=2:raise ValueError("Invalid appearance rounds")
        stopped=set();accepted=0
        for i in range(rounds):
            for target in ("hair_shape","clothes_shape","hair_color"):
                if target in stopped:continue
                tag=f"appearance-{target}-{i+1}"
                trial={"target":target,"round":i+1,"before":errors.copy()};report["trials"].append(trial)
                if errors[target] is None:
                    trial.update(status="skipped",reason="Incompatible pose or unavailable region");stopped.add(target);persist();continue
                await status(call,token)
                rows=await catalog(call,token,target)
                if not rows:
                    trial.update(status="skipped",reason="No safely reversible native control");stopped.add(target);persist();continue
                plan=await asyncio.to_thread(propose,target,rows,files["full_front"],errors.copy());trial["plan"]=plan
                validated=validate(plan,rows)
                if validated is None:
                    trial.update(status="skipped",reason="No proposed change");stopped.add(target);persist();continue
                entry,change,inverse=validated
                before=await snapshot(call,token);hair_before=await hair_geometry(call,token)
                trial["write"]=await set_one(call,token,entry,change);persist()
                domain=entry["domain"]
                expected=[{"id":k,"value":change["value"]} for k in entry.get("affected",[change["id"]]) if k in before.get(domain,{})]
                assert_snapshot(before,await snapshot(call,token),domain if domain!="hair" else None,expected)
                _,newfiles=await capture(call,token,lab,out,tag+"-trial",base["capture_id"])
                new=usable_scores(source,await asyncio.to_thread(detect,newfiles["full_front"],mode))
                # Never promote previously unmeasured metrics to verified.
                new={k:v if errors[k] is not None else None for k,v in new.items()}
                trial["after"]=new
                if decision(errors,new,target,noise):
                    errors=new;files=newfiles;accepted+=1;trial["status"]="accepted"
                else:
                    trial["restore"]=await set_one(call,token,entry,inverse)
                    assert_snapshot(before,await snapshot(call,token))
                    _,files=await capture(call,token,lab,out,tag+"-restored",base["capture_id"])
                    restored=usable_scores(source,await asyncio.to_thread(detect,files["full_front"],mode))
                    if any(v is not None and (restored[k] is None or abs(restored[k]-v)>max(.004,3*noise[k])) for k,v in errors.items()):raise RuntimeError("Appearance rollback render differs")
                    trial["status"]="rejected_restored";stopped.add(target)
                await status(call,token)
                if type_counts(await inventory(call,token))!=groups:raise RuntimeError("Appearance trial changed assembled group counts")
                hair_after=await hair_geometry(call,token)
                if (domain!="hair" or trial["status"]=="rejected_restored") and hair_before!=hair_after:raise RuntimeError("Appearance trial changed hair statistics")
                if domain=="hair" and sorted((r["category"],r["strand_count"]) for r in hair_before)!=sorted((r["category"],r["strand_count"]) for r in hair_after):raise RuntimeError("Hair trial changed strand inventory")
                persist()
        report.update(status="appearance_reviewed",accepted_trials=accepted,final_errors=errors,measurable=[k for k,v in errors.items() if v is not None])
        return report
    except Exception as e:
        report.update(status="failed",error=repr(e));raise
    finally:persist()
