import os
import shutil
import uuid
from copy import deepcopy
from types import SimpleNamespace

import pymupdf
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

import uap_oracle.api as api
import uap_oracle.context as module
from uap_oracle.db import connect
from uap_oracle.ingest import save_asset
from uap_oracle.settings import ASSET_DIR
from test_pipeline import pdf_with_texts


def source(filename="source.pdf", digest="original-hash"):
    return {"system": "TEST", "collection_id": "collection", "collection_url": "https://example.org/collection",
            "document_url": None, "original_filename": filename, "sha256": digest, "asset_url": "/api/assets/original"}


def chunk(index, *, document="doc", version="v1", text=None):
    text = text or f"source text {index}"
    return {"chunk_id": f"{document}:{version}:{index}", "document_id": document, "chunk_index": index,
            "chunking_version": version, "text": text, "page_start": index + 1, "page_end": index + 1,
            "metadata": {"page_spans": [{"page_number": index + 1, "char_start": 0, "char_end": len(text)}]},
            "source": source(), "extraction_ok": True}


def result(c):
    return {"chunk_id": c["chunk_id"], "document_id": c["document_id"], "passage": c["text"],
            "page_start": c["page_start"], "page_end": c["page_end"], "score": .8,
            "source": deepcopy(c["source"]), "match": {"representation": "narrative", "text": c["text"]}}


def test_context_keeps_primary_and_separate_neighbor_provenance():
    chunks = [chunk(i) for i in range(5)]
    primary = {**result(chunks[2]), "rerank_score": 3.1, "retrieval_rank": 1, "fusion_score": .03}
    original = deepcopy(primary)
    expanded = module.attach_context(primary, chunks)
    assert primary == original
    assert {k: v for k, v in expanded.items() if k != "context"} == original
    neighbors = expanded["context"]["passages"]
    assert [n["chunk_index"] for n in neighbors] == [1, 3]
    assert [n["page_start"] for n in neighbors] == [2, 4]
    assert [n["side"] for n in neighbors] == ["previous", "next"]
    assert all(n["ranked"] is False and "score" not in n and n["source"]["document_url"] is None for n in neighbors)
    neighbors[0]["source"]["sha256"] = "mutated"
    assert chunks[1]["source"]["sha256"] == "original-hash"


@pytest.mark.parametrize("index,expected", [(0, [1]), (1, [0, 2]), (2, [1])])
def test_three_chunk_boundaries(index, expected):
    chunks = [chunk(i) for i in range(3)]
    neighbors = module.attach_context(result(chunks[index]), chunks)["context"]["passages"]
    assert [c["chunk_index"] for c in neighbors] == expected


def test_isolation_whole_chunk_budget_and_quality_status():
    anchor = chunk(1)
    prior = chunk(0, text="x" * 4001)
    following = chunk(2, text="next"); following["extraction_ok"] = False
    context = module.attach_context(result(anchor), [anchor, prior, following,
        chunk(0, document="other"), chunk(0, version="old"), chunk(3)])["context"]
    assert [c["chunk_index"] for c in context["passages"]] == [2]
    assert context["added_characters"] == 4
    assert context["passages"][0]["extraction_ok"] is False
    assert module.attach_context(result(anchor), [anchor])["context"]["passages"] == []


@pytest.mark.parametrize("change", ["missing", "text", "hash", "document", "page"])
def test_stale_primary_is_not_combined_with_new_source(change):
    anchor = chunk(1); primary = result(anchor)
    if change == "missing":
        chunks = []
    else:
        chunks = [anchor]
        if change == "text": anchor["text"] = "changed"
        if change == "hash": anchor["source"]["sha256"] = "changed"
        if change == "document": anchor["document_id"] = "changed"
        if change == "page": anchor["page_start"] = 3
    with pytest.raises(module.ContextSourceChanged):
        module.attach_context(primary, chunks)


def test_empty_result_does_not_open_context_connection(monkeypatch):
    monkeypatch.setattr(module, "connect", lambda: pytest.fail("empty results need no context query"))
    assert module.add_adjacent_context([]) == []


@pytest.fixture
def fake_search(monkeypatch):
    chunks = [chunk(i) for i in range(3)]
    chunks.append(chunk(0, document="second"))
    results = [result(chunks[1]), result(chunks[-1])]
    events = []
    class Connection:
        def __init__(self, collection_id=None): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, *args): return SimpleNamespace(fetchall=lambda: [])
    monkeypatch.setattr(api, "connect", Connection)
    monkeypatch.setattr(api, "register_vector", lambda conn: None)
    monkeypatch.setattr(api, "model_version", lambda: "fixture")
    monkeypatch.setattr(api, "embed_queries", lambda texts: [[0.] * 384 for _ in texts])
    monkeypatch.setattr(api, "validate_query", lambda q: None)
    def retrieve(*args):
        events.append("retrieve")
        return deepcopy(results)
    monkeypatch.setattr(api, "retrieve_original", retrieve)
    monkeypatch.setattr(api, "retrieve_spacing", retrieve)
    def rerank(query, candidates, limit):
        events.append("rerank")
        assert all("context" not in c for c in candidates)
        assert all(c["passage"] in {r["passage"] for r in results} for c in candidates)
        ranked = [{**c, "rerank_score": float(i), "retrieval_rank": i + 1} for i, c in enumerate(reversed(candidates))]
        return ranked[:limit], {"profile": "minilm-v1", "candidates": [], "elapsed_ms": 0}
    monkeypatch.setattr(api, "rerank_results", rerank)
    def expand(ranked, collection_id=None):
        events.append("context")
        return [module.attach_context(r, chunks) for r in ranked]
    monkeypatch.setattr(api, "add_adjacent_context", expand)
    return events


