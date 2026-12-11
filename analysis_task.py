"""Execute real image analysis in a separately owned worker, never a browser request thread."""
import argparse,logging
from pathlib import Path
from job_diagnostics import atomic_json

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--folder",type=Path,required=True)
    p.add_argument("--mode",choices=("photo","anime"),required=True)
    p.add_argument("--kind",choices=("generate","analyze","decompose"),required=True)
    a=p.parse_args()
    from app import analyze_full,decompose_only,ROOT
    folder=a.folder.resolve()
    if folder.parent!=(ROOT/"output").resolve():raise ValueError("Invalid job folder")
    logging.basicConfig(level=logging.INFO)
    raw=(folder/"input-upload.bin").read_bytes()
    result=(decompose_only if a.kind=="decompose" else analyze_full)(raw,a.mode,folder)
    atomic_json(folder/"analysis-result.json",result)
if __name__=="__main__":main()
