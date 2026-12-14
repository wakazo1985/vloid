"""Stage 12: native expression, skeleton, spring-settings and reopen checks.
A same-process reload is not a cold-start or external VRM engine test.
"""
import json,math,shutil,uuid
from pathlib import Path
from face_body_fit import payload,list_domain,equal_value,number,save_json,candidates
from hair_fit import checked
from outfit_fit import scoped_parameters,unique_rows
from assembly import status,inventory,type_counts,hair_geometry
from review_fit import snapshot,assert_snapshot,capture,manifest,write
from native_output import digest,check_file,check_vroid
from texture_fit import verified_file,read_rgba

def same(a,b,path="state"):
    if isinstance(a,dict):
        if not isinstance(b,dict) or a.keys()!=b.keys():raise RuntimeError("Identity mismatch: "+path)
        for k in a:same(a[k],b[k],path+"/"+str(k))
    elif isinstance(a,list):
        if not isinstance(b,list) or len(a)!=len(b):raise RuntimeError("Length mismatch: "+path)
        for i,(x,y) in enumerate(zip(a,b)):same(x,y,path+"/"+str(i))
    elif number(a):
        if not equal_value(a,b):raise RuntimeError("Numeric mismatch: "+path)
    elif type(a)!=type(b) or a!=b:raise RuntimeError("Value mismatch: "+path)

def param_values(rows,domain):
    result={}
    for p in rows:
        if p.get("persistent") is False or p.get("value") is None:continue
        if p.get("type") not in ("float","int","bool","color","vector3","quaternion","enum"):continue
        k=p["id"]
        if k in result:raise RuntimeError("Duplicate "+domain+" parameter")
        result[k]=p["value"]
        if p.get("type") in ("float","int") and number(p.get("min")) and number(p.get("max")):
            if not number(p["value"]) or not p["min"]-1e-5<=p["value"]<=p["max"]+1e-5:
                raise RuntimeError("Native parameter outside declared range: "+k)
    return result

CLOTHING_TYPES={"TransferableGroupType.N00.Level1."+x for x in ("Tops","Bottoms","Onepiece","Shoes","Socks","InnerTop","InnerBottom","ClothingSet","AccessoryArm","AccessoryNeck")}

async def native_hair_targets(call,token):
    r=checked(await call("list_hair_groups",{"expected_model":token}),token)
    result=[]
    for g in r["groups"]:
        scope,category,owner=g.get("scope"),g.get("category"),g.get("owner")
        if not isinstance(scope,str) or not scope or not isinstance(category,str) or not isinstance(owner,dict) or not owner.get("id"):
            raise RuntimeError("Native hair geometry identity missing")
        result.append({k:g[k] for k in ("scope","category","type","transferable_id","group_id","strand_count") if k in g}|{"owner_id":owner["id"]})
    if len({g["scope"] for g in result})!=len(result):raise RuntimeError("Duplicate native hair geometry scope")
    return sorted(result,key=lambda g:g["scope"])

async def hair_guide_controls(call,token,targets):
    result={}
    for cat in sorted({g["category"] for g in targets}):
        nodes=checked(await call("list_hair_nodes",{"category":cat}),token)["nodes"]
        roots=[n["id"] for n in nodes if n.get("parent") is None]
        for g in targets:
            if g["category"]!=cat or roots.count(g["scope"])!=1:continue
            scope=g["scope"]
            rows=await scoped_parameters(call,token,"hair",scope,cat)
            prefix="hair/"+scope+"/guide/"
            exact=[p for p in rows if (p.get("id")==prefix+"Position" and p.get("units")=="meters" or p.get("id")==prefix+"Scale") and p.get("type")=="vector3" and p.get("editable") is True and p.get("persistent") is not False]
            if exact:result[scope]={"category":cat,"parameters":param_values(exact,"hair_guide")}
    return result

