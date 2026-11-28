"""Tests for the workflows added during the audit. The database is a FAKE client: these prove request building,
permission checks and response handling in my code, NOT behaviour of Supabase or Postgres (see database/tests for those)."""
import io, time
import jwt, pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.repositories.rest import get_rest

SECRET = "test-secret-test-secret-test-secret-123"
A, B = "a0000000-0000-0000-0000-000000000001", "b0000000-0000-0000-0000-000000000001"
RID = "e1000000-0000-0000-0000-000000000001"


class Fake:
    def __init__(self, members, tables=None):
        self.members, self.tables = members, tables or {}
        self.inserted, self.updated, self.rpcs, self.deleted, self.selects = [], [], [], [], []

    async def select(self, table, token, params=None):
        self.selects.append((table, params))
        if table == "memberships":
            role = self.members.get((params["user_id"].split(".", 1)[1], params["organization_id"].split(".", 1)[1]))
            return [{"role": role}] if role else []
        return self.tables.get(table, [])

    async def insert(self, table, token, rows):
        self.inserted.append((table, rows)); return [{"id": "new", **(rows if isinstance(rows, dict) else {})}]

    async def update(self, table, token, match, values):
        self.updated.append((table, match, values)); return [{"id": "x", **values}]

    async def delete(self, table, token, match): self.deleted.append((table, match)); return None
    async def rpc(self, fn, token, args): self.rpcs.append((fn, args)); return []
    async def ping(self): return True
    async def _req(self, *a, **k): return None


def tok(u): return {"Authorization": "Bearer " + jwt.encode({"sub": u, "aud": "authenticated", "exp": int(time.time()) + 600}, SECRET, algorithm="HS256")}


@pytest.fixture()
def env(monkeypatch):
    for k, v in (("SUPABASE_JWT_SECRET", SECRET), ("LLM_PROVIDER", "none"), ("CV_MODEL_PATH", ""), ("SUPABASE_SERVICE_ROLE_KEY", "")):
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    fake = Fake({("adm", A): "admin", ("rep", A): "reporter", ("admB", B): "admin"})
    app.dependency_overrides[get_rest] = lambda: fake
    with TestClient(app) as test_client:
        yield test_client, fake
    app.dependency_overrides.clear(); get_settings.cache_clear()


def test_coordinates_must_come_as_a_pair(env):
    c, _ = env
    r = c.post(f"/api/orgs/{A}/reports", headers=tok("rep"), json={"title": "Leak", "description": "Wet floor", "latitude": 12.9})
    assert r.status_code == 422


def test_report_inherits_location_coordinates_and_stores_priority(env):
    c, f = env
    f.tables["locations"] = [{"latitude": 12.97, "longitude": 77.59}]
    r = c.post(f"/api/orgs/{A}/reports", headers=tok("rep"), json={"title": "Leak", "description": "Wet floor", "location_id": "L1", "severity": 5, "safety_risk": True})
    assert r.status_code == 201
    row = [x for t, x in f.inserted if t == "reports"][0]
    assert (row["latitude"], row["longitude"]) == (12.97, 77.59) and row["reporter_id"] == "rep" and row["organization_id"] == A
    assert row["priority_score"] > 0 and row["priority_explanation"]


def test_unknown_location_or_category_rejected(env):
    c, _ = env
    assert c.post(f"/api/orgs/{A}/reports", headers=tok("rep"), json={"title": "Leak", "description": "Wet floor", "location_id": "nope"}).status_code == 400
    assert c.post(f"/api/orgs/{A}/reports", headers=tok("rep"), json={"title": "Leak", "description": "Wet floor", "category_id": "nope"}).status_code == 400


def test_evidence_rules(env):
    c, _ = env
    ok = {"storage_path": f"{A}/{RID}/p.png"}
    assert c.post(f"/api/orgs/{A}/reports/{RID}/evidence", headers=tok("rep"), json=ok).status_code == 201
    assert c.post(f"/api/orgs/{A}/reports/{RID}/evidence", headers=tok("rep"), json={"storage_path": f"{A}/other/p.png"}).status_code == 400
    assert c.post(f"/api/orgs/{A}/reports/{RID}/evidence", headers=tok("rep"), json={**ok, "kind": "repair"}).status_code == 403
    assert c.post(f"/api/orgs/{A}/reports/{RID}/evidence", headers=tok("adm"), json={**ok, "kind": "repair"}).status_code == 201


