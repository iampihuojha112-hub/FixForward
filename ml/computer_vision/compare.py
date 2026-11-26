"""Build a comparison table from experiment JSONs (only experiments that have real metrics)."""
import json, sys
from pathlib import Path


def build_table(folder="ml/computer_vision/experiments"):
    rows = []
    for f in sorted(Path(folder).glob("*.json")):
        e = json.loads(f.read_text(encoding="utf-8")); m = e.get("metrics")
        if m: rows.append((e["experiment_name"], e["architecture"], m["precision"], m["recall"], m["map50"], m["map50_95"],
                           m["speed_ms"].get("inference"), m["model_size_mb"]))
    head = "| experiment | architecture | P | R | mAP50 | mAP50-95 | inference ms | size MB |\n|---|---|---|---|---|---|---|---|\n"
    return head + "\n".join(f"| {r[0]} | {r[1]} | {r[2]:.3f} | {r[3]:.3f} | {r[4]:.3f} | {r[5]:.3f} | {r[6]:.1f} | {r[7]} |" for r in rows)


if __name__ == "__main__":
    print(build_table(*sys.argv[1:2]))
