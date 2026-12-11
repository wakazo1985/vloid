"""Glue for existing landmark detectors and official See-through PSD output."""
import json,hashlib,math
from job_diagnostics import atomic_json
from pathlib import Path

def file_hash(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def coverage(data):
    return {"face_landmarks":len(data["face"]),"pose_landmarks":len(data["pose"]),
            "face":"detected" if data["face"] else "not_detected",
            "body":"detected" if data["pose"] else "not_detected",
            "unseen_surfaces":"inferred_or_native_defaults_not_observed",
            "source_count":1}

def verify_reference(image,out):
    out=Path(out).resolve();image=Path(image)
    expected=out/"input.png"
    if image.is_symlink() or expected.is_symlink() or image.resolve()!=expected or not expected.is_file():
        raise RuntimeError("Single normalized input.png required")
    evidence=json.loads((out/"evidence.json").read_text(encoding="utf8"))
    state=json.loads((out/"job-state.json").read_text(encoding="utf8"))
    if state.get("kind")!="generate" or state.get("mode")!=evidence.get("mode") or evidence.get("reference_sha256")!=state.get("input_sha256"):
        raise RuntimeError("Input and analysis identity mismatch")
    if evidence.get("normalized_sha256")!=file_hash(expected):
        raise RuntimeError("Normalized reference changed after analysis")
    from PIL import Image
    with Image.open(expected) as im:
        if list(im.size)!=[evidence["width"],evidence["height"]]:raise RuntimeError("Reference dimensions differ")
    for name in ("face","pose"):
        rows=evidence[name]
        keys=("x","y","score") if name=="face" and evidence.get("mode")=="anime" else ("x","y","z")
        if not isinstance(rows,list) or any(not isinstance(p,dict) or any(type(p.get(k)) not in (int,float) or not math.isfinite(p[k]) for k in keys) for p in rows):
            raise RuntimeError("Invalid reference landmarks: "+name)
    result=coverage(evidence)
    if result!=evidence.get("coverage") or not (result["face_landmarks"] or result["pose_landmarks"]):raise RuntimeError("Missing or inconsistent reference detection")
    atomic_json(out/"stage04-source-verified.json",{"status":"source_verified","source_sha256":state["input_sha256"],"normalized_sha256":evidence["normalized_sha256"],"coverage":result})
    return evidence

def evidence(raw, mode, job, analyze, decompose, segment_photo=None):
    if mode not in ("photo","anime"):
        raise ValueError("Invalid image mode")
    job=Path(job)
    report=analyze(raw,mode)
    data={"mode":mode,"face_engine":report["face_engine"],"width":report["width"],
          "height":report["height"],"face":report["face"],"pose":report["pose"],
          "landmark_status":report["status"],"warnings":report["warnings"],"psd":[],
          "coordinate_space":"normalized EXIF-corrected reference image",
          "reference_sha256":report.get("image_sha256"),"photo_parts":None}
    if mode=="photo" and segment_photo is not None:
        data["photo_parts"]=segment_photo(job/"input.png",job)
    if mode=="anime":
        data["psd"]=decompose(job/"input.png",job)
        if not data["psd"]:
            raise RuntimeError("See-through did not return a PSD")
    data["coverage"]=coverage(data)
    if (job/"input.png").is_file():data["normalized_sha256"]=file_hash(job/"input.png")
    atomic_json(job/"evidence.json",data)
    return data

def visual_evidence(job, root):
    """Use psd-tools for reading layers and Pillow only for preview resizing."""
    from PIL import Image, ImageDraw
    from psd_tools import PSDImage
    job=Path(job).resolve()
    data=json.loads((job/"evidence.json").read_text(encoding="utf8"))
    entries=[]
    tiles=[]
    for rel in data["psd"]:
        p=(root/rel).resolve()
        if not p.is_relative_to(job):
            raise ValueError("PSD outside job")
        psd=PSDImage.open(p)
        for layer in psd.descendants():
            if layer.is_group():
                continue
            im=layer.composite()
            if im is None:
                continue
            im=im.convert("RGBA")
            n=len(entries)+1
            folder=job/"psd-parts"
            folder.mkdir(exist_ok=True)
            partfile=folder/("%03d.png"%n)
            im.save(partfile)
            canvas_size=list(psd.size)
            im.thumbnail((230,230))
            tile=Image.new("RGB",(250,250),(200,200,200))
            tile.paste(im,((250-im.width)//2, (230-im.height)//2),im)
            ImageDraw.Draw(tile).text((8,232),str(n),fill="black")
            tiles.append(tile)
            entries.append({"number":n,"name":layer.name,"bbox":list(layer.bbox),
                            "canvas_size":canvas_size,"file":partfile.relative_to(job).as_posix(),
                            "psd":rel,"source":"inferred_anime_layer"})
            if len(entries)>256:
                raise RuntimeError("Unexpectedly many PSD layers; refusing silent truncation")
    if data.get("photo_parts"):
        for part in data["photo_parts"]["regions"]:
            if not part.get("file"):
                continue
            p=(job/part["file"]).resolve()
            if not p.is_relative_to(job):
                raise ValueError("Photo part outside job")
            with Image.open(p) as src:
                im=src.convert("RGBA")
            im=im.crop(part["bbox"])
            im.thumbnail((230,230))
            n=len(entries)+1
            tile=Image.new("RGB",(250,250),(200,200,200))
            tile.paste(im,((250-im.width)//2,(230-im.height)//2),im)
            ImageDraw.Draw(tile).text((8,232),str(n),fill="black")
            tiles.append(tile)
            entries.append({"number":n,"name":part["name"],"bbox":part["bbox"],
                            "source":"visible_photo_mask","file":part["file"],
                            "mean_confidence":part["mean_confidence"]})
    if data["mode"]=="anime" and not entries:
        raise RuntimeError("PSD contains no usable layers")
    paths=[]
    for i in range(0,len(tiles),8):
        chunk=tiles[i:i+8]
        sheet=Image.new("RGB",(1000,250*((len(chunk)+3)//4)),(230,230,230))
        for j,tile in enumerate(chunk):
            sheet.paste(tile,((j%4)*250,(j//4)*250))
        p=job/("layers-%02d.png"%(i//8+1))
        sheet.save(p)
        paths.append(p)
    # Keep full landmark JSON on disk; send the indexed 2D coordinates, not speculative depth.
    summary={"mode":data["mode"],"face_engine":data["face_engine"],
             "image_size":[data["width"],data["height"]],
             "landmark_status":data["landmark_status"],"coverage":coverage(data),
             "face_xy":[[i,round(p["x"],4),round(p["y"],4)] for i,p in enumerate(data["face"])],
             "pose_xy":[[i,round(p["x"],4),round(p["y"],4),round(p.get("visibility",0),3)] for i,p in enumerate(data["pose"])],
             "layers":entries,"photo_parts":data.get("photo_parts"),"warnings":data["warnings"]}
    return summary,paths