def test_request_info_creates_comment_then_status(env):
    c, f = env
    assert c.post(f"/api/orgs/{A}/reports/{RID}/request-info", headers=tok("adm"), json={"message": "Which floor?"}).status_code == 201
    assert f.inserted[0][0] == "report_comments" and f.inserted[0][1]["kind"] == "info_request" and f.inserted[0][1]["author_id"] == "adm"
    assert f.updated[0][2] == {"status": "info_requested"}
    assert c.post(f"/api/orgs/{A}/reports/{RID}/request-info", headers=tok("rep"), json={"message": "x"}).status_code == 403


def test_reporter_respond_and_reopen_call_database_functions(env):
    c, f = env
    assert c.post(f"/api/orgs/{A}/reports/{RID}/respond", headers=tok("rep"), json={"message": "2nd floor"}).status_code == 200
    assert c.post(f"/api/orgs/{A}/reports/{RID}/reopen", headers=tok("rep"), json={"reason": "leak is back"}).status_code == 200
    assert f.rpcs == [("reporter_respond", {"p_report": RID, "p_message": "2nd floor"}), ("reporter_reopen", {"p_report": RID, "p_reason": "leak is back"})]
    assert c.post(f"/api/orgs/{A}/reports/{RID}/reopen", headers=tok("rep"), json={"reason": "x"}).status_code == 422


def test_member_management_is_admin_only_and_uses_db_functions(env):
    c, f = env
    assert c.patch(f"/api/orgs/{A}/members/u1", headers=tok("rep"), json={"role": "admin"}).status_code == 403
    assert c.patch(f"/api/orgs/{A}/members/u1", headers=tok("adm"), json={"role": "root"}).status_code == 422
    assert c.patch(f"/api/orgs/{A}/members/u1", headers=tok("adm"), json={"role": "reporter"}).status_code == 200
    assert c.delete(f"/api/orgs/{A}/members/u1", headers=tok("adm")).status_code == 200
    assert c.get(f"/api/orgs/{A}/members", headers=tok("adm")).status_code == 200
    assert [x[0] for x in f.rpcs] == ["set_member_role", "remove_member", "org_members"]
    assert all(x[1]["p_org"] == A for x in f.rpcs)


def test_other_org_admin_is_blocked_on_every_new_admin_route(env):
    c, _ = env
    h = tok("admB")
    for m, path, body in [("get", "/audit", None), ("get", "/members", None), ("get", "/assignments", None), ("get", "/risk/dashboard", None),
                          ("post", "/categories", {"key": "ab", "labels": {"en": "x"}}), ("patch", "/categories/c1", {"weight": 3}),
                          ("delete", "/categories/c1", None), ("patch", f"/locations/l1", {"name": "x"}), ("patch", "", {"name": "Hijack"}),
                          ("post", "/invite/rotate", None), ("post", "/summaries/group", {}), ("post", "/maintenance-report", {}),
                          ("post", f"/reports/{RID}/summary", {}), ("post", f"/reports/{RID}/analyze-duplicates", None),
                          ("post", "/documents/d1/reindex", None), ("post", "/models", {"architecture": "yolov8n", "version": "v1"}),
                          ("post", f"/reports/{RID}/analyze", None), ("post", f"/reports/{RID}/respond", {"message": "x"})]:
        r = getattr(c, m)(f"/api/orgs/{A}{path}", headers=h, **({"json": body} if body is not None else {}))
        assert r.status_code == 403, (m, path, r.status_code)


def test_category_validation_and_delete_guard(env):
    c, f = env
    assert c.post(f"/api/orgs/{A}/categories", headers=tok("adm"), json={"key": "Bad Key", "labels": {"en": "x"}}).status_code == 422
    assert c.post(f"/api/orgs/{A}/categories", headers=tok("adm"), json={"key": "hvac", "labels": {"en": "HVAC", "hi": "एचवीएसी"}, "weight": 4}).status_code == 201
    f.tables["reports"] = [{"id": "r"}]
    assert c.delete(f"/api/orgs/{A}/categories/c1", headers=tok("adm")).status_code == 409
    assert not f.deleted


def test_profile_and_org_update(env):
    c, f = env
    assert c.put("/api/me/profile", headers=tok("rep"), json={"preferred_language": "fr"}).status_code == 422
    assert c.put("/api/me/profile", headers=tok("rep"), json={}).status_code == 400
    assert c.put("/api/me/profile", headers=tok("rep"), json={"preferred_language": "kn"}).status_code == 200
    assert c.patch(f"/api/orgs/{A}", headers=tok("rep"), json={"name": "Hi"}).status_code == 403
    assert c.patch(f"/api/orgs/{A}", headers=tok("adm"), json={"name": "Renamed", "org_type": "healthcare"}).status_code == 200
    assert f.updated[-1][2] == {"name": "Renamed", "org_type": "healthcare"}


