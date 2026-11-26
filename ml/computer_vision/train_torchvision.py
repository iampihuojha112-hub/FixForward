"""Faster R-CNN / SSD training + evaluation on a YOLO-format dataset (the output of make_splits.py).
  python train_torchvision.py train    --config configs/example_torchvision.yaml
  python train_torchvision.py evaluate --experiment experiments/frcnn_baseline.json --data D:\\prepared\\mbdd\\dataset.yaml
Needs: pip install torch torchvision torchmetrics pycocotools pyyaml pillow.   NOT run on real data by the author.
The pure helpers (read_yolo_labels, iou, precision_recall_at_iou) have unit tests; the torch parts are untested."""
import argparse, json, os, random, subprocess, time
from pathlib import Path

ARCHS = ("fasterrcnn_resnet50_fpn", "ssd300_vgg16", "ssdlite320_mobilenet_v3_large")


def read_yolo_labels(path, w, h):
    """YOLO txt -> [(class_id, x1, y1, x2, y2)] in pixels. Invalid lines are skipped."""
    out = []
    p = Path(path)
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        t = line.split()
        if len(t) != 5:
            continue
        try:
            c = int(t[0]); cx, cy, bw, bh = (float(v) for v in t[1:])
        except ValueError:
            continue
        x1, y1, x2, y2 = (cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h
        if x2 > x1 and y2 > y1:
            out.append((c, x1, y1, x2, y2))
    return out


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy; ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def precision_recall_at_iou(preds, gts, iou_thr=0.5, score_thr=0.25):
    """preds: per image [(cls, score, x1,y1,x2,y2)], gts: per image [(cls,x1,y1,x2,y2)]. Greedy matching by score."""
    tp = fp = fn = 0
    for P, G in zip(preds, gts):
        used = set()
        for p in sorted((q for q in P if q[1] >= score_thr), key=lambda q: -q[1]):
            best, bj = 0.0, -1
            for j, g in enumerate(G):
                if j in used or g[0] != p[0]:
                    continue
                v = iou(p[2:], g[1:])
                if v > best:
                    best, bj = v, j
            if best >= iou_thr:
                tp += 1; used.add(bj)
            else:
                fp += 1
        fn += len(G) - len(used)
    prec = tp / (tp + fp) if tp + fp else 0.0; rec = tp / (tp + fn) if tp + fn else 0.0
    return prec, rec


def build_model(arch, num_classes, pretrained=False):
    """num_classes EXCLUDES background. Torchvision labels are 1..n (0 = background)."""
    from torchvision.models import detection as D
    n = num_classes + 1
    if arch == "fasterrcnn_resnet50_fpn":
        m = D.fasterrcnn_resnet50_fpn(weights="DEFAULT" if pretrained else None, weights_backbone=None)
        from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
        m.roi_heads.box_predictor = FastRCNNPredictor(m.roi_heads.box_predictor.cls_score.in_features, n)
        return m
    if arch == "ssd300_vgg16":
        return D.ssd300_vgg16(weights=None, weights_backbone=None, num_classes=n)
    if arch == "ssdlite320_mobilenet_v3_large":
        return D.ssdlite320_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=n)
    raise ValueError(f"unknown architecture {arch}; choose one of {ARCHS}")


def _load_yaml(p):
    import yaml
    return yaml.safe_load(Path(p).read_text(encoding="utf-8"))