async def collect(call,token):
    exp=checked(await call("list_expressions",{}),token)["expressions"]
    ids=unique_rows(exp,"id")
    if not ids or len(ids)!=len(exp):raise RuntimeError("Missing or ambiguous expressions")
    expressions={}
    for k in sorted(ids):
        vals=param_values(await scoped_parameters(call,token,"expressions",k),"expressions")
        if not vals:raise RuntimeError("No expression definition: "+k)
        expressions[k]=vals
    hair=await hair_geometry(call,token)
    bones={}
    for cat in sorted({g["category"] for g in hair}):
        r=checked(await call("list_hair_bone_groups",{"category":cat}),token)
        groups=unique_rows(r["groups"],"id")
        if len(groups)!=len(r["groups"]):raise RuntimeError("Ambiguous hair bone group")
        rows=await scoped_parameters(call,token,"hair_bones",category=cat)
        params=param_values(rows,"hair_bones")
        for gid in groups:
            required={f"hair_bones/{gid}/{k}" for k in ("BoneCount","SpringRootRate","Stiffness","Gravity","ColliderRadius")}
            if not required<=params.keys():raise RuntimeError("Incomplete hair physics properties")
        bones[cat]={"groups":sorted(groups),"parameters":params}
    accessories=checked(await call("list_accessories",{}),token)["instances"]
    acc=unique_rows(accessories,"id")
    if len(acc)!=len(accessories):raise RuntimeError("Ambiguous accessory")
    accvals={k:param_values(await scoped_parameters(call,token,"accessories",k),"accessories") for k in sorted(acc)}
    groups=await inventory(call,token)
    worn=[{"id":g["id"],"type":g["type"],"removable":g.get("removable") is True} for g in groups if g.get("active_leaf") is True and g["type"] in CLOTHING_TYPES]
    targets=await native_hair_targets(call,token)
    return {"shape":await snapshot(call,token),"group_counts":type_counts(groups),
            "hair_targets":targets,"hair_guides":await hair_guide_controls(call,token,targets),"worn_clothing":sorted(worn,key=lambda g:g["id"]),
            "hair":hair,"expressions":expressions,"hair_physics":bones,"accessories":accvals,
            "general":param_values(await list_domain(call,"general",token),"general"),
            "clothing_positions":param_values([p for p in await list_domain(call,"clothing",token) if p.get("id","").endswith("/position") and p.get("type")=="vector3"],"clothing_positions")}

async def body_reference(call,token,out,lab,tag):
    r=checked(await call("capture_body_reference",{"expected_model":token,"label":tag}),token)
    if r.get("captured") is not True or r.get("schema")!="vroid-body-reference-v1":raise RuntimeError("Native rig capture missing")
    p=verified_file(r,Path(lab)/"saves")
    data=json.loads(p.read_text(encoding="utf8"))
    if data.get("model_token")!=token or data.get("schema")!=r["schema"]:raise RuntimeError("Rig capture identity differs")
    shutil.copyfile(p,Path(out)/f"stage12-rig-{tag}.json")
    # Upstream validates matrices, triangles, influences and node tree. Keep
    # full geometry/weights for reload comparison; omit only runtime identity.
    return {k:data[k] for k in ("height_cm","nodes","meshes")}

async def expression_image(call,token,out,lab,tag):
    r=manifest(await call("capture_review",{"expected_model":token,"views":["front"],"size":512,"label":tag,"include_images":False}))
    if r.get("model_token")!=token or r.get("views")!=["front"] or r.get("size")!=512:raise RuntimeError("Expression capture identity differs")
    p=verified_file(r["images"]["front"],Path(lab)/"reviews")
    dest=Path(out)/f"stage12-{tag}.png";shutil.copyfile(p,dest)
    return dest

def image_difference(a,b):
    from PIL import ImageChops,ImageStat
    a=read_rgba(a).convert("RGB");b=read_rgba(b).convert("RGB")
    if a.size!=b.size:raise RuntimeError("Review image dimensions differ")
    return sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/(3*255)

