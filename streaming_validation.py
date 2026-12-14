"""R08 validate recorded actual rendering; distinguish from R09 streaming acceptance."""
import hashlib,math,io
from PIL import Image
from pathlib import Path

VIEWS=("front","right","back","left","chroma-green")

def number(x):
    return type(x) in (int,float) and math.isfinite(x)

def verify_streaming_evidence(out,report,version):
    out=Path(out).resolve()
    s=report.get("streaming_render",{})
    if s.get("passed") is not True or s.get("version")!=version or s.get("errors")!=[]:
        raise RuntimeError("Streaming render failed or wrong VRM version")
    materials=s.get("materials",[])
    if not materials or any(m.get("invalid_textures")!=0 for m in materials):
        raise RuntimeError("Missing or invalid imported materials/textures")
    if s.get("mtoon_declared",0)>0 and not s.get("mtoon_loaded",0)>0:
        raise RuntimeError("MToon shader not imported")
    views=s.get("views",[]);files=s.get("files",[])
    if [v.get("name") for v in views]!=list(VIEWS) or [f.get("name") for f in files]!=list(VIEWS):
        raise RuntimeError("Missing/duplicate streaming views")
    for v,f in zip(views,files):
        name=v["name"];path=out/"stage12-streaming-evidence"/(name+".png")
        if f.get("path")!="stage12-streaming-evidence/"+name+".png" or path.is_symlink() or not path.resolve().is_relative_to(out) or not path.is_file():
            raise RuntimeError("Streaming evidence path mismatch")
        data=path.read_bytes()
        if len(data)!=f.get("bytes") or hashlib.sha256(data).hexdigest()!=f.get("sha256") or data[:8]!=b"\x89PNG\r\n\x1a\n" or len(data)<33:
            raise RuntimeError("Streaming evidence hash/PNG mismatch")
        width,height=v.get("width"),v.get("height")
        if (width,height)!=(640,360) or (int.from_bytes(data[16:20],"big"),int.from_bytes(data[20:24],"big"))!=(width,height):
            raise RuntimeError("Streaming evidence dimensions differ")
        if v.get("passed") is not True or not all(type(v.get(k)) is int and v[k]>=0 for k in ("clear","visible","opaque","partial","green","draw_calls","triangles")):
            raise RuntimeError("Invalid streaming measurement")
        if v["clear"]+v["visible"]!=width*height or v["opaque"]+v["partial"]!=v["visible"] or not v["draw_calls"] or not v["triangles"]:
            raise RuntimeError("Incomplete streaming pixels or empty render")
        # Re-decode and count the actual PNG pixels; a forged report or
        # header-only image cannot substitute for rendered evidence.
        try:
            with Image.open(io.BytesIO(data)) as png:
                if png.format!="PNG":raise ValueError("Expected PNG")
                rgba=png.convert("RGBA")
                histogram=rgba.getchannel("A").histogram()
                actual_clear,actual_opaque=histogram[0],histogram[255]
                actual_green=sum(n for n,p in rgba.getcolors(width*height) if p==(0,255,0,255))
        except Exception as exc:
            raise RuntimeError("Invalid streaming evidence image") from exc
        if (actual_clear,actual_opaque,actual_green)!=(v["clear"],v["opaque"],v["green"]):
            raise RuntimeError("Streaming report pixels do not match PNG")
        if name=="chroma-green":
            if v.get("background")!="green" or v["clear"] or not 0<v["green"]<width*height:
                raise RuntimeError("Chroma key render failed")
        elif v.get("background")!="transparent" or not v["clear"] or not v["opaque"]:
            raise RuntimeError("Alpha render failed")
    w=s.get("workload",{})
    if w.get("frames")!=60 or w.get("warmup_frames")!=10 or w.get("simulation_hz")!=60 or not all(number(w.get(k)) and w[k]>=0 for k in ("median_ms","p95_ms","max_ms")) or not w["median_ms"]<=w["p95_ms"]<=w["max_ms"]:
        raise RuntimeError("Incomplete workload measurement")
    if not w.get("backend",{}).get("renderer") or not w.get("draw_calls") or not w.get("triangles"):
        raise RuntimeError("Missing render backend/load metrics")
    return {"status":"observed","version":version,"views":list(VIEWS),"mtoon_loaded":s["mtoon_loaded"],"workload":w,"external_streaming_acceptance":"R09_unverified"}
