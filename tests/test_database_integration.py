import os
import shutil
import uuid

import pytest

from uap_oracle.db import connect
from uap_oracle.ingest import ingest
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
