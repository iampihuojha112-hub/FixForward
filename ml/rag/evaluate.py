"""Retrieval evaluation (separate from LLM answer quality). queries.json: [{"query": "...", "relevant": ["doc_a.txt"]}]
docs folder: *.txt files, one per document. Methods: tfidf (keyword) and, if installed, embedding models."""
import argparse, json, time
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def rank_tfidf(docs, queries):
    v = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True); d = v.fit_transform(docs)
    return cosine_similarity(v.transform(queries), d)


def rank_embed(docs, queries, model):
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(model)
    return m.encode(["query: " + q for q in queries], normalize_embeddings=True) @ m.encode(["passage: " + d for d in docs], normalize_embeddings=True).T


def metrics(S, names, gold, ks=(1, 3)):
    out = {f"recall@{k}": [] for k in ks}; out.update({f"precision@{k}": [] for k in ks}); rr = []
    for qi, rel in enumerate(gold):
        order = list(np.argsort(-S[qi])); rel = set(rel); top = lambda k: {names[j] for j in order[:k]}
        for k in ks:
            out[f"recall@{k}"].append(len(top(k) & rel) / len(rel)); out[f"precision@{k}"].append(len(top(k) & rel) / k)
        rr.append(next((1 / (n + 1) for n, j in enumerate(order) if names[j] in rel), 0.0))
    return {**{k: round(float(np.mean(v)), 3) for k, v in out.items()}, "MRR": round(float(np.mean(rr)), 3)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--docs", required=True); ap.add_argument("--queries", required=True)
    ap.add_argument("--embed-models", nargs="*", default=[]); a = ap.parse_args()
    files = sorted(Path(a.docs).glob("*.txt")); names = [f.name for f in files]; docs = [f.read_text(encoding="utf-8") for f in files]
    qs = json.loads(Path(a.queries).read_text(encoding="utf-8")); q = [x["query"] for x in qs]; gold = [x["relevant"] for x in qs]
    runs = [("tfidf_char", lambda: rank_tfidf(docs, q))] + [(m, (lambda mm=m: rank_embed(docs, q, mm))) for m in a.embed_models]
    for name, fn in runs:
        t = time.time(); S = fn(); print(json.dumps({"method": name, **metrics(S, names, gold), "latency_s": round(time.time() - t, 3)}))


if __name__ == "__main__":
    main()
