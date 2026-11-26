"""Prepare an evaluated model for FixForward. Works for YOLO (.pt) and Faster R-CNN/SSD (.pth + model.json).
Prints the files to copy, the two .env lines, and the SQL that registers it. (You can also import the experiment JSON on the
admin 'Model comparison' page, which does the same registration through the API.) Uses only real experiment data."""
import argparse, json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--experiment", required=True); ap.add_argument("--org", required=True)
    ap.add_argument("--version", required=True); ap.add_argument("--dataset", required=True); a = ap.parse_args()
    e = json.loads(Path(a.experiment).read_text(encoding="utf-8")); q = lambda s: "'" + str(s).replace("'", "''") + "'"
    art = Path(e["artifact_path"]); files = [art] + ([art.parent / "model.json"] if art.suffix == ".pth" else [])
    print("-- 1) copy into backend/models/ :")
    for f in files: print("--    " + str(f))
    print(f"insert into model_registry(organization_id,architecture,version,dataset,state,train_config,seed,metrics,artifact_path,code_version,trained_at)\n"
          f"values ({q(a.org)},{q(e['architecture'])},{q(a.version)},{q(a.dataset)},'deployed',{q(json.dumps(e['config']))}::jsonb,"
          f"{e['seed']},{q(json.dumps(e.get('metrics')))}::jsonb,{q('models/' + art.name)},{q(e['code_version'])},{q(e['trained_at'])});")
    print("\n-- 2) add to backend/.env:\nCV_MODEL_PATH=models/" + art.name + f"\nCV_MODEL_VERSION={a.version}")


if __name__ == "__main__":
    main()
