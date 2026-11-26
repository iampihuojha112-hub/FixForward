import csv, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "computer_vision"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "duplicate_detection"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rag"))
import voc_to_yolo as v, make_splits as ms
import importlib.util
_spec = importlib.util.spec_from_file_location('dup_eval', Path(__file__).resolve().parents[1] / 'duplicate_detection' / 'evaluate.py')
dup_eval = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(dup_eval)

XML = """<annotation><size><width>200</width><height>100</height></size>
<object><name>crack</name><bndbox><xmin>20</xmin><ymin>10</ymin><xmax>120</xmax><ymax>60</ymax></bndbox></object>
<object><name>mystery</name><bndbox><xmin>1</xmin><ymin>1</ymin><xmax>5</xmax><ymax>5</ymax></bndbox></object>
<object><name>crack</name><bndbox><xmin>50</xmin><ymin>50</ymin><xmax>50</xmax><ymax>60</ymax></bndbox></object></annotation>"""


def test_voc_conversion_math_and_skips():
    lines, skipped = v.voc_xml_to_yolo(XML, {"crack": 0})
    assert lines == ["0 0.350000 0.350000 0.500000 0.500000"]
    assert "mystery" in skipped and any("invalid" in s for s in skipped)
    assert v.validate_yolo_line(lines[0], 1) and not v.validate_yolo_line("3 0.5 0.5 0.1 0.1", 2) and not v.validate_yolo_line("0 1.5 .5 .1 .1", 1)


def test_voc_never_invents_class_ids():
    lines, skipped = v.voc_xml_to_yolo(XML, {})
    assert lines == [] and skipped.count("crack") == 2 and "mystery" in skipped


def _img(path, color, size=(64, 64), noise=None):
    im = Image.new("RGB", size, color)
    if noise:
        for i in range(0, 64, 2): im.putpixel((i, i), noise)
    im.save(path)


def test_split_is_reproducible_and_leak_free(tmp_path):
    imgs, labels = tmp_path / "i", tmp_path / "l"; imgs.mkdir(); labels.mkdir()
    # 10 distinct images; image 'dup' is an exact copy of 'a0'
    for n in range(10):
        im = Image.new("L", (64, 64)); im.putdata([((x * (n + 3) + y * (n * 7 + 1)) % 256) for y in range(64) for x in range(64)])
        im.convert("RGB").save(imgs / f"a{n}.png"); (labels / f"a{n}.txt").write_text("0 .5 .5 .1 .1")
    (imgs / "dup.png").write_bytes((imgs / "a0.png").read_bytes()); (labels / "dup.txt").write_text("0 .5 .5 .1 .1")
    paths = sorted(imgs.glob("*.png")); groups = ms.group_images(paths)
    s1, s2 = ms.split_groups(groups, 7), ms.split_groups(groups, 7)
    assert s1 == s2
    where = {paths[i].name: k for k, idxs in s1.items() for i in idxs}
    assert where["dup.png"] == where["a0.png"]            # duplicates never cross splits
    assert sum(len(x) for x in s1.values()) == len(paths)


def test_dup_eval_runs_on_synthetic_sample_and_is_sane():
    d = Path(__file__).resolve().parents[1] / "duplicate_detection" / "sample"
    rep = list(csv.DictReader(open(d / "reports.csv", encoding="utf-8")))
    pairs = [(r["id_a"], r["id_b"], r["label"]) for r in csv.DictReader(open(d / "pairs.csv", encoding="utf-8"))]
    res = dup_eval.evaluate([r["id"] for r in rep], [r["text"] for r in rep], pairs, "tfidf_char")
    assert 0 <= res["test_f1"] <= 1 and 0 <= res["MRR"] <= 1 and res["P@1"] >= 0
    assert dup_eval.prf([1, 0, 1], [1, 1, 0]) == (0.5, 0.5, 0.5)


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def test_torchvision_pure_helpers(tmp_path):
    tv = _load(Path(__file__).resolve().parents[1] / "computer_vision" / "train_torchvision.py", "tv")
    lab = tmp_path / "a.txt"; lab.write_text("1 0.5 0.5 0.2 0.4\nbad line\n0 0.1 0.1 0 0\n")
    got = tv.read_yolo_labels(lab, 100, 200)
    assert got == [(1, 40.0, 60.0, 60.0, 140.0)]                       # bad + zero-size lines skipped
    assert tv.iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0 and tv.iou((0, 0, 10, 10), (20, 20, 30, 30)) == 0.0
    gts = [[(0, 0, 0, 10, 10), (1, 50, 50, 60, 60)]]
    preds = [[(0, 0.9, 0, 0, 10, 10), (1, 0.8, 0, 0, 5, 5), (0, 0.1, 20, 20, 30, 30)]]
    p, r = tv.precision_recall_at_iou(preds, gts)
    assert (p, r) == (0.5, 0.5)                                         # 1 TP, 1 FP (low-score box ignored), 1 FN


