"""Explainable, RULE-BASED priority score. This is NOT a trained ML model."""
from dataclasses import dataclass


@dataclass
class PriorityResult:
    score: int
    level: str
    explanation: list


def compute_priority(severity, safety_risk, category_weight, related_reports=0, recurring=False) -> PriorityResult:
    sev = (max(1, min(5, severity)) - 1) * 10            # 0..40
    saf = 25 if safety_risk else 0                        # 0 or 25
    cat = round(max(0, min(10, category_weight)) * 1.5)   # 0..15
    rel = min(related_reports, 4) * 3                     # 0..12
    rec = 8 if recurring else 0                           # 0 or 8
    parts = [
        {"factor": "severity", "points": sev, "why": f"Reporter-observed severity {severity}/5"},
        {"factor": "safety", "points": saf, "why": "Safety risk flagged" if safety_risk else "No safety risk flagged"},
        {"factor": "category", "points": cat, "why": f"Category weight {category_weight}/10"},
        {"factor": "related_reports", "points": rel, "why": f"{related_reports} related report(s)"},
        {"factor": "recurrence", "points": rec,
         "why": "Location has a recurring-issue alert" if recurring else "No recurrence alert"},
    ]
    score = min(100, sev + saf + cat + rel + rec)
    level = "critical" if score >= 75 else "high" if score >= 55 else "medium" if score >= 30 else "low"
    return PriorityResult(score, level, parts)
