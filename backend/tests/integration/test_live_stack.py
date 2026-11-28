"""FULL-CHAIN TEST: FastAPI (real) -> PostgREST (real) -> Postgres 16 + pgvector (real) with the project's migrations and RLS.
Run with database/tests/run_live_stack_tests.sh. Skipped otherwise.
WHAT THIS IS NOT: Supabase. Auth.users/auth.uid()/storage tables are a small stand-in, Supabase Auth (GoTrue), the Storage API
(uploads, signed URLs) and the Kong gateway are NOT exercised. Tokens are signed here with a test secret."""
import os, subprocess, time, uuid
import httpx, jwt, pytest

pytestmark = pytest.mark.skipif(not os.environ.get("LIVE_STACK"), reason="needs the live stack (run_live_stack_tests.sh)")
SECRET, REST = os.environ.get("LIVE_SECRET", ""), os.environ.get("LIVE_REST", "")
U = {n: str(uuid.uuid4()) for n in ("adminA", "rep1", "rep2", "adminB", "rep3")}
S: dict = {}


def sql(q):
    return subprocess.run(
        ["su", "postgres", "-c", f"psql -p 5433 -d fftest -At -c \"{q}\""],
        capture_output=True,
        text=True
    ).stdout.strip()

def tok(u):
    return {"Authorization": "Bearer " + jwt.encode({"sub": U[u], "role": "authenticated", "aud": "authenticated", "exp": int(time.time()) + 3600}, SECRET, algorithm="HS256")}


@pytest.fixture(scope="module")
def c():
    os.environ.update(SUPABASE_URL=REST.rsplit(":", 1)[0] + ":" + REST.rsplit(":", 1)[1], SUPABASE_ANON_KEY="anon", SUPABASE_JWT_SECRET=SECRET, LLM_PROVIDER="none", CV_MODEL_PATH="", SUPABASE_SERVICE_ROLE_KEY="")
    from app.core.config import get_settings
    get_settings.cache_clear()
    from fastapi.testclient import TestClient
    from app.main import app
    for n, i in U.items():
        sql(f"insert into auth.users(id,email,raw_user_meta_data) values ('{i}','{n}@t.io','{{\\\"full_name\\\":\\\"{n}\\\"}}') on conflict do nothing")
    with TestClient(app) as client:
        yield client


def req(c, m, path, u, **kw):
    return getattr(c, m)(path, headers=tok(u), **kw)


def A(path=""): return f"/api/orgs/{S['A']}{path}"


def test_01_signup_trigger_made_profiles(c):
    assert sql("select count(*) from profiles where full_name in ('adminA','rep1')") == "2"


def test_02_create_orgs_and_join_with_invite(c):
    r = req(c, "post", "/api/orgs", "adminA", json={"name": "Org A", "org_type": "corporate"}); assert r.status_code == 201, r.text; S["A"] = r.json()["id"]
    r = req(c, "post", "/api/orgs", "adminB", json={"name": "Org B", "org_type": "healthcare"}); S["B"] = r.json()["id"]
    code = req(c, "get", A("/invite"), "adminA").json()["invite_code"]
    for u in ("rep1", "rep2"):
        assert req(c, "post", "/api/orgs/join", u, json={"invite_code": code}).status_code == 200
    assert req(c, "post", "/api/orgs/join", "rep3", json={"invite_code": "wrongcode"}).status_code == 400
    mine = req(c, "get", "/api/me/orgs", "rep1").json()
    assert [(m["role"], m["organizations"]["name"]) for m in mine] == [("reporter", "Org A")]
    assert req(c, "get", "/api/me/orgs", "adminA").json()[0]["role"] == "admin"


def test_03_default_categories_and_admin_setup(c):
    cats = req(c, "get", A("/categories"), "rep1").json(); assert len(cats) == 7
    S["leak"] = next(x["id"] for x in cats if x["key"] == "water_leak"); S["wall"] = next(x["id"] for x in cats if x["key"] == "wall_damage")
    r = req(c, "post", A("/locations"), "adminA", json={"name": "Block A", "kind": "building", "latitude": 12.9716, "longitude": 77.5946}); assert r.status_code == 201, r.text; S["loc"] = r.json()["id"]
    r = req(c, "post", A("/assignees"), "adminA", json={"name": "Plumbing team", "kind": "team"}); assert r.status_code == 201; S["asg"] = r.json()["id"]
    assert req(c, "post", A("/locations"), "rep1", json={"name": "x"}).status_code == 403


