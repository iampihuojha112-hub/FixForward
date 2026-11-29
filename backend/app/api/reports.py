from datetime import date
from enum import Enum
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, model_validator
from ..core.auth import member_ctx, admin_ctx, Ctx
from ..core.config import get_settings
from ..services import priority as prio, duplicates as dup, analysis
import httpx
from ..repositories.rest import Rest
import asyncio

router = APIRouter(prefix="/api/orgs/{org_id}", tags=["reports"])


class Status(str, Enum):
    submitted = "submitted"; under_review = "under_review"; info_requested = "info_requested"
    assigned = "assigned"; in_progress = "in_progress"; resolved = "resolved"
    verified = "verified"; reopened = "reopened"


class ReportIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=5000)
    category_id: str | None = None
    location_id: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    severity: int = Field(default=3, ge=1, le=5)
    safety_risk: bool = False

    @model_validator(mode="after")
    def coords_pair(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must be given together")
        return self


class StatusIn(BaseModel):
    status: Status


class PriorityIn(BaseModel):
    priority: str = Field(pattern="^(low|medium|high|critical)$")
    reason: str = Field(min_length=3, max_length=500)


class AssignIn(BaseModel):
    assignee_id: str


class NoteIn(BaseModel):
    note: str = Field(min_length=1, max_length=2000)


class MessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)


class ResolutionIn(BaseModel):
    summary: str = Field(min_length=1, max_length=2000)


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(duplicate|distinct)$")


class EvidenceIn(BaseModel):
    storage_path: str
    kind: str = Field(default="issue", pattern="^(issue|repair)$")


def _own_org_path(c: Ctx, path: str):
    if not path.startswith(f"{c.org_id}/"):
        raise HTTPException(400, "Storage path must start with your organization id")


async def _system_analysis(
    org_id: str,
    report_id: str,
    client: httpx.AsyncClient
):
    s = get_settings()

    if not s.supabase_service_role_key or not s.supabase_url:
        return

    svc = Rest(
        s.supabase_url,
        s.supabase_service_role_key,
        client
    )

    try:
        await analysis.analyze_report(
            svc,
            s.supabase_service_role_key,
            org_id,
            report_id
        )
    except Exception:
        pass

@router.post("/reports", status_code=201)
async def create_report( 
    body: ReportIn,
    bg: BackgroundTasks,
    request: Request,
    c: Ctx = Depends(member_ctx)
):
    weight = 5
    data = body.model_dump()
    if body.category_id:
        cat = await c.rest.select("categories", c.user.token, {"id": f"eq.{body.category_id}", "organization_id": f"eq.{c.org_id}", "select": "weight"})
        if not cat:
            raise HTTPException(400, "Unknown category for this organization")
        weight = cat[0]["weight"]
    if body.location_id:
        loc = await c.rest.select("locations", c.user.token, {"id": f"eq.{body.location_id}", "organization_id": f"eq.{c.org_id}", "select": "latitude,longitude"})
        if not loc:
            raise HTTPException(400, "Unknown location for this organization")
        if data["latitude"] is None and loc[0]["latitude"] is not None:      # inherit the place's coordinates
            data["latitude"], data["longitude"] = loc[0]["latitude"], loc[0]["longitude"]
    p = prio.compute_priority(body.severity, body.safety_risk, weight)
    row = {**data, "organization_id": c.org_id, "reporter_id": c.user.id,
           "priority": p.level, "priority_score": p.score, "priority_explanation": p.explanation}
    rep = (await c.rest.insert("reports", c.user.token, row))[0]
    bg.add_task(
    _system_analysis,
    c.org_id,
    rep["id"],
    request.app.state.http_client
)
    return rep


