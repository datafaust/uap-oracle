import hashlib
import json
import uuid
from dataclasses import dataclass
from pathlib import Path

from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from .chunk import make_chunks
from .db import connect
from .embeddings import embed, model_version
from .extract import extract_pages
from .settings import ASSET_DIR, CHUNKING_VERSION, EXTRACTION_VERSION, MODEL_NAME
from .sentences import SENTENCE_VERSION, ensure_sentences
from .source import PdfInput, document_fields, faa_narrative_span, stable_id
from .token_budget import budget_identity


@dataclass(frozen=True)
class PreparedPdfInput(PdfInput):
    """Source adapter seam: supplied text plus a separately inspectable PDF."""
    pages: list | None = None
    title: str | None = None
    metadata: dict | None = None
    asset_metadata: dict | None = None
    extraction_version: str = EXTRACTION_VERSION


def save_asset(collection_id: str, sha: str, data: bytes) -> Path:
    folder = ASSET_DIR / collection_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{sha}.pdf"
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError(f"stored asset hash mismatch: {path}")
    if not path.exists():
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
    return path


def upsert_collection(conn, item: dict):
    keys = list(item)
    values = [Jsonb(item[k]) if k == "raw_metadata" else item[k] for k in keys]
    assignments = ", ".join(f"{k} = EXCLUDED.{k}" for k in keys if k != "collection_id")
    conn.execute(
        f"INSERT INTO collections ({', '.join(keys)}) VALUES ({', '.join(['%s'] * len(keys))}) "
        f"ON CONFLICT (collection_id) DO UPDATE SET {assignments}", values,
    )


def import_one(conn, collection_id: str, item: PdfInput) -> str:
    prepared = isinstance(item, PreparedPdfInput)
    extraction_version = item.extraction_version if prepared else EXTRACTION_VERSION
    data = item.read()
    sha = hashlib.sha256(data).hexdigest()
    doc_id = stable_id(collection_id, item.name)
    current = conn.execute(
        "SELECT sha256, extraction_version, chunking_version FROM documents WHERE document_id = %s",
        (doc_id,),
    ).fetchone()
    if current == (sha, extraction_version, CHUNKING_VERSION):
        version = model_version()
        missing = conn.execute(
            "SELECT c.chunk_id, c.text FROM chunks c WHERE c.document_id = %s AND NOT EXISTS "
            "(SELECT 1 FROM chunk_embeddings e WHERE e.chunk_id = c.chunk_id "
            "AND e.embedding_model = %s AND e.embedding_version = %s) ORDER BY c.chunk_index",
            (doc_id, MODEL_NAME, version),
        ).fetchall()
        vectors = embed([text for _, text in missing]) if missing else []
        for (chunk_id, _), vector in zip(missing, vectors, strict=True):
            conn.execute(
                "INSERT INTO chunk_embeddings VALUES (%s,%s,%s,%s)",
                (chunk_id, MODEL_NAME, version, Vector(vector)),
            )
        sentences_added = ensure_sentences(conn, doc_id)
        return "processed" if missing or sentences_added else "skipped"

    pages = item.pages if prepared else extract_pages(data)
    chunks = make_chunks(pages, select_span=(faa_narrative_span
                         if collection_id == "nara-493468575" else None))
    vectors = embed([x["text"] for x in chunks]) if chunks else []
    title, date, metadata = ((item.title, None, item.metadata) if prepared else
                             document_fields("\n".join(x["text"] for x in pages)))
    asset_path = save_asset(collection_id, sha, data)
    conn.execute(
        "INSERT INTO documents (document_id, collection_id, original_filename, sha256, page_count, "
        "title, document_date, metadata, extraction_version, chunking_version) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
        "ON CONFLICT (document_id) DO UPDATE SET sha256=EXCLUDED.sha256, page_count=EXCLUDED.page_count, "
        "title=EXCLUDED.title, document_date=EXCLUDED.document_date, metadata=EXCLUDED.metadata, "
        "extraction_version=EXCLUDED.extraction_version, chunking_version=EXCLUDED.chunking_version, ingested_at=now()",
        (doc_id, collection_id, item.name, sha, len(pages), title, date, Jsonb(metadata),
         extraction_version, CHUNKING_VERSION),
    )
    conn.execute("DELETE FROM assets WHERE document_id = %s", (doc_id,))
    conn.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))
    conn.execute("DELETE FROM pages WHERE document_id = %s", (doc_id,))
    for page in pages:
        page_id = stable_id(doc_id, str(page["page_number"]))
        conn.execute(
            "INSERT INTO pages (page_id, document_id, page_number, text, extraction_method, "
            "extraction_version, extraction_status, quality_metadata) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (page_id, doc_id, page["page_number"], page["text"], page["extraction_method"],
             page["extraction_version"], page["extraction_status"], Jsonb(page["quality_metadata"])),
        )
    for chunk, vector in zip(chunks, vectors):
        chunk_id = stable_id(doc_id, CHUNKING_VERSION, str(chunk["chunk_index"]))
        conn.execute(
            "INSERT INTO chunks (chunk_id, document_id, chunk_index, text, page_start, page_end, "
            "chunking_strategy, chunking_version, metadata) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (chunk_id, doc_id, chunk["chunk_index"], chunk["text"], chunk["page_start"],
             chunk["page_end"], chunk["chunking_strategy"], chunk["chunking_version"], Jsonb(chunk["metadata"])),
        )
        conn.execute(
            "INSERT INTO chunk_embeddings VALUES (%s,%s,%s,%s)",
            (chunk_id, MODEL_NAME, model_version(), Vector(vector)),
        )
    conn.execute(
        "INSERT INTO assets (asset_id, document_id, asset_type, mime_type, original_filename, "
        "storage_uri, sha256, size_bytes, metadata) VALUES (%s,%s,%s,'application/pdf',%s,%s,%s,%s,%s)",
        (stable_id(doc_id, "derived_pdf" if prepared else "original_pdf"), doc_id,
         "derived_pdf" if prepared else "original_pdf", item.name, str(asset_path), sha, len(data),
         Jsonb((item.asset_metadata or {}) if prepared else {})),
    )
    ensure_sentences(conn, doc_id)
    return "processed"