def test_04_reporter_submits_report_database_side_effects(c):
    r = req(c, "post", A("/reports"), "rep1", json={"title": "Water leaking from ceiling", "description": "Ceiling leak in corridor near lab", "category_id": S["leak"], "location_id": S["loc"], "severity": 4, "safety_risk": True})
    assert r.status_code == 201, r.text; rep = r.json(); S["r1"] = rep["id"]
    assert rep["latitude"] == 12.9716 and rep["priority_score"] > 0 and rep["status"] == "submitted"
    d = req(c, "get", A(f"/reports/{S['r1']}"), "rep1").json()
    assert [h["to_status"] for h in d["history"]] == ["submitted"]
    assert d["notes"] == [] and d["duplicates"] == []            # admin-only parts stay empty for reporters
    assert {n["kind"] for n in req(c, "get", A("/notifications"), "rep1").json()} == {"report_received"}
    assert any(n["kind"] in ("high_attention", "new_report") for n in req(c, "get", A("/notifications"), "adminA").json())


def test_05_validation_and_foreign_references(c):
    p = A("/reports"); good = {"title": "abc", "description": "abcdef"}
    assert req(c, "post", p, "rep1", json={**good, "latitude": 1.0}).status_code == 422
    assert req(c, "post", p, "rep1", json={**good, "severity": 9}).status_code == 422
    assert req(c, "post", p, "rep1", json={**good, "category_id": str(uuid.uuid4())}).status_code == 400
    other = req(c, "get", f"/api/orgs/{S['B']}/categories", "adminB").json()[0]["id"]
    assert req(c, "post", p, "rep1", json={**good, "category_id": other}).status_code == 400   # another org's category


def test_06_isolation_through_the_api_and_directly_through_postgrest(c):
    assert len(req(c, "get", A("/reports"), "rep1").json()) == 1
    assert req(c, "get", A("/reports"), "rep2").json() == []
    assert req(c, "get", A(f"/reports/{S['r1']}"), "rep2").status_code == 404
    assert req(c, "get", A("/reports"), "adminB").status_code == 403
    assert req(c, "get", A("/analytics"), "adminB").status_code == 403
    # bypass the backend entirely: call PostgREST with each user's token. RLS alone must protect the data.
    for u, expect in (("adminB", 0), ("rep2", 0), ("rep1", 1), ("adminA", 1)):
        rows = httpx.get(f"{REST}/rest/v1/reports", headers={**tok(u), "apikey": "x"}).json(); assert len(rows) == expect, (u, rows)
    for table in ("audit_logs", "assignees", "risk_alerts", "documents", "model_registry"):
        assert httpx.get(f"{REST}/rest/v1/{table}", headers={**tok("rep1"), "apikey": "x"}).json() == [], table          # reporters: nothing
        rows = httpx.get(f"{REST}/rest/v1/{table}", headers={**tok("adminB"), "apikey": "x"}).json()
        assert all(x["organization_id"] == S["B"] for x in rows), table                                                  # admin B: only org B rows
    r = httpx.patch(f"{REST}/rest/v1/reports?id=eq.{S['r1']}", headers={**tok("rep1"), "apikey": "x", "Prefer": "return=representation"}, json={"status": "resolved"})
    assert r.json() == []                                          # reporter cannot change status even directly
    r = httpx.post(f"{REST}/rest/v1/rpc/set_member_role", headers={**tok("rep1"), "apikey": "x"}, json={"p_org": S["A"], "p_user": U["rep1"], "p_role": "admin"})
    assert r.status_code >= 400                                    # cannot self-promote


def test_07_more_reports_duplicates_and_priority(c):
    for t, d, cat in (("Ceiling leak in the lab corridor", "Water dripping from the ceiling in the corridor near the lab", "leak"),
                      ("Water dripping from corridor ceiling", "There is a leak from the ceiling in the corridor", "leak"),
                      ("Wall damp patch", "Wall near the corridor is damp and peeling", "wall")):
        r = req(c, "post", A("/reports"), "rep1", json={"title": t, "description": d, "category_id": S[cat], "location_id": S["loc"], "severity": 3}); assert r.status_code == 201, r.text; S.setdefault("more", []).append(r.json()["id"])
    r = req(c, "post", A(f"/reports/{S['r1']}/analyze-duplicates"), "adminA"); assert r.status_code == 200, r.text
    j = r.json(); assert j["found"] and len(j["candidates"]) >= 2 and j["rescored"] is True
    again = req(c, "post", A(f"/reports/{S['r1']}/analyze-duplicates"), "adminA"); assert again.status_code == 200, again.text   # idempotent
    d = req(c, "get", A(f"/reports/{S['r1']}"), "adminA").json()
    assert len(d["duplicates"]) == len(j["candidates"]) and d["duplicates"][0]["other"]["title"]
    assert d["report"]["priority_explanation"][3]["points"] > 0       # related_reports factor now counted
    other = d["duplicates"][0]["other_report_id"]
    r = req(c, "patch", A(f"/reports/{S['r1']}/duplicates/{other}"), "adminA", json={"decision": "duplicate"}); assert r.status_code == 200 and r.json()["decision"] == "duplicate"
    assert req(c, "post", A(f"/reports/{S['r1']}/analyze-duplicates"), "rep1").status_code == 403


