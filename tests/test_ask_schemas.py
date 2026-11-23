import pytest
from pydantic import ValidationError

from uap_oracle.ask_schemas import AskRequest, AskResponse, Citation, Evidence


@pytest.fixture
def evidence():
    return {
        "evidence_id": "E1", "document_id": "existing-document", "chunk_id": "existing-chunk",
        "title": None, "passage": "The pilot reported lights.\nSecond page text.",
        "page_start": 1, "page_end": 2, "score": .82, "extraction_ok": False,
        "source": {"system": "NARA", "collection_id": "nara-493468575",
                   "collection_url": "https://catalog.archives.gov/id/493468575",
                   "document_url": None, "original_filename": "report.pdf", "sha256": "a" * 64,
                   "asset_url": "/api/assets/existing-asset"},
    }


def answered(evidence):
    return {"question": "What did the pilot report?", "status": "answered",
            "answer": {"text": "The pilot reported lights.", "citations": [{"evidence_id": "E1"}]},
            "evidence": [evidence]}


def test_request_defaults_and_filter():
    assert AskRequest(question="What was reported?").collection_id is None
    request = AskRequest(question="What was reported?", collection_id="nara-493468575")
    assert AskRequest.model_validate_json(request.model_dump_json()) == request
    assert len(AskRequest(question="x" * 500).question) == 500


@pytest.mark.parametrize("fields", [
    {}, {"question": ""}, {"question": " \n\t"}, {"question": "x" * 501},
    {"question": 123}, {"question": "Question", "collection_id": " "},
    {"question": "Question", "model": "provider-specific-model"},
])
def test_invalid_request(fields):
    with pytest.raises(ValidationError):
        AskRequest.model_validate(fields)


def test_answer_round_trip_preserves_retrieved_provenance(evidence):
    response = AskResponse.model_validate(answered(evidence))
    restored = AskResponse.model_validate_json(response.model_dump_json())
    assert restored == response
    assert restored.evidence[0].model_dump() == evidence
    assert restored.answer.citations[0].evidence_id == restored.evidence[0].evidence_id


def test_multiple_documents_and_citations(evidence):
    payload = answered(evidence)
    payload["evidence"].append({**evidence, "evidence_id": "E2", "document_id": "another-doc",
                                "chunk_id": "another-chunk"})
    payload["answer"]["citations"].append({"evidence_id": "E2"})
    assert len(AskResponse.model_validate(payload).answer.citations) == 2


@pytest.mark.parametrize("field,value", [
    ("page_start", 0), ("page_end", 0), ("page_start", 3), ("page_start", True),
    ("passage", " \n"), ("chunk_id", ""), ("evidence_id", ""),
    ("score", float("nan")), ("score", float("inf")),
])
def test_invalid_evidence(evidence, field, value):
    with pytest.raises(ValidationError):
        Evidence.model_validate({**evidence, field: value})


@pytest.mark.parametrize("url", ["/tmp/report.pdf", "https://example.com/report.pdf",
                                 "/api/assets/", "/api/assets/id/other", "/api/assets/id?x=1",
                                 "/api/assets/id?collection_id=unknown",
                                 "/api/assets/id?collection_id=nara-597821-ocr-pilot&x=1"])
def test_evidence_requires_local_asset_route(evidence, url):
    evidence["source"]["asset_url"] = url
    with pytest.raises(ValidationError):
        Evidence.model_validate(evidence)


@pytest.mark.parametrize("case", ["unknown_id", "no_evidence", "duplicate_id", "no_citations",
                                  "no_answer", "blank_answer", "error", "reason"])
def test_invalid_answer_response(evidence, case):
    payload = answered(evidence)
    if case == "unknown_id":
        payload["answer"]["citations"][0]["evidence_id"] = "invented-by-model"
    elif case == "no_evidence":
        payload["evidence"] = []
    elif case == "duplicate_id":
        payload["evidence"].append(evidence)
    elif case == "no_citations":
        payload["answer"]["citations"] = []
    elif case == "no_answer":
        payload["answer"] = None
    elif case == "blank_answer":
        payload["answer"]["text"] = " "
    elif case == "error":
        payload["error"] = {"code": "provider_timeout", "message": "Timed out"}
    else:
        payload["insufficient_evidence_reason"] = "Incomplete sources"
    with pytest.raises(ValidationError):
        AskResponse.model_validate(payload)


def test_citation_cannot_override_source_metadata():
    with pytest.raises(ValidationError):
        Citation(evidence_id="E1", document_id="invented", page_start=99, asset_url="fake")


@pytest.mark.parametrize("include_evidence", [False, True])
def test_insufficient_evidence_can_retain_inspectable_passages(evidence, include_evidence):
    response = AskResponse(question="Was it extraterrestrial?", status="insufficient_evidence",
                           evidence=[evidence] if include_evidence else [],
                           insufficient_evidence_reason="The reports do not establish an origin.")
    assert response.answer is None
    assert response.error is None


@pytest.mark.parametrize("status", ["insufficient_evidence", "error", "unknown"])
def test_status_requires_details(status):
    with pytest.raises(ValidationError):
        AskResponse(question="Question", status=status)


@pytest.mark.parametrize("code", ["retrieval_unavailable", "provider_unavailable",
                                  "provider_timeout", "invalid_model_output"])
def test_provider_neutral_error(code):
    response = AskResponse(question="Question", status="error",
                           error={"code": code, "message": "Safe failure detail"})
    assert response.answer is None
    assert response.error.code == code


@pytest.mark.parametrize("status", ["insufficient_evidence", "error"])
def test_abstention_and_error_cannot_include_answer(evidence, status):
    payload = answered(evidence)
    payload.update(status=status, insufficient_evidence_reason="Incomplete evidence" if status == "insufficient_evidence" else None,
                   error={"code": "provider_timeout", "message": "Timed out"} if status == "error" else None)
    with pytest.raises(ValidationError):
        AskResponse.model_validate(payload)


def test_ambiguous_library_selection_rejected():
    with pytest.raises(ValidationError):
        AskRequest(question="lights", collection_id="faa", collection_ids=["faa"])