def test_api_default_and_explicit_off_leave_original_shape(fake_search):
    client = TestClient(api.app)
    base = client.get('/api/search', params={"q": "lights"}).json()
    off = client.get('/api/search', params={"q": "lights", "context": "off"}).json()
    assert base == off
    assert "context" not in fake_search
    assert all("context" not in r for r in base["results"])


@pytest.mark.parametrize("mode", ["narrative", "narrative-sentences"])
@pytest.mark.parametrize("policy", ["off", "follow-flights-v1"])
def test_api_expands_after_reranking_and_fusion(fake_search, mode, policy):
    client = TestClient(api.app)
    params = {"q": "aircraft followed by lights", "limit": 2, "retrieval": mode,
              "reranker": "minilm-v1", "query_policy": policy, "text_view": "reviewed-spacing-v1"}
    baseline = client.get('/api/search', params=params)
    expanded = client.get('/api/search', params={**params, "context": "adjacent"})
    assert baseline.status_code == expanded.status_code == 200
    expected, actual = baseline.json(), expanded.json()
    assert [{k: v for k, v in r.items() if k != "context"} for r in actual["results"]] == expected["results"]
    def stable(value):
        if isinstance(value, dict):
            return {k: stable(v) for k, v in value.items() if k != "elapsed_ms"}
        if isinstance(value, list):
            return [stable(v) for v in value]
        return value
    assert stable(actual["reranking"]) == stable(expected["reranking"])
    assert fake_search[-1] == "context" and fake_search.count("context") == 1
    assert sum(len(r["context"]["passages"]) for r in actual["results"]) == 2


def test_api_invalid_context_and_changed_source(fake_search, monkeypatch):
    client = TestClient(api.app)
    assert client.get('/api/search', params={"q": "lights", "context": "unknown"}).status_code == 422
    def changed(results, collection_id=None): raise module.ContextSourceChanged("Search source changed; repeat the query")
    monkeypatch.setattr(api, "add_adjacent_context", changed)
    response = client.get('/api/search', params={"q": "lights", "context": "adjacent"})
    assert response.status_code == 409 and "repeat" in response.json()["detail"]


@pytest.mark.skipif(os.getenv("UAP_TEST_DB") != "1", reason="requires isolated local pgvector")
def test_database_neighbor_query_pages_assets_and_quality():
    cid = f"test-context-{uuid.uuid4().hex}"; did = f"{cid}-doc"
    data = pdf_with_texts("Earlier context about a reported sighting.", "Ranked evidence about the sighting.", "Later reported update.")
    import hashlib
    digest = hashlib.sha256(data).hexdigest()
    path = save_asset(cid, digest, data)
    try:
        with connect() as conn:
            conn.execute("INSERT INTO collections(collection_id,source_system,title,raw_metadata) VALUES (%s,'TEST','Context', '{}')", (cid,))
            conn.execute("INSERT INTO documents(document_id,collection_id,original_filename,sha256,page_count,extraction_version,chunking_version) VALUES (%s,%s,'original.pdf',%s,3,'fixture','fixture')", (did, cid, digest))
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                for i, page in enumerate(pdf):
                    text = page.get_text(sort=True)
                    metadata = {"page_spans": [{"page_number": i + 1, "char_start": 0, "char_end": len(text)}]}
                    conn.execute("INSERT INTO pages(page_id,document_id,page_number,text,extraction_method,extraction_version,extraction_status) VALUES (%s,%s,%s,%s,'native_pdf','fixture',%s)", (f'{did}:p{i}', did, i + 1, text, 'low_confidence' if i == 2 else 'ok'))
                    conn.execute("INSERT INTO chunks(chunk_id,document_id,chunk_index,text,page_start,page_end,chunking_strategy,chunking_version,metadata) VALUES (%s,%s,%s,%s,%s,%s,'page_aware','fixture',%s)", (f'{did}:c{i}', did, i, text, i + 1, i + 1, Jsonb(metadata)))
            conn.execute("INSERT INTO assets(asset_id,document_id,asset_type,mime_type,original_filename,storage_uri,sha256,size_bytes) VALUES (%s,%s,'original_pdf','application/pdf','original.pdf',%s,%s,%s)", (did + ':asset', did, str(path), digest, len(data)))
            text = conn.execute("SELECT text FROM chunks WHERE chunk_id=%s", (did + ':c1',)).fetchone()[0]
        primary = {"chunk_id": did + ':c1', "document_id": did, "passage": text, "page_start": 2, "page_end": 2,
                   "score": .8, "source": {"system": "TEST", "collection_id": cid, "collection_url": None,
                    "document_url": None, "original_filename": "original.pdf", "sha256": digest, "asset_url": '/api/assets/' + did + ':asset'}}
        expanded = module.add_adjacent_context([primary])[0]
        assert {k: v for k, v in expanded.items() if k != 'context'} == primary
        assert [n['page_start'] for n in expanded['context']['passages']] == [1, 3]
        assert [n['extraction_ok'] for n in expanded['context']['passages']] == [True, False]
        assert TestClient(api.app).get(primary['source']['asset_url']).content == data
        with connect() as conn: conn.execute("UPDATE chunks SET text='changed' WHERE chunk_id=%s", (did + ':c1',))
        with pytest.raises(module.ContextSourceChanged): module.add_adjacent_context([primary])
    finally:
        with connect() as conn:
            conn.execute("DELETE FROM documents WHERE collection_id=%s", (cid,))
            conn.execute("DELETE FROM collections WHERE collection_id=%s", (cid,))
        shutil.rmtree(ASSET_DIR / cid, ignore_errors=True)
