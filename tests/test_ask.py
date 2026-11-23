import io
import json
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError

import pytest
from fastapi.testclient import TestClient

from uap_oracle import api, generation
from uap_oracle.answering import assemble_evidence, model_evidence_view, serialize_model_evidence
from uap_oracle.generation import GenerationFailure, OllamaProvider, get_answer_provider


@pytest.fixture
def passage():
    return dict(document_id="doc", chunk_id="chunk", title=None,
                passage="The pilot reported lights.", page_start=1, page_end=2,
                score=.82, extraction_ok=False,
                source=dict(system="NARA", collection_id="nara-493468575",
                            collection_url="https://catalog.archives.gov/id/493468575",
                            document_url=None, original_filename="report.pdf", sha256="a" * 64,
                            asset_url="/api/assets/asset"))


@pytest.fixture
def setup(monkeypatch, passage):
    class Provider:
        calls = []
        output = None
        failure = None

        def generate(self, messages, schema):
            self.calls.append((messages, schema))
            if self.failure:
                raise self.failure
            return self.output

    provider = Provider()
    calls = []
    rows = [passage]

    def search(**kwargs):
        calls.append(kwargs)
        return {"results": rows}

    monkeypatch.setattr(api, "search", search)
    api.app.dependency_overrides[get_answer_provider] = lambda: provider
    with TestClient(api.app) as client:
        yield client, provider, calls, rows
    api.app.dependency_overrides.clear()


def answer(ids):
    return json.dumps(dict(status="answered", answer=dict(text="The pilot reported lights.",
                      citations=[dict(evidence_id=eid) for eid in ids]), insufficient_evidence_reason=None))


