from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from ..core.auth import member_ctx, admin_ctx, Ctx
from ..core.config import get_settings
from ..services import risk as risk_svc, cv, embeddings, documents as docs

router = APIRouter(prefix="/api", tags=["operations"])
OPEN = {"submitted", "under_review", "info_requested", "assigned", "in_progress", "reopened"}


def _dt(v: str) -> datetime:
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


@router.get("/health/live")
def live():
    return {"status": "ok"}


@router.get("/orgs/{org_id}/health")
async def health(c: Ctx = Depends(admin_ctx)):
    s = get_settings()
    cvs = cv.status()
    llm_ok = s.llm_provider != "none" and bool(s.llm_api_key and s.llm_model)
    emb = embeddings.available()
    items = {
        "database": "healthy" if await c.rest.ping() else "unavailable",
        "authentication": "healthy" if s.supabase_jwt_secret else "not_configured",
        "file_storage": "healthy" if s.supabase_url else "not_configured",
        "computer_vision": {"configured": "healthy", "not_configured": "not_configured"}.get(cvs["state"], "unavailable"),
        "duplicate_detection": "healthy",
        "automatic_duplicate_analysis": "healthy" if s.supabase_service_role_key and s.supabase_url else "not_configured",
        "embedding_service": "healthy" if emb else "not_configured",
        "rag_retrieval": "healthy" if emb and s.supabase_url else "not_configured",
        "ocr": "healthy" if s.ocr_enabled and docs.ocr_available() else "not_configured",
        "generative_ai": "healthy" if llm_ok else "not_configured",
        "email_notifications": "not_configured",
        "background_jobs": "healthy",
    }
    notes = {"computer_vision": cvs.get("message", ""), "embedding_service": "" if emb else "sentence-transformers is not installed",
             "generative_ai": "" if llm_ok else "LLM_* settings are empty",
            "automatic_duplicate_analysis": "" if s.supabase_service_role_key and s.supabase_url else "Without SUPABASE_SERVICE_ROLE_KEY, duplicates are analysed when an administrator opens a report",
             "ocr": "" if items["ocr"] == "healthy" else "Scanned PDFs will be rejected with instructions",
             "email_notifications": "Email is not implemented; notifications are in-app only",
             "background_jobs": "Document indexing runs as in-process background tasks (no separate queue). This status is not independently measured."}
    return {"items": items, "notes": notes}   # never returns keys or secrets


@router.get("/orgs/{org_id}/analytics")
async def analytics(c: Ctx = Depends(admin_ctx), date_from: date | None = None, date_to: date | None = None,
                    category_id: str | None = None, location_id: str | None = None, priority: str | None = None, status: str | None = None):
    params: dict = {"organization_id": f"eq.{c.org_id}", "limit": 5000,
                    "select": "status,priority,category_id,location_id,created_at,resolved_at"}
    for k, v in (("category_id", category_id), ("location_id", location_id), ("priority", priority), ("status", status)):
        if v:
            params[k] = f"eq.{v}"
    ands = ([f"created_at.gte.{date_from}T00:00:00Z"] if date_from else []) + ([f"created_at.lte.{date_to}T23:59:59Z"] if date_to else [])
    if ands:
        params["and"] = f"({','.join(ands)})"
    rows = await c.rest.select("reports", c.user.token, params)
    cats = {x["id"]: x["labels"].get("en", x["key"]) for x in await c.rest.select("categories", c.user.token, {"organization_id": f"eq.{c.org_id}"})}
    locs = {x["id"]: x["name"] for x in await c.rest.select("locations", c.user.token, {"organization_id": f"eq.{c.org_id}"})}
    alerts = await c.rest.select("risk_alerts", c.user.token, {"organization_id": f"eq.{c.org_id}", "status": "in.(open,acknowledged,investigating)", "select": "id"})
    now = datetime.now(timezone.utc)
    days, res_h = defaultdict(int), []
    for r in rows:
        days[r["created_at"][:10]] += 1
        if r.get("resolved_at"):
            res_h.append((_dt(r["resolved_at"]) - _dt(r["created_at"])).total_seconds() / 3600)
    opn = [r for r in rows if r["status"] in OPEN]
    st = Counter(r["status"] for r in rows)
    return {"total": len(rows), "open": len(opn), "assigned": st["assigned"], "in_progress": st["in_progress"],
            "resolved": st["resolved"] + st["verified"], "high_priority": sum(1 for r in rows if r["priority"] in ("high", "critical")),
            "open_risk_alerts": len(alerts),
            "backlog": {"open_over_7_days": sum(1 for r in opn if now - _dt(r["created_at"]) > timedelta(days=7)),
                        "open_over_30_days": sum(1 for r in opn if now - _dt(r["created_at"]) > timedelta(days=30))},
            "by_status": dict(st), "by_priority": dict(Counter(r["priority"] for r in rows)),
            "by_category": [{"name": cats.get(k, "–"), "count": n} for k, n in Counter(r["category_id"] for r in rows).most_common()],
            "by_location": [{"name": locs.get(k, "–"), "count": n} for k, n in Counter(r["location_id"] for r in rows).most_common(12)],
            "trend": sorted(days.items()), "avg_resolution_hours": round(sum(res_h) / len(res_h), 1) if res_h else None}