def test_report_list_builds_date_and_location_filters(env):
    c, f = env
    c.get(f"/api/orgs/{A}/reports?date_from=2026-01-01&date_to=2026-02-01&location_id=L1&category_id=C1", headers=tok("adm"))
    p = [x for t, x in f.selects if t == "reports"][-1]
    assert p["and"] == "(created_at.gte.2026-01-01T00:00:00Z,created_at.lte.2026-02-01T23:59:59Z)" and p["location_id"] == "eq.L1" and p["category_id"] == "eq.C1"
    assert c.get(f"/api/orgs/{A}/reports?sort=drop table", headers=tok("adm")).status_code == 422


def test_analytics_filters_names_and_backlog(env):
    c, f = env
    f.tables["reports"] = [
        {"status": "submitted", "priority": "high", "category_id": "c1", "location_id": "l1", "created_at": "2020-01-01T00:00:00+00:00", "resolved_at": None},
        {"status": "resolved", "priority": "low", "category_id": "c1", "location_id": "l1", "created_at": "2026-01-01T00:00:00+00:00", "resolved_at": "2026-01-01T10:00:00+00:00"}]
    f.tables["categories"] = [{"id": "c1", "key": "leak", "labels": {"en": "Water leakage"}}]
    f.tables["locations"] = [{"id": "l1", "name": "Block A"}]
    r = c.get(f"/api/orgs/{A}/analytics?priority=high&date_from=2020-01-01", headers=tok("adm")).json()
    assert r["total"] == 2 and r["open"] == 1 and r["resolved"] == 1 and r["backlog"]["open_over_30_days"] == 1
    assert r["by_category"] == [{"name": "Water leakage", "count": 2}] and r["by_location"][0]["name"] == "Block A" and r["avg_resolution_hours"] == 10.0
    assert [x for t, x in f.selects if t == "reports"][-1]["priority"] == "eq.high"


def test_risk_recompute_creates_only_new_alerts(env):
    c, f = env
    f.tables["categories"] = [{"id": "c1", "key": "water_leak", "risk_group": "moisture"}]
    now = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
    f.tables["reports"] = [{"id": f"r{i}", "category_id": "c1", "location_id": "L1", "latitude": None, "longitude": None, "created_at": now} for i in range(3)]
    assert c.post(f"/api/orgs/{A}/risk/recompute", headers=tok("adm"), json={}).json() == {"detected": 1, "new_alerts": 1}
    f.tables["risk_alerts"] = [{"group_key": "L1|moisture", "window_days": 60}]
    assert c.post(f"/api/orgs/{A}/risk/recompute", headers=tok("adm"), json={}).json() == {"detected": 1, "new_alerts": 0}


def test_cv_analyze_reports_not_configured_without_inventing(env):
    c, f = env
    r = c.post(f"/api/orgs/{A}/reports/{RID}/analyze", headers=tok("rep"))
    assert r.status_code == 200 and r.json()["state"] == "not_configured" and r.json()["analyzed"] == 0
    assert not [t for t, _ in f.inserted if t == "detections"]


def test_llm_features_report_missing_provider_not_fake_text(env):
    c, f = env
    f.tables["reports"] = [{"id": RID, "title": "Leak", "description": "Wet", "status": "submitted", "priority": "high", "severity": 3, "created_at": "2026-01-01T00:00:00Z",
                            "category_id": None, "location_id": None, "priority_explanation": []}]
    for path, body in [(f"/reports/{RID}/summary", {}), ("/summaries/group", {}), ("/maintenance-report", {})]:
        r = c.post(f"/api/orgs/{A}{path}", headers=tok("adm"), json=body)
        assert r.status_code == 503 and "not configured" in r.json()["detail"], path
    assert c.post(f"/api/orgs/{A}/assistant/improve-description", headers=tok("rep"), json={"title": "t", "description": "wet floor"}).status_code == 503
    assert c.post(f"/api/orgs/{A}/reports/{RID}/explain-status", headers=tok("rep"), json={}).status_code == 503


def test_group_summary_with_no_reports_does_not_call_llm(env):
    c, _ = env
    r = c.post(f"/api/orgs/{A}/summaries/group", headers=tok("adm"), json={})
    assert r.status_code == 200 and r.json()["ai_generated"] is False