def test_08_list_filters_sorting_pagination(c):
    g = lambda q, u="adminA": req(c, "get", A("/reports?" + q), u).json()
    assert len(g("")) == 4 and len(g("limit=2")) == 2 and len(g("limit=2&offset=3")) == 1
    assert len(g("q=ceiling")) == 3 and g("q=zzzz") == [] and len(g("q=a,b)(")) >= 0
    assert len(g("date_from=2020-01-01&date_to=2099-01-01")) == 4 and g("date_to=2000-01-01") == []
    assert len(g(f"category_id={S['wall']}")) == 1 and len(g(f"location_id={S['loc']}")) == 4 and len(g("status=submitted")) == 4
    scores = [x["priority_score"] for x in g("sort=priority_score.desc")]; assert scores == sorted(scores, reverse=True)
    assert len(g("", "rep1")) == 4 and g("", "rep2") == []


def test_09_info_request_respond_assign_resolve_reopen(c):
    r1 = S["r1"]
    assert req(c, "post", A(f"/reports/{r1}/request-info"), "adminA", json={"message": "Which floor?"}).status_code == 201
    d = req(c, "get", A(f"/reports/{r1}"), "rep1").json(); assert d["report"]["status"] == "info_requested" and d["comments"][0]["kind"] == "info_request"
    assert req(c, "post", A(f"/reports/{r1}/respond"), "rep2", json={"message": "hi"}).status_code in (400, 403, 404)
    assert req(c, "post", A(f"/reports/{r1}/respond"), "rep1", json={"message": "Second floor"}).status_code == 200
    assert req(c, "post", A(f"/reports/{r1}/respond"), "rep1", json={"message": "again"}).status_code == 400        # nothing requested any more
    assert req(c, "get", A(f"/reports/{r1}"), "rep1").json()["report"]["status"] == "under_review"
    assert req(c, "post", A(f"/reports/{r1}/assign"), "adminA", json={"assignee_id": S["asg"]}).status_code == 201
    asg = req(c, "get", A("/assignments"), "adminA").json(); assert asg[0]["assignees"]["name"] == "Plumbing team" and asg[0]["reports"]["title"]
    assert req(c, "post", A(f"/reports/{r1}/notes"), "adminA", json={"note": "Pipe joint replaced"}).status_code == 201
    for s in ("in_progress", "resolved"): assert req(c, "patch", A(f"/reports/{r1}/status"), "adminA", json={"status": s}).status_code == 200
    d = req(c, "get", A(f"/reports/{r1}"), "adminA").json(); assert d["report"]["resolved_at"] and d["notes"][0]["note"] == "Pipe joint replaced" and d["assignments"][0]["assignees"]["name"]
    assert req(c, "post", A(f"/reports/{r1}/reopen"), "rep2", json={"reason": "not mine"}).status_code in (400, 403, 404)
    assert req(c, "post", A(f"/reports/{r1}/reopen"), "rep1", json={"reason": "Leak is back again"}).status_code == 200
    d = req(c, "get", A(f"/reports/{r1}"), "rep1").json(); assert d["report"]["status"] == "reopened" and d["report"]["resolved_at"] is None
    assert req(c, "post", A(f"/reports/{r1}/reopen"), "rep1", json={"reason": "once more"}).status_code == 400
    assert [h["to_status"] for h in d["history"]] == ["submitted", "info_requested", "under_review", "assigned", "in_progress", "resolved", "reopened"]
    kinds = {n["kind"] for n in req(c, "get", A("/notifications"), "rep1").json()}; assert {"status_info_requested", "status_assigned", "status_resolved"} <= kinds
    assert "reporter_reopened" in {n["kind"] for n in req(c, "get", A("/notifications"), "adminA").json()}


