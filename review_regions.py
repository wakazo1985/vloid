"""Conservative semantic-region appearance measurements using existing MediaPipe masks."""
from pathlib import Path
from face_body_fit import number

def region_features(image,job,data):
    import numpy as np
    from PIL import Image
    from scipy.ndimage import binary_erosion
    with Image.open(image) as im:rgb=np.asarray(im.convert("RGB"))
    result={}
    for item in data["regions"]:
        name=item["name"]
        if name not in ("hair","clothes","face_skin","body_skin") or not item.get("file") or not number(item.get("mean_confidence")) or item["mean_confidence"]<.7:continue
        p=(Path(job)/item["file"]).resolve()
        if not p.is_relative_to(Path(job).resolve()):raise ValueError("Region outside job")
        with Image.open(p) as layer:
            a=np.asarray(layer.convert("RGBA"))[:,:,3]>127
        if a.shape!=rgb.shape[:2]:raise ValueError("Region/image size mismatch")
        y,x=np.where(a)
        if len(x)<128:continue
        # Reject cropped regions: their complete aspect ratio cannot be measured.
        if min(x.min(),y.min())<2 or x.max()>=a.shape[1]-2 or y.max()>=a.shape[0]-2:continue
        bw,bh=int(x.max()-x.min()+1),int(y.max()-y.min()+1)
        core=binary_erosion(a,iterations=2)
        if core.sum()<64:continue
        pix=rgb[core]/255.
        # CIELAB via Pillow's standard ICC conversion; normalized channel differences.
        from PIL import ImageCms
        sample=Image.fromarray((pix*255).round().astype("uint8").reshape(-1,1,3),"RGB")
        lab=np.asarray(ImageCms.profileToProfile(sample,ImageCms.createProfile("sRGB"),ImageCms.createProfile("LAB"),outputMode="LAB")).reshape(-1,3).astype(float)/255
        row={f"lab{i}":float(np.median(lab[:,i])) for i in range(3)}
        row.update(aspect=float(bw/bh),fill=float(a.sum()/(bw*bh)))
        # Compare a coarse spatial lightness pattern over the detected region.
        # A mask-weighted resize avoids importing background into the pattern.
        from PIL import Image
        crop=rgb[y.min():y.max()+1,x.min():x.max()+1]
        coverage=a[y.min():y.max()+1,x.min():x.max()+1].astype("float32")
        gray=np.asarray(Image.fromarray(crop).convert("L"),dtype="float32")/255
        def reduced(v):
            return np.asarray(Image.fromarray(v.astype("float32"),"F").resize((16,16),Image.Resampling.BOX))
        weight=reduced(coverage);weighted=reduced(gray*coverage)
        valid=weight>=.85
        values=np.divide(weighted,weight,out=np.zeros_like(weighted),where=weight>0)
        if valid.sum()>=32:
            row["pattern"]=[float(v) if ok else None for v,ok in zip(values.ravel(),valid.ravel())]
        result[name]=row
    return result

def appearance_scores(reference,observed):
    import math
    result={}
    for name in ("hair","clothes","face_skin","body_skin"):
        a=reference.get(name);b=observed.get(name)
        for suffix,keys in (("shape",("aspect","fill")),("color",("lab0","lab1","lab2"))):
            result[name+"_"+suffix]=math.sqrt(sum((a[k]-b[k])**2 for k in keys)/len(keys)) if a and b and all(number(a.get(k)) and number(b.get(k)) for k in keys) else None
    for name in ("clothes","hair"):
        a=reference.get(name,{}).get("pattern",[])
        b=observed.get(name,{}).get("pattern",[])
        pairs=[(x,y) for x,y in zip(a,b) if number(x) and number(y)] if len(a)==len(b)==256 else []
        if len(pairs)>=32:
            import numpy as np
            v=np.asarray(pairs)
            v-=v.mean(axis=0)
            result[name+"_pattern"]=float(np.sqrt(np.mean((v[:,0]-v[:,1])**2)))
        else:result[name+"_pattern"]=None
    return result

def pose_compatible(a,b):
    """A narrow comparison gate, not camera/pose calibration."""
    from review_fit import xy
    import math
    def directions(r):
        p=xy(r,"pose")
        pairs=((11,12),(23,24),(11,23),(12,24),(11,13),(12,14),(13,15),(14,16),(23,25),(24,26),(25,27),(26,28))
        if not all(i in p for ab in pairs for i in ab):return None
        result=[]
        for i,j in pairs:
            x,y=p[j][0]-p[i][0],p[j][1]-p[i][1];n=math.hypot(x,y)
            if n<4:return None
            result.append((x/n,y/n))
        return result
    x,y=directions(a),directions(b)
    return x is not None and y is not None and all(u[0]*v[0]+u[1]*v[1]>=.94 for u,v in zip(x,y))

def usable_scores(reference,observed):
    r=appearance_scores(reference.get("regions",{}),observed.get("regions",{}))
    if not pose_compatible(reference,observed):
        return {k:None for k in r}
    return r
