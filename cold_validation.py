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
        result[rid]={"part":reg["part"],"native_type":reg["native_type"],"images":images}
    return result

async def prepare_cold(call,out,lab):
    initial=await status(call);token=initial["model_token"];pid=native_pid(initial)
    before={"parameters":await collect(call,token),"textures":await raster_snapshot(call,token,lab),
            "rig":await body_reference(call,token,out,lab,"cold-before")}
    save_json(Path(out)/"stage12-cold-before.json",before)
    # Explicitly exit only the owned isolated copy and require confirmed exit.
    r=payload(await call("exit_vroid",{"expected_model":token,"discard_unsaved":True,"close_attached":False}))
    if r.get("stopped") is not True or r.get("mode")!="copy" or r.get("graceful") is not True or r.get("pid")!=pid:
        raise RuntimeError("Owned native process exit not confirmed")
    save_json(Path(out)/"stage12-cold-exit.json",r)
    return before,r

async def verify_cold(call,out,lab,before,exit_receipt,expected_hash):
    out=Path(out);path=Path(lab)/"saves"/(out.name+".vroid")
    report={"status":"incomplete","limitations":["New native process launched from verified saved VROID; only exposed native parameters/rasters are compared."]}
    try:
        if digest(path)!=expected_hash or digest(out/path.name)!=expected_hash:raise RuntimeError("Saved VROID hash changed")
        s=await status(call);token=s["model_token"];pid=native_pid(s)
        if pid==exit_receipt["pid"]:raise RuntimeError("Cold reopen did not establish a different native PID")
        after={"parameters":await collect(call,token),"textures":await raster_snapshot(call,token,lab),
               "rig":await body_reference(call,token,out,lab,"cold-after")}
        save_json(out/"stage12-cold-after.json",after)
        same(before,after,"cold_reopen")
        await capture(call,token,lab,out,"cold-reopen")
        if digest(path)!=expected_hash or digest(out/path.name)!=expected_hash:raise RuntimeError("Saved VROID changed")
        report.update(status="cold_reopen_verified",prior_pid=exit_receipt["pid"],new_pid=pid,new_model_token=token,
                      texture_regions=len(after["textures"]),layer_count=sum(len(layers) for r in after["textures"].values() for layers in r["images"].values()))
        return report
    except Exception as e:
        report.update(status="failed",error=repr(e));raise
    finally:save_json(out/"stage12-cold-reopen.json",report)
