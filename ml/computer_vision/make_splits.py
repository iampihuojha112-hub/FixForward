"""Reproducible leakage-safe train/val/test split. Exact duplicates AND near duplicates (average hash)
are grouped and kept in the SAME split. Originals are only read; copies go to --out.
Writes: <out>/images/{train,val,test}, <out>/labels/{train,val,test}, <out>/split_manifest.json, <out>/dataset.yaml"""
import argparse, hashlib, json, random, shutil
from pathlib import Path
from PIL import Image

EXT = {".jpg", ".jpeg", ".png", ".webp"}


def ahash(path: Path, size=8) -> int:
    im = Image.open(path).convert("L").resize((size, size))
    px = list(im.tobytes()); avg = sum(px) / len(px)
    return sum(1 << i for i, p in enumerate(px) if p > avg)


def group_images(paths, hamming=4):
    """Union-find over exact hash and near-duplicate average-hash (Hamming distance <= hamming)."""
    parent = list(range(len(paths)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    def union(a, b): parent[find(a)] = find(b)
    sha = {}
    for i, p in enumerate(paths):
        sha.setdefault(hashlib.sha256(p.read_bytes()).hexdigest(), []).append(i)
    for idxs in sha.values():
        for j in idxs[1:]: union(idxs[0], j)
    hs = [ahash(p) for p in paths]
    for i in range(len(paths)):
        for j in range(i + 1, len(paths)):
            if bin(hs[i] ^ hs[j]).count("1") <= hamming: union(i, j)
    groups = {}
    for i in range(len(paths)): groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def split_groups(groups, seed, ratios=(0.8, 0.1, 0.1)):
    rng = random.Random(seed); g = sorted(groups); rng.shuffle(g)
    total = sum(len(x) for x in g); out = {"train": [], "val": [], "test": []}
    for grp in g:
        n_train, n_val = len(out["train"]), len(out["val"])
        if n_train < ratios[0] * total: out["train"].extend(grp)
        elif n_val < ratios[1] * total: out["val"].extend(grp)
        else: out["test"].extend(grp)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True); ap.add_argument("--labels", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--classes", required=True, help="JSON list of class names")
    ap.add_argument("--seed", type=int, default=42); ap.add_argument("--hamming", type=int, default=4)
    a = ap.parse_args()
    imgs = sorted(p for p in Path(a.images).rglob("*") if p.suffix.lower() in EXT)
    pairs = [(p, Path(a.labels) / f"{p.stem}.txt") for p in imgs]
    missing = [str(p) for p, l in pairs if not l.exists()]
    pairs = [(p, l) for p, l in pairs if l.exists()]
    groups = group_images([p for p, _ in pairs], a.hamming)
    sp = split_groups(groups, a.seed)
    out = Path(a.out); manifest = {"seed": a.seed, "hamming": a.hamming, "images_without_label": missing, "splits": {}}
    for name, idxs in sp.items():
        (out / "images" / name).mkdir(parents=True, exist_ok=True); (out / "labels" / name).mkdir(parents=True, exist_ok=True)
        for i in idxs:
            p, l = pairs[i]; shutil.copy2(p, out / "images" / name / p.name); shutil.copy2(l, out / "labels" / name / l.name)
        manifest["splits"][name] = [pairs[i][0].name for i in idxs]
    (out / "split_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    names = json.loads(Path(a.classes).read_text(encoding="utf-8"))
    (out / "dataset.yaml").write_text(f"path: {out.resolve().as_posix()}\ntrain: images/train\nval: images/val\ntest: images/test\n"
                                      f"names: {json.dumps(names, ensure_ascii=False)}\n", encoding="utf-8")
    print({k: len(v) for k, v in sp.items()}, "| images without label:", len(missing))


if __name__ == "__main__":
    main()
