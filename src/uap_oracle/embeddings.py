from functools import lru_cache
from importlib.metadata import version

from fastembed import TextEmbedding

from .settings import MODEL_CACHE, MODEL_DIM, MODEL_NAME


def model_version() -> str:
    # FastEmbed resolves a Hugging Face snapshot; keep its commit with every vector.
    snapshot = model().model._model_dir.name
    return f"fastembed-{version('fastembed')}:{snapshot}"


@lru_cache(maxsize=1)
def model():
    MODEL_CACHE.mkdir(parents=True, exist_ok=True)
    return TextEmbedding(model_name=MODEL_NAME, cache_dir=str(MODEL_CACHE))


def embed(texts: list[str]):
    vectors = list(model().embed(texts))
    if any(len(v) != MODEL_DIM for v in vectors):
        raise ValueError(f"{MODEL_NAME} did not produce {MODEL_DIM}-dimension vectors")
    return vectors
