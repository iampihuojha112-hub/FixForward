import uuid
from datetime import date
import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from ..core.auth import admin_ctx, member_ctx, Ctx
from ..core.config import get_settings
from ..core.ratelimit import limit
from ..services import cv, embeddings, llm, documents as docs, chunking, retrieval, records

router = APIRouter(prefix="/api/orgs/{org_id}", tags=["ai"])
IMG_TYPES = {"image/jpeg", "image/png", "image/webp"}
LANG = {"en": "English", "hi": "Hindi", "kn": "Kannada"}
LLM_NOTE = "AI-generated suggestion. Not a verified finding."


# ---------------------------------------------------------------- computer vision
@router.post("/cv/predict", dependencies=[Depends(limit("cv", 20))])
async def cv_predict(file: UploadFile = File(...), c: Ctx = Depends(member_ctx)):
    if file.content_type not in IMG_TYPES:
        raise HTTPException(415, "Only JPEG, PNG or WebP images are accepted")
    data = await file.read()
    if len(data) > get_settings().max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "Image is too large")
    try:
        return cv.predict(data)
    except cv.CVUnavailable as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/reports/{report_id}/analyze", dependencies=[Depends(limit("cv", 20))])
async def analyze_evidence(report_id: str, force: bool = False, c: Ctx = Depends(member_ctx)):
    """Runs the CV model on this report's issue photos and stores the results (visible to the reporter and admins).
    With no model configured it answers 200 with state=not_configured: nothing is invented."""
    st = cv.status()
    if st["state"] != "configured":
        return {"state": st["state"], "message": st["message"], "analyzed": 0}
    ev = await c.rest.select("report_evidence", c.user.token, {"report_id": f"eq.{report_id}", "kind": "eq.issue", "organization_id": f"eq.{c.org_id}"})
    done = {d["evidence_id"] for d in await c.rest.select("detections", c.user.token, {"report_id": f"eq.{report_id}", "select": "evidence_id"})}
    n = 0
    for e in ev:
        if e["id"] in done and not force:
            continue
        data = await c.rest.storage_download("evidence", e["storage_path"], c.user.token)
        try:
            r = cv.predict(data)
        except (cv.CVUnavailable, ValueError) as ex:
            return {"state": "error", "message": str(ex), "analyzed": n}
        await c.rest.insert("detections", c.user.token, {"organization_id": c.org_id, "report_id": report_id, "evidence_id": e["id"],
                            "model_version": r["model_version"], "results": r["detections"]})
        n += 1
    return {"state": "ok", "analyzed": n}


# ---------------------------------------------------------------- documents (RAG)
async def _ingest(c: Ctx, doc_id: str, title: str, version: int, data: bytes):
    try:
        pages = docs.extract_pages(title, data)
        chunks = chunking.chunk_pages(pages, title)
        vecs = embeddings.embed([ch["content"] for ch in chunks])
        rows = [{**ch, "organization_id": c.org_id, "document_id": doc_id, "embedding": v} for ch, v in zip(chunks, vecs)]
        for i in range(0, len(rows), 50):
            await c.rest.insert("document_chunks", c.user.token, rows[i:i + 50])
        await c.rest.update("documents", c.user.token, {"id": f"eq.{doc_id}"}, {"status": "indexed", "error": None})
        old = await c.rest.select("documents", c.user.token, {"organization_id": f"eq.{c.org_id}", "title": f"eq.{title}",
                                  "version": f"lt.{version}", "status": "neq.superseded", "select": "id"})
        for o in old:                       # older versions stop being searchable once the new one is indexed
            await c.rest.delete("document_chunks", c.user.token, {"document_id": f"eq.{o['id']}"})
            await c.rest.update("documents", c.user.token, {"id": f"eq.{o['id']}"}, {"status": "superseded"})
    except (docs.ExtractError, embeddings.EmbeddingUnavailable) as e:
        await c.rest.update("documents", c.user.token, {"id": f"eq.{doc_id}"}, {"status": "failed", "error": str(e)})
    except Exception as e:
        await c.rest.update("documents", c.user.token, {"id": f"eq.{doc_id}"}, {"status": "failed", "error": f"Unexpected error: {type(e).__name__}"})