def test_faithfulness_heuristics():
    f = _load(Path(__file__).resolve().parents[1] / "rag" / "faithfulness.py", "faith")
    chunks = [{"title": "m.pdf", "page": 4, "content": "Seal the damp wall using a waterproof membrane after drying the plaster fully."}]
    good = "Seal the damp wall using a waterproof membrane after drying the plaster [1]."
    bad = "Replace the entire roof with titanium sheets imported from abroad [3]."
    assert f.citation_validity(good, 1)["invalid"] == [] and f.citation_validity(bad, 1)["invalid"] == [3]
    assert f.groundedness(good, chunks) == 1.0 and f.groundedness(bad, chunks) == 0.0
    assert f.abstained("The knowledge base does not contain enough information.") and not f.abstained(good)
    s = f.score([{"answer": good, "chunks": chunks}, {"answer": "There is not enough information.", "chunks": [], "expect_abstain": True}])
    assert s["abstention_correct"] == 1.0 and s["citation_validity"] == 1.0


def test_yolo_and_torchvision_experiments_share_one_schema(tmp_path):
    """compare.py and register_model.py must accept experiment files from BOTH training pipelines."""
    import json as _json, subprocess, sys as _sys
    cv = Path(__file__).resolve().parents[1] / "computer_vision"
    common = {"seed": 1, "code_version": "abc", "state": "evaluated", "trained_at": "2026-01-01T00:00:00", "config": {"epochs": 1}}
    yolo = {**common, "experiment_name": "y", "architecture": "yolov8n.pt", "artifact_path": "runs/y/weights/best.pt",
            "metrics": {"precision": .5, "recall": .4, "map50": .45, "map50_95": .3, "speed_ms": {"preprocess": 1.0, "inference": 12.0, "postprocess": 2.0}, "model_size_mb": 6.2}}
    tv = {**common, "experiment_name": "f", "architecture": "fasterrcnn_resnet50_fpn", "artifact_path": "runs/f/best.pth",
          "metrics": {"precision": .6, "recall": .5, "map50": .55, "map50_95": .35, "speed_ms": {"inference": 180.0}, "model_size_mb": 160.0}}
    (tmp_path / "y.json").write_text(_json.dumps(yolo)); (tmp_path / "f.json").write_text(_json.dumps(tv))
    comp = _load(cv / "compare.py", "cmp").build_table(str(tmp_path))
    assert "yolov8n.pt" in comp and "fasterrcnn_resnet50_fpn" in comp and "180.0" in comp and "12.0" in comp
    out = subprocess.run([_sys.executable, str(cv / "register_model.py"), "--experiment", str(tmp_path / "f.json"), "--org", "o", "--version", "v1", "--dataset", "d"], capture_output=True, text=True).stdout
    assert "model.json" in out and "CV_MODEL_PATH=models/best.pth" in out
    out = subprocess.run([_sys.executable, str(cv / "register_model.py"), "--experiment", str(tmp_path / "y.json"), "--org", "o", "--version", "v1", "--dataset", "d"], capture_output=True, text=True).stdout
    assert "model.json" not in out and "CV_MODEL_PATH=models/best.pt" in out
