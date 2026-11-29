"""Report analysis: duplicate candidates + re-scored priority. Used (a) by the system right after submission when a
service key is configured, and (b) by administrators on demand. Admin overrides are never overwritten."""
from . import duplicates as dup, priority as prio


async def analyze_report(rest, token: str, org_id: str, report_id: str) -> dict:
    pool = await rest.select("reports", token, {"organization_id": f"eq.{org_id}", "limit": 2000,
                             "select": "id,title,description,category_id,location_id,created_at,severity,safety_risk,priority_override_reason"})
    cur = next((r for r in pool if r["id"] == report_id), None)
    if not cur:
        return {"candidates": [], "found": False}
    cands = dup.find_candidates(cur, pool)
    for cd in cands:
        await rest._req("POST", "/rest/v1/duplicate_candidates", token, params={"on_conflict": "report_id,other_report_id"},
                        json={"organization_id": org_id, "report_id": report_id, "other_report_id": cd["other_report_id"],
                              "score": cd["score"], "method": dup.METHOD, "evaluation_version": dup.EVAL_VERSION},
                        headers={"Prefer": "resolution=ignore-duplicates,return=minimal"})
    weight = 5
    if cur.get("category_id"):
        c = await rest.select("categories", token, {"id": f"eq.{cur['category_id']}", "select": "weight"})
        weight = c[0]["weight"] if c else 5
    recurring = False
    if cur.get("location_id"):
        al = await rest.select("risk_alerts", token, {"organization_id": f"eq.{org_id}", "status": "not.in.(dismissed,addressed)",
                               "location_id": f"eq.{cur['location_id']}", "select": "id", "limit": 1})
        recurring = bool(al)
    res = prio.compute_priority(
        cur["severity"],
        cur["safety_risk"],
        weight,
        related_reports=len(cands),
        recurring=recurring
    )
    rescored = False

    if not cur.get("priority_override_reason"):      # never overwrite an administrator's decision
        await rest.update("reports", token, {"id": f"eq.{report_id}", "organization_id": f"eq.{org_id}"},
                          {"priority": res.level, "priority_score": res.score, "priority_explanation": res.explanation})
        rescored = True
    return {"candidates": cands, "found": True, "rescored": rescored, "priority": res.level, "score": res.score}