@router.post("/documents", status_code=202, dependencies=[Depends(limit("upload", 10))])
async def upload_document(bg: BackgroundTasks, file: UploadFile = File(...), c: Ctx = Depends(admin_ctx)):
    s = get_settings()
    data = await file.read()
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "File is too large")
    name = (file.filename or "document").replace("/", "_").replace("\\", "_")[:150]
    if name.rsplit(".", 1)[-1].lower() not in docs.ALLOWED:
        raise HTTPException(415, "Only PDF, DOCX and TXT files are accepted")
    prev = await c.rest.select("documents", c.user.token, {"organization_id": f"eq.{c.org_id}", "title": f"eq.{name}", "order": "version.desc", "limit": 1, "select": "version"})
    version = (prev[0]["version"] + 1) if prev else 1
    path = f"{c.org_id}/{uuid.uuid4()}-{name}"
    async with httpx.AsyncClient(timeout=60) as hc:
        r = await hc.post(f"{s.supabase_url}/storage/v1/object/documents/{path}",
                          headers={"apikey": s.supabase_anon_key, "Authorization": f"Bearer {c.user.token}",
                                   "Content-Type": file.content_type or "application/octet-stream"}, content=data)
    if r.status_code >= 400:
        raise HTTPException(502, "Could not store the document")
    doc = (await c.rest.insert("documents", c.user.token, {"organization_id": c.org_id, "title": name, "storage_path": path,
           "version": version, "uploaded_by": c.user.id}))[0]
    bg.add_task(_ingest, c, doc["id"], name, version, data)
    return doc


@router.get("/documents")
async def list_documents(c: Ctx = Depends(admin_ctx)):
    return await c.rest.select("documents", c.user.token, {"organization_id": f"eq.{c.org_id}", "order": "created_at.desc"})


@router.post("/documents/{doc_id}/reindex", status_code=202)
async def reindex_document(doc_id: str, bg: BackgroundTasks, c: Ctx = Depends(admin_ctx)):
    rows = await c.rest.select("documents", c.user.token, {"id": f"eq.{doc_id}", "organization_id": f"eq.{c.org_id}"})
    if not rows or not rows[0].get("storage_path"):
        raise HTTPException(404, "Document not found")
    d = rows[0]
    if d["status"] == "superseded":
        raise HTTPException(409, "This version was replaced by a newer one")
    data = await c.rest.storage_download("documents", d["storage_path"], c.user.token)
    await c.rest.delete("document_chunks", c.user.token, {"document_id": f"eq.{doc_id}"})
    await c.rest.update("documents", c.user.token, {"id": f"eq.{doc_id}"}, {"status": "pending", "error": None})
    bg.add_task(_ingest, c, doc_id, d["title"], d["version"], data)
    return {"ok": True}


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str, c: Ctx = Depends(admin_ctx)):
    rows = await c.rest.select("documents", c.user.token, {"id": f"eq.{doc_id}", "organization_id": f"eq.{c.org_id}", "select": "storage_path"})
    await c.rest.delete("documents", c.user.token, {"id": f"eq.{doc_id}", "organization_id": f"eq.{c.org_id}"})   # chunks+embeddings cascade
    s = get_settings()
    if rows and rows[0].get("storage_path") and s.supabase_url:
        async with httpx.AsyncClient(timeout=30) as hc:
            await hc.delete(f"{s.supabase_url}/storage/v1/object/documents/{rows[0]['storage_path']}",
                            headers={"apikey": s.supabase_anon_key, "Authorization": f"Bearer {c.user.token}"})
    return {"ok": True}


# ---------------------------------------------------------------- assistant
class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    language: str = Field(default="en", pattern="^(en|hi|kn)$")


REPORTER_GUIDE = ("Reporter guidance: choose the closest category, describe what you see and where, add a clear photo, "
                  "and flag a safety risk only if people could be hurt.")


async def _llm(system: str, user: str) -> str:
    try:
        return await llm.generate(system, user)
    except llm.LLMUnavailable as e:
        raise HTTPException(503, str(e))


async def _names(c: Ctx):
    cats = {x["id"]: x["labels"].get("en", x["key"]) for x in await c.rest.select("categories", c.user.token, {"organization_id": f"eq.{c.org_id}"})}
    locs = {x["id"]: x["name"] for x in await c.rest.select("locations", c.user.token, {"organization_id": f"eq.{c.org_id}"})}
    return cats, locs



