"""Evaluate a trained model on the TEST split and merge real metrics into its experiment JSON."""
import argparse, json, os
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--experiment", required=True); ap.add_argument("--data", required=True)
    ap.add_argument("--device", default=""); a = ap.parse_args()
    from ultralytics import YOLO
    p = Path(a.experiment); exp = json.loads(p.read_text(encoding="utf-8"))
    model = YOLO(exp["artifact_path"])
    r = model.val(data=a.data, split="test", device=a.device, plots=True)
    exp["metrics"] = {"precision": float(r.box.mp), "recall": float(r.box.mr), "map50": float(r.box.map50),
                      "map50_95": float(r.box.map), "speed_ms": {k: float(v) for k, v in r.speed.items()},
                      "model_size_mb": round(os.path.getsize(exp["artifact_path"]) / 1e6, 2)}
    exp["state"] = "evaluated"; exp["evaluated_on"] = "test split"
    p.write_text(json.dumps(exp, indent=1), encoding="utf-8"); print(json.dumps(exp["metrics"], indent=1))


if __name__ == "__main__":
    main()
