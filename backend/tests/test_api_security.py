"""API-level authorization tests using a fake database client (no network)."""
import time
import jwt
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.repositories.rest import get_rest

SECRET = "test-secret-test-secret-test-secret-123"
ORG_A, ORG_B = "a0000000-0000-0000-0000-000000000001", "b0000000-0000-0000-0000-000000000001"
USER_B = "00000000-0000-0000-0000-00000000000b"


class FakeRest:
    """Mimics RLS: memberships only for (user, org) pairs in self.members."""
    def __init__(self, members):
        self.members, self.calls = members, []

    async def select(self, table, token, params=None):
        self.calls.append((table, params))
        if table == "memberships":
            org = params["organization_id"].split(".", 1)[1]
            user = params["user_id"].split(".", 1)[1]
            role = self.members.get((user, org))
            return [{"role": role}] if role else []
        return []

    async def insert(self, *a, **k): return [{"id": "x"}]
    async def update(self, *a, **k): return [{"id": "x"}]
    async def ping(self): return True


def token(user):
    return jwt.encode({"sub": user, "aud": "authenticated", "exp": int(time.time()) + 600}, SECRET, algorithm="HS256")


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("SUPABASE_JWT_SECRET", SECRET)
    monkeypatch.setenv("LLM_PROVIDER", "none")
    get_settings.cache_clear()
    fake = FakeRest({(USER_B, ORG_B): "admin", ("reporter-1", ORG_A): "reporter"})
    app.dependency_overrides[get_rest] = lambda: fake
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def h(user): return {"Authorization": f"Bearer {token(user)}"}


def test_no_token_is_401(client):
    assert client.get(f"/api/orgs/{ORG_A}/reports").status_code == 401


def test_bad_token_is_401(client):
    assert client.get(f"/api/orgs/{ORG_A}/reports", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_expired_token_is_401(client):
    old = jwt.encode({"sub": "u", "aud": "authenticated", "exp": int(time.time()) - 5}, SECRET, algorithm="HS256")
    assert client.get(f"/api/orgs/{ORG_A}/reports", headers={"Authorization": f"Bearer {old}"}).status_code == 401


def test_cross_org_access_is_denied(client):
    """Admin of org B must not read, create or administer anything in org A."""
    base = f"/api/orgs/{ORG_A}"
    assert client.get(f"{base}/reports", headers=h(USER_B)).status_code == 403
    assert client.post(f"{base}/reports", headers=h(USER_B), json={"title": "abc", "description": "abcdef"}).status_code == 403
    assert client.get(f"{base}/analytics", headers=h(USER_B)).status_code == 403
    assert client.get(f"{base}/documents", headers=h(USER_B)).status_code == 403
    assert client.post(f"{base}/assistant/ask", headers=h(USER_B), json={"question": "leaks?"}).status_code == 403


def test_reporter_cannot_use_admin_routes(client):
    base = f"/api/orgs/{ORG_A}"
    for method, path in (("get", "/analytics"), ("get", "/risk"), ("get", "/documents"), ("get", "/health"),
                         ("get", "/models"), ("get", "/members"), ("get", "/assignees"), ("get", "/audit"), ("get", "/assignments"),
                         ("get", "/risk/dashboard")):
        assert getattr(client, method)(base + path, headers=h("reporter-1")).status_code == 403, path
    r = client.patch(f"{base}/reports/abc/status", headers=h("reporter-1"), json={"status": "resolved"})
    assert r.status_code == 403


def test_reporter_can_create_report_and_validation_works(client):
    base = f"/api/orgs/{ORG_A}/reports"
    ok = client.post(base, headers=h("reporter-1"), json={"title": "Leak", "description": "Water on floor", "severity": 4})
    assert ok.status_code == 201
    assert client.post(base, headers=h("reporter-1"), json={"title": "x", "description": "y"}).status_code == 422
    assert client.post(base, headers=h("reporter-1"), json={"title": "Leak", "description": "Water on floor", "severity": 9}).status_code == 422


def test_assistant_reports_unconfigured_provider_for_reporter(client):
    r = client.post(f"/api/orgs/{ORG_A}/assistant/ask", headers=h("reporter-1"), json={"question": "how do I report?"})
    assert r.status_code == 503 and "not configured" in r.json()["detail"]


def test_health_never_leaks_secrets(client):
    client.app.dependency_overrides[get_rest] = lambda: FakeRest({("adm", ORG_A): "admin"})
    r = client.get(f"/api/orgs/{ORG_A}/health", headers=h("adm"))
    assert r.status_code == 200 and SECRET not in r.text
    assert r.json()["items"]["generative_ai"] == "not_configured"


def test_cv_endpoint_reports_not_configured_not_fake_results(client, monkeypatch):
    monkeypatch.setenv("CV_MODEL_PATH", "")
    get_settings.cache_clear()
    r = client.post(f"/api/orgs/{ORG_A}/cv/predict", headers=h("reporter-1"), files={"file": ("a.png", b"\x89PNG", "image/png")})
    assert r.status_code == 503 and r.json()["detail"] == "Computer Vision model is not configured or loaded."


def test_cv_rejects_non_images(client):
    r = client.post(f"/api/orgs/{ORG_A}/cv/predict", headers=h("reporter-1"), files={"file": ("a.txt", b"hi", "text/plain")})
    assert r.status_code == 415


def test_evidence_path_must_belong_to_own_org(client):
    r = client.post(f"/api/orgs/{ORG_A}/reports/abc/evidence", headers=h("reporter-1"),
                    json={"storage_path": f"{ORG_B}/x.png"})
    assert r.status_code == 400
