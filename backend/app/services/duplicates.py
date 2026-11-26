"""Duplicate/similarity candidates: character n-gram TF-IDF (works for English, Hindi, Kannada)
plus category, location and time signals. Suggestions only: an admin always decides."""
from datetime import datetime
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

METHOD = "tfidf-char-ngram+meta"
EVAL_VERSION = "unevaluated"   # update after running ml/duplicate_detection/evaluate.py on real labelled pairs


def _parse(ts):
    return ts if isinstance(ts, datetime) else datetime.fromisoformat(str(ts).replace("Z", "+00:00"))


def find_candidates(new: dict, existing: list, threshold: float = 0.35, top_k: int = 5) -> list:
    pool = [r for r in existing if r["id"] != new.get("id")]
    if not pool:
        return []
    texts = [f'{r["title"]} {r["description"]}' for r in pool] + [f'{new["title"]} {new["description"]}']
    m = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True).fit_transform(texts)
    sims = cosine_similarity(m[-1], m[:-1])[0]
    out = []
    for r, s in zip(pool, sims):
        score = float(s)
        if new.get("category_id") and r.get("category_id") == new["category_id"]:
            score += 0.10
        if new.get("location_id") and r.get("location_id") == new["location_id"]:
            score += 0.15
        try:
            if abs((_parse(new["created_at"]) - _parse(r["created_at"])).days) <= 14:
                score += 0.05
        except (KeyError, ValueError, TypeError):
            pass
        score = min(score, 1.0)
        if score >= threshold:
            out.append({"other_report_id": r["id"], "score": round(score, 4), "text_similarity": round(float(s), 4)})
    return sorted(out, key=lambda x: -x["score"])[:top_k]
