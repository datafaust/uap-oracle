"""One application selects one database per request, without fallback or shared state."""
from contextlib import contextmanager
from types import SimpleNamespace
import json

import psycopg
import pytest
from fastapi.testclient import TestClient

from uap_oracle import api, context, db
from uap_oracle.generation import get_answer_provider

FAA, BLUEBOOK = db.LIBRARY_COLLECTIONS


@pytest.fixture
def libraries(monkeypatch):
    calls, provider_calls, unavailable = [], [], set()
    monkeypatch.setattr(db, "DATABASE_URL", "postgresql://faa")
    monkeypatch.setattr(db, "BLUEBOOK_DATABASE_URL", "postgresql://bluebook")

    @contextmanager
    def connect(url, **options):
        calls.append((url, options))
        if url in unavailable:
            raise psycopg.OperationalError("private connection details")
        yield SimpleNamespace(url=url, execute=lambda *args: None)

    def retrieve(conn, vector, version, collection_id, retrieval, limit):
        assert conn.url == ("postgresql://bluebook" if collection_id == BLUEBOOK else "postgresql://faa")
        assert retrieval == "narrative" and limit == 5
        return [{"chunk_id": "chunk", "document_id": "doc", "title": None,
                 "passage": "The report described lights.", "score": 0.8,
                 "page_start": 1, "page_end": 1, "extraction_ok": collection_id != BLUEBOOK,
                 "source": {"system": "NARA", "collection_id": collection_id or FAA,
                            "collection_url": "https://catalog.archives.gov/id/597821",
                            "document_url": None, "original_filename": "report.pdf", "sha256": "hash",
                            "asset_url": db.asset_url("same-id", collection_id)}}]

    class Provider:
        def generate(self, messages, schema):
            evidence = json.loads(messages[1]["content"])["evidence"]
            provider_calls.append(evidence)
            return json.dumps({"status": "answered", "answer": {"text": "The report described lights.",
                              "citations": [{"evidence_id": evidence[0]["evidence_id"]}]},
                               "insufficient_evidence_reason": None})

    monkeypatch.setattr(db.psycopg, "connect", connect)
    monkeypatch.setattr(api, "register_vector", lambda conn: None)
    monkeypatch.setattr(api, "embed_queries", lambda texts: [[0.] * 384])
    monkeypatch.setattr(api, "model_version", lambda: "existing-bge-version")
    monkeypatch.setattr(api, "retrieve_original", retrieve)
    api.app.dependency_overrides[get_answer_provider] = Provider
    with TestClient(api.app) as client:
        yield client, calls, provider_calls, unavailable
    api.app.dependency_overrides.clear()


def test_sequential_search_ask_and_default_route(libraries):
    client, calls, provider_calls, _ = libraries
    for collection in (FAA, BLUEBOOK, FAA):
        search = client.get('/api/search', params={"q": "lights", "collection_id": collection})
        answer = client.post('/api/ask', json={"question": "lights", "collection_id": collection})
        assert search.status_code == answer.status_code == 200
        assert answer.json()["status"] == "answered"
        source = answer.json()["evidence"][0]["source"]
        assert source["collection_id"] == collection
        assert source["asset_url"] == db.asset_url("same-id", collection)
    assert [c[0] for c in calls] == ["postgresql://faa"] * 2 + ["postgresql://bluebook"] * 2 + ["postgresql://faa"] * 2
    assert len(provider_calls) == 3
    assert client.get('/api/search', params={"q": "lights"}).status_code == 200
    assert calls[-1] == ("postgresql://faa", {"connect_timeout": 5})


@pytest.mark.parametrize("failed,healthy,url", [(BLUEBOOK, FAA, "postgresql://bluebook"), (FAA, BLUEBOOK, "postgresql://faa")])
def test_failure_is_local_and_no_fallback(libraries, failed, healthy, url):
    client, calls, provider_calls, unavailable = libraries
    unavailable.add(url)
    response = client.get('/api/search', params={"q": "lights", "collection_id": failed})
    assert response.status_code == 503
    assert failed in response.json()["detail"] and "private" not in response.text
    response = client.post('/api/ask', json={"question": "lights", "collection_id": failed})
    assert response.status_code == 503 and response.json()["error"]["code"] == "retrieval_unavailable"
    assert len(calls) == 2 and not provider_calls
    assert client.get('/api/assets/same-id', params={"collection_id": failed}).status_code == 503
    assert client.post('/api/ask', json={"question": "lights", "collection_id": healthy}).status_code == 200
    unavailable.clear()
    assert client.get('/api/search', params={"q": "lights", "collection_id": failed}).status_code == 200