async def expression_review(call,token,out,lab,ids):
    # No saved expression weight is altered by preview_expression.
    checked(await call("preview_expression",{"expected_model":token,"expression":None}),token)
    base=await expression_image(call,token,out,lab,"neutral")
    repeat=await expression_image(call,token,out,lab,"neutral-repeat")
    noise=image_difference(base,repeat)
    results=[]
    for i,k in enumerate(ids):
        await status(call,token)
        try:
            checked(await call("preview_expression",{"expected_model":token,"expression":k}),token)
            p=await expression_image(call,token,out,lab,f"expression-{i:02d}")
            diff=image_difference(base,p)
            results.append({"id":k,"image":p.name,"pixel_difference":diff,"visible_difference_observed":diff>max(.001,2*noise)})
        finally:
            checked(await call("preview_expression",{"expected_model":token,"expression":None}),token)
    restored=await expression_image(call,token,out,lab,"neutral-restored")
    if image_difference(base,restored)>max(.004,3*noise):raise RuntimeError("Neutral expression render not restored")
    # Native IDs are implementation-specific. Only exact recognized IDs are
    # correlated with VRM presets; never infer a label from its array index.
    aliases={"a":"aa","i":"ih","u":"ou","e":"ee","o":"oh","aa":"aa","ih":"ih","ou":"ou","ee":"ee","oh":"oh",
             "blink":"blink","blink_l":"blinkLeft","blink_r":"blinkRight","blinkleft":"blinkLeft","blinkright":"blinkRight",
             "joy":"happy","happy":"happy","angry":"angry","sorrow":"sad","sad":"sad","fun":"relaxed","relaxed":"relaxed","surprised":"surprised"}
    mapped=[{**r,"preset":aliases[r["id"].casefold()]} for r in results if r["id"].casefold() in aliases]
    missing_visible=[r["id"] for r in mapped if not r["visible_difference_observed"]]
    return {"neutral_repeat_difference":noise,"expressions":results,"all_visible_changes_observed":all(r["visible_difference_observed"] for r in results),
            "recognized_native_previews":mapped,"unrecognized_native_ids":[r["id"] for r in results if r["id"].casefold() not in aliases],
            "recognized_preview_failures":missing_visible,"status":"failed" if missing_visible else "observed" if mapped else "unmapped"}

