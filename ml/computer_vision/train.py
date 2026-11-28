"""Train an ultralytics YOLO model from a YAML config. Supports --resume. Records the run as experiment JSON.
Metrics come ONLY from the real validation results ultralytics produced."""
import argparse, json, subprocess, time
from pathlib import Path
import yaml


def git_rev():
    try: return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception: return "unknown"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--config", required=True); ap.add_argument("--resume", action="store_true")
    a = ap.parse_args(); cfg = yaml.safe_load(Path(a.config).read_text(encoding="utf-8"))
    from ultralytics import YOLO
    runs = Path(cfg["project"])
    if not runs.is_absolute():
        runs = Path.cwd() / runs
    name = cfg["experiment_name"]
    if a.resume:
        model = YOLO(str(runs / name / "weights" / "last.pt")); model.train(resume=True)
    else:
        model = YOLO(cfg["model"])
        t0 = time.time()
        model.train(task="detect", data=cfg["data"], epochs=cfg["epochs"], imgsz=cfg["imgsz"], batch=cfg["batch"], seed=cfg["seed"],
                    device=cfg.get("device", ""), patience=cfg.get("patience", 10), project=str(runs), name=name, exist_ok=True)
    best = runs / name / "weights" / "best.pt"
    exp = {"experiment_name": name, "architecture": cfg["model"], "config": cfg, "seed": cfg["seed"], "code_version": git_rev(),
           "artifact_path": str(best), "state": "trained", "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "training_seconds": round(time.time() - t0, 1) if not a.resume else None}
    out = Path("ml/computer_vision/experiments") / f"{name}.json"
    out.write_text(json.dumps(exp, indent=1), encoding="utf-8"); print("saved", out)


if __name__ == "__main__":
    main()
