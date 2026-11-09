"""Read-only scan of stored and derived inputs against actual runtime tokenizers."""
from .db import connect
from .embeddings import model
from .rerank import rerank_model
from .sentences import SENTENCE_VERSION, representations, sentence_spans
from .settings import CHUNKING_VERSION, MODEL_NAME
from .text_views import spacing_view
from .token_budget import (EMBEDDING_LIMIT, PASSAGE_PAIR_LIMIT, budget_identity,
                           embedding_tokenizer, rerank_tokenizer, representation_counts)


def audit_tokens(collection_id: str):
    identity = budget_identity()
    issues = []
    counts = {"parents": 0, "sentences": 0, "derived_parents": 0, "derived_sentences": 0}
    maxima = {"embedding_tokens": 0, "empty_query_pair_tokens": 0}
    runtime_embedding = model().model.tokenizer
    runtime_rerank = rerank_model().model.tokenizer

    def check(kind, identifier, text):
        counts[kind] += 1
        measured = representation_counts(text)
        for key, value in measured.items():
            maxima[key] = max(maxima[key], value)
        if measured["embedding_tokens"] > EMBEDDING_LIMIT or measured["empty_query_pair_tokens"] > PASSAGE_PAIR_LIMIT:
            issues.append({"kind": kind, "id": identifier, "error": "budget_exceeded", **measured})
        for name, runtime, expected in (
            ("embedding", runtime_embedding.encode(text), embedding_tokenizer().encode(text)),
            ("rerank", runtime_rerank.encode("", text), rerank_tokenizer().encode("", text)),
        ):
            active = [i for i, mask in zip(runtime.ids, runtime.attention_mask, strict=True) if mask]
            if active != expected.ids:
                issues.append({"kind": kind, "id": identifier, "error": "runtime_token_mismatch", "model": name})

    with connect() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        chunks = conn.execute(
            "SELECT c.chunk_id,c.text,c.metadata,c.chunking_version FROM chunks c "
            "JOIN documents d USING(document_id) WHERE d.collection_id=%s ORDER BY c.chunk_id",
            (collection_id,)).fetchall()
        if not chunks:
            raise ValueError(f"no chunks in collection {collection_id}")
        for chunk_id, text, metadata, version in chunks:
            if version != CHUNKING_VERSION or metadata.get("token_budget") != identity:
                issues.append({"kind": "parents", "id": chunk_id, "error": "stale_budget_version"})
            check("parents", chunk_id, text)
            derived = spacing_view(text)[0]
            check("derived_parents", chunk_id, derived)
            for a, b in sentence_spans(derived):
                check("derived_sentences", f"{chunk_id}:{a}:{b}", derived[a:b])
            expected = {s["sentence_id"]: s for s in representations(
                {"chunk_id": chunk_id, "text": text, "metadata": metadata})}
            rows = conn.execute(
                "SELECT sentence_id,text,chunk_char_start,chunk_char_end,page_spans FROM sentence_embeddings "
                "WHERE chunk_id=%s AND representation_version=%s AND embedding_model=%s AND embedding_version=%s",
                (chunk_id, SENTENCE_VERSION, MODEL_NAME, identity["embedding_revision"])).fetchall()
            if {r[0] for r in rows} != set(expected):
                issues.append({"kind": "sentences", "id": chunk_id, "error": "incomplete_sentence_index"})
            for sid, sentence, start, end, spans in rows:
                check("sentences", sid, sentence)
                item = expected.get(sid)
                if not item or (sentence, start, end, spans) != (
                    item["text"], item["chunk_char_start"], item["chunk_char_end"], item["page_spans"]):
                    issues.append({"kind": "sentences", "id": sid, "error": "source_span_mismatch"})
    return {"collection_id": collection_id, "token_budget": identity,
            "counts": counts, "maxima": maxima, "issues": issues, "ok": not issues}