class RiskParams(BaseModel):
    window_days: int = Field(default=60, ge=7, le=365)
    min_reports: int = Field(default=3, ge=2, le=50)


@router.post("/orgs/{org_id}/risk/recompute")
async def recompute(body: RiskParams, c: Ctx = Depends(admin_ctx)):
    reps = await c.rest.select("reports", c.user.token, {"organization_id": f"eq.{c.org_id}", "limit": 5000,
                               "select": "id,category_id,location_id,latitude,longitude,created_at"})
    cats = {x["id"]: x for x in await c.rest.select("categories", c.user.token, {"organization_id": f"eq.{c.org_id}"})}
    found = risk_svc.detect_recurring(reps, cats, window_days=body.window_days, min_reports=body.min_reports)
    live_alerts = await c.rest.select("risk_alerts", c.user.token, {"organization_id": f"eq.{c.org_id}", "status": "not.eq.dismissed",
                                      "select": "group_key,window_days"})
    seen = {(a["group_key"], a["window_days"]) for a in live_alerts}
    created = []
    for a in found:
        if (a["group_key"], a["window_days"]) in seen:
            continue
        created += await c.rest.insert("risk_alerts", c.user.token, {**a, "organization_id": c.org_id})
    return {"detected": len(found), "new_alerts": len(created)}


@router.get("/orgs/{org_id}/risk")
async def list_alerts(c: Ctx = Depends(admin_ctx), status: str | None = None):
    params = {"organization_id": f"eq.{c.org_id}", "order": "created_at.desc", "limit": 100}
    if status:
        params["status"] = f"eq.{status}"
    alerts = await c.rest.select("risk_alerts", c.user.token, params)
    ids = sorted({i for a in alerts for i in a["report_ids"]})
    reps = {r["id"]: r for r in (await c.rest.select("reports", c.user.token, {"id": f"in.({','.join(ids)})", "select": "id,title,status,priority,created_at,latitude,longitude"}) if ids else [])}
    locs = {x["id"]: x["name"] for x in await c.rest.select("locations", c.user.token, {"organization_id": f"eq.{c.org_id}"})}
    for a in alerts:
        a["reports"] = sorted((reps[i] for i in a["report_ids"] if i in reps), key=lambda r: r["created_at"])
        a["location_name"] = locs.get(a.get("location_id"))
    return alerts