def test_unknown_collection_rejected_before_database_or_embedding(libraries, monkeypatch):
    client, calls, _, _ = libraries
    monkeypatch.setattr(api, "embed_queries", lambda texts: pytest.fail("unknown collection embedded"))
    for response in (client.get('/api/search', params={"q": "lights", "collection_id": "unknown"}),
                     client.post('/api/ask', json={"question": "lights", "collection_id": "unknown"}),
                     client.get('/api/assets/same-id?collection_id=unknown')):
        assert response.status_code == 422 and "Unknown collection_id" in response.json()["detail"]
    assert not calls


def test_single_database_compatibility_and_cli(libraries, monkeypatch):
    _, calls, _, _ = libraries
    monkeypatch.setattr(db, "BLUEBOOK_DATABASE_URL", None)
    with db.connect_library(BLUEBOOK):
        pass
    assert calls[-1][0] == "postgresql://faa"
    # CLI/import/migration connection remains selected exclusively by DATABASE_URL.
    with db.connect():
        pass
    assert calls[-1] == ("postgresql://faa", {})


def test_adjacent_context_uses_selected_database(libraries, monkeypatch):
    _, calls, _, _ = libraries
    monkeypatch.setattr(context, "attach_context", lambda result, chunks: result)
    @contextmanager
    def connect(collection_id):
        with db.connect_library(collection_id) as conn:
            conn.execute = lambda *args: SimpleNamespace(fetchall=lambda: [])
            yield conn
    monkeypatch.setattr(context, "connect", connect)
    assert context.add_adjacent_context([{"chunk_id": "chunk", "document_id": "doc"}], BLUEBOOK)
    assert calls[-1][0] == "postgresql://bluebook"


def test_combined_ask_sequential_isolated_and_one_generation(libraries):
    client, calls, provider_calls, _ = libraries
    response = client.post('/api/ask', json={"question": "lights", "collection_ids": [FAA, BLUEBOOK]})
    assert response.status_code == 200
    body = response.json()
    assert [c[0] for c in calls] == ["postgresql://faa", "postgresql://bluebook"]
    assert len(provider_calls) == 1
    assert len({e["evidence_id"] for e in body["evidence"]}) == 2  # same chunk ID, separate databases
    assert {e["source"]["collection_id"] for e in body["evidence"]} == {FAA, BLUEBOOK}
    assert body["libraries"] == [dict(collection_id=c, status="available", retrieved_count=1, evidence_count=1)
                                 for c in (FAA, BLUEBOOK)]
    for item in body["evidence"]:
        assert item["source"]["asset_url"] == db.asset_url("same-id", item["source"]["collection_id"])


@pytest.mark.parametrize("failed_url", ["postgresql://faa", "postgresql://bluebook"])
def test_partial_outage_reports_each_library_without_generation(libraries, failed_url):
    client, calls, provider_calls, unavailable = libraries
    unavailable.add(failed_url)
    response = client.post('/api/ask', json={"question": "lights", "collection_ids": [FAA, BLUEBOOK]})
    assert response.status_code == 503
    assert len(calls) == 2 and not provider_calls
    body = response.json()
    assert len(body["evidence"]) == 1
    assert sorted(item["status"] for item in body["libraries"]) == ["available", "unavailable"]
    failed = next(item["collection_id"] for item in body["libraries"] if item["status"] == "unavailable")
    assert failed in body["error"]["message"] and "private" not in response.text


@pytest.mark.parametrize("selection", [[], ["unknown"], [FAA, "unknown"]])
def test_invalid_multi_selection_does_not_retrieve(libraries, selection):
    client, calls, provider_calls, _ = libraries
    assert client.post('/api/ask', json={"question": "lights", "collection_ids": selection}).status_code == 422
    assert not calls and not provider_calls


def test_duplicate_libraries_are_searched_once(libraries):
    client, calls, provider_calls, _ = libraries
    assert client.post('/api/ask', json={"question": "lights", "collection_ids": [FAA, FAA]}).status_code == 200
    assert len(calls) == len(provider_calls) == 1


def test_legacy_omitted_selector_keeps_unfiltered_default_database(libraries, monkeypatch):
    client, calls, _, _ = libraries
    seen = []
    retrieve = api.retrieve_original
    def legacy_retrieve(conn, vector, version, collection_id, retrieval, limit):
        seen.append(collection_id)
        rows = retrieve(conn, vector, version, collection_id, retrieval, limit)
        # A pilot-only DATABASE_URL remains supported for legacy clients.
        rows[0]["source"]["collection_id"] = BLUEBOOK
        return rows
    monkeypatch.setattr(api, "retrieve_original", legacy_retrieve)
    response = client.post('/api/ask', json={"question": "lights"})
    assert response.status_code == 200 and seen == [None]
    assert calls[0][0] == "postgresql://faa"
    assert response.json()["libraries"][0]["collection_id"] == BLUEBOOK
