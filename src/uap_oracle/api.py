import hashlib
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pgvector import Vector
from pgvector.psycopg import register_vector

from .db import connect
from .embeddings import model, model_version
from .settings import ASSET_DIR, MODEL_DIM, MODEL_NAME

app = FastAPI(title="UAP Oracle local search")


@app.get("/api/search")
def search(q: str = Query(min_length=1, max_length=500), limit: int = Query(5, ge=1, le=50),
           collection_id: str | None = None):
    vector = next(model().query_embed(q))
    if len(vector) != MODEL_DIM:
        raise RuntimeError("query embedding dimension differs from indexed dimension")
    with connect() as conn:
        register_vector(conn)
        rows = conn.execute(
            "SELECT c.chunk_id, d.document_id, d.title, c.text, c.page_start, c.page_end, "
            "1 - (e.embedding <=> %s) AS score, a.asset_id, a.original_filename, a.sha256, "
            "co.collection_id, co.source_system, co.catalog_url, d.source_url, "
            "(SELECT bool_and(p.extraction_status = 'ok') FROM pages p WHERE p.document_id=d.document_id "
            "AND p.page_number BETWEEN c.page_start AND c.page_end) AS extraction_ok "
            "FROM chunk_embeddings e JOIN chunks c USING (chunk_id) "
            "JOIN documents d ON d.document_id=c.document_id "
            "JOIN collections co ON co.collection_id=d.collection_id "
            "JOIN assets a ON a.document_id=d.document_id AND a.asset_type='original_pdf' "
            "WHERE e.embedding_model=%s AND e.embedding_version=%s "
            "AND (%s::text IS NULL OR co.collection_id=%s) "
            "ORDER BY e.embedding <=> %s LIMIT %s",
            (Vector(vector), MODEL_NAME, model_version(), collection_id, collection_id, Vector(vector), limit),
        ).fetchall()
    return {"query": q, "results": [
        {"chunk_id": r[0], "document_id": r[1], "title": r[2], "passage": r[3],
         "page_start": r[4], "page_end": r[5], "score": float(r[6]), "extraction_ok": r[14],
         "source": {"system": r[11], "collection_id": r[10], "collection_url": r[12],
                    "document_url": r[13], "original_filename": r[8], "sha256": r[9],
                    "asset_url": f"/api/assets/{r[7]}"}}
        for r in rows]}


@app.get("/api/assets/{asset_id}")
def asset(asset_id: str):
    with connect() as conn:
        row = conn.execute(
            "SELECT storage_uri, original_filename, sha256 FROM assets "
            "WHERE asset_id=%s AND asset_type='original_pdf'", (asset_id,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "asset not found")
    path = Path(row[0]).resolve()
    if not path.is_relative_to(ASSET_DIR) or not path.is_file():
        raise HTTPException(404, "asset file not found")
    if hashlib.sha256(path.read_bytes()).hexdigest() != row[2]:
        raise HTTPException(409, "asset hash mismatch")
    return FileResponse(path, media_type="application/pdf", filename=Path(row[1]).name)