async def _save(c: Ctx, q: str, answer: str, sources):
    conv = (await c.rest.insert("ai_conversations", c.user.token, {
        "organization_id": c.org_id,
        "user_id": c.user.id
    }))[0]

    await c.rest.insert("ai_messages", c.user.token, [
        {
            "organization_id": c.org_id,
            "conversation_id": conv["id"],
            "role": "user",
            "content": q,
            "sources": []
        },
        {
            "organization_id": c.org_id,
            "conversation_id": conv["id"],
            "role": "assistant",
            "content": answer,
            "sources": sources
        }
    ])

@router.post("/assistant/ask", dependencies=[Depends(limit("assistant", 15))])
async def ask(body: AskIn, c: Ctx = Depends(member_ctx)):
    chunks, recs = [], REPORTER_GUIDE
    if c.role == "admin":
        if not embeddings.available():
            raise HTTPException(503, "Embedding service is not available, so the knowledge base cannot be searched.")
        qv = embeddings.embed([body.question], "query")[0]
        cand = await c.rest.rpc("match_chunks", c.user.token, {"p_org": c.org_id, "p_query": qv, "p_text": body.question, "p_k": 6})
        by_v = sorted(cand, key=lambda x: -(x["vscore"] or 0))
        by_k = sorted([x for x in cand if (x["kscore"] or 0) > 0], key=lambda x: -x["kscore"])
        chunks = retrieval.rrf(by_v, by_k, k=5)
        alerts = await c.rest.select("risk_alerts", c.user.token, {"organization_id": f"eq.{c.org_id}", "status": "in.(open,acknowledged,investigating)",
                                     "limit": 10, "select": "explanation,created_at"})
        recs = "\n".join(f'- ({a["created_at"][:10]}) {a["explanation"]}' for a in alerts)
    system, user = llm.build_prompt(body.question, chunks, recs, LANG[body.language])
    answer = await _llm(system, user)
    sources = [{"title": x["title"], "page": x.get("page"), "section": x.get("section")} for x in chunks]
    await _save(c, body.question, answer, sources)
    return {"answer": answer, "sources": sources, "ai_generated": True,
            "note": LLM_NOTE + ("" if chunks or c.role != "admin" else " No matching documents were found.")}


@router.get("/assistant/history")
async def history(c: Ctx = Depends(member_ctx)):
    convs = await c.rest.select("ai_conversations", c.user.token, {"organization_id": f"eq.{c.org_id}", "user_id": f"eq.{c.user.id}",
                                "order": "created_at.desc", "limit": 10, "select": "id,created_at"})
    if not convs:
        return []
    ids = ",".join(x["id"] for x in convs)
    msgs = await c.rest.select("ai_messages", c.user.token, {"conversation_id": f"in.({ids})", "order": "created_at.asc"})
    return [{"id": x["id"], "created_at": x["created_at"], "messages": [m for m in msgs if m["conversation_id"] == x["id"]]} for x in convs]


class LangIn(BaseModel):
    language: str = Field(default="en", pattern="^(en|hi|kn)$")


@router.post("/reports/{report_id}/summary", dependencies=[Depends(limit("assistant", 15))])
async def summarize_report(report_id: str, body: LangIn, c: Ctx = Depends(admin_ctx)):
    t, f = c.user.token, {"report_id": f"eq.{report_id}"}
    rep = await c.rest.select("reports", t, {"id": f"eq.{report_id}", "organization_id": f"eq.{c.org_id}"})
    if not rep:
        raise HTTPException(404, "Report not found")
    cats, locs = await _names(c)
    facts = records.facts_for_single(rep[0], await c.rest.select("status_history", t, {**f, "order": "created_at"}),
                                     await c.rest.select("report_comments", t, {**f, "order": "created_at"}),
                                     await c.rest.select("maintenance_updates", t, {**f, "order": "created_at"}),
                                     await c.rest.select("detections", t, f), cats, locs)
    sys_, usr = llm.build_task_prompt("Summarize this issue for an administrator in at most 8 lines: what was reported, where, current state, "
                                      "what has been done, and what is still open.", facts, LANG[body.language])
    return {"summary": await _llm(sys_, usr), "ai_generated": True, "note": LLM_NOTE}


class GroupIn(BaseModel):
    location_id: str | None = None
    category_id: str | None = None
    days: int = Field(default=90, ge=7, le=730)
    language: str = Field(default="en", pattern="^(en|hi|kn)$")


