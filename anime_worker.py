"""Adapter for hysts/anime-face-detector 0.1.0, no custom inference."""
import json, sys
from anime_face_detector import create_detector
import cv2
import numpy as np

def main():
    detector = create_detector("yolov3", device="cpu")
    if sys.argv[1:] == ["--check"]:
        print("Anime Face Detector model load OK")
        return
    img = cv2.imdecode(np.frombuffer(sys.stdin.buffer.read(), dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Invalid image")
    h, w = img.shape[:2]
    preds = detector(img)
    if len(preds) > 1:
        raise ValueError("Multiple anime faces detected")
    result = [{"x": float(x/w), "y": float(y/h), "score": float(s)}
              for x, y, s in preds[0]["keypoints"]] if preds else []
    print(json.dumps(result, allow_nan=False))

if __name__ == "__main__":
    main()