def test_documents_validation(env):
    c, _ = env
    r = c.post(f"/api/orgs/{A}/documents", headers=tok("adm"), files={"file": ("virus.exe", b"x", "application/octet-stream")})
    assert r.status_code == 415
    assert c.post(f"/api/orgs/{A}/documents/zzz/reindex", headers=tok("adm")).status_code == 404


def test_health_lists_honest_states(env):
    c, _ = env
    h = c.get(f"/api/orgs/{A}/health", headers=tok("adm")).json()
    assert h["items"]["email_notifications"] == "not_configured" and h["items"]["automatic_duplicate_analysis"] == "not_configured"
    assert h["items"]["computer_vision"] == "not_configured" and "Email is not implemented" in h["notes"]["email_notifications"]


# ---- pure services
def test_analysis_never_overwrites_admin_priority():
    import asyncio
    from app.services.analysis import analyze_report
    base = {"id": "r1", "title": "Water leak ceiling", "description": "ceiling leaking in corridor", "category_id": "c1", "location_id": "L1",
            "created_at": "2026-01-01T00:00:00Z", "severity": 3, "safety_risk": False}
    other = {**base, "id": "r2", "title": "Ceiling leak corridor", "description": "leak from the ceiling in the corridor"}

    class R(Fake):
        pass
    for override, expect_update in ((None, True), ("fire risk", False)):
        f = R({}, {"reports": [{**base, "priority_override_reason": override}, other], "categories": [{"weight": 8}], "risk_alerts": []})
        out = asyncio.run(analyze_report(f, "t", "o", "r1"))
        assert out["found"] and out["candidates"] and out["candidates"][0]["other_report_id"] == "r2"
        assert bool([u for u in f.updated if u[0] == "reports"]) is expect_update


def test_scanned_pdf_gives_ocr_instructions():
    from pypdf import PdfWriter
    from app.services import documents as docs
    w = PdfWriter(); w.add_blank_page(100, 100); buf = io.BytesIO(); w.write(buf)
    with pytest.raises(docs.ExtractError) as e:
        docs.extract_pages("scan.pdf", buf.getvalue())
    assert "OCR" in str(e.value)


def test_records_facts_are_computed_not_invented():
    from app.services.records import facts_for_reports
    reps = [{"created_at": "2026-01-02T00:00:00Z", "title": "A", "status": "submitted", "priority": "high", "severity": 3, "category_id": "c", "location_id": "l"},
            {"created_at": "2026-01-09T00:00:00Z", "title": "B", "status": "resolved", "priority": "low", "severity": 1, "category_id": "c", "location_id": "l"}]
    t = facts_for_reports(reps, {"c": "Leak"}, {"l": "Block A"}, "x")
    assert "total_reports=2" in t and "2026-01-02..2026-01-09" in t and "Block A" in t


def test_risk_alert_includes_group_specific_suggestion():
    from datetime import datetime, timezone
    from app.services.risk import detect_recurring
    now = datetime(2026, 11, 24, tzinfo=timezone.utc)
    reps = [{"id": f"r{i}", "category_id": "c", "location_id": "L", "created_at": "2026-11-20T00:00:00+00:00"} for i in range(3)]
    a = detect_recurring(reps, {"c": {"key": "wiring", "risk_group": "electrical"}}, now=now)[0]
    assert "electrician" in a["explanation"] and "not a confirmed diagnosis" in a["explanation"]


def test_resolution_summary_and_model_selection(env):
    c, f = env
    assert c.patch(f"/api/orgs/{A}/reports/{RID}/resolution", headers=tok("rep"), json={"summary": "done"}).status_code == 403
    assert c.patch(f"/api/orgs/{A}/reports/{RID}/resolution", headers=tok("adm"), json={"summary": ""}).status_code == 422
    assert c.patch(f"/api/orgs/{A}/reports/{RID}/resolution", headers=tok("adm"), json={"summary": "Pipe joint replaced"}).status_code == 200
    assert f.updated[-1][2] == {"resolution_summary": "Pipe joint replaced"}
    assert c.post(f"/api/orgs/{A}/models/m1/select", headers=tok("rep")).status_code == 403
    assert c.post(f"/api/orgs/{B}/models/m1/select", headers=tok("adm")).status_code == 403
    assert c.post(f"/api/orgs/{A}/models/m1/select", headers=tok("adm")).status_code == 200
    assert f.rpcs[-1] == ("select_model", {"p_org": A, "p_model": "m1"})