@router.get("/reports")
async def list_reports(c: Ctx = Depends(member_ctx), status: str | None = None, priority: str | None = None,
                       category_id: str | None = None, location_id: str | None = None, q: str | None = None,
                       date_from: date | None = None, date_to: date | None = None,
                       sort: str = Query("created_at.desc", pattern="^(created_at|priority_score|status)\\.(asc|desc)$"),
                       limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    params: dict = {"organization_id": f"eq.{c.org_id}", "order": sort, "limit": limit, "offset": offset}
    for k, v in (("status", status), ("priority", priority), ("category_id", category_id), ("location_id", location_id)):
        if v:
            params[k] = f"eq.{v}"
    ands = []
    if date_from:
        ands.append(f"created_at.gte.{date_from}T00:00:00Z")
    if date_to:
        ands.append(f"created_at.lte.{date_to}T23:59:59Z")
    if ands:
        params["and"] = f"({','.join(ands)})"
    if q:
        safe = q.replace(",", " ").replace("(", " ").replace(")", " ")[:100]
        params["or"] = f"(title.ilike.*{safe}*,description.ilike.*{safe}*)"
    return await c.rest.select("reports", c.user.token, params)   # RLS limits reporters to their own


@router.get("/reports/{report_id}")

async def report_detail(report_id: str, c: Ctx = Depends(member_ctx)):
    rows = await c.rest.select(
        "reports",
        c.user.token,
        {
            "id": f"eq.{report_id}",
            "organization_id": f"eq.{c.org_id}"
        }
    )

    if not rows:
        raise HTTPException(404, "Report not found")

    f = {"report_id": f"eq.{report_id}"}
    t = c.user.token

    # Fetch independent report data simultaneously.
    history, evidence, detections, comments = await asyncio.gather(
        c.rest.select("status_history", t, {**f, "order": "created_at"}),
        c.rest.select("report_evidence", t, {**f, "order": "created_at"}),
        c.rest.select("detections", t, f),
        c.rest.select("report_comments", t, {**f, "order": "created_at"})
    )

    out = {
        "report": rows[0],
        "history": history,
        "evidence": evidence,
        "detections": detections,
        "comments": comments,
        "notes": [],
        "duplicates": [],
        "assignments": []
    }

    if c.role == "admin":
        notes, duplicates, assignments = await asyncio.gather(
            c.rest.select(
                "maintenance_updates", t,
                {**f, "order": "created_at"}
            ),
            c.rest.select(
                "duplicate_candidates", t,
                {
                    **f,
                    "order": "score.desc",
                    "select": "*,other:reports!other_report_id(title,status)"
                }
            ),
            c.rest.select(
                "assignments", t,
                {
                    **f,
                    "order": "created_at.desc",
                    "select": "*,assignees(name,kind)"
                }
            )
        )

        out["notes"] = notes
        out["duplicates"] = duplicates
        out["assignments"] = assignments

    return out



@router.post("/reports/{report_id}/evidence", status_code=201)
async def add_evidence(report_id: str, body: EvidenceIn, c: Ctx = Depends(member_ctx)):
    _own_org_path(c, body.storage_path)
    if not body.storage_path.startswith(f"{c.org_id}/{report_id}/"):
        raise HTTPException(400, "Storage path must be organization/report/file")
    if body.kind == "repair" and c.role != "admin":
        raise HTTPException(403, "Only administrators can add repair evidence")
    return (await c.rest.insert("report_evidence", c.user.token, {"organization_id": c.org_id, "report_id": report_id, **body.model_dump()}))[0]


@router.patch("/reports/{report_id}/status")
async def set_status(report_id: str, body: StatusIn, c: Ctx = Depends(admin_ctx)):
    rows = await c.rest.update("reports", c.user.token, {"id": f"eq.{report_id}", "organization_id": f"eq.{c.org_id}"}, {"status": body.status.value})
    if not rows:
        raise HTTPException(404, "Report not found")
    return rows[0]


@router.post("/reports/{report_id}/request-info", status_code=201)
async def request_info(report_id: str, body: MessageIn, c: Ctx = Depends(admin_ctx)):
    cm = (await c.rest.insert("report_comments", c.user.token, {"organization_id": c.org_id, "report_id": report_id,
          "author_id": c.user.id, "kind": "info_request", "body": body.message}))[0]
    await c.rest.update("reports", c.user.token, {"id": f"eq.{report_id}", "organization_id": f"eq.{c.org_id}"}, {"status": "info_requested"})
    return cm


@router.post("/reports/{report_id}/respond")
async def respond(report_id: str, body: MessageIn, c: Ctx = Depends(member_ctx)):
    await c.rest.rpc("reporter_respond", c.user.token, {"p_report": report_id, "p_message": body.message})
    return {"ok": True}


@router.post("/reports/{report_id}/reopen")
async def reopen(report_id: str, body: ReasonIn, c: Ctx = Depends(member_ctx)):
    await c.rest.rpc("reporter_reopen", c.user.token, {"p_report": report_id, "p_reason": body.reason})
    return {"ok": True}


@router.patch("/reports/{report_id}/priority")
async def override_priority(report_id: str, body: PriorityIn, c: Ctx = Depends(admin_ctx)):
    # the database audit trigger records before/after values including this reason
    rows = await c.rest.update("reports", c.user.token, {"id": f"eq.{report_id}", "organization_id": f"eq.{c.org_id}"},
                               {"priority": body.priority, "priority_override_reason": body.reason})
    if not rows:
        raise HTTPException(404, "Report not found")
    return rows[0]

@router.delete("/reports/{report_id}/priority-override")
async def clear_priority_override(report_id: str, c: Ctx = Depends(admin_ctx)):
    rows = await c.rest.update(
        "reports",
        c.user.token,
        {"id": f"eq.{report_id}", "organization_id": f"eq.{c.org_id}"},
        {"priority_override_reason": None}
    )
    if not rows:
        raise HTTPException(404, "Report not found")

    result = await analysis.analyze_report(
        c.rest, c.user.token, c.org_id, report_id
    )
    return {"ok": True, "analysis": result}

@router.patch("/reports/{report_id}/resolution")
async def set_resolution(report_id: str, body: ResolutionIn, c: Ctx = Depends(admin_ctx)):
    """Plain-language summary of what was done. The reporter can read it on their own report."""
    rows = await c.rest.update("reports", c.user.token, {"id": f"eq.{report_id}", "organization_id": f"eq.{c.org_id}"}, {"resolution_summary": body.summary})
    if not rows:
        raise HTTPException(404, "Report not found")
    return rows[0]


@router.post("/reports/{report_id}/assign", status_code=201)
async def assign(report_id: str, body: AssignIn, c: Ctx = Depends(admin_ctx)):
    a = (await c.rest.insert("assignments", c.user.token, {"organization_id": c.org_id, "report_id": report_id,
                             "assignee_id": body.assignee_id, "assigned_by": c.user.id}))[0]
    await c.rest.update("reports", c.user.token, {"id": f"eq.{report_id}", "organization_id": f"eq.{c.org_id}"}, {"status": "assigned"})
    return a


@router.get("/assignments")
async def list_assignments(c: Ctx = Depends(admin_ctx), limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    return await c.rest.select("assignments", c.user.token, {"organization_id": f"eq.{c.org_id}", "order": "created_at.desc",
                               "limit": limit, "offset": offset, "select": "*,assignees(name,kind),reports(id,title,status,priority)"})


@router.post("/reports/{report_id}/notes", status_code=201)
async def add_note(report_id: str, body: NoteIn, c: Ctx = Depends(admin_ctx)):
    return (await c.rest.insert("maintenance_updates", c.user.token, {"organization_id": c.org_id, "report_id": report_id,
            "author_id": c.user.id, "note": body.note}))[0]


@router.get("/assignees")
async def list_assignees(c: Ctx = Depends(admin_ctx)):
    return await c.rest.select("assignees", c.user.token, {"organization_id": f"eq.{c.org_id}", "order": "name"})


@router.post("/assignees", status_code=201)
async def add_assignee(body: dict, c: Ctx = Depends(admin_ctx)):
    name = str(body.get("name", "")).strip()
    if not name:
        raise HTTPException(400, "name is required")
    kind = body.get("kind") if body.get("kind") in ("person", "team") else "person"
    return (await c.rest.insert("assignees", c.user.token, {"organization_id": c.org_id, "name": name[:120], "kind": kind}))[0]


@router.delete("/assignees/{assignee_id}")
async def delete_assignee(assignee_id: str, c: Ctx = Depends(admin_ctx)):
    await c.rest.delete("assignees", c.user.token, {"id": f"eq.{assignee_id}", "organization_id": f"eq.{c.org_id}"})
    return {"ok": True}


@router.post("/reports/{report_id}/analyze-duplicates")
async def analyze_duplicates(report_id: str, c: Ctx = Depends(admin_ctx)):
    """Computes candidates, stores them, and re-scores priority (unless an admin overrode it)."""
    res = await analysis.analyze_report(c.rest, c.user.token, c.org_id, report_id)
    if not res["found"]:
        raise HTTPException(404, "Report not found")
    return {"method": dup.METHOD, "evaluation_version": dup.EVAL_VERSION, **res}


@router.patch("/reports/{report_id}/duplicates/{other_id}")
async def decide(report_id: str, other_id: str, body: DecisionIn, c: Ctx = Depends(admin_ctx)):
    rows = await c.rest.update("duplicate_candidates", c.user.token,
                               {"report_id": f"eq.{report_id}", "other_report_id": f"eq.{other_id}", "organization_id": f"eq.{c.org_id}"},
                               {"decision": body.decision, "decided_by": c.user.id})
    if not rows:
        raise HTTPException(404, "Candidate not found")
    return rows[0]
