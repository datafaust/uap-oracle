import os
import shutil
import uuid

import pytest
from fastapi.testclient import TestClient

from uap_oracle.api import app
from uap_oracle.chunk import make_chunks
from uap_oracle.db import connect
from uap_oracle.ingest import ingest
from uap_oracle.sentences import index_sentences, representations, sentence_spans
from uap_oracle.settings import ASSET_DIR
from uap_oracle.source import PdfInput
from test_pipeline import pdf_with_texts

pytestmark = pytest.mark.usefixtures("offline_tokenizers")


def test_sentence_spans_preserve_decimals_whitespace_and_unpunctuated_tail():
    text = "  Light at 3.1 miles.\nIt turned on and off!  No final punctuation  "
    assert [text[a:b] for a, b in sentence_spans(text)] == [
        "Light at 3.1 miles.", "It turned on and off!", "No final punctuation"]
    assert list(sentence_spans(" \n ")) == []


def test_sentence_provenance_across_pages_and_long_chunk_boundaries():
    pages = [{"page_number": 1, "text": "First sentence. A light"},
             {"page_number": 2, "text": "turned on and off. Then vanished."}]
    chunks = make_chunks(pages)
    chunk = {**chunks[0], "chunk_id": "parent"}
    sentences = representations(chunk)
    assert sentences[1]["text"] == "A light\nturned on and off."
    assert sentences[1]["page_spans"] == [
        {"page_number": 1, "char_start": 16, "char_end": 23},
        {"page_number": 2, "char_start": 0, "char_end": 18}]
    for item in sentences:
        assert chunk["text"][item["chunk_char_start"]:item["chunk_char_end"]] == item["text"]
        assert item["sentence_id"] in {x["sentence_id"] for x in representations(chunk)}
    long = make_chunks([{"page_number": 4, "text": "word " * 600 + "End."}])
    for i, parent in enumerate(long):
        for item in representations({**parent, "chunk_id": str(i)}):
            for span in item["page_spans"]:
                assert span["page_number"] == 4
                assert 0 <= span["char_start"] < span["char_end"] <= 3004
    with pytest.raises(ValueError, match="page spans"):
        representations({**chunk, "text": "inconsistent"})


