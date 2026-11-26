"""HEURISTIC checks of generated answers against the chunks that were retrieved. These do NOT replace human review.
Input JSONL, one per line: {"question":..., "answer":..., "chunks":[{"title":..,"page":..,"content":..}], "expect_abstain": false}
Reports: citation_validity (every [n] points to an existing source), groundedness (share of answer sentences whose content
words mostly appear in the chunks), abstention_correct (says 'not enough information' exactly when it should)."""
import argparse, json, re
from pathlib import Path

STOP = set("the a an of to in and or is are was were be for on at by with from as it this that these those can will should may".split())
ABSTAIN = ("not enough information", "does not contain", "do not contain", "not recorded", "cannot find", "no information",
           "knowledge base does not", "जानकारी नहीं", "ಮಾಹಿತಿ ಇಲ್ಲ")


def words(t):
    return {w for w in re.findall(r"[\w\u0900-\u097F\u0C80-\u0CFF]+", t.lower()) if w not in STOP and len(w) > 2}


def citation_validity(answer, n_sources):
    cites = [int(x) for x in re.findall(r"\[(\d+)\]", answer)]
    return {"cited": len(cites), "invalid": [c for c in cites if not 1 <= c <= n_sources]}


def groundedness(answer, chunks, min_overlap=0.6):
    ctx = set().union(*(words(c["content"]) for c in chunks)) if chunks else set()
    sents = [s for s in re.split(r"(?<=[.!?।])\s+", answer) if len(words(s)) >= 4]
    if not sents:
        return 1.0
    ok = sum(1 for s in sents if len(words(s) & ctx) / len(words(s)) >= min_overlap)
    return ok / len(sents)


def abstained(answer):
    a = answer.lower()
    return any(p in a for p in ABSTAIN)


def score(rows):
    n = len(rows) or 1
    cv = [citation_validity(r["answer"], len(r["chunks"])) for r in rows]
    return {"n": len(rows), "citation_validity": round(sum(1 for c in cv if not c["invalid"]) / n, 3),
            "groundedness": round(sum(groundedness(r["answer"], r["chunks"]) for r in rows) / n, 3),
            "abstention_correct": round(sum(1 for r in rows if abstained(r["answer"]) == bool(r.get("expect_abstain"))) / n, 3)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--answers", required=True); a = ap.parse_args()
    print(json.dumps(score([json.loads(l) for l in Path(a.answers).read_text(encoding="utf-8").splitlines() if l.strip()]), indent=1))
