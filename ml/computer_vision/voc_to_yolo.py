"""Convert Pascal VOC XML annotations to YOLO txt. Never touches the source files (writes to --out).
You must supply the class map: nothing is guessed.   Example class map (JSON):  {"crack": 0, "spalling": 1}"""
import argparse, json, sys
import xml.etree.ElementTree as ET
from pathlib import Path


def voc_xml_to_yolo(xml_text: str, class_map: dict):
    """Returns (lines, skipped_names). Boxes are clipped to the image; invalid boxes are skipped."""
    root = ET.fromstring(xml_text)
    size = root.find("size")
    w, h = float(size.find("width").text), float(size.find("height").text)
    if w <= 0 or h <= 0:
        raise ValueError("invalid image size in annotation")
    lines, skipped = [], []
    for obj in root.findall("object"):
        name = obj.find("name").text.strip()
        if name not in class_map:
            skipped.append(name)
            continue
        b = obj.find("bndbox")
        x1, y1, x2, y2 = (float(b.find(t).text) for t in ("xmin", "ymin", "xmax", "ymax"))
        x1, x2 = max(0.0, min(x1, w)), max(0.0, min(x2, w))
        y1, y2 = max(0.0, min(y1, h)), max(0.0, min(y2, h))
        if x2 <= x1 or y2 <= y1:
            skipped.append(f"{name}(invalid box)")
            continue
        lines.append(f"{class_map[name]} {(x1 + x2) / 2 / w:.6f} {(y1 + y2) / 2 / h:.6f} {(x2 - x1) / w:.6f} {(y2 - y1) / h:.6f}")
    return lines, skipped


def validate_yolo_line(line: str, n_classes: int) -> bool:
    p = line.split()
    if len(p) != 5:
        return False
    try:
        c = int(p[0]); vals = [float(v) for v in p[1:]]
    except ValueError:
        return False
    return 0 <= c < n_classes and all(0.0 <= v <= 1.0 for v in vals)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotations", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--class-map", required=True, help="JSON file: {class_name: index}")
    a = ap.parse_args()
    cmap = json.loads(Path(a.class_map).read_text(encoding="utf-8"))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    unknown, done = {}, 0
    for x in sorted(Path(a.annotations).glob("*.xml")):
        lines, skipped = voc_xml_to_yolo(x.read_text(encoding="utf-8"), cmap)
        (out / f"{x.stem}.txt").write_text("\n".join(lines), encoding="utf-8")
        for s in skipped:
            unknown[s] = unknown.get(s, 0) + 1
        done += 1
    print(f"converted {done} files -> {out}")
    if unknown:
        print("SKIPPED object names (not in your class map):", json.dumps(unknown, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