def test_answer_resolves_trusted_provenance_and_defaults(setup):
    client, provider, calls, rows = setup
    rows.append({**rows[0], "chunk_id": "second", "document_id": "second-doc"})
    evidence = assemble_evidence(rows)
    provider.output = answer([e.evidence_id for e in evidence])
    response = client.post("/api/ask", json={"question": "What was reported?", "collection_id": "nara-493468575"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "answered"
    assert body["evidence"] == [e.model_dump() for e in evidence]
    assert calls == [dict(q="What was reported?", limit=5, collection_id="nara-493468575")]
    supplied = json.loads(provider.calls[0][0][1]["content"])
    assert supplied["evidence"] == [model_evidence_view(e) for e in evidence]
    assert body["evidence"][0]["source"]["document_url"] is None
    assert body["evidence"][0]["page_end"] == 2
    assert "untrusted" in provider.calls[0][0][0]["content"]


@pytest.mark.parametrize("kind", ["unknown", "mixed", "empty", "bad-json", "metadata", "inconsistent", "wrong-type"])
def test_invalid_model_outputs(setup, kind):
    client, provider, _, rows = setup
    eid = assemble_evidence(rows)[0].evidence_id
    provider.output = {
        "unknown": answer(["invented"]), "mixed": answer([eid, "invented"]),
        "empty": answer([]), "bad-json": "not JSON",
        "metadata": json.dumps({**json.loads(answer([eid])), "evidence": rows}),
        "inconsistent": json.dumps({**json.loads(answer([eid])), "status": "insufficient_evidence"}),
        "wrong-type": "[]",
    }[kind]
    result = client.post("/api/ask", json={"question": "Question?"})
    assert result.status_code == 502
    assert result.json()["error"]["code"] == "invalid_model_output"
    assert result.json()["answer"] is None
    assert "invented" not in result.text


def test_abstention(setup):
    client, provider, _, _ = setup
    provider.output = json.dumps(dict(status="insufficient_evidence", answer=None,
                                     insufficient_evidence_reason="The reports do not establish a cause."))
    result = client.post("/api/ask", json={"question": "What caused the lights?"})
    assert result.status_code == 200
    assert result.json()["status"] == "insufficient_evidence"
    assert result.json()["answer"] is None
    assert result.json()["insufficient_evidence_reason"]


def test_empty_retrieval_skips_generation(setup):
    client, provider, _, rows = setup
    rows.clear()
    result = client.post("/api/ask", json={"question": "Question?"})
    assert result.json()["status"] == "insufficient_evidence"
    assert not provider.calls


@pytest.mark.parametrize("code,status", [("provider_unavailable", 503), ("provider_timeout", 504),
                                         ("invalid_model_output", 502)])
def test_provider_errors(setup, monkeypatch, code, status):
    client, provider, _, _ = setup
    provider.failure = GenerationFailure(code)
    response = client.post("/api/ask", json={"question": "Question?"})
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert response.json()["evidence"]
    # The independently registered GET route never invokes the answer provider.
    monkeypatch.setattr(api, "embed_queries", lambda *_: (_ for _ in ()).throw(api.HTTPException(422, "search reached")))
    assert client.get("/api/search", params={"q": "lights"}).status_code == 422


def test_retrieval_failure_is_safe(setup, monkeypatch):
    client, provider, _, _ = setup
    monkeypatch.setattr(api, "search", lambda **_: (_ for _ in ()).throw(RuntimeError("secret database path")))
    result = client.post("/api/ask", json={"question": "Question?"})
    assert result.status_code == 503
    assert result.json()["error"]["code"] == "retrieval_unavailable"
    assert "secret" not in result.text
    assert not provider.calls


@pytest.mark.parametrize("question", ["", "  ", "x" * 501])
def test_request_validation(setup, question):
    client, provider, calls, _ = setup
    assert client.post("/api/ask", json={"question": question}).status_code == 422
    assert not calls and not provider.calls


def test_context_is_bounded_whole_stable_and_deduplicated(passage):
    rows = [passage, {**passage, "chunk_id": "other"}]
    evidence = assemble_evidence(rows)
    reverse = assemble_evidence(rows[::-1])
    assert {e.chunk_id: e.evidence_id for e in evidence} == {e.chunk_id: e.evidence_id for e in reverse}
    assert len(assemble_evidence([passage, passage])) == 1
    size = len(serialize_model_evidence(evidence[:1]).encode("utf-8"))
    assert assemble_evidence(rows, max_bytes=size) == evidence[:1]
    assert assemble_evidence(rows, max_bytes=size - 1) == []
    assert assemble_evidence([{**passage, "passage": "界" * 10000}]) == []
    assert len(assemble_evidence([{**passage, "chunk_id": str(i)} for i in range(8)])) == 5


def test_ollama_request_and_config(monkeypatch):
    monkeypatch.setenv("UAP_OLLAMA_MODEL", "custom:model")
    monkeypatch.setenv("UAP_OLLAMA_BASE_URL", "http://localhost:1234/")
    monkeypatch.setenv("UAP_OLLAMA_TIMEOUT", "7")
    monkeypatch.setenv("UAP_OLLAMA_MAX_OUTPUT_TOKENS", "300")
    monkeypatch.setenv("UAP_OLLAMA_MAX_RESPONSE_BYTES", "1024")

    def open_mock(request, timeout):
        assert request.full_url == "http://localhost:1234/api/chat"
        assert timeout == 7
        payload = json.loads(request.data)
        assert payload["model"] == "custom:model"
        assert payload["stream"] is False and payload["think"] is False
        assert payload["format"] == {"type": "object"}
        assert payload["options"] == dict(temperature=0, num_ctx=16384, num_predict=300)
        return io.BytesIO(json.dumps(dict(done=True, message=dict(content='{"status":"test"}'))).encode())

    monkeypatch.setattr(generation, "urlopen", open_mock)
    provider = get_answer_provider()
    assert provider.max_response_bytes == 1024
    assert provider.generate([], {"type": "object"}) == '{"status":"test"}'


@pytest.mark.parametrize("failure,code", [
    (URLError("connection refused"), "provider_unavailable"),
    (TimeoutError(), "provider_timeout"),
    (URLError(TimeoutError()), "provider_timeout"),
    (HTTPError("url", 500, "internal", {}, None), "provider_unavailable"),
    (IncompleteRead(b"partial"), "provider_unavailable"),
])
def test_ollama_transport_errors(monkeypatch, failure, code):
    def fail(*args, **kwargs):
        raise failure
    monkeypatch.setattr(generation, "urlopen", fail)
    with pytest.raises(GenerationFailure) as exc:
        OllamaProvider().generate([], {})
    assert exc.value.code == code


@pytest.mark.parametrize("raw", [b"not json", b"[]", b"{}", b'\xff',
    b'{"done":true,"message":{"content":null}}',
    b'{"done":false,"message":{"content":"{}"}}',
    b'{"done":true,"done_reason":"length","message":{"content":"{}"}}',
    b"x" * 101])
def test_ollama_malformed_and_bounded_responses(monkeypatch, raw):
    monkeypatch.setattr(generation, "urlopen", lambda *a, **kw: io.BytesIO(raw))
    with pytest.raises(GenerationFailure) as exc:
        OllamaProvider(max_response_bytes=100).generate([], {})
    assert exc.value.code == "invalid_model_output"


def test_bluebook_evidence_reaches_provider_and_citations_unchanged(setup):
    client, provider, calls, rows = setup
    rows[0].update(asset_type="derived_pdf", page_end=1, source_pages=[{
        "case_naid": "28929106", "object_id": "28929109", "case_page_number": 3,
        "pdf_page_number": 1, "verification_status": "unverified",
        "nara_object": {"objectUrl": "https://catalog.archives.gov/source.jpg"},
        "sha256": "b" * 64,
    }])
    rows[0]["source"]["collection_id"] = "nara-597821-ocr-pilot"
    evidence = assemble_evidence(rows)
    provider.output = answer([evidence[0].evidence_id])
    response = client.post("/api/ask", json={"question": "What was reported?",
                                             "collection_id": "nara-597821-ocr-pilot"})
    assert response.status_code == 200
    body = response.json()
    supplied = json.loads(provider.calls[0][0][1]["content"])
    assert supplied["evidence"] == [model_evidence_view(e) for e in evidence]
    assert body["evidence"][0]["source_pages"] == rows[0]["source_pages"]
    assert body["evidence"][0]["asset_type"] == "derived_pdf"
    assert body["evidence"][0]["page_start"] == body["evidence"][0]["page_end"] == 1
    assert calls == [dict(q="What was reported?", limit=5, collection_id="nara-597821-ocr-pilot")]
    # The model budget excludes full API provenance but preserves grounding.
    size = len(serialize_model_evidence(evidence).encode("utf-8"))
    assert assemble_evidence(rows, max_bytes=size) == evidence
    assert assemble_evidence(rows, max_bytes=size - 1) == []


def test_balanced_budget_skips_large_passages_and_reuses_capacity(passage):
    from uap_oracle.answering import assemble_library_evidence
    from copy import deepcopy

    def group(collection, lengths):
        rows = []
        for i, length in enumerate(lengths):
            item = deepcopy(passage)
            item.update(chunk_id=str(i), passage="界" * length, score=1000 if collection == "faa" else -1000)
            item["source"]["collection_id"] = collection
            rows.append(item)
        return rows

    groups = [group("faa", [4000, 500, 500, 500, 500]), group("bluebook", [500] * 5)]
    evidence = assemble_library_evidence(groups)
    assert len(serialize_model_evidence(evidence).encode("utf-8")) <= 10000
    assert [sum(e.source.collection_id == c for e in evidence) for c in ("faa", "bluebook")] == [2, 3]
    assert all(len(e.passage) == 500 for e in evidence)  # whole text, no truncation
    assert len({e.evidence_id for e in evidence}) == len(evidence)
    assert {e.source.collection_id for e in assemble_library_evidence(groups[::-1])} == {"faa", "bluebook"}
    # Unused library capacity can accommodate all five remaining candidates.
    assert len(assemble_library_evidence([groups[0][1:], []])) == 4


def test_rank_rounds_then_flexible_allocation(passage):
    from copy import deepcopy
    from uap_oracle.answering import assemble_library_evidence
    groups = []
    for collection in ("faa", "bluebook"):
        rows = []
        for i in range(5):
            item = deepcopy(passage)
            item["chunk_id"] = str(i)
            item["source"]["collection_id"] = collection
            rows.append(item)
        groups.append(rows)
    evidence = assemble_library_evidence(groups, max_bytes=5000)
    assert [e.source.collection_id for e in evidence[:6]] == ["faa", "bluebook"] * 3
    assert len(evidence) > 6  # compact evidence allows later ranks to fit
    assert abs(sum(e.source.collection_id == "faa" for e in evidence)
               - sum(e.source.collection_id == "bluebook" for e in evidence)) <= 1
    assert len(assemble_library_evidence([groups[0], []])) == 5


def test_one_library_without_evidence_is_distinguished(setup, monkeypatch):
    client, provider, _, rows = setup
    from uap_oracle.db import FAA_COLLECTION, BLUEBOOK_COLLECTION
    monkeypatch.setattr(api, "search", lambda **kw: {"results": rows if kw["collection_id"] == FAA_COLLECTION else []})
    provider.output = answer([assemble_evidence(rows)[0].evidence_id])
    response = client.post('/api/ask', json={"question": "lights", "collection_ids": [FAA_COLLECTION, BLUEBOOK_COLLECTION]})
    assert response.status_code == 200
    body = response.json()
    assert body["libraries"][1] == dict(collection_id=BLUEBOOK_COLLECTION, status="available", retrieved_count=0, evidence_count=0)
    assert json.loads(provider.calls[0][0][1]["content"])["libraries"] == body["libraries"]
    rows.clear()
    provider.calls.clear()
    response = client.post('/api/ask', json={"question": "lights", "collection_ids": [FAA_COLLECTION, BLUEBOOK_COLLECTION]})
    assert response.json()["status"] == "insufficient_evidence" and not provider.calls


def test_collection_leak_fails_closed(setup, monkeypatch):
    client, provider, _, rows = setup
    monkeypatch.setattr(api, "search", lambda **kw: {"results": rows})
    response = client.post('/api/ask', json={"question": "lights", "collection_ids": ["nara-597821-ocr-pilot"]})
    assert response.status_code == 503 and not provider.calls
