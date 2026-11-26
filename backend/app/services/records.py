"""Builds FACTS from database rows. Numbers/dates/locations given to the AI are computed here in code,
so the model summarises them instead of inventing them."""
from collections import Counter


def _line(r: dict, cats: dict, locs: dict) -> str:
    return (f'- [{r["created_at"][:10]}] "{r["title"]}" | category={cats.get(r.get("category_id"), "n/a")} | '
            f'location={locs.get(r.get("location_id"), "n/a")} | status={r["status"]} | priority={r["priority"]} | severity={r["severity"]}/5')


def facts_for_reports(reports: list, cats: dict, locs: dict, label: str) -> str:
    c_status = Counter(r["status"] for r in reports); c_cat = Counter(cats.get(r.get("category_id"), "n/a") for r in reports)
    head = (f"FACTS ({label}): total_reports={len(reports)}; by_status={dict(c_status)}; by_category={dict(c_cat)}; "
            f"date_range={min((r['created_at'][:10] for r in reports), default='n/a')}..{max((r['created_at'][:10] for r in reports), default='n/a')}")
    return head + "\n" + "\n".join(_line(r, cats, locs) for r in reports[:60])


def facts_for_single(report: dict, history: list, comments: list, notes: list, detections: list, cats: dict, locs: dict) -> str:
    det = "; ".join(f'{d["label"]} ({d["confidence"]:.2f})' for x in detections for d in (x.get("results") or [])) or "none (no CV result)"
    return "\n".join([
        "REPORT RECORD:", _line(report, cats, locs), f'description: {report["description"][:1500]}',
        "status_history: " + " -> ".join(f'{h["to_status"]}@{h["created_at"][:10]}' for h in history),
        "priority_explanation: " + "; ".join(f'{p["why"]} (+{p["points"]})' for p in (report.get("priority_explanation") or [])),
        "comments: " + " | ".join(f'{c["kind"]}: {c["body"][:200]}' for c in comments) if comments else "comments: none",
        "maintenance_notes: " + " | ".join(n["note"][:200] for n in notes) if notes else "maintenance_notes: none",
        f"cv_detections: {det}"])
