"""Compare app outputs with Google's published regression fixture.
Not an independent human-labelled accuracy test.
"""
import hashlib
import json
from pathlib import Path
import sys
import urllib.request
import numpy as np
from google.protobuf import text_format
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app import analyze,setup_dirs
WORK=ROOT/"output/roadmap02"
WORK.mkdir(parents=True,exist_ok=True)
BASE="https://raw.githubusercontent.com/google-ai-edge/mediapipe/master/mediapipe/tasks/testdata/vision/"
def get(url,name):
    with urllib.request.urlopen(url,timeout=60) as response:
        data=response.read(20_000_001)
    if len(data)>20_000_000: raise ValueError("Fixture too large")
    (WORK/name).write_bytes(data)
    return data
def parse_points(data):
    # Protobuf text parser; standard NormalizedLandmarkList wire schema.
    spec=descriptor_pb2.FileDescriptorProto(name="reference_landmark.proto",package="reference",syntax="proto2")
    point=spec.message_type.add(name="NormalizedLandmark")
    for idx,name in enumerate(("x","y","z","visibility","presence"),1):
        point.field.add(name=name,number=idx,type=2,label=1)
    points=spec.message_type.add(name="NormalizedLandmarkList")
    points.field.add(name="landmark",number=1,type=11,label=3,type_name=".reference.NormalizedLandmark")
    pool=descriptor_pool.DescriptorPool()
    pool.Add(spec)
    cls=message_factory.GetMessageClass(pool.FindMessageTypeByName("reference.NormalizedLandmarkList"))
    message=cls()
    text_format.Parse(data.decode("utf8"),message)
    return np.array([[p.x,p.y] for p in message.landmark],dtype=float)
def main():
    setup_dirs()
    report={"status":"failed","scope":"Google upstream expected-output regression; not independent accuracy"}
    try:
        image=get("https://storage.googleapis.com/mediapipe-assets/portrait.jpg","portrait.jpg")
        expected=get(BASE+"portrait_expected_face_landmarks.pbtxt","portrait_expected_face_landmarks.pbtxt")
        target=parse_points(expected)
        data=analyze(image,"photo")
        actual=np.array([[p["x"],p["y"]] for p in data["face"]])
        assert actual.shape==target.shape==(478,2),(actual.shape,target.shape)
        error=np.abs(actual-target)
        distances=np.linalg.norm(actual-target,axis=1)
        report.update(points=len(actual),image_sha256=hashlib.sha256(image).hexdigest(),
                      expected_sha256=hashlib.sha256(expected).hexdigest(),
                      model_sha256=hashlib.sha256((ROOT/"models/face_landmarker.task").read_bytes()).hexdigest(),
                      max_abs_xy=float(error.max()),mean_euclidean=float(distances.mean()),
                      p95_euclidean=float(np.percentile(distances,95)),margin_per_axis=0.03)
        # The upstream face_landmarker_test uses 0.03 on each normalized x/y component.
        assert error.max()<=0.03, report
        report["status"]="passed"
    except Exception as exc:
        report["error"]=repr(exc)
        raise
    finally:
        (WORK/"face-reference-results.json").write_text(json.dumps(report,indent=2),encoding="utf8")
        print(json.dumps(report,indent=2))
if __name__=="__main__": main()
