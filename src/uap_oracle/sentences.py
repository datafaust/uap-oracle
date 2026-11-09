"""Additive, versioned sentence representations of unchanged parent chunks."""
import re
import uuid
from typing import Literal

from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from .db import connect
from .embeddings import embed, model_version
from .settings import MODEL_NAME
from .source import stable_id
from .token_budget import budget_identity, split_spans

SENTENCE_VERSION = "punctuation-token-safe-v2"
RetrievalMode = Literal["narrative", "narrative-sentences"]
DEFAULT_RETRIEVAL: RetrievalMode = "narrative"


def sentence_spans(text: str):
    """Verbatim spans; decimals stay intact. Abbreviations may split sentences."""
    start = 0
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s|$)", text)]
    if not ends or ends[-1] != len(text):
        ends.append(len(text))
    for end in ends:
        lo, hi = start, end
        while lo < hi and text[lo].isspace():
            lo += 1
        while hi > lo and text[hi - 1].isspace():
            hi -= 1
        if lo < hi:
            for a, b in split_spans(text[lo:hi]):
                # Match historical whitespace trimming without losing source offsets.
                while a < b and text[lo + a].isspace():
                    a += 1
                while b > a and text[lo + b - 1].isspace():
                    b -= 1
                if a < b:
                    yield lo + a, lo + b
        start = end


def representations(chunk: dict) -> list[dict]:
    """Map sentence offsets through parent page spans, including multi-page chunks."""
    text = chunk["text"]
    segments = []
    pos = 0
    for span in chunk["metadata"]["page_spans"]:
        length = span["char_end"] - span["char_start"]
        segments.append((pos, pos + length, span))
        pos += length + 1  # Parent chunk joins source spans with one newline.
    if pos - 1 != len(text):
        raise ValueError("chunk page spans do not match text length")
    result = []
    for index, (start, end) in enumerate(sentence_spans(text)):
        pages = []
        for lo, hi, span in segments:
            a, b = max(start, lo), min(end, hi)
            if a < b:
                pages.append({"page_number": span["page_number"],
                              "char_start": span["char_start"] + a - lo,
                              "char_end": span["char_start"] + b - lo})
        result.append({"sentence_id": stable_id(chunk["chunk_id"], SENTENCE_VERSION, str(start), str(end)),
                       "sentence_index": index, "text": text[start:end],
                       "chunk_char_start": start, "chunk_char_end": end, "page_spans": pages})
    return result


def ensure_sentences(conn, document_id: str) -> int:
    """Index missing sentence vectors using stored chunks, within caller transaction."""
    version = model_version()
    # Serialize concurrent indexers for this document without touching its source rows.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (document_id,))
    chunks = conn.execute("SELECT chunk_id,text,metadata FROM chunks WHERE document_id=%s ORDER BY chunk_index",
                          (document_id,)).fetchall()
    pending = []
    for chunk_id, text, metadata in chunks:
        existing = {r[0] for r in conn.execute(
            "SELECT sentence_id FROM sentence_embeddings WHERE chunk_id=%s AND representation_version=%s "
            "AND embedding_model=%s AND embedding_version=%s", (chunk_id, SENTENCE_VERSION, MODEL_NAME, version))}
        for item in representations({"chunk_id": chunk_id, "text": text, "metadata": metadata}):
            if item["sentence_id"] not in existing:
                pending.append((chunk_id, item))
    vectors = embed([item["text"] for _, item in pending]) if pending else []
    for (chunk_id, item), vector in zip(pending, vectors, strict=True):
        conn.execute(
            "INSERT INTO sentence_embeddings (sentence_id,chunk_id,sentence_index,text,chunk_char_start,"
            "chunk_char_end,page_spans,representation_version,embedding_model,embedding_version,embedding) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (item["sentence_id"], chunk_id, item["sentence_index"], item["text"], item["chunk_char_start"],
             item["chunk_char_end"], Jsonb(item["page_spans"]), SENTENCE_VERSION, MODEL_NAME, version, Vector(vector)))
    return len(pending)


def index_sentences(collection_id: str) -> dict:
    """Backfill preserved chunks without PDF extraction or narrative re-embedding."""
    run_id = str(uuid.uuid4())
    counts = {"processed": 0, "skipped": 0, "failed": 0, "sentences_added": 0}
    with connect() as conn:
        register_vector(conn)
        if not conn.execute("SELECT 1 FROM collections WHERE collection_id=%s", (collection_id,)).fetchone():
            raise ValueError(f"unknown collection: {collection_id}")
        docs = conn.execute("SELECT document_id,original_filename FROM documents WHERE collection_id=%s "
                            "ORDER BY original_filename", (collection_id,)).fetchall()
        conn.execute("INSERT INTO processing_runs (run_id,collection_id,status,pipeline_version,config,file_count) "
                     "VALUES (%s,%s,'running',%s,%s,%s)",
                     (run_id, collection_id, f"{SENTENCE_VERSION}/{model_version()}",
                      Jsonb({"operation": "index_sentences", "token_budget": budget_identity()}), len(docs)))
        conn.commit()
        for doc_id, filename in docs:
            try:
                added = ensure_sentences(conn, doc_id)
                conn.commit()
                counts["processed" if added else "skipped"] += 1
                counts["sentences_added"] += added
            except Exception as exc:
                conn.rollback()
                counts["failed"] += 1
                conn.execute("INSERT INTO processing_events (run_id,original_filename,status,message) "
                             "VALUES (%s,%s,'failed',%s)", (run_id, filename, f"{type(exc).__name__}: {exc}"[:1000]))
                conn.commit()
        conn.execute("UPDATE processing_runs SET finished_at=now(),status=%s,success_count=%s,"
                     "skipped_count=%s,failure_count=%s WHERE run_id=%s",
                     ("partial_failure" if counts["failed"] else "completed", counts["processed"],
                      counts["skipped"], counts["failed"], run_id))
    return {"run_id": run_id, **counts}
