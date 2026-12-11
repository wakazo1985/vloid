"""Cold reload and exact readable raster preservation checks."""
import hashlib,json
from pathlib import Path
from face_body_fit import payload,save_json
from hair_fit import checked
from assembly import status
from native_validation import collect,body_reference,same
from native_output import digest
from texture_fit import verified_file,read_rgba
from review_fit import capture
from process_identity import native_identity,assert_exited

def native_pid(state):
    pid=state.get("pid")
    if type(pid)!=int or pid<=0:raise RuntimeError("Native process PID unavailable")
    return pid

def layer_state(row):
    return {k:row.get(k) for k in ("layer_id","Name","Opacity","Visibility","CompositionMode","AlphaLocked")}

def metadata_digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()

def layer_digest(row):return metadata_digest(layer_state(row))
def stack_digest(rows):return metadata_digest([layer_state(row) for row in rows])

async def raster_snapshot(call,token,lab):
    r=checked(await call("list_texture_regions",{"expected_model":token}),token)
    result={}
    for reg in r["regions"]:
        rid=reg["region_id"]
        if rid in result:raise RuntimeError("Duplicate texture region")
        data=checked(await call("list_texture_layers",{"expected_model":token,"region_id":rid}),token)
        if data.get("region_id")!=rid:raise RuntimeError("Texture region mismatch")
        rows={p["layer_id"]:p for p in data["layers"]}
        if len(rows)!=len(data["layers"]):raise RuntimeError("Duplicate layer identity")
        images={}
        seen=set()
        for p in rows.values():
            if p.get("state_sha256")!=layer_digest(p):raise RuntimeError("Layer metadata digest mismatch")
        for image in data["images"]:
            layers=[]
            if image.get("order")!="bottom_to_top":raise RuntimeError("Native layer order not confirmed")
            if image["image_id"]!=json.dumps(image["image"],separators=(",",":"),ensure_ascii=False):raise RuntimeError("Native image identity mismatch")
            if any(lid not in rows for lid in image["layer_ids"]):raise RuntimeError("Unknown image layer")
            if image.get("stack_sha256")!=stack_digest([rows[lid] for lid in image["layer_ids"]]):raise RuntimeError("Native layer stack digest mismatch")
            for lid in image["layer_ids"]:
                if lid in seen or lid not in rows:raise RuntimeError("Ambiguous layer membership")
                seen.add(lid)
                p=rows[lid]
                receipt=checked(await call("export_texture_layer",{"expected_model":token,"region_id":rid,"layer_id":lid}),token)
                if receipt.get("region_id")!=rid or layer_state(receipt["layer"])!=layer_state(p) or receipt["layer"].get("image")!=image["image"] or p.get("image")!=image["image"]:raise RuntimeError("Native exported layer identity mismatch")
                native=verified_file(receipt,Path(lab)/"reviews")
                if type(receipt.get("bytes"))!=int or receipt["bytes"]!=native.stat().st_size:raise RuntimeError("Native layer export length mismatch")
                im=read_rgba(native)
                layers.append({"id":lid,"state":{k:p.get(k) for k in ("Name","Opacity","Visibility","CompositionMode","AlphaLocked")},"size":list(im.size),"rgba_sha256":hashlib.sha256(im.tobytes()).hexdigest()})
            key=image["image_id"]
            if key in images:raise RuntimeError("Duplicate editable image")
            images[key]=layers
        if seen!=set(rows):raise RuntimeError("Unmapped raster layer")
        result[rid]={"part":reg["part"],"native_type":reg["native_type"],"bindings":reg.get("image_bindings",[]),"images":images}
    return result

