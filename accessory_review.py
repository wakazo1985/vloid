"""Stage 10 conditional single-accessory review using fixed visible image crops.
The vision model proposes correspondence; SSIM only measures that crop.
"""
import asyncio,math
from pathlib import Path
from face_body_fit import number,equal_value,save_json,request_image_json
from hair_fit import checked,schema,STR,NUM
from outfit_fit import scoped_parameters,controls,changes_plan,unique_rows
from texture_fit import box_pixels,read_rgba
from review_fit import capture,decision,snapshot,assert_snapshot
from assembly import status,inventory,type_counts,hair_geometry
from review_regions import pose_compatible,usable_scores

BOX={"type":"array","items":NUM,"minItems":4,"maxItems":4}
MATCH=schema({"instance":STR,"source_box":BOX,"native_box":BOX,"note":STR})
EDIT=schema({"changes":{"type":"array","maxItems":1,"items":schema({"id":STR,"value":{"type":"array","items":NUM,"minItems":3,"maxItems":4}})},"note":STR})

def crop_score(source,native,source_box,native_box):
    import numpy as np
    from PIL import Image
    from skimage.metrics import structural_similarity
    a=read_rgba(source);b=read_rgba(native)
    ba=box_pixels(source_box,a.size);bb=box_pixels(native_box,b.size)
    for im,box in ((a,ba),(b,bb)):
        w,h=box[2]-box[0],box[3]-box[1]
        if min(w,h)<16 or w*h>im.width*im.height*.25:raise ValueError("Accessory ROI too small or broad")
    ratio=(ba[2]-ba[0])/(ba[3]-ba[1])/((bb[2]-bb[0])/(bb[3]-bb[1]))
    if not .67<=ratio<=1.5:raise ValueError("Accessory crop aspect mismatch")
    def view(im,box):
        return np.asarray(im.crop(box).convert("RGB").resize((96,96),Image.Resampling.LANCZOS),dtype=float)/255
    x,y=view(a,ba),view(b,bb)
    if x.std(axis=(0,1)).mean()<.035 or y.std(axis=(0,1)).mean()<.035:return None
    return float((1-structural_similarity(x,y,data_range=1,channel_axis=2))/2)

def validate_edit(plan,rows):
    changes=changes_plan(plan,rows)
    if len(changes)>1:raise ValueError("One accessory control per trial")
    for c in changes:
        k=c["id"];v=c["value"];old=rows[k]["value"]
        if k.endswith("/PartOriginLocalPosition"):
            if math.dist(v,old)>.01:raise ValueError("Accessory position trial exceeds 1 cm")
        elif k.endswith("/PartOriginLocalScale"):
            if not all(.9<=x/o<=1.1 for x,o in zip(v,old)):raise ValueError("Accessory scale trial exceeds 10 percent")
        elif k.endswith("/PartOriginLocalRotation"):
            if 2*math.acos(min(1,abs(sum(x*y for x,y in zip(v,old)))))>math.pi/12:raise ValueError("Accessory rotation trial exceeds 15 degrees")
        else:raise ValueError("Only local transforms are supported")
    return changes

def proposer(host,model,reference):
    def run(kind,context,native):
        from PIL import Image,ImageOps,ImageDraw
        sheet=Image.new("RGB",(1024,544),"#ddd")
        # Equal square panels use actual normalized image coordinates, not
        # letterbox coordinates: stretch deliberately for the ROI proposal.
        for i,p in enumerate((reference,native)):
            with Image.open(p) as im:sheet.paste(im.convert("RGB").resize((512,512)),(512*i,24))
        ImageDraw.Draw(sheet).text((8,6),"REFERENCE / NATIVE",fill="black")
        path=Path(native).with_name(Path(native).stem+"-accessory.png");sheet.save(path)
        return request_image_json(host,model,path,MATCH if kind=="match" else EDIT,
            "Compare the two square panels, each with independent top-left normalized coordinates excluding header. For match choose one exact worn instance ID only if its corresponding visible accessory is recognizable in both images. Supply matching boxes including a small margin; if uncertain return empty instance. For edit choose one exact local transform control, maximum 1 cm position, 10% scale or 15 degrees quaternion rotation; empty changes if uncertain. Do not treat other objects as the accessory.",context)
    return run

