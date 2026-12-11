"""Use stage 04's existing detector runtime for native review images."""
import argparse,json,tempfile
from pathlib import Path
from app import analyze

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--image",type=Path,required=True)
    p.add_argument("--mode",choices=("photo","anime"),required=True)
    a=p.parse_args()
    r=analyze(a.image.read_bytes(),a.mode,persist=False,diagnostic_folder=a.image.parent)
    from photo_parts import segment
    from review_regions import region_features
    with tempfile.TemporaryDirectory() as d:
        data=segment(a.image,Path(d),Path(__file__).resolve().parent/"models")
        r["regions"]=region_features(a.image,Path(d),data)
    print(json.dumps(r,ensure_ascii=True,allow_nan=False))

if __name__=="__main__":main()