async def verify_reopen(call,out,lab,export_report):
    out=Path(out);lab=Path(lab)
    report={"status":"incomplete","limitations":["Same-process VROID reopen, not cold-start. Hair physics settings and VRM spring structure are not physical simulation proof. Pixel difference is not semantic expression correctness."]}
    def persist():save_json(out/"stage12-validation.json",report)
    persist()
    try:
        if export_report.get("status")!="native_pair_verified":raise RuntimeError("Stage 11 output required")
        token=(await status(call))["model_token"]
        if export_report.get("model_token")!=token:raise RuntimeError("Export model mismatch")
        receipt=export_report["save_receipt"];path=lab/"saves"/(out.name+".vroid")
        original=check_file(receipt,token,path)
        if digest(out/path.name)!=original["sha256"]:raise RuntimeError("Published VROID differs")
        from cold_validation import raster_snapshot,compare_rasters
        before=await collect(call,token)
        raster_before=await raster_snapshot(call,token,lab)
        save_json(out/"stage12-raster-before.json",raster_before)
        rig_before=await body_reference(call,token,out,lab,"before")
        report["before"]=before;persist()
        report["expression_preview"]=await expression_review(call,token,out,lab,sorted(before["expressions"]));persist()
        if report["expression_preview"]["recognized_preview_failures"]:
            raise RuntimeError("Native facial preview did not visibly deform: "+str(report["expression_preview"]["recognized_preview_failures"]))
        same(before,await collect(call,token))
        baseline,files=await capture(call,token,lab,out,"before-reopen")
        # Only a verified saved file in the dedicated copy may be reopened.
        opened=payload(await call("open_character",{"expected_model":token,"filename":path.name,"discard_unsaved":True}))
        new=(await status(call))["model_token"]
        if new==token or opened.get("model_token")!=new:raise RuntimeError("Native reopen not confirmed")
        report["reopen_token_changed"]=True
        after=await collect(call,new)
        same(before,after)
        raster_after=await raster_snapshot(call,new,lab)
        report["raster_id_remapping"]=compare_rasters(raster_before,raster_after)
        save_json(out/"stage12-raster-after.json",raster_after)
        report["raster_readback_verified"]=True
        rig_after=await body_reference(call,new,out,lab,"after")
        same(rig_before,rig_after,"body_reference")
        _,after_files=await capture(call,new,lab,out,"after-reopen")
        report["reopen_image_differences"]={k:image_difference(files[k],after_files[k]) for k in files}
        # Prove at least one real editable native slider can be changed and restored.
        rows=candidates("face",await list_domain(call,"face",new))
        if not rows:raise RuntimeError("Reopened model has no editable face sliders")
        k,p=next(iter(rows.items()));old=p["value"]
        step=.02*(p["max"]-p["min"]);v=old+step if old+step<=p["max"] else old-step
        if not p["min"]<=v<=p["max"] or equal_value(v,old):raise RuntimeError("No bounded reedit probe")
        snap=await snapshot(call,new)
        await write(call,new,"face",[{"id":k,"value":v}])
        assert_snapshot(snap,await snapshot(call,new),"face",[{"id":k,"value":v}])
        await write(call,new,"face",[{"id":k,"value":old}])
        assert_snapshot(snap,await snapshot(call,new))
        same(before,await collect(call,new))
        report["reedit"]={"id":k,"original":old,"trial":v,"restored":True}
        # Probe a second persistent domain when an editable slider exists.
        report["additional_reedit"]=[]
        for domain in ("body","clothing"):
            rows=candidates(domain,await list_domain(call,domain,new)) if domain=="body" else {
                p["id"]:p for p in await list_domain(call,domain,new)
                if p.get("type")=="float" and p.get("editable") is True and all(number(p.get(k)) for k in ("min","max","value")) and p["min"]<p["max"] and not p.get("alias_of")}
            if not rows:continue
            k,p=next(iter(rows.items()));old=p["value"]
            step=.02*(p["max"]-p["min"]);v=old+step if old+step<=p["max"] else old-step
            if not p["min"]<=v<=p["max"] or equal_value(v,old):continue
            snap=await snapshot(call,new)
            await write(call,new,domain,[{"id":k,"value":v}])
            assert_snapshot(snap,await snapshot(call,new),domain,[{"id":k,"value":v}])
            await write(call,new,domain,[{"id":k,"value":old}])
            assert_snapshot(snap,await snapshot(call,new))
            report["additional_reedit"].append({"domain":domain,"id":k,"restored":True})
        same(before,await collect(call,new))
        same(raster_after,await raster_snapshot(call,new,lab),"raster_reedit")
        # Save a separate probe, never overwrite the delivered VROID.
        name="reedit-check-"+uuid.uuid4().hex+".vroid"
        saved=payload(await call("save_as",{"expected_model":new,"filename":name}))
        probe=lab/"saves"/name
        report["reedit_save"]=check_file(saved,new,probe);report["reedit_save"].update(check_vroid(probe))
        if digest(path)!=original["sha256"] or digest(out/path.name)!=original["sha256"]:raise RuntimeError("Original VROID changed during reedit")
        report.update(status="native_reopen_and_reedit_verified",rig_readback_verified=True,physics_settings_verified=True,
                      dynamic_physics_verified=False,cold_reopen_verified=False)
        return report
    except Exception as e:
        report.update(status="failed",error=repr(e));raise
    finally:persist()
