"""Optional local cross-encoder ordering of an already-retrieved document pool."""
import math
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Literal

from fastembed.rerank.cross_encoder import TextCrossEncoder
from huggingface_hub import snapshot_download

from .settings import MODEL_CACHE
from .token_budget import PAIR_LIMIT, QUERY_CONTENT_LIMIT, untruncated, validate_query

RerankerProfile = Literal["off", "minilm-v1"]
DEFAULT_RERANKER: RerankerProfile = "off"
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
RERANK_REVISION = "a09144355adeed5f58c8ed011d209bf8ee5a1fec"
DEFAULT_CANDIDATE_LIMIT = 10


def _snapshot(files):
    cache = MODEL_CACHE / "rerank"
    # Use a pinned snapshot. A warm cached model needs no network request.
    path = cache / "models--Xenova--ms-marco-MiniLM-L-6-v2" / "snapshots" / RERANK_REVISION
    if not all((path / name).is_file() for name in files):
        path = Path(snapshot_download(RERANK_MODEL, revision=RERANK_REVISION, cache_dir=str(cache), allow_patterns=files))
    return path


def rerank_tokenizer_path():
    # Index sizing needs the pinned tokenizer, not a reranking inference session.
    return _snapshot(["tokenizer.json"]) / "tokenizer.json"


@lru_cache(maxsize=1)
def rerank_model():
    path = _snapshot(["config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "onnx/model.onnx"])
    cache = MODEL_CACHE / "rerank"
    return TextCrossEncoder(RERANK_MODEL, cache_dir=str(cache), specific_model_path=str(path),
                            providers=["CPUExecutionProvider"], threads=2)


def reranker_identity(profile: RerankerProfile) -> dict:
    if profile == "off":
        return {"profile": "off"}
    if profile != "minilm-v1":
        raise ValueError(f"unknown reranker: {profile}")
    rerank_model()
    return {"profile": profile, "model": RERANK_MODEL, "revision": RERANK_REVISION,
            "runtime": f"fastembed-{version('fastembed')}", "provider": "CPUExecutionProvider", "threads": 2,
            "query_input": "original_question", "document_input": "full_parent_chunk",
            "score_type": "raw_logit", "max_pair_tokens": PAIR_LIMIT,
            "max_query_content_tokens": QUERY_CONTENT_LIMIT}


def rerank_results(query: str, candidates: list[dict], limit: int) -> tuple[list[dict], dict]:
    started = perf_counter()
    identity = reranker_identity("minilm-v1")
    encoder = rerank_model()
    # Fail explicitly instead of silently clipping evidence from long future chunks.
    tokenizer = untruncated(encoder.model.tokenizer)
    validate_query(query, tokenizer)
    token_counts = [len(tokenizer.encode(query, item["passage"]).ids) for item in candidates]
    if any(n > identity["max_pair_tokens"] for n in token_counts):
        raise ValueError("Reranker query/passage exceeds 512 tokens; use reranker=off or shorter source chunks")
    scores = list(encoder.rerank(query, [item["passage"] for item in candidates], batch_size=16)) if candidates else []
    if len(scores) != len(candidates) or any(not math.isfinite(float(s)) for s in scores):
        raise RuntimeError("reranker returned missing or non-finite scores")
    scored = [{**item, "retrieval_rank": i, "rerank_score": float(score)}
              for i, (item, score) in enumerate(zip(candidates, scores, strict=True), 1)]
    ordered = sorted(scored, key=lambda item: (-item["rerank_score"], item["retrieval_rank"]))[:limit]
    pool = [{**{key: item[key] for key in ("chunk_id", "document_id", "page_start", "page_end", "source",
                                         "score", "retrieval_rank", "rerank_score")},
             **({"candidate_fusion": item["candidate_fusion"]} if "candidate_fusion" in item else {})}
            for item in scored]
    return ordered, {**identity, "candidate_count": len(candidates), "candidates": pool,
                     "pair_token_counts": token_counts, "elapsed_ms": (perf_counter() - started) * 1000}
