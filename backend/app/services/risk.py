"""Recurring Infrastructure Risk Detection. Pattern-based alerts, NOT confirmed diagnoses."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone


def _dt(v):
    d = v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _cell(r, grid=0.001):
    if r.get("location_id"):
        return str(r["location_id"])
    if r.get("latitude") is not None and r.get("longitude") is not None:
        return f'geo:{round(r["latitude"] / grid)}:{round(r["longitude"] / grid)}'
    return None


SUGGESTED = {
    "moisture": "Suggested (not a diagnosis): check pipework, waterproofing/roofing and drainage near this location.",
    "electrical": "Suggested (not a diagnosis): have a qualified electrician inspect the wiring, fittings and supply here.",
}
DEFAULT_SUGGESTION = "Suggested (not a diagnosis): inspect the area in person and compare the linked reports."


def detect_recurring(reports, categories, now=None, window_days=60, min_reports=3):
    """reports: id, category_id, location_id, latitude, longitude, created_at.
    categories: id -> {key, risk_group}. Categories sharing a risk_group are analysed together."""
    now = now or datetime.now(timezone.utc)
    start = now - timedelta(days=window_days)
    groups = defaultdict(list)
    for r in reports:
        t = _dt(r["created_at"])
        cell = _cell(r)
        cat = categories.get(str(r.get("category_id")))
        if t < start or t > now or cell is None or not cat:
            continue
        groups[(cell, cat.get("risk_group") or cat["key"])].append((t, r, cat["key"]))
    mid = start + timedelta(days=window_days / 2)
    alerts = []
    for (cell, gkey), items in groups.items():
        if len(items) < min_reports:
            continue
        first = sum(1 for t, _, _ in items if t < mid)
        second = len(items) - first
        trend = "increasing" if second > first else "decreasing" if second < first else "steady"
        cats = sorted({k for _, _, k in items})
        alerts.append({
            "group_key": f"{cell}|{gkey}",
            "location_id": None if cell.startswith("geo:") else cell,
            "window_days": window_days,
            "report_ids": [str(r["id"]) for _, r, _ in items],
            "categories": cats, "trend": trend,
            "explanation": (f"{len(items)} related reports ({', '.join(cats)}) were filed at the same location in the "
                            f"last {window_days} days ({first} in the first half, {second} in the second half; "
                            f"trend: {trend}). This is a pattern-based alert, not a confirmed diagnosis. "
                            "A joint inspection is recommended. " + SUGGESTED.get(gkey, DEFAULT_SUGGESTION)),
        })
    return sorted(alerts, key=lambda a: -len(a["report_ids"]))
