def rrf(vector_ranked: list, keyword_ranked: list, k: int = 6, c: int = 60) -> list:
    """Reciprocal Rank Fusion of two ranked lists of chunk dicts (key: id)."""
    score, by_id = {}, {}
    for ranked in (vector_ranked, keyword_ranked):
        for rank, ch in enumerate(ranked):
            score[ch["id"]] = score.get(ch["id"], 0) + 1 / (c + rank + 1)
            by_id[ch["id"]] = ch
    return [by_id[i] for i in sorted(score, key=score.get, reverse=True)[:k]]
