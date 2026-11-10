import json
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from uap_oracle import feedback
from uap_oracle.api import app


@pytest.fixture
def setup(tmp_path, monkeypatch):
    path = tmp_path / "evaluations" / "answer_feedback.jsonl"
    monkeypatch.setattr(feedback, "FEEDBACK_PATH", path)
    monkeypatch.setenv("UAP_OLLAMA_MODEL", "test:model")
    with TestClient(app) as client:
        yield client, path


def payload(**changes):
    return {"question": "What was reported?", "answer": "Reported lights.\nA second line. 界",
            "feedback": "yes", "cited_evidence_ids": ["evidence-1", "evidence-2"], **changes}


def test_appends_valid_feedback_as_json_lines(setup):
    client, path = setup
    for value in ("yes", "partial", "no"):
        response = client.post("/api/feedback", json=payload(feedback=value))
        assert response.status_code == 201
        assert response.json() == {"status": "saved"}
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    for line, value in zip(lines, ("yes", "partial", "no"), strict=True):
        entry = json.loads(line)
        timestamp = datetime.fromisoformat(entry.pop("timestamp"))
        assert timestamp.utcoffset() == timedelta(0)
        assert abs((datetime.now(timestamp.tzinfo) - timestamp).total_seconds()) < 10
        assert entry == {**payload(feedback=value), "model": "test:model", "comment": None}


@pytest.mark.parametrize("changes", [
    {"feedback": "maybe"}, {"feedback": "Yes"}, {"feedback": None},
    {"question": " "}, {"question": "x" * 501}, {"question": 42},
    {"answer": ""}, {"answer": " "}, {"answer": "x" * 65537},
    {"cited_evidence_ids": []}, {"cited_evidence_ids": ["x"] * 51},
    {"cited_evidence_ids": [""]}, {"cited_evidence_ids": [" "]},
    {"cited_evidence_ids": ["x" * 257]}, {"cited_evidence_ids": [42]},
    {"log_path": "/tmp/elsewhere.jsonl"}, {"model": "client:model"}, {"comment": "text"},
])
def test_rejects_invalid_feedback_without_writing(setup, changes):
    client, path = setup
    assert client.post("/api/feedback", json=payload(**changes)).status_code == 422
    assert not path.exists()


def test_missing_required_field(setup):
    client, path = setup
    body = payload()
    del body["feedback"]
    assert client.post("/api/feedback", json=body).status_code == 422
    assert not path.exists()


def test_write_failure_returns_safe_error(setup, monkeypatch):
    client, path = setup
    path.parent.mkdir()
    path.mkdir()  # Opening a directory for append must fail.
    response = client.post("/api/feedback", json=payload())
    assert response.status_code == 503
    assert response.json() == {"detail": "Could not save feedback. Please try again."}
    assert str(path) not in response.text
