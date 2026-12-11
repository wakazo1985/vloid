"""R06 rendered-face landmark evidence using the existing MediaPipe model.
No anatomical claim is made when the detector cannot find a reliable face.
"""
import argparse,json,math
from pathlib import Path
from job_diagnostics import atomic_json
from native_output import digest

MOUTHS=("aa","ih","ou","ee","oh")
BLINKS=("blink","blinkLeft","blinkRight")
# Official MediaPipe Face Mesh topology: inner lips, eye lids and corners.
PAIRS={"mouth_open":(13,14),"mouth_width":(61,291),"left_open":(386,374),"right_open":(159,145)}
ANCHORS=(33,263)
def measures(rows,width,height):
    if len(rows)!=478:return None
    ids=set(ANCHORS)|{i for pair in PAIRS.values() for i in pair}
    points={}
    for i in ids:
        p=rows[i]
        x,y=p["x"],p["y"]
        if not all(math.isfinite(v) and 0<=v<=1 for v in (x,y)):return None
        points[i]=(x*width,y*height)
    scale=math.dist(*(points[i] for i in ANCHORS))
    if scale<20:return None
    return {k:math.dist(points[i],points[j])/scale for k,(i,j) in PAIRS.items()}

def compare(samples):
    base=samples.get("neutral");repeat=samples.get("neutral-repeat");restored=samples.get("neutral-restored")
    if not base or not repeat or not restored:return {"status":"unmeasured","reason":"Neutral/repeat/restored landmarks unavailable","trials":[]}
    noise={k:abs(base[k]-repeat[k]) for k in PAIRS}
    # 0.005 is a project measurement floor, not a validated detector accuracy.
    threshold={k:max(.005,3*v) for k,v in noise.items()}
    restored_ok=all(abs(restored[k]-base[k])<=threshold[k] for k in PAIRS)
    trials=[]
    for name in (*MOUTHS,*BLINKS):
        s=samples.get(name)
        if s is None:
            trials.append({"name":name,"status":"unmeasured"});continue
        d={k:s[k]-base[k] for k in PAIRS}
        if name in MOUTHS:ok=any(abs(d[k])>threshold[k] for k in ("mouth_open","mouth_width"))
        elif name=="blink":ok=all(d[k]<-threshold[k] for k in ("left_open","right_open"))
        else:
            target,other=("left_open","right_open") if name=="blinkLeft" else ("right_open","left_open")
            ok=d[target]<-threshold[target] and abs(d[target])>abs(d[other])+threshold[target]
        trials.append({"name":name,"status":"observed" if ok else "not_confirmed","delta":d})
    return {"status":"observed" if restored_ok and all(t["status"]=="observed" for t in trials) else "not_confirmed",
            "trials":trials,"noise":noise,"threshold":threshold,"neutral_restored":restored_ok,
            "scope":"2D detected lip/eyelid distances only, not proof of anatomical or tracking correctness"}

def inspect(folder,model,report):
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions,vision
    import numpy as np
    from PIL import Image
    folder=Path(folder);model=Path(model)
    frames={};samples={}
    options=vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(model)),running_mode=vision.RunningMode.IMAGE,num_faces=2)
    with vision.FaceLandmarker.create_from_options(options) as detector:
        for name in ("neutral","neutral-repeat","neutral-restored",*MOUTHS,*BLINKS):
            # Exact file names from the already verified render manifest.
            p=folder/(name+".png")
            if not p.is_file():
                frames[name]={"status":"missing"};samples[name]=None;continue
            with Image.open(p) as im:
                arr=np.asarray(im.convert("RGB"));w,h=im.size
            result=detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=arr))
            rows=[{"x":float(x.x),"y":float(x.y)} for x in result.face_landmarks[0]] if len(result.face_landmarks)==1 else []
            samples[name]=measures(rows,w,h)
            frames[name]={"status":"measured" if samples[name] else "unmeasured","face_count":len(result.face_landmarks),"sha256":digest(p),"landmarks":rows,"measures":samples[name]}
    out={**compare(samples),"engine":"MediaPipe Face Landmarker 0.10.21","model_sha256":digest(model),"frames":frames,
         "limitations":["Photo-trained detector may not generalize to stylized avatars.","No detection or insufficient change is not a pass.","Individual semantic vowel correctness requires visual review."]}
    atomic_json(Path(report),out)
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--folder",type=Path,required=True);p.add_argument("--model",type=Path,required=True);p.add_argument("--report",type=Path,required=True)
    a=p.parse_args();r=inspect(a.folder,a.model,a.report);print(json.dumps({k:v for k,v in r.items() if k!="frames"},ensure_ascii=True))
