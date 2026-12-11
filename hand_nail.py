"""Use pinned upstream nail detection and the exact cap-to-canvas binding check.
The binder's Foot name is an input selector, not a nail detector. Adapt only
that selector in an in-memory copy; retain original Hand positions/UV/weights.
"""
import json,subprocess,uuid,shutil
from pathlib import Path
from hair_fit import checked
from texture_fit import verified_file,read_rgba,digest

BIND_CODE="""
import json,sys
from vroid_mcp.body_paint import bind_toenail_canvas
data=json.load(sys.stdin)
reference=data['reference']
hands=[m for m in reference['meshes'] if m['name']=='Hand']
if len(hands)!=1:raise ValueError('Unique Hand required')
# Reuse the upstream cap-triangle/skin/UV equivalence proof with Hand input.
# Only the selector name changes, never coordinates or weight information.
reference=dict(reference,meshes=[dict(hands[0],name='Foot')])
found=dict(data['mapping'],separable=True)
try:
    image=bind_toenail_canvas(reference,data['surface'],data['images'],found)
except ValueError as e:
    print(json.dumps({'status':'unsupported','reason':str(e)}))
else:
    print(json.dumps({'status':'bound','image':image}))
"""

def bind_hand(reference,mapping,surface,images,lab):
    upstream=Path(lab).parent/"VRoid-Character-MCP"
    py=upstream/".venv/Scripts/python.exe"
    if not py.is_file():raise RuntimeError("Pinned upstream Python missing")
    import os
    from detail_diagnostics import run_capture
    folder=Path(os.environ["VLOID_JOB_DIR"]) if "VLOID_JOB_DIR" in os.environ else Path(lab)/"reviews"
    p=run_capture(folder,"hand-nail",[str(py),"-c",BIND_CODE],input=json.dumps({"reference":reference,"mapping":mapping,"surface":surface,"images":images}),text=True,encoding="utf8",cwd=upstream,timeout=120)
    if p.returncode:raise RuntimeError("Native cap binding helper failed: "+"see hand-nail logs")
    return json.loads(p.stdout)

def nail_overlay(mapping,colors,lab):
    from PIL import Image,ImageChops
    size=(mapping["texture"]["width"],mapping["texture"]["height"])
    if size[0]*size[1]>4194304:raise ValueError("Nail texture too large")
    canvas=Image.new("RGBA",size);occupied=Image.new("L",size)
    catalog={m["nail_id"]:m for m in mapping["masks"]}
    if len(catalog)!=10:raise ValueError("Incomplete native nail map")
    for row in colors:
        m=read_rgba(verified_file(catalog[row["id"]],Path(lab)/"reviews"))
        if m.size!=size:raise ValueError("Nail mask size mismatch")
        alpha=m.getchannel("A")
        if ImageChops.multiply(occupied,alpha).getbbox():raise ValueError("Shared nail pixels")
        occupied=ImageChops.lighter(occupied,alpha)
        color=tuple(round(v*255) for v in row["color"])
        layer=Image.new("RGBA",size,color)
        layer.putalpha(alpha.point(lambda a:round(a*color[3]/255)))
        canvas=Image.alpha_composite(canvas,layer)
    return canvas

async def prepare_hand(call,token,rid,canvas,lab):
    receipt=checked(await call("export_nail_uv_map",{"expected_model":token}),token)
    mapping=json.loads(verified_file(receipt,Path(lab)/"reviews").read_text(encoding="utf8"))
    if mapping.get("model_token")!=token or mapping.get("renderer")!="Hand" or mapping.get("nail_count")!=10:raise RuntimeError("Native nail map mismatch")
    reference=json.loads(verified_file(mapping["reference"],Path(lab)/"saves").read_text(encoding="utf8"))
    sf=checked(await call("export_texture_surface",{"expected_model":token}),token)
    surface=json.loads(verified_file(sf,Path(lab)/"reviews").read_text(encoding="utf8"))
    if surface.get("model_token")!=token or surface.get("current_group_type")!=canvas["current_group_type"]:raise RuntimeError("Hand canvas changed")
    binding=bind_hand(reference,mapping,surface,[x["image"] for x in canvas["images"]],lab)
    if binding.get("status")!="bound":return binding,None,None
    images=[i for i in canvas["images"] if i["image"]==binding["image"]]
    if len(images)!=1:raise RuntimeError("Hand canvas binding ambiguous")
    return binding,mapping,images[0]