async def refine_accessory(call,propose,detect,reference,out,lab):
    out=Path(out);report={"status":"incomplete","limitations":["AI-proposed visible correspondence, fixed crop SSIM proxy; not independent accessory detection or exact geometry."]}
    def persist():save_json(out/"stage10-accessory.json",report)
    def skip(reason):
        report.update(status="accessory_reviewed",result="skipped",reason=reason);return report
    persist()
    try:
        token=(await status(call))["model_token"];mode=reference["mode"]
        async def instances():return unique_rows(checked(await call("list_accessories",{}),token)["instances"],"id")
        worn=await instances()
        if not worn:return skip("No native accessory instance")
        base,files=await capture(call,token,lab,out,"accessory-base")
        source=out/"input.png"
        original=await asyncio.to_thread(detect,source,mode)
        native=await asyncio.to_thread(detect,files["full_front"],mode)
        if not pose_compatible(original,native):return skip("Reference and native pose not comparable")
        plan=await asyncio.to_thread(propose,"match",{"instances":list(worn.values())},files["full_front"])
        if not isinstance(plan,dict) or set(plan)!={"instance","source_box","native_box","note"} or not isinstance(plan["instance"],str) or not isinstance(plan["note"],str):raise ValueError("Invalid accessory correspondence")
        ident=plan["instance"]
        if not ident:return skip("No reliable visible match proposed")
        if ident not in worn:raise ValueError("Unknown accessory instance")
        report["match"]=plan
        def metric(image):return crop_score(source,image,plan["source_box"],plan["native_box"])
        a=metric(files["full_front"])
        _,files=await capture(call,token,lab,out,"accessory-repeat",base["capture_id"])
        b=metric(files["full_front"])
        if a is None or b is None:return skip("Insufficient crop detail")
        n=await asyncio.to_thread(detect,files["full_front"],mode)
        if not pose_compatible(original,n):return skip("Repeat pose differs")
        errors=usable_scores(original,n);errors["accessory_roi"]=b
        initial=usable_scores(original,native);initial["accessory_roi"]=a
        errors={k:v if initial[k] is not None else None for k,v in errors.items()}
        noise={k:abs(v-initial[k]) if v is not None else 0 for k,v in errors.items()}
        rows={k:p for k,p in controls(await scoped_parameters(call,token,"accessories",ident),"accessories").items() if k.endswith(("/PartOriginLocalPosition","/PartOriginLocalScale","/PartOriginLocalRotation"))}
        if not rows:return skip("No reversible accessory transform")
        edit=await asyncio.to_thread(propose,"edit",{"instance":ident,"controls":list(rows.values()),"match":plan,"errors":errors},files["full_front"])
        changes=validate_edit(edit,rows)
        if not changes:return skip("No correction proposed")
        before=await snapshot(call,token);groups=type_counts(await inventory(call,token));hair=await hair_geometry(call,token)
        async def values():
            return {p["id"]:p["value"] for p in await scoped_parameters(call,token,"accessories",ident) if p.get("editable") is True and p.get("type") in ("vector3","quaternion","float","color") and p.get("value") is not None}
        old=await values()
        async def set_values(changes,expected):
            r=checked(await call("set_parameters",{"expected_model":token,"domain":"accessories","scope":ident,"changes":changes}),token)
            if r.get("ok") is not True or r.get("settled") is not True or {p.get("id") for p in r.get("applied",[])}!={p["id"] for p in changes}:raise RuntimeError("Accessory trial write not confirmed")
            now=await values()
            if now.keys()!=expected.keys() or any(not equal_value(now[k],v) for k,v in expected.items()):raise RuntimeError("Accessory parameter readback differs")
            return r
        expected={**old,**{p["id"]:p["value"] for p in changes}}
        report.update(plan=edit,before=errors,write=await set_values(changes,expected));persist()
        _,newfiles=await capture(call,token,lab,out,"accessory-trial",base["capture_id"])
        measured=await asyncio.to_thread(detect,newfiles["full_front"],mode)
        new=usable_scores(original,measured)
        new["accessory_roi"]=metric(newfiles["full_front"]) if pose_compatible(original,measured) else None
        new={k:v if errors[k] is not None else None for k,v in new.items()};report["after"]=new
        if decision(errors,new,"accessory_roi",noise):report["result"]="accepted"
        else:
            report["restore"]=await set_values([{"id":p["id"],"value":old[p["id"]]} for p in changes],old)
            _,restored=await capture(call,token,lab,out,"accessory-restored",base["capture_id"])
            observed=metric(restored["full_front"])
            if observed is None or abs(observed-b)>max(.004,3*noise["accessory_roi"]):raise RuntimeError("Accessory restored crop differs")
            report["result"]="rejected_restored"
        assert_snapshot(before,await snapshot(call,token))
        if set(await instances())!=set(worn) or groups!=type_counts(await inventory(call,token)) or hair!=await hair_geometry(call,token):raise RuntimeError("Accessory trial changed assembly")
        report["status"]="accessory_reviewed"
        return report
    except Exception as e:
        report.update(status="failed",error=repr(e));raise
    finally:persist()
