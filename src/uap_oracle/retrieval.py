"""Exact cosine retrieval of original stored representations."""
from pgvector import Vector

from .sentences import SENTENCE_VERSION
from .settings import MODEL_NAME
from .db import asset_url


def retrieve_original(conn, vector, version, collection_id, retrieval, pool_limit, exclude=()):
    rows = conn.execute(
        "WITH candidates AS ("
        "SELECT e.chunk_id, 1-(e.embedding <=> %(vector)s) AS score, 'narrative' AS kind, "
        "NULL::text AS matched_text, NULL::jsonb AS spans, NULL::integer AS char_start, "
        "NULL::integer AS char_end, NULL::text AS sentence_id "
        "FROM chunk_embeddings e WHERE e.embedding_model=%(model)s AND e.embedding_version=%(version)s "
        "UNION ALL SELECT s.chunk_id, 1-(s.embedding <=> %(vector)s), 'sentence', s.text, "
        "s.page_spans, s.chunk_char_start, s.chunk_char_end, s.sentence_id "
        "FROM sentence_embeddings s WHERE %(sentences)s AND s.representation_version=%(representation)s "
        "AND s.embedding_model=%(model)s AND s.embedding_version=%(version)s), "
        "ranked AS (SELECT candidates.*, c.document_id, "
        "row_number() OVER (PARTITION BY c.document_id ORDER BY candidates.score DESC, "
        "candidates.kind, candidates.chunk_id, candidates.sentence_id) AS doc_rank "
        "FROM candidates JOIN chunks c USING(chunk_id) JOIN documents d ON d.document_id=c.document_id "
        "WHERE (%(collection)s::text IS NULL OR d.collection_id=%(collection)s) "
        "AND c.chunk_id <> ALL(%(exclude)s::text[])) "
        "SELECT c.chunk_id, d.document_id, d.title, c.text, c.page_start, c.page_end, "
        "ranked.score, a.asset_id, a.original_filename, a.sha256, "
        "co.collection_id, co.source_system, co.catalog_url, d.source_url, "
        "(SELECT bool_and(p.extraction_status = 'ok') FROM pages p WHERE p.document_id=d.document_id "
        "AND p.page_number BETWEEN c.page_start AND c.page_end) AS extraction_ok, "
        "ranked.kind, ranked.matched_text, ranked.spans, ranked.char_start, ranked.char_end, ranked.sentence_id, a.metadata "
        "FROM ranked JOIN chunks c USING(chunk_id) JOIN documents d ON d.document_id=c.document_id "
        "JOIN collections co ON co.collection_id=d.collection_id "
        "JOIN assets a ON a.document_id=d.document_id AND (a.asset_type='original_pdf' OR a.asset_type='derived_pdf') "
        "WHERE ranked.doc_rank=1 ORDER BY ranked.score DESC, d.original_filename, d.document_id LIMIT %(limit)s",
        {"vector": Vector(vector), "model": MODEL_NAME, "version": version, "collection": collection_id,
         "limit": pool_limit, "sentences": retrieval == "narrative-sentences", "representation": SENTENCE_VERSION, "exclude": list(exclude)},
    ).fetchall()
    return [
        {"chunk_id": r[0], "document_id": r[1], "title": r[2], "passage": r[3],
         "page_start": r[4], "page_end": r[5], "score": float(r[6]), "extraction_ok": r[14],
         "match": {"representation": r[15], "text": r[16] if r[15] == "sentence" else r[3],
                   "sentence_id": r[20], "page_spans": r[17],
                   "chunk_char_start": r[18], "chunk_char_end": r[19]},
         "source": {"system": r[11], "collection_id": r[10], "collection_url": r[12],
                    "document_url": r[13], "original_filename": r[8], "sha256": r[9],
                    "asset_url": asset_url(r[7], r[10])},
         **pdf_provenance(r[21], r[4], r[5])}
        for r in rows]


def pdf_provenance(metadata, start, end):
    """Add derived-source identity to search evidence; FAA response shape stays intact."""
    if "source_pages" not in metadata:
        return {}
    return {"asset_type": "derived_pdf", "source_pages": [p for p in metadata["source_pages"]
            if start <= p["pdf_page_number"] <= end]}
