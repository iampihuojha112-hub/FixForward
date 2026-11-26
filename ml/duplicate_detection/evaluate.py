"""Compare duplicate-detection methods on YOUR labelled pairs.
reports.csv: id,text      pairs.csv: id_a,id_b,label   (label 1 = same incident, 0 = different)
The threshold is picked on a seeded validation half and reported on the other (test) half.
Ranking metrics (P@K, MRR) use every labelled duplicate as ground truth."""
import argparse, csv, json, random
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

METHODS = {"tfidf_word": dict(analyzer="word", ngram_range=(1, 2), sublinear_tf=True),
           "tfidf_char": dict(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)}


def similarity_matrix(texts, method, st_model=None):
    if method == "sentence_transformer":
        from sentence_transformers import SentenceTransformer
        v = SentenceTransformer(st_model).encode(texts, normalize_embeddings=True); return v @ v.T
    m = TfidfVectorizer(**METHODS[method]).fit_transform(texts); return cosine_similarity(m)


def prf(y, pred):
    tp = int(sum(1 for a, b in zip(y, pred) if a and b)); fp = int(sum(1 for a, b in zip(y, pred) if not a and b))
    fn = int(sum(1 for a, b in zip(y, pred) if a and not b))
    p = tp / (tp + fp) if tp + fp else 0.0; r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def evaluate(ids, texts, pairs, method, seed=42, ks=(1, 3), st_model=None):
    S = similarity_matrix(texts, method, st_model); ix = {i: n for n, i in enumerate(ids)}
    rows = [(ix[a], ix[b], int(l)) for a, b, l in pairs if a in ix and b in ix]
    rng = random.Random(seed); rng.shuffle(rows); half = len(rows) // 2; val, test = rows[:half], rows[half:]
    best_t, best_f = 0.5, -1
    for t in np.linspace(0.05, 0.95, 91):
        f = prf([r[2] for r in val], [S[r[0], r[1]] >= t for r in val])[2]
        if f > best_f: best_f, best_t = f, float(t)
    p, r, f1 = prf([x[2] for x in test], [S[x[0], x[1]] >= best_t for x in test])
    pos = {}
    for a, b, l in rows:
        if l: pos.setdefault(a, set()).add(b); pos.setdefault(b, set()).add(a)
    pk = {k: [] for k in ks}; rr = []
    for q, rel in pos.items():
        order = [j for j in np.argsort(-S[q]) if j != q]
        for k in ks: pk[k].append(len(set(order[:k]) & rel) / k)
        rr.append(next((1 / (n + 1) for n, j in enumerate(order) if j in rel), 0.0))
    return {"method": method, "threshold_from_val": round(best_t, 2), "test_precision": round(p, 3), "test_recall": round(r, 3),
            "test_f1": round(f1, 3), **{f"P@{k}": round(float(np.mean(v)), 3) for k, v in pk.items()}, "MRR": round(float(np.mean(rr)), 3),
            "n_test_pairs": len(test)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--reports", required=True); ap.add_argument("--pairs", required=True)
    ap.add_argument("--methods", nargs="+", default=list(METHODS)); ap.add_argument("--st-model", default="intfloat/multilingual-e5-small")
    a = ap.parse_args()
    rep = list(csv.DictReader(open(a.reports, encoding="utf-8"))); pairs = [(r["id_a"], r["id_b"], r["label"]) for r in csv.DictReader(open(a.pairs, encoding="utf-8"))]
    for m in a.methods: print(json.dumps(evaluate([r["id"] for r in rep], [r["text"] for r in rep], pairs, m, st_model=a.st_model), ensure_ascii=False))


if __name__ == "__main__":
    main()