@pytest.mark.skipif(os.getenv("UAP_TEST_DB") != "1", reason="requires local pgvector")
def test_ingest_backfill_search_and_partial_index_repair(tmp_path, monkeypatch):
    cid = f"test-{uuid.uuid4().hex}"
    collection = {"collection_id": cid, "source_system": "TEST", "title": "Sentence tests", "raw_metadata": {}}
    text = "The light was stationary and turned on and off periodically. Other aircraft also reported it."
    data = pdf_with_texts(text, "A second page has more context about the same reported light near the airport.")
    path = tmp_path / "source.pdf"
    path.write_bytes(data)
    files = [PdfInput("source.pdf", len(data), path=path)]
    client = TestClient(app)
    try:
        first = ingest(collection, files, source_description=str(tmp_path))
        assert first["failed"] == 0 and first["processed"] == 1
        assert ingest(collection, files, source_description=str(tmp_path))["skipped"] == 1
        with connect() as conn:
            source_before = conn.execute(
                "SELECT c.chunk_id,c.text,c.metadata,e.embedding::text FROM chunks c "
                "JOIN documents d USING(document_id) JOIN chunk_embeddings e USING(chunk_id) "
                "WHERE d.collection_id=%s ORDER BY c.chunk_id", (cid,)).fetchall()
            sentences = conn.execute(
                "SELECT s.sentence_id,s.text,s.page_spans FROM sentence_embeddings s "
                "JOIN chunks c USING(chunk_id) JOIN documents d USING(document_id) WHERE d.collection_id=%s", (cid,)).fetchall()
            assert len(sentences) == 3
            pages = dict(conn.execute("SELECT p.page_number,p.text FROM pages p JOIN documents d USING(document_id) "
                                      "WHERE d.collection_id=%s", (cid,)).fetchall())
            for _, sentence, spans in sentences:
                assert sentence == "\n".join(pages[s["page_number"]][s["char_start"]:s["char_end"]] for s in spans)
        response = client.get('/api/search', params={"q": text, "collection_id": cid, "retrieval": "narrative-sentences"})
        assert response.status_code == 200, response.text
        results = response.json()["results"]
        assert len(results) == 1  # Several candidate sentences, one document.
        assert results[0]["chunk_id"] == source_before[0][0]
        assert results[0]["passage"] == source_before[0][1]
        sentence_result = client.get('/api/search', params={
            "q": "The light was stationary and turned on and off periodically.",
            "collection_id": cid, "retrieval": "narrative-sentences"}).json()["results"][0]
        assert sentence_result["match"]["representation"] == "sentence"
        assert sentence_result["score"] > .99
        match = sentence_result["match"]
        assert sentence_result["passage"][match["chunk_char_start"]:match["chunk_char_end"]] == match["text"]
        assert match["page_spans"] == [{"page_number": 1, "char_start": 0, "char_end": 60}]
        # The reranker sees parent context and keeps the original citation fields.
        reranked = client.get('/api/search', params={"q": text, "collection_id": cid,
                              "retrieval": "narrative-sentences", "reranker": "minilm-v1"})
        assert reranked.status_code == 200, reranked.text
        ranked = reranked.json()
        assert ranked["reranking"]["candidate_count"] == 1
        assert ranked["results"][0]["passage"] == results[0]["passage"]
        assert ranked["results"][0]["source"] == results[0]["source"]
        assert ranked["results"][0]["retrieval_rank"] == 1
        assert "rerank_score" in ranked["results"][0]
        import uap_oracle.api as api_module
        with monkeypatch.context() as patch:
            def fail_rerank(*args):
                raise RuntimeError("controlled reranker failure")
            patch.setattr(api_module, "rerank_results", fail_rerank)
            assert client.get('/api/search', params={"q": text, "collection_id": cid,
                              "reranker": "minilm-v1"}).status_code == 503
            assert client.get('/api/search', params={"q": text, "collection_id": cid}).status_code == 200
        assert results[0]["source"]["document_url"] is None
        assert client.get(results[0]["source"]["asset_url"]).content == data
        assert client.get('/api/search', params={"q": text, "retrieval": "unknown"}).status_code == 422
        with connect() as conn:
            conn.execute("DELETE FROM sentence_embeddings WHERE sentence_id=%s", (sentences[0][0],))
        response = client.get('/api/search', params={"q": text, "collection_id": cid, "retrieval": "narrative-sentences"})
        assert response.status_code == 409
        assert client.get('/api/search', params={"q": text, "collection_id": cid}).status_code == 200
        monkeypatch.setattr('uap_oracle.ingest.extract_pages', lambda _: pytest.fail("must reuse stored text"))
        # Existing-input ingestion repairs missing sentence vectors without extracting.
        assert ingest(collection, files, source_description=str(tmp_path))["processed"] == 1
        assert index_sentences(cid)["skipped"] == 1
        with connect() as conn:
            source_after = conn.execute(
                "SELECT c.chunk_id,c.text,c.metadata,e.embedding::text FROM chunks c "
                "JOIN documents d USING(document_id) JOIN chunk_embeddings e USING(chunk_id) "
                "WHERE d.collection_id=%s ORDER BY c.chunk_id", (cid,)).fetchall()
            assert source_after == source_before
        # Failure is recorded and can be retried without partial sentence writes.
        with connect() as conn:
            conn.execute("DELETE FROM sentence_embeddings WHERE chunk_id=%s", (source_before[0][0],))
        import uap_oracle.sentences as module
        original = module.embed
        def fail(_):
            raise RuntimeError("controlled embedding failure")
        monkeypatch.setattr(module, 'embed', fail)
        failed = index_sentences(cid)
        assert failed['failed'] == 1
        with connect() as conn:
            assert conn.execute("SELECT count(*) FROM sentence_embeddings WHERE chunk_id=%s", (source_before[0][0],)).fetchone()[0] == 0
            assert 'controlled embedding failure' in conn.execute(
                "SELECT message FROM processing_events WHERE run_id=%s", (failed['run_id'],)).fetchone()[0]
        monkeypatch.setattr(module, 'embed', original)
        assert index_sentences(cid)['sentences_added'] == 3
        assert index_sentences(cid)['sentences_added'] == 0
        # Multiple high-scoring parent chunks must not consume multiple document slots.
        with connect() as conn:
            conn.execute(
                "INSERT INTO chunks SELECT %s,document_id,1,text,page_start,page_end,chunking_strategy,"
                "chunking_version,metadata FROM chunks WHERE chunk_id=%s",
                (cid + "-extra", source_before[0][0]))
            conn.execute("INSERT INTO chunk_embeddings SELECT %s,embedding_model,embedding_version,embedding "
                         "FROM chunk_embeddings WHERE chunk_id=%s", (cid + "-extra", source_before[0][0]))
        assert index_sentences(cid)['sentences_added'] == 3
        for mode in ("narrative", "narrative-sentences"):
            response = client.get('/api/search', params={"q": text, "collection_id": cid, "retrieval": mode})
            assert response.status_code == 200
            assert len(response.json()["results"]) == 1
        with connect() as conn:
            conn.execute("DELETE FROM chunks WHERE chunk_id=%s", (cid + "-extra",))
            assert conn.execute("SELECT count(*) FROM sentence_embeddings WHERE chunk_id=%s",
                                (cid + "-extra",)).fetchone()[0] == 0
    finally:
        with connect() as conn:
            conn.execute("DELETE FROM documents WHERE collection_id=%s", (cid,))
            conn.execute("DELETE FROM processing_events WHERE run_id IN (SELECT run_id FROM processing_runs WHERE collection_id=%s)", (cid,))
            conn.execute("DELETE FROM processing_runs WHERE collection_id=%s", (cid,))
            conn.execute("DELETE FROM collections WHERE collection_id=%s", (cid,))
        shutil.rmtree(ASSET_DIR / cid, ignore_errors=True)