@router.get("/orgs/{org_id}/risk/dashboard")
async def risk_dashboard(c: Ctx = Depends(admin_ctx), weeks: int = Query(12, ge=4, le=52)):
    start = datetime.now(timezone.utc) - timedelta(weeks=weeks)
    reps = await c.rest.select("reports", c.user.token, {"organization_id": f"eq.{c.org_id}", "created_at": f"gte.{start.isoformat()}", "select": "category_id,created_at", "limit": 5000})
    cats = {x["id"]: x["labels"].get("en", x["key"]) for x in await c.rest.select("categories", c.user.token, {"organization_id": f"eq.{c.org_id}"})}
    alerts = await c.rest.select("risk_alerts", c.user.token, {"organization_id": f"eq.{c.org_id}", "select": "status,location_id,report_ids,categories"})
    weekly: dict = defaultdict(lambda: defaultdict(int))
    for r in reps:
        d = _dt(r["created_at"]).date(); wk = (d - timedelta(days=d.weekday())).isoformat()
        weekly[wk][cats.get(r["category_id"], "–")] += 1
    locs = {x["id"]: x["name"] for x in await c.rest.select("locations", c.user.token, {"organization_id": f"eq.{c.org_id}"})}
    hot = Counter(locs.get(a["location_id"], "(coordinates only)") for a in alerts if a["status"] not in ("dismissed", "addressed"))
    return {"alerts_by_status": dict(Counter(a["status"] for a in alerts)), "recurring_issue_count": sum(len(a["report_ids"]) for a in alerts if a["status"] != "dismissed"),
            "hotspots": [{"name": k, "alerts": n} for k, n in hot.most_common(10)],
            "categories": sorted({k for w in weekly.values() for k in w}), "weekly": [{"week": w, **dict(v)} for w, v in sorted(weekly.items())]}


class AlertStatus(BaseModel):
    status: str = Field(pattern="^(open|acknowledged|investigating|addressed|dismissed)$")


@router.patch("/orgs/{org_id}/risk/{alert_id}")
async def alert_status(alert_id: str, body: AlertStatus, c: Ctx = Depends(admin_ctx)):
    rows = await c.rest.update("risk_alerts", c.user.token, {"id": f"eq.{alert_id}", "organization_id": f"eq.{c.org_id}"}, {"status": body.status})
    if not rows:
        raise HTTPException(404, "Alert not found")
    return rows[0]


@router.get("/orgs/{org_id}/notifications")
async def notifications(c: Ctx = Depends(member_ctx), unread: bool = False):
    p = {"organization_id": f"eq.{c.org_id}", "user_id": f"eq.{c.user.id}", "order": "created_at.desc", "limit": 50}
    if unread:
        p["read_at"] = "is.null"
    return await c.rest.select("notifications", c.user.token, p)


@router.post("/orgs/{org_id}/notifications/read")
async def mark_read(c: Ctx = Depends(member_ctx)):
    await c.rest.update("notifications", c.user.token, {"user_id": f"eq.{c.user.id}", "organization_id": f"eq.{c.org_id}", "read_at": "is.null"},
                        {"read_at": datetime.now(timezone.utc).isoformat()})
    return {"ok": True}


class ModelIn(BaseModel):
    architecture: str = Field(min_length=2, max_length=80)
    version: str = Field(min_length=1, max_length=40)
    dataset: str | None = None
    state: str = Field(default="candidate", pattern="^(candidate|configured|training|trained|evaluated|deployed)$")
    class_mapping: dict | None = None
    train_config: dict | None = None
    seed: int | None = None
    metrics: dict | None = None
    artifact_path: str | None = None
    code_version: str | None = None


@router.get("/orgs/{org_id}/models")
async def models(c: Ctx = Depends(admin_ctx)):
    return await c.rest.select("model_registry", c.user.token, {"organization_id": f"eq.{c.org_id}", "order": "created_at.desc"})


@router.post("/orgs/{org_id}/models", status_code=201)
async def register_model(body: ModelIn, c: Ctx = Depends(admin_ctx)):
    """Register a model/experiment. Metrics must come from ml/computer_vision/evaluate.py output (never typed by hand)."""
    return (await c.rest.insert("model_registry", c.user.token, {**body.model_dump(), "organization_id": c.org_id}))[0]


@router.post("/orgs/{org_id}/models/{model_id}/select")
async def select_model(model_id: str, c: Ctx = Depends(admin_ctx)):
    """Marks one registered model as the organization's selected model (a record; deploying still means setting CV_MODEL_PATH)."""
    await c.rest.rpc("select_model", c.user.token, {"p_org": c.org_id, "p_model": model_id})
    return {"ok": True}