def ingest(collection: dict, files: list[PdfInput], *, source_description: str,
           input_hashes: dict | None = None, stop_on_failure: bool = False,
           preserve_collection: bool = False) -> dict:
    run_id = str(uuid.uuid4())
    counts = {"processed": 0, "skipped": 0, "failed": 0}
    with connect() as conn:
        register_vector(conn)
        if preserve_collection:
            current = conn.execute('SELECT to_jsonb(c) FROM collections c WHERE collection_id=%s',
                                   (collection['collection_id'],)).fetchone()
            if current is None or current[0] != collection:
                raise ValueError('existing collection differs; refusing to overwrite')
        else:
            upsert_collection(conn, collection)
        conn.execute(
            "INSERT INTO processing_runs (run_id, collection_id, status, pipeline_version, config, file_count) "
            "VALUES (%s,%s,'running',%s,%s,%s)",
            (run_id, collection["collection_id"], f"{EXTRACTION_VERSION}/{CHUNKING_VERSION}/{SENTENCE_VERSION}/{model_version()}",
             Jsonb({"source": source_description, **(input_hashes or {}),
                    "token_budget": budget_identity()}), len(files)),
        )
        conn.commit()
        for item in files:
            try:
                status = import_one(conn, collection["collection_id"], item)
                conn.commit()
                counts[status] += 1
            except Exception as exc:
                conn.rollback()
                counts["failed"] += 1
                conn.execute(
                    "INSERT INTO processing_events (run_id, original_filename, status, message) VALUES (%s,%s,'failed',%s)",
                    (run_id, item.name, f"{type(exc).__name__}: {exc}"[:1000]),
                )
                conn.commit()
                if stop_on_failure:
                    break
        conn.execute(
            "UPDATE processing_runs SET finished_at=now(), status=%s, success_count=%s, "
            "skipped_count=%s, failure_count=%s WHERE run_id=%s",
            ("partial_failure" if counts["failed"] else "completed", counts["processed"],
             counts["skipped"], counts["failed"], run_id),
        )
    return {"run_id": run_id, **counts}