def test_10_priority_override_and_audit_trail(c):
    r = req(c, "patch", A(f"/reports/{S['r1']}/priority"), "adminA", json={"priority": "critical", "reason": "Electrical risk nearby"}); assert r.status_code == 200
    a = req(c, "get", A("/audit?entity=reports"), "adminA").json()
    assert any(x["detail"]["after"].get("priority_override_reason") == "Electrical risk nearby" and x["actor_id"] == U["adminA"] for x in a)
    assert len(req(c, "get", A("/audit?limit=2"), "adminA").json()) == 2 and req(c, "get", A("/audit"), "rep1").status_code == 403
    assert req(c, "post", A(f"/reports/{S['r1']}/analyze-duplicates"), "adminA").json()["rescored"] is False    # override is never overwritten
    assert req(c, "get", A(f"/reports/{S['r1']}"), "adminA").json()["report"]["priority"] == "critical"


def test_11_recurring_risk_end_to_end(c):
    r = req(c, "post", A("/risk/recompute"), "adminA", json={"window_days": 60, "min_reports": 3}); assert r.status_code == 200, r.text
    assert r.json()["new_alerts"] == 1
    al = req(c, "get", A("/risk"), "adminA").json()[0]
    assert len(al["reports"]) == 4 and al["location_name"] == "Block A" and "not a confirmed diagnosis" in al["explanation"] and al["status"] == "open"
    assert req(c, "post", A("/risk/recompute"), "adminA", json={}).json()["new_alerts"] == 0               # no duplicate alerts
    assert "risk_alert" in {n["kind"] for n in req(c, "get", A("/notifications"), "adminA").json()}          # admin notified by trigger
    assert req(c, "patch", A(f"/risk/{al['id']}"), "adminA", json={"status": "acknowledged"}).json()["status"] == "acknowledged"
    dash = req(c, "get", A("/risk/dashboard"), "adminA").json(); assert dash["alerts_by_status"] == {"acknowledged": 1} and dash["hotspots"][0]["name"] == "Block A" and dash["weekly"]
    assert req(c, "get", A("/risk"), "rep1").status_code == 403 and req(c, "get", f"/api/orgs/{S['B']}/risk", "adminA").status_code == 403
    assert len(req(c, "get", A("/risk?status=dismissed"), "adminA").json()) == 0


def test_12_analytics(c):
    a = req(c, "get", A("/analytics"), "adminA").json()
    assert a["total"] == 4 and a["open"] == 4 and a["by_category"][0] == {"name": "Water leakage", "count": 3} and a["by_location"][0]["name"] == "Block A" and a["open_risk_alerts"] == 1
    assert req(c, "get", A(f"/analytics?category_id={S['wall']}"), "adminA").json()["total"] == 1
    assert req(c, "get", A("/analytics?date_to=2000-01-01"), "adminA").json()["total"] == 0
    assert req(c, "get", A("/analytics?priority=critical"), "adminA").json()["total"] == 1


def test_13_members(c):
    m = req(c, "get", A("/members"), "adminA").json(); assert len(m) == 3 and {x["email"] for x in m} == {"adminA@t.io", "rep1@t.io", "rep2@t.io"}
    assert req(c, "get", A("/members"), "rep1").status_code == 403
    assert req(c, "patch", A(f"/members/{U['rep2']}"), "adminA", json={"role": "admin"}).status_code == 200
    assert req(c, "patch", A(f"/members/{U['rep2']}"), "adminA", json={"role": "reporter"}).status_code == 200
    r = req(c, "patch", A(f"/members/{U['adminA']}"), "adminA", json={"role": "reporter"}); assert r.status_code == 400 and "at least one administrator" in r.text
    assert req(c, "delete", A(f"/members/{U['adminA']}"), "adminA").status_code == 400
    assert req(c, "delete", A(f"/members/{U['rep2']}"), "adminA").status_code == 200
    assert req(c, "get", A("/reports"), "rep2").status_code == 403                                          # removed user loses access immediately


