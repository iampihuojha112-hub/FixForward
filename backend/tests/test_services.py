from datetime import datetime, timedelta, timezone
import pytest
from app.services.priority import compute_priority
from app.services.risk import detect_recurring
from app.services.chunking import chunk_pages
from app.services.duplicates import find_candidates
from app.services.retrieval import rrf
from app.services import documents as docs, cv


def test_priority_is_explained_and_bounded():
    r = compute_priority(5, True, 10, related_reports=9, recurring=True)
    assert r.score <= 100 and r.level == "critical"
    assert sum(p["points"] for p in r.explanation) == r.score
    assert {p["factor"] for p in r.explanation} == {"severity", "safety", "category", "related_reports", "recurrence"}


def test_priority_low():
    assert compute_priority(1, False, 0).level == "low"


NOW = datetime(2026, 11, 24, tzinfo=timezone.utc)
CATS = {"c1": {"key": "water_leak", "risk_group": "moisture"}, "c2": {"key": "wall_damage", "risk_group": "moisture"},
        "c3": {"key": "road_surface", "risk_group": None}}


def rep(i, cat, loc, days_ago):
    return {"id": f"r{i}", "category_id": cat, "location_id": loc, "created_at": (NOW - timedelta(days=days_ago)).isoformat()}


def test_risk_groups_related_categories_at_same_location():
    reps = [rep(1, "c1", "L1", 50), rep(2, "c2", "L1", 20), rep(3, "c1", "L1", 5), rep(4, "c1", "L2", 3)]
    a = detect_recurring(reps, CATS, now=NOW, window_days=60, min_reports=3)
    assert len(a) == 1 and set(a[0]["report_ids"]) == {"r1", "r2", "r3"}
    assert a[0]["categories"] == ["wall_damage", "water_leak"] and a[0]["trend"] == "increasing"
    assert "not a confirmed diagnosis" in a[0]["explanation"]


def test_risk_respects_window_and_threshold():
    reps = [rep(1, "c1", "L1", 200), rep(2, "c1", "L1", 190), rep(3, "c1", "L1", 5)]
    assert detect_recurring(reps, CATS, now=NOW, window_days=60, min_reports=3) == []


def test_risk_uses_coordinates_when_no_location():
    reps = [{"id": f"g{i}", "category_id": "c3", "location_id": None, "latitude": 12.97161, "longitude": 77.5946,
             "created_at": (NOW - timedelta(days=i)).isoformat()} for i in range(1, 4)]
    a = detect_recurring(reps, CATS, now=NOW)
    assert len(a) == 1 and a[0]["location_id"] is None


def test_chunking_overlap_and_pages():
    words = " ".join(f"w{i}" for i in range(400))
    ch = chunk_pages([(1, "Heading\n" + words), (2, "short page")], "doc", size=100, overlap=20)
    assert ch[0]["page"] == 1 and ch[-1]["page"] == 2 and ch[0]["section"] == "Heading"
    assert ch[0]["content"].split()[-20:] == ch[1]["content"].split()[:20]
    with pytest.raises(ValueError):
        chunk_pages([(1, "x")], "d", size=10, overlap=10)


def test_chunking_kannada_hindi_text():
    ch = chunk_pages([(1, "ನೀರಿನ ಸೋರಿಕೆ ಗೋಡೆಯಲ್ಲಿ ಕಂಡುಬಂದಿದೆ " * 5), (2, "दीवार में नमी है " * 5)], "d", size=8, overlap=2)
    assert len(ch) >= 2


def test_duplicates_find_similar_and_ignore_unrelated():
    base = {"id": "n", "title": "Water leaking from ceiling", "description": "Ceiling leak in corridor near lab",
            "category_id": "c1", "location_id": "L1", "created_at": NOW.isoformat()}
    ex = [{"id": "a", "title": "Ceiling water leak", "description": "Leak in the lab corridor ceiling", "category_id": "c1",
           "location_id": "L1", "created_at": NOW.isoformat()},
          {"id": "b", "title": "Broken street light", "description": "Lamp outside gate is dark", "category_id": "c3",
           "location_id": "L9", "created_at": NOW.isoformat()}]
    out = find_candidates(base, ex)
    assert [o["other_report_id"] for o in out] == ["a"]


def test_duplicates_never_includes_itself_and_handles_empty():
    r = {"id": "n", "title": "abc def", "description": "ghi jkl", "created_at": NOW.isoformat()}
    assert find_candidates(r, [r]) == []


def test_rrf_prefers_items_in_both_lists():
    v = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    k = [{"id": "c"}, {"id": "a"}]
    assert [x["id"] for x in rrf(v, k, k=2)] == ["a", "c"]


def test_document_extract_txt_and_rejections():
    assert docs.extract_pages("a.txt", b"hello world")[0][0] == 1
    with pytest.raises(docs.ExtractError):
        docs.extract_pages("a.exe", b"x")
    with pytest.raises(docs.ExtractError):
        docs.extract_pages("a.pdf", b"not a pdf")


def test_cv_never_simulates_predictions(monkeypatch):
    monkeypatch.setenv("CV_MODEL_PATH", "")
    from app.core.config import get_settings
    get_settings.cache_clear()
    assert cv.status()["message"] == "Computer Vision model is not configured or loaded."
    with pytest.raises(cv.CVUnavailable):
        cv.predict(b"anything")


def test_torchvision_model_needs_its_json_sidecar(tmp_path, monkeypatch):
    from app.core.config import get_settings
    pth = tmp_path / "best.pth"; pth.write_bytes(b"x")
    monkeypatch.setenv("CV_MODEL_PATH", str(pth)); get_settings.cache_clear()
    assert cv.status()["state"] == "unavailable" and "model.json" in cv.status()["message"]
    (tmp_path / "model.json").write_text("{}")
    get_settings.cache_clear(); assert cv.status()["state"] == "configured"
    get_settings.cache_clear()
