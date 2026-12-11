"""Use stage 04's existing detector runtime for native review images."""
import argparse,json
from pathlib import Path
from app import analyze

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--image",type=Path,required=True)
    p.add_argument("--mode",choices=("photo","anime"),required=True)
    a=p.parse_args()
    r=analyze(a.image.read_bytes(),a.mode,persist=False)
    print(json.dumps(r,ensure_ascii=True,allow_nan=False))

if __name__=="__main__":main()
