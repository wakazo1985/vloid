"""Photo semantic masks via Google's existing MediaPipe ImageSegmenter."""
from pathlib import Path
import hashlib

MODEL="selfie_multiclass_256x256.tflite"
CLASSES=("background","hair","body_skin","face_skin","clothes","others")

def segment(image, job, models):
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    from PIL import Image
    import numpy as np
    job=Path(job)
    model=Path(models)/MODEL
    if not model.is_file():
        raise RuntimeError("Photo segmentation model missing. Run GUI setup.")
    with Image.open(image) as im:
        rgb=im.convert("RGB")
    frame=mp.Image(image_format=mp.ImageFormat.SRGB,data=np.asarray(rgb))
    opts=vision.ImageSegmenterOptions(base_options=BaseOptions(model_asset_path=str(model)),
        running_mode=vision.RunningMode.IMAGE,output_category_mask=True,output_confidence_masks=True)
    with vision.ImageSegmenter.create_from_options(opts) as engine:
        result=engine.segment(frame)
        mask=np.array(result.category_mask.numpy_view(),copy=True).squeeze()
        conf=[np.array(x.numpy_view(),copy=True).squeeze() for x in result.confidence_masks]
    if mask.shape!=(rgb.height,rgb.width) or len(conf)!=len(CLASSES) or any(x.shape!=mask.shape for x in conf):
        raise RuntimeError("Unexpected segmentation output dimensions/classes")
    if mask.min()<0 or mask.max()>=len(CLASSES) or not all(np.isfinite(x).all() for x in conf):
        raise RuntimeError("Invalid segmentation output")
    folder=job/"photo-parts"
    folder.mkdir(exist_ok=True)
    Image.fromarray(mask.astype("uint8")).save(folder/"categories.png")
    items=[]
    for i,name in enumerate(CLASSES):
        selected=mask==i
        alpha=Image.fromarray(selected.astype("uint8")*255)
        box=alpha.getbbox()
        row={"name":name,"class_id":i,"pixels":int(selected.sum()),"bbox":list(box) if box else None,
             "fraction":float(selected.mean()),"mean_confidence":float(conf[i][selected].mean()) if box else None}
        if box and i:
            layer=rgb.convert("RGBA");layer.putalpha(alpha)
            path=folder/(name+".png");layer.save(path)
            row["file"]=path.relative_to(job).as_posix()
        items.append(row)
    return {"engine":"MediaPipe selfie multiclass","model_sha256":hashlib.sha256(model.read_bytes()).hexdigest(),
            "canvas_size":list(rgb.size),"category_mask":"photo-parts/categories.png","regions":items,
            "limitations":"Visible pixel classes only; others is not a verified accessory class. No hidden geometry or garment type."}
