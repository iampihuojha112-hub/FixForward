"""Computer Vision inference. No trained model -> clear 'not configured' state. NEVER simulates predictions."""
import io
import os
from functools import lru_cache
from PIL import Image, UnidentifiedImageError
from ..core.config import get_settings

NOT_CONFIGURED = "Computer Vision model is not configured or loaded."


class CVUnavailable(Exception):
    pass


def _load_tv(path: str):
    """Faster R-CNN / SSD saved by ml/computer_vision/train_torchvision.py (best.pth + model.json next to it)."""
    import json
    try:
        import torch
        from torchvision.models import detection as D
        from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
    except ImportError as e:
        raise CVUnavailable("torch/torchvision are not installed (pip install -r requirements-ml.txt)") from e
    with open(os.path.join(os.path.dirname(path), "model.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    n = len(meta["classes"]) + 1
    a = meta["architecture"]
    if a == "fasterrcnn_resnet50_fpn":
        m = D.fasterrcnn_resnet50_fpn(weights=None, weights_backbone=None)
        m.roi_heads.box_predictor = FastRCNNPredictor(m.roi_heads.box_predictor.cls_score.in_features, n)
    elif a == "ssd300_vgg16":
        m = D.ssd300_vgg16(weights=None, weights_backbone=None, num_classes=n)
    elif a == "ssdlite320_mobilenet_v3_large":
        m = D.ssdlite320_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=n)
    else:
        raise CVUnavailable(f"Unknown architecture in model.json: {a}")
    m.load_state_dict(torch.load(path, map_location="cpu"))
    m.eval()
    return m, meta["classes"]


def _predict_tv(path: str, img, conf: float):
    import torch
    import torchvision.transforms.functional as F
    model, classes = _load_cached_tv(path)
    with torch.no_grad():
        r = model([F.to_tensor(img)])[0]
    return [{"label": classes[int(l) - 1], "confidence": round(float(s), 4), "box": [round(float(v), 1) for v in b.tolist()]}
            for b, l, s in zip(r["boxes"], r["labels"], r["scores"]) if float(s) >= conf and 1 <= int(l) <= len(classes)]


@lru_cache
def _load_cached_tv(path: str):
    return _load_tv(path)


@lru_cache
def _load(path: str):
    try:
        from ultralytics import YOLO  # optional dependency (requirements-ml.txt)
    except ImportError as e:
        raise CVUnavailable("ultralytics is not installed (pip install -r requirements-ml.txt)") from e
    return YOLO(path)


def status() -> dict:
    s = get_settings()
    if not s.cv_model_path:
        return {"state": "not_configured", "message": NOT_CONFIGURED}
    if not os.path.isfile(s.cv_model_path):
        return {"state": "unavailable", "message": "CV_MODEL_PATH is set but the file does not exist."}
    if s.cv_model_path.endswith(".pth") and not os.path.isfile(os.path.join(os.path.dirname(s.cv_model_path), "model.json")):
        return {"state": "unavailable", "message": "model.json must sit next to the .pth file (it is written by train_torchvision.py)."}
    return {"state": "configured", "version": s.cv_model_version or "unversioned"}


def predict(image_bytes: bytes, conf: float = 0.05) -> dict:
    st = status()
    if st["state"] != "configured":
        raise CVUnavailable(st["message"])
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.verify()
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise ValueError("Unsupported or corrupted image")
    path = get_settings().cv_model_path
    if path.endswith(".pth"):
        return {"model_version": st["version"], "width": img.width, "height": img.height, "detections": _predict_tv(path, img, conf)}
    model = _load(path)
    res = model.predict(img, conf=conf, verbose=False)[0]
    dets = [{"label": res.names[int(b.cls)], "confidence": round(float(b.conf), 4),
             "box": [round(float(v), 1) for v in b.xyxy[0].tolist()]} for b in res.boxes]
    return {"model_version": st["version"], "width": img.width, "height": img.height, "detections": dets}