def test_14_categories_locations_org(c):
    assert req(c, "post", A("/categories"), "adminA", json={"key": "hvac", "labels": {"en": "HVAC", "hi": "एचवीएसी", "kn": "ಎಚ್‌ವಿಎಸಿ"}, "weight": 4}).status_code == 201
    assert req(c, "post", A("/categories"), "adminA", json={"key": "hvac", "labels": {"en": "x"}}).status_code == 409          # unique per org
    cid = next(x["id"] for x in req(c, "get", A("/categories"), "adminA").json() if x["key"] == "hvac")
    assert req(c, "patch", A(f"/categories/{cid}"), "adminA", json={"weight": 7, "risk_group": "air"}).json()["weight"] == 7
    assert req(c, "delete", A(f"/categories/{cid}"), "adminA").status_code == 200
    assert req(c, "delete", A(f"/categories/{S['leak']}"), "adminA").status_code == 409                                       # in use
    assert req(c, "delete", A(f"/locations/{S['loc']}"), "adminA").status_code == 409
    child = req(c, "post", A("/locations"), "adminA", json={"name": "Floor 2", "kind": "floor", "parent_id": S["loc"]}).json(); assert child["parent_id"] == S["loc"]
    assert req(c, "patch", A(f"/locations/{child['id']}"), "adminA", json={"latitude": 12.0}).status_code == 400
    assert req(c, "patch", A(f"/locations/{child['id']}"), "adminA", json={"latitude": 12.0, "longitude": 77.0}).status_code == 200
    foreign = req(c, "post", f"/api/orgs/{S['B']}/locations", "adminB", json={"name": "Ward"}).json()["id"]
    assert req(c, "post", A("/locations"), "adminA", json={"name": "bad", "parent_id": foreign}).status_code in (400, 409)    # parent from another org
    assert req(c, "patch", A(""), "adminA", json={"name": "Org A Renamed"}).json()["name"] == "Org A Renamed"
    old = req(c, "get", A("/invite"), "adminA").json()["invite_code"]; assert req(c, "post", A("/invite/rotate"), "adminA").json()["invite_code"] != old


def test_15_profile_language_and_models_and_cv(c):
    assert req(c, "put", "/api/me/profile", "rep1", json={"preferred_language": "kn", "full_name": "Rep One"}).status_code == 200
    assert req(c, "put", "/api/me/profile", "rep1", json={"preferred_language": "hi"}).status_code == 200                      # upsert twice
    p = req(c, "get", "/api/me/profile", "rep1").json(); assert p["preferred_language"] == "hi" and p["full_name"] == "Rep One"
    assert req(c, "post", A("/models"), "adminA", json={"architecture": "yolov8n.pt", "version": "v1", "state": "candidate"}).status_code == 201
    assert req(c, "post", A("/models"), "rep1", json={"architecture": "x", "version": "v"}).status_code == 403
    assert req(c, "get", A("/models"), "adminA").json()[0]["architecture"] == "yolov8n.pt"
    r = req(c, "post", A(f"/reports/{S['r1']}/analyze"), "rep1"); assert r.status_code == 200 and r.json()["state"] == "not_configured"
    h = req(c, "get", A("/health"), "adminA").json(); assert h["items"]["database"] == "healthy" and h["items"]["computer_vision"] == "not_configured"
    assert req(c, "get", A("/documents"), "adminA").json() == []
    assert req(c, "post", A("/notifications/read"), "rep1").status_code == 200 and req(c, "get", A("/notifications?unread=true"), "rep1").json() == []


def test_16_resolution_summary_and_selected_model(c):
    r1 = S["r1"]
    assert req(c, "patch", A(f"/reports/{r1}/resolution"), "rep1", json={"summary": "hack"}).status_code == 403
    assert req(c, "patch", A(f"/reports/{r1}/resolution"), "adminA", json={"summary": "Joint replaced and pressure tested"}).status_code == 200
    d = req(c, "get", A(f"/reports/{r1}"), "rep1").json()["report"]; assert d["resolution_summary"] == "Joint replaced and pressure tested"     # visible to the reporter
    assert req(c, "get", A(f"/reports/{S['more'][0]}"), "rep2").status_code in (403, 404)       # rep2 was removed from the org earlier
    ids = [m["id"] for m in (req(c, "post", A("/models"), "adminA", json={"architecture": a, "version": "v1"}).json() for a in ("fasterrcnn_resnet50_fpn", "ssd300_vgg16"))]
    for i in ids: assert req(c, "post", A(f"/models/{i}/select"), "adminA").status_code == 200
    sel = [m for m in req(c, "get", A("/models"), "adminA").json() if m["is_selected"]]; assert len(sel) == 1 and sel[0]["id"] == ids[-1]
    assert req(c, "post", A(f"/models/{ids[0]}/select"), "rep1").status_code == 403
    assert req(c, "post", f"/api/orgs/{S['B']}/models/{ids[0]}/select", "adminB").status_code in (400, 404)       # another org's model
    assert any(x["detail"]["after"].get("resolution_summary") for x in req(c, "get", A("/audit?entity=reports"), "adminA").json())
