"""Glue for existing landmark detectors and official See-through PSD output."""
import json
from pathlib import Path

def evidence(raw, mode, job, analyze, decompose):
    if mode not in ("photo","anime"):
        raise ValueError("Invalid image mode")
    job=Path(job)
    report=analyze(raw,mode)
    data={"mode":mode,"face_engine":report["face_engine"],"width":report["width"],
          "height":report["height"],"face":report["face"],"pose":report["pose"],
          "landmark_status":report["status"],"warnings":report["warnings"],"psd":[]}
    if mode=="anime":
        data["psd"]=decompose(job/"input.png",job)
        if not data["psd"]:
            raise RuntimeError("See-through did not return a PSD")
    (job/"evidence.json").write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8")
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
            im.thumbnail((230,230))
            n=len(entries)+1
            tile=Image.new("RGB",(250,250),(200,200,200))
            tile.paste(im,((250-im.width)//2, (230-im.height)//2),im)
            ImageDraw.Draw(tile).text((8,232),str(n),fill="black")
            tiles.append(tile)
            entries.append({"number":n,"name":layer.name,"bbox":list(layer.bbox)})
            if len(entries)>=32:
                break
        if len(entries)>=32:
            break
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
             "landmark_status":data["landmark_status"],
             "face_xy":[[i,round(p["x"],4),round(p["y"],4)] for i,p in enumerate(data["face"])],
             "pose_xy":[[i,round(p["x"],4),round(p["y"],4),round(p.get("visibility",0),3)] for i,p in enumerate(data["pose"])],
             "layers":entries,"warnings":data["warnings"]}
    return summary,paths