def compare_rasters(before,after):
    """Re-enumerate saved resource IDs; never remap by appearance alone.
    Only unique native slots with the same ordered metadata and exact pixels
    may be matched. Unbound or ambiguous changed identifiers fail closed.
    """
    changes=[]
    def pair(a,b,match,where):
        if len(a)!=len(b):raise RuntimeError("Raster count mismatch: "+where)
        result=[];remaining=set(b)
        for k in a:
            if k in remaining:
                result.append((k,k));remaining.remove(k)
        for k in a:
            if k in b:continue
            choices=[j for j in remaining if match(k,a[k],j,b[j])]
            if len(choices)!=1:raise RuntimeError("Ambiguous raster identity: "+where+"/"+k)
            j=choices[0];remaining.remove(j);result.append((k,j))
            changes.append({"scope":where,"before":k,"after":j})
        if remaining:raise RuntimeError("Unmatched raster identities")
        return result
    def binding_key(region):
        rows=region.get("bindings",[])
        return sorted(json.dumps(x,sort_keys=True,ensure_ascii=False) for x in rows)
    def region_match(k,a,j,b):
        return bool(binding_key(a)) and (a["native_type"],a["part"],binding_key(a))==(b["native_type"],b["part"],binding_key(b))
    for rid,new_rid in pair(before,after,region_match,"region"):
        a,b=before[rid],after[new_rid]
        same(a["native_type"],b["native_type"],"native_type");same(a["part"],b["part"],"part")
        same(binding_key(a),binding_key(b),"image_bindings")
        def image_match(k,x,j,y):
            old,new=json.loads(k),json.loads(j)
            native=old.get("image_id")
            if not native or native!=new.get("image_id"):return False
            # Native EditableElements binding must identify this image exactly.
            bindings=[r for r in a.get("bindings",[]) if r.get("image_id")==native and r.get("native_key")]
            return len(bindings)==1
        for key,new_key in pair(a["images"],b["images"],image_match,"image/"+rid):
            x,y=a["images"][key],b["images"][new_key]
            if len(x)!=len(y):raise RuntimeError("Raster stack length mismatch")
            for i,(p,q) in enumerate(zip(x,y)):
                same({k:v for k,v in p.items() if k!="id"},{k:v for k,v in q.items() if k!="id"},"raster/"+rid+"/"+str(i))
                if p["id"]!=q["id"]:
                    # A node ID may change, but the exact image and stack position,
                    # layer metadata and pixels must all be preserved.
                    if any(r["id"]==p["id"] for r in y) or any(r["id"]==q["id"] for r in x):raise RuntimeError("Raster layer identity reordered")
                    changes.append({"scope":"layer/"+rid+"/"+key+"/"+str(i),"before":p["id"],"after":q["id"]})
    return changes

async def prepare_cold(call,out,lab):
    initial=await status(call);token=initial["model_token"];pid=native_pid(initial)
    old_process=native_identity(pid,lab)
    before={"parameters":await collect(call,token),"textures":await raster_snapshot(call,token,lab),
            "rig":await body_reference(call,token,out,lab,"cold-before")}
    save_json(Path(out)/"stage12-cold-before.json",before)
    # Explicitly exit only the owned isolated copy and require confirmed exit.
    r=payload(await call("exit_vroid",{"expected_model":token,"discard_unsaved":True,"close_attached":False}))
    if r.get("stopped") is not True or r.get("mode")!="copy" or r.get("graceful") is not True or r.get("pid")!=pid:
        raise RuntimeError("Owned native process exit not confirmed")
    assert_exited(old_process)
    r["os_process"]=old_process;r["os_exit_verified"]=True
    save_json(Path(out)/"stage12-cold-exit.json",r)
    return before,r

async def verify_cold(call,out,lab,before,exit_receipt,expected_hash):
    out=Path(out);path=Path(lab)/"saves"/(out.name+".vroid")
    report={"status":"incomplete","limitations":["New native process launched from verified saved VROID; only exposed native parameters/rasters are compared."]}
    try:
        if digest(path)!=expected_hash or digest(out/path.name)!=expected_hash:raise RuntimeError("Saved VROID hash changed")
        s=await status(call);token=s["model_token"];pid=native_pid(s)
        if pid==exit_receipt["pid"]:raise RuntimeError("Cold reopen did not establish a different native PID")
        if exit_receipt.get("os_exit_verified") is not True:raise RuntimeError("Old native OS exit not verified")
        assert_exited(exit_receipt["os_process"])
        new_process=native_identity(pid,lab)
        report["new_os_process"]=new_process
        after={"parameters":await collect(call,token),"textures":await raster_snapshot(call,token,lab),
               "rig":await body_reference(call,token,out,lab,"cold-after")}
        save_json(out/"stage12-cold-after.json",after)
        same(before["parameters"],after["parameters"],"cold_parameters")
        same(before["rig"],after["rig"],"cold_rig")
        report["raster_id_remapping"]=compare_rasters(before["textures"],after["textures"])
        await capture(call,token,lab,out,"cold-reopen")
        if digest(path)!=expected_hash or digest(out/path.name)!=expected_hash:raise RuntimeError("Saved VROID changed")
        report.update(status="cold_reopen_verified",prior_pid=exit_receipt["pid"],new_pid=pid,new_model_token=token,
                      texture_regions=len(after["textures"]),layer_count=sum(len(layers) for r in after["textures"].values() for layers in r["images"].values()))
        return report
    except Exception as e:
        report.update(status="failed",error=repr(e));raise
    finally:save_json(out/"stage12-cold-reopen.json",report)