def _split_items(data_yaml, split):
    cfg = _load_yaml(data_yaml); root = Path(cfg["path"])
    imgs = sorted((root / cfg[split]).glob("*")); names = cfg["names"]
    names = [names[k] for k in sorted(names)] if isinstance(names, dict) else list(names)
    return [(i, root / "labels" / split / f"{i.stem}.txt") for i in imgs if i.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")], names


def _tensorize(items):
    import torch
    from PIL import Image
    import torchvision.transforms.functional as F
    out = []
    for img_p, lab_p in items:
        im = Image.open(img_p).convert("RGB"); w, h = im.size
        g = read_yolo_labels(lab_p, w, h)
        boxes = torch.tensor([x[1:] for x in g], dtype=torch.float32).reshape(-1, 4)
        labels = torch.tensor([x[0] + 1 for x in g], dtype=torch.int64)
        out.append((F.to_tensor(im), {"boxes": boxes, "labels": labels}, g))
    return out


def _git_rev():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


def train(cfg_path):
    import torch
    cfg = _load_yaml(cfg_path); random.seed(cfg["seed"]); torch.manual_seed(cfg["seed"])
    tr, names = _split_items(cfg["data"], "train"); va, _ = _split_items(cfg["data"], "val")
    dev = torch.device("cuda" if torch.cuda.is_available() and cfg.get("device", "") != "cpu" else "cpu")
    model = build_model(cfg["architecture"], len(names), cfg.get("pretrained", False)).to(dev)
    opt = torch.optim.SGD([p for p in model.parameters() if p.requires_grad], lr=cfg.get("lr", 0.005), momentum=0.9, weight_decay=5e-4)
    out = Path(cfg["project"]) / cfg["experiment_name"]; out.mkdir(parents=True, exist_ok=True)
    best, bad, t0 = -1.0, 0, time.time()
    for ep in range(cfg["epochs"]):
        model.train(); random.shuffle(tr); total = 0.0
        for i in range(0, len(tr), cfg["batch"]):
            batch = _tensorize(tr[i:i + cfg["batch"]])
            batch = [b for b in batch if len(b[1]["boxes"])] or batch
            imgs = [b[0].to(dev) for b in batch]; tg = [{k: v.to(dev) for k, v in b[1].items()} for b in batch]
            loss = sum(model(imgs, tg).values()); opt.zero_grad(); loss.backward(); opt.step(); total += float(loss)
        score = _val_map50(model, va, dev)
        print(f"epoch {ep + 1}/{cfg['epochs']} loss={total:.3f} val_mAP50={score:.4f}")
        if score > best:
            best, bad = score, 0
            torch.save(model.state_dict(), out / "best.pth")
            (out / "model.json").write_text(json.dumps({"architecture": cfg["architecture"], "classes": names}), encoding="utf-8")
        else:
            bad += 1
            if bad >= cfg.get("patience", 10):
                print("early stopping"); break
    exp = {"experiment_name": cfg["experiment_name"], "architecture": cfg["architecture"], "config": cfg, "seed": cfg["seed"],
           "code_version": _git_rev(), "artifact_path": str(out / "best.pth"), "state": "trained",
           "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "training_seconds": round(time.time() - t0, 1)}
    p = Path("ml/computer_vision/experiments") / f"{cfg['experiment_name']}.json"; p.write_text(json.dumps(exp, indent=1), encoding="utf-8"); print("saved", p)


def _predict_all(model, items, dev):
    import torch
    model.eval(); preds, gts, tgs, lat = [], [], [], []
    with torch.no_grad():
        for i in range(0, len(items), 4):
            batch = _tensorize(items[i:i + 4]); t = time.time()
            res = model([b[0].to(dev) for b in batch]); lat.append((time.time() - t) / len(batch) * 1000)
            for r, b in zip(res, batch):
                preds.append([(int(l) - 1, float(s), *map(float, bx)) for bx, l, s in zip(r["boxes"].cpu(), r["labels"].cpu(), r["scores"].cpu())])
                gts.append(b[2]); tgs.append(b[1])
    return preds, gts, tgs, lat


def _val_map50(model, items, dev):
    import torch
    from torchmetrics.detection import MeanAveragePrecision
    preds, gts, tgs, _ = _predict_all(model, items, dev)
    m = MeanAveragePrecision(iou_thresholds=[0.5])
    m.update([{"boxes": torch.tensor([p[2:] for p in P], dtype=torch.float32).reshape(-1, 4), "scores": torch.tensor([p[1] for p in P]),
               "labels": torch.tensor([p[0] + 1 for p in P], dtype=torch.int64)} for P in preds], [{k: v for k, v in t.items()} for t in tgs])
    return float(m.compute()["map_50"])


def evaluate(exp_path, data_yaml, device=""):
    import torch
    from torchmetrics.detection import MeanAveragePrecision
    p = Path(exp_path); exp = json.loads(p.read_text(encoding="utf-8"))
    meta = json.loads((Path(exp["artifact_path"]).parent / "model.json").read_text(encoding="utf-8"))
    dev = torch.device("cuda" if torch.cuda.is_available() and device != "cpu" else "cpu")
    model = build_model(meta["architecture"], len(meta["classes"])).to(dev); model.load_state_dict(torch.load(exp["artifact_path"], map_location=dev))
    te, _ = _split_items(data_yaml, "test"); preds, gts, tgs, lat = _predict_all(model, te, dev)
    pr, rc = precision_recall_at_iou(preds, gts)
    m = MeanAveragePrecision(iou_thresholds=[0.5] + [round(0.5 + 0.05 * k, 2) for k in range(1, 10)])
    m.update([{"boxes": torch.tensor([q[2:] for q in P], dtype=torch.float32).reshape(-1, 4), "scores": torch.tensor([q[1] for q in P]),
               "labels": torch.tensor([q[0] + 1 for q in P], dtype=torch.int64)} for P in preds], list(tgs))
    r = m.compute()
    exp["metrics"] = {"precision": pr, "recall": rc, "map50": float(r["map_50"]), "map50_95": float(r["map"]),
                      "speed_ms": {"inference": sum(lat) / len(lat)}, "model_size_mb": round(os.path.getsize(exp["artifact_path"]) / 1e6, 2)}
    exp["state"] = "evaluated"; exp["evaluated_on"] = "test split"
    p.write_text(json.dumps(exp, indent=1), encoding="utf-8"); print(json.dumps(exp["metrics"], indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("train"); a.add_argument("--config", required=True)
    b = sp.add_parser("evaluate"); b.add_argument("--experiment", required=True); b.add_argument("--data", required=True); b.add_argument("--device", default="")
    x = ap.parse_args()
    train(x.config) if x.cmd == "train" else evaluate(x.experiment, x.data, x.device)
