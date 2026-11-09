"""Actual tokenizer budgets; never infer token counts from character lengths."""
import hashlib
import re
from functools import lru_cache

from tokenizers import Tokenizer

EMBEDDING_LIMIT = 512
PAIR_LIMIT = 512
QUERY_CONTENT_LIMIT = 128
PASSAGE_PAIR_LIMIT = PAIR_LIMIT - QUERY_CONTENT_LIMIT
BUDGET_VERSION = "bge512-minilm512-query128-v1"


class TokenOverflow(ValueError):
    pass


def untruncated(tokenizer):
    copy = Tokenizer.from_str(tokenizer.to_str())
    copy.no_truncation()
    copy.no_padding()
    return copy


@lru_cache(maxsize=1)
def embedding_tokenizer():
    from .embeddings import model
    return untruncated(model().model.tokenizer)


@lru_cache(maxsize=1)
def rerank_tokenizer():
    from .rerank import rerank_tokenizer_path
    return untruncated(Tokenizer.from_file(str(rerank_tokenizer_path())))


def validate_embedding(text: str):
    count = len(embedding_tokenizer().encode(text).ids)
    if count > EMBEDDING_LIMIT:
        raise TokenOverflow(f"Embedding input has {count} tokens; maximum is {EMBEDDING_LIMIT}; input was not truncated")
    return count


def validate_query(query: str, tokenizer=None):
    tokenizer = tokenizer if tokenizer is not None else rerank_tokenizer()
    count = len(tokenizer.encode(query, add_special_tokens=False).ids)
    if count > QUERY_CONTENT_LIMIT:
        raise TokenOverflow(f"Reranker query has {count} content tokens; maximum is {QUERY_CONTENT_LIMIT}; shorten the query or use reranker=off")
    return count


def representation_counts(text: str):
    return {"embedding_tokens": len(embedding_tokenizer().encode(text).ids),
            "empty_query_pair_tokens": len(rerank_tokenizer().encode("", text).ids)}


def fits(text: str):
    # The optional insertion-only view can change tokenization in either direction.
    from .text_views import spacing_view
    derived = spacing_view(text)[0]
    for value in dict.fromkeys((text, derived)):
        counts = representation_counts(value)
        if counts["embedding_tokens"] > EMBEDDING_LIMIT or counts["empty_query_pair_tokens"] > PASSAGE_PAIR_LIMIT:
            return False
    return True


def split_spans(text: str, max_chars: int = 2000):
    """Contiguous end-exclusive spans, preserving every character and making progress.

    Prefer whitespace boundaries. Binary search finds a fitting prefix, not
    necessarily the longest one: tokenizer length need not be monotonic. Every
    chosen boundary is checked again, including after whitespace adjustment.
    """
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        if not fits(text[start:end]):
            lo, hi = start, end
            while lo + 1 < hi:
                middle = (lo + hi) // 2
                if fits(text[start:middle]):
                    lo = middle
                else:
                    hi = middle
            end = lo
            if end == start:
                raise TokenOverflow("A source character cannot fit the representation budget")
        if end < len(text):
            boundaries = [m.end() + start for m in re.finditer(r"\s+", text[start:end])]
            for boundary in reversed(boundaries):
                if boundary >= start + (end - start) // 2 and fits(text[start:boundary]):
                    end = boundary
                    break
        if not fits(text[start:end]):
            raise TokenOverflow("Source span exceeds representation budget")
        yield start, end
        start = end


def budget_identity():
    from .embeddings import model_version
    from .rerank import RERANK_MODEL, RERANK_REVISION
    from .settings import MODEL_NAME
    return {"version": BUDGET_VERSION, "embedding_model": MODEL_NAME,
            "embedding_revision": model_version(), "embedding_limit": EMBEDDING_LIMIT,
            "rerank_model": RERANK_MODEL, "rerank_revision": RERANK_REVISION,
            "pair_limit": PAIR_LIMIT, "query_content_limit": QUERY_CONTENT_LIMIT,
            "empty_query_pair_limit": PASSAGE_PAIR_LIMIT,
            "embedding_tokenizer_sha256": hashlib.sha256(embedding_tokenizer().to_str().encode()).hexdigest(),
            "rerank_tokenizer_sha256": hashlib.sha256(rerank_tokenizer().to_str().encode()).hexdigest(),
            "tokenizer_hash_policy": "serialized_without_truncation_or_padding",
            "derived_view_checked": "reviewed-spacing-v1"}
