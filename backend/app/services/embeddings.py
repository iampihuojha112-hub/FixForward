from functools import lru_cache
from ..core.config import get_settings


class EmbeddingUnavailable(Exception):
    pass


@lru_cache
def _model():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as e:
        raise EmbeddingUnavailable("sentence-transformers is not installed (pip install -r requirements-ml.txt)") from e
    return SentenceTransformer(get_settings().embedding_model)


def available() -> bool:
    try:
        import sentence_transformers  # noqa: F401
        return True
    except ImportError:
        return False


def embed(texts: list, kind: str = "passage") -> list:
    """E5 models expect 'query: ' / 'passage: ' prefixes. 384-dim output must match vector(384)."""
    prefix = "query: " if kind == "query" else "passage: "
    vecs = _model().encode([prefix + t for t in texts], normalize_embeddings=True)
    return [v.tolist() for v in vecs]
