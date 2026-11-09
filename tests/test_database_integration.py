import os
import shutil
import uuid

import pytest

from uap_oracle.db import connect
from uap_oracle.ingest import import_one, ingest
from uap_oracle.settings import ASSET_DIR
from uap_oracle.source import PdfInput
from test_pipeline import pdf_with_texts


@pytest.mark.skipif(os.getenv("UAP_TEST_DB") != "1", reason="set UAP_TEST_DB=1 with local pgvector running")
def test_duplicate_bytes_and_repeat_ingestion(tmp_path):
    collection_id = f"test-{uuid.uuid4().hex}"
    collection = {
        "collection_id": collection_id, "source_system": "TEST", "naid": None,
        "title": "Test collection", "source_agency": None, "description_level": None,
        "record_group_number": None, "coverage_start": None, "coverage_end": None,
        "expected_item_count": 2, "access_restriction": None, "use_restriction": None,
        "catalog_url": None, "metadata_source_url": None, "raw_metadata": {},
    }
    data = pdf_with_texts("AIRCRAFT REPORTED HOVERING LIGHTS NEAR THE AIRPORT AT NIGHT ABOVE THE RUNWAY")
    files = []
    for name in ("one.pdf", "two.pdf"):
        path = tmp_path / name
        path.write_bytes(data)
        files.append(PdfInput(name, len(data), path=path))
    try:
        first = ingest(collection, files, source_description=str(tmp_path))
        second = ingest(collection, files, source_description=str(tmp_path))
        assert (first["processed"], first["failed"]) == (2, 0)
        assert (second["processed"], second["skipped"]) == (0, 2)
        with connect() as conn:
            docs = conn.execute("SELECT document_id, sha256, source_url FROM documents WHERE collection_id=%s",
                                (collection_id,)).fetchall()
            assert len(docs) == 2
            assert docs[0][0] != docs[1][0] and docs[0][1] == docs[1][1]
            assert all(x[2] is None for x in docs)
            assert conn.execute(
                "SELECT count(*) FROM chunks c JOIN documents d USING (document_id) "
                "JOIN assets a ON a.document_id=d.document_id AND a.asset_type='original_pdf' "
                "WHERE d.collection_id=%s AND c.page_start=1 AND c.page_end=1", (collection_id,)
            ).fetchone()[0] == 2
        changed = pdf_with_texts("AIRCRAFT REPORTED TWO MOVING LIGHTS OVER THE AIRPORT DURING A NIGHT FLIGHT")
        files[0].path.write_bytes(changed)
        assert ingest(collection, files[:1], source_description=str(tmp_path))["processed"] == 1
        with connect() as conn:
            updated = conn.execute("SELECT sha256 FROM documents WHERE collection_id=%s ORDER BY original_filename",
                                   (collection_id,)).fetchall()
            assert len(updated) == 2 and updated[0][0] != updated[1][0]
    finally:
        with connect() as conn:
            conn.execute("DELETE FROM documents WHERE collection_id=%s", (collection_id,))
            conn.execute("DELETE FROM processing_events WHERE run_id IN "
                         "(SELECT run_id FROM processing_runs WHERE collection_id=%s)", (collection_id,))
            conn.execute("DELETE FROM processing_runs WHERE collection_id=%s", (collection_id,))
            conn.execute("DELETE FROM collections WHERE collection_id=%s", (collection_id,))
        shutil.rmtree(ASSET_DIR / collection_id, ignore_errors=True)