async def _group_reports(c: Ctx, location_id, category_id, days):
    since = date.fromordinal(date.today().toordinal() - days).isoformat()
    p = {"organization_id": f"eq.{c.org_id}", "created_at": f"gte.{since}", "order": "created_at.asc", "limit": 500}
    if location_id:
        p["location_id"] = f"eq.{location_id}"
    if category_id:
        p["category_id"] = f"eq.{category_id}"
    return await c.rest.select("reports", c.user.token, p)


@router.post("/summaries/group", dependencies=[Depends(limit("assistant", 15))])
async def summarize_group(body: GroupIn, c: Ctx = Depends(admin_ctx)):
    reps = await _group_reports(c, body.location_id, body.category_id, body.days)
    if not reps:
        return {"summary": "No reports match this selection.", "ai_generated": False, "note": ""}
    cats, locs = await _names(c)
    facts = records.facts_for_reports(reps, cats, locs, f"last {body.days} days")
    sys_, usr = llm.build_task_prompt("Summarize these reports: recurring problems, timeline, current open items. Quote counts exactly from FACTS.", facts, LANG[body.language])
    return {"summary": await _llm(sys_, usr), "ai_generated": True, "note": LLM_NOTE, "report_count": len(reps)}


@router.post("/maintenance-report", dependencies=[Depends(limit("assistant", 15))])
async def maintenance_report(body: GroupIn, c: Ctx = Depends(admin_ctx)):
    reps = await _group_reports(c, body.location_id, body.category_id, body.days)
    if not reps:
        raise HTTPException(404, "No reports in this period/selection")
    cats, locs = await _names(c)
    ids = ",".join(r["id"] for r in reps)
    notes = await c.rest.select("maintenance_updates", c.user.token, {"report_id": f"in.({ids})", "order": "created_at.asc", "limit": 300})
    facts = records.facts_for_reports(reps, cats, locs, f"last {body.days} days") + "\nMAINTENANCE NOTES:\n" + "\n".join(f'- [{n["created_at"][:10]}] {n["note"][:200]}' for n in notes)
    sys_, usr = llm.build_task_prompt("Write a DRAFT maintenance report with sections: Overview, Issues by category, Actions taken (only from notes), "
                                      "Open items, Suggested next steps (labelled AI suggestions). Use only FACTS.", facts, LANG[body.language])
    return {"draft": await _llm(sys_, usr), "ai_generated": True, "note": LLM_NOTE + " Review before sharing.", "report_count": len(reps)}


class ImproveIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=3, max_length=5000)
    language: str = Field(default="en", pattern="^(en|hi|kn)$")


@router.post("/assistant/improve-description", dependencies=[Depends(limit("assistant", 15))])
async def improve_description(body: ImproveIn, c: Ctx = Depends(member_ctx)):
    sys_, usr = llm.build_task_prompt("Rewrite the reporter's description to be clearer and more specific using ONLY what they wrote (add no new details). "
                                      "Then list up to 3 short questions they could answer to make the report more useful.",
                                      f"title: {body.title}\ndescription: {body.description}", LANG[body.language])
    return {"suggestion": await _llm(sys_, usr), "ai_generated": True, "note": LLM_NOTE}


@router.post("/reports/{report_id}/explain-status", dependencies=[Depends(limit("assistant", 15))])
async def explain_status(report_id: str, body: LangIn, c: Ctx = Depends(member_ctx)):
    rep = await c.rest.select("reports", c.user.token, {"id": f"eq.{report_id}", "organization_id": f"eq.{c.org_id}"})   # RLS: reporters see only their own
    if not rep:
        raise HTTPException(404, "Report not found")
    hist = await c.rest.select("status_history", c.user.token, {"report_id": f"eq.{report_id}", "order": "created_at"})
    cm = await c.rest.select("report_comments", c.user.token, {"report_id": f"eq.{report_id}", "order": "created_at"})
    cats, locs = await _names(c)
    facts = records.facts_for_single(rep[0], hist, cm, [], [], cats, locs)
    sys_, usr = llm.build_task_prompt("Explain to the reporter, in simple words, what the current status means and what happens next. "
                                      "If an administrator asked for information, say so.", facts, LANG[body.language])
    return {"explanation": await _llm(sys_, usr), "ai_generated": True, "note": LLM_NOTE}