@pytest.mark.skipif(os.getenv("UAP_TEST_DB") != "1", reason="set UAP_TEST_DB=1 with local pgvector running")
def test_partial_parent_embedding_recovery(tmp_path, monkeypatch):
    import uap_oracle.ingest as importer

    collection_id = f"test-{uuid.uuid4().hex}"
    collection = {"collection_id": collection_id, "source_system": "TEST",
                  "title": "Partial embedding recovery", "raw_metadata": {}}
    page_text = "\n".join(
        f"Report line {i}: aircraft observed lights above the airport during flight."
        for i in range(20)
    )
    data = pdf_with_texts(page_text, page_text, page_text)
    path = tmp_path / "multi-chunk.pdf"
    path.write_bytes(data)
    item = PdfInput(path.name, len(data), path=path)

    def source_rows(conn, doc_id):
        return {table: conn.execute(
            f"SELECT xmin::text, row_to_json(t)::text FROM {table} t "
            "WHERE document_id=%s ORDER BY row_to_json(t)::text", (doc_id,)
        ).fetchall() for table in ("documents", "pages", "chunks", "assets")}

    def embedding_rows(conn, doc_id, table="chunk_embeddings"):
        return conn.execute(
            f"SELECT t.chunk_id, t.xmin::text, row_to_json(t)::text FROM {table} t "
            "JOIN chunks c USING (chunk_id) WHERE c.document_id=%s "
            "ORDER BY t.chunk_id, row_to_json(t)::text", (doc_id,)
        ).fetchall()

    try:
        first = ingest(collection, [item], source_description=str(tmp_path))
        assert (first["processed"], first["failed"]) == (1, 0)
        with connect() as conn:
            doc_id = conn.execute("SELECT document_id FROM documents WHERE collection_id=%s",
                                  (collection_id,)).fetchone()[0]
            sources = source_rows(conn, doc_id)
            before = embedding_rows(conn, doc_id)
            sentences = embedding_rows(conn, doc_id, "sentence_embeddings")
            assert len(before) >= 2
            missing_id = before[0][0]
            missing_text = conn.execute("SELECT text FROM chunks WHERE chunk_id=%s",
                                        (missing_id,)).fetchone()[0]
            conn.execute("DELETE FROM chunk_embeddings WHERE chunk_id=%s", (missing_id,))

        def unexpected(*args, **kwargs):
            pytest.fail("unchanged PDF or valid embeddings were reprocessed")

        original_embed = importer.embed
        embedded = []

        def record_embed(texts):
            embedded.extend(texts)
            return original_embed(texts)

        monkeypatch.setattr(importer, "extract_pages", unexpected)
        monkeypatch.setattr(importer, "make_chunks", unexpected)
        monkeypatch.setattr(importer, "save_asset", unexpected)
        monkeypatch.setattr(importer, "embed", record_embed)
        repaired = ingest(collection, [item], source_description=str(tmp_path))
        assert (repaired["processed"], repaired["skipped"], repaired["failed"]) == (1, 0, 0)
        assert embedded == [missing_text]
        with connect() as conn:
            after = embedding_rows(conn, doc_id)
            assert len(after) == len(before)
            assert [r for r in after if r[0] != missing_id] == before[1:]
            assert next(r[2] for r in after if r[0] == missing_id) == before[0][2]
            assert source_rows(conn, doc_id) == sources
            assert embedding_rows(conn, doc_id, "sentence_embeddings") == sentences

        monkeypatch.setattr(importer, "embed", unexpected)
        # The per-document path must work in a read-only transaction. The ingest
        # wrapper intentionally still writes collection metadata and run audits.
        with connect() as conn:
            conn.execute("SET TRANSACTION READ ONLY")
            assert import_one(conn, collection_id, item) == "skipped"
            assert embedding_rows(conn, doc_id) == after
            assert source_rows(conn, doc_id) == sources
            assert embedding_rows(conn, doc_id, "sentence_embeddings") == sentences
    finally:
        with connect() as conn:
            conn.execute("DELETE FROM documents WHERE collection_id=%s", (collection_id,))
            conn.execute("DELETE FROM processing_events WHERE run_id IN "
                         "(SELECT run_id FROM processing_runs WHERE collection_id=%s)", (collection_id,))
            conn.execute("DELETE FROM processing_runs WHERE collection_id=%s", (collection_id,))
            conn.execute("DELETE FROM collections WHERE collection_id=%s", (collection_id,))
        shutil.rmtree(ASSET_DIR / collection_id, ignore_errors=True)
