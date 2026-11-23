import argparse
import json
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError, URLError

import pytest

from uap_oracle import nara_api as n

FIXTURES = Path(__file__).parent / "fixtures/nara-api"


def test_offline_versioning_and_raw_preservation(tmp_path, monkeypatch):
    monkeypatch.delenv("NARA_API_KEY", raising=False)
    monkeypatch.setattr(n, "request_json", Mock(side_effect=AssertionError("network")))
    fixture = FIXTURES / "records.json"
    first = n.fetch(tmp_path, "records", "28929106", fixture=fixture)
    path = Path(first["artifact_path"])
    assert path.read_bytes() == fixture.read_bytes()
    before = {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    assert n.fetch(tmp_path, "records", "28929106", fixture=fixture) == first
    assert before == {p: p.read_bytes() for p in tmp_path.rglob("*.json")}
    changed = tmp_path / "changed.json"
    changed.write_bytes(fixture.read_bytes() + b"\n")
    second = n.fetch(tmp_path, "records", "28929106", fixture=changed)
    assert second != first
    assert path.read_bytes() == fixture.read_bytes()
    meta = json.loads(Path(first["metadata_path"]).read_bytes())
    assert meta["http_status"] is None and meta["mode"] == "fixture"
    assert meta["content_sha256"] == n.sha_file(path)
    assert meta["endpoint"] == "records/search"


def test_atomic_publish_and_failure(tmp_path, monkeypatch):
    path = tmp_path / "artifact.json"
    original = n.os.link
    def link(source, target):
        assert not path.exists()
        assert Path(source).read_bytes() == b"complete"
        original(source, target)
    monkeypatch.setattr(n.os, "link", link)
    n.immutable_write(path, b"complete")
    monkeypatch.setattr(n.os, "link", original)
    n.immutable_write(path, b"complete")
    with pytest.raises(ValueError, match="immutable"):
        n.immutable_write(path, b"changed")
    assert list(tmp_path.iterdir()) == [path]
    monkeypatch.setattr(n.os, "link", Mock(side_effect=OSError("disk failure")))
    with pytest.raises(OSError):
        n.immutable_write(tmp_path / "failed", b"x")
    assert list(tmp_path.iterdir()) == [path]


def test_auth_and_live_request(monkeypatch):
    monkeypatch.delenv("NARA_API_KEY", raising=False)
    with pytest.raises(ValueError, match="NARA_API_KEY"):
        n.request_json("records/search", {})
    monkeypatch.setenv("NARA_API_KEY", "test-secret")
    response = Mock(status=200)
    response.read.return_value = b'{}'
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    opener = Mock()
    opener.open.return_value = response
    monkeypatch.setattr(n, "build_opener", Mock(return_value=opener))
    route, params = n.endpoint("records", "28929106", None)
    assert params == {"naId_is": "28929106"}
    assert n.request_json(route, params) == (b'{}', 200)
    request = opener.open.call_args.args[0]
    assert request.get_header("X-api-key") == "test-secret"
    assert request.get_header("Content-type") == "application/json"
    assert request.full_url == n.BASE + "records/search?naId_is=28929106"
    assert request.method == "GET"
    assert opener.open.call_args.kwargs["timeout"] == 30
    assert n.NoRedirect().redirect_request(None, None, 302, None, None, "https://example.invalid") is None


@pytest.mark.parametrize("error,count", [(401, 1), (403, 1), (404, 1), (302, 1), (429, 3), (503, 3), (None, 3)])
def test_failures_bounded_and_redacted(monkeypatch, error, count):
    monkeypatch.setenv("NARA_API_KEY", "test-secret")
    exc = HTTPError("url", error, "test-secret", {}, None) if error else URLError("test-secret")
    opener = Mock()
    opener.open.side_effect = exc
    monkeypatch.setattr(n, "build_opener", Mock(return_value=opener))
    monkeypatch.setattr(n.time, "sleep", Mock())
    with pytest.raises(ValueError) as caught:
        n.request_json("records/search", {})
    assert "test-secret" not in str(caught.value)
    assert opener.open.call_count == count


def test_failure_not_stored(tmp_path, monkeypatch):
    monkeypatch.setattr(n, "request_json", Mock(return_value=(b'{"statusCode":403}', 200)))
    with pytest.raises(ValueError, match="unsuccessful"):
        n.fetch(tmp_path, "records", "28929106")
    assert list(tmp_path.iterdir()) == []


def test_extract_provenance_and_scoring(tmp_path):
    fetched = n.fetch(tmp_path, "extracted-text", "28929106", "28929107", FIXTURES / "ocr-synthetic.json")
    raw = Path(fetched["artifact_path"])
    result = n.extract(raw, FIXTURES / "records.json")
    row = result["records"][0]
    assert row["text"] == json.loads(raw.read_bytes())["text"]
    assert row["object_id"] == "28929107"
    assert row["original_jpg_filename"] == "synthetic.jpg"
    assert result["sources"][0]["acquisition"]["content_sha256"] == n.sha_file(raw)
    assert "page" not in row and "viewer" not in row
    assert n.assess(row["text"])["classification"] == "likely_usable"
    path = n.save_derived(tmp_path, "", result)
    raw_before = raw.read_bytes()
    scored = n.run(argparse.Namespace(nara_command="score", input=path, text_file=False, thresholds=None, data_root=tmp_path))
    assert scored["results"][0]["object_id"] == "28929107"
    assert raw.read_bytes() == raw_before
    assert "quality" in scored["output"]


@pytest.mark.parametrize("source", n.SOURCES)
def test_synthetic_sources_preserved(tmp_path, source):
    payload = json.loads((FIXTURES / "ocr-synthetic.json").read_bytes())
    payload["text_source"] = source
    path = tmp_path / "input.json"
    path.write_bytes(n.encoded(payload))
    result = n.extract(path)
    assert result["records"][0]["text_source"] == source
    assert result["records"][0]["verification_status"] == "unverified"
    assert result["records"][0]["title"] is None


@pytest.mark.parametrize("payload", [{}, [], {"text": "unknown"}, {"body": None}, {"body": {"hits": {"hits": [None]}}},
                                      {"schema": "uap-synthetic-transcription-v1", "text": None}])
def test_unknown_schema(tmp_path, payload):
    path = tmp_path / "unknown.json"
    path.write_bytes(n.encoded(payload))
    result = n.extract(path)
    assert result["status"] == "unsupported_schema" and result["records"] == []


def test_metadata_only_missing_fields(tmp_path):
    path = tmp_path / "record.json"
    payload = {"body": {"hits": {"hits": [{"_source": {"record": {"naId": 123}}}]}}}
    path.write_bytes(n.encoded(payload))
    row = n.extract(path)["records"][0]
    assert row["text"] is None and row["object_id"] is None


def test_quality_signals():
    assert n.assess("")["classification"] == "likely_failure"
    assert n.assess("short")["classification"] == "needs_review"
    assert n.assess("@#$%" * 30)["classification"] == "likely_failure"
    text = "A1b C2d E3f ||| !!! ??? bro-\nken bro-\nken bro-\nken"
    reasons = n.assess(text)["reasons"]
    assert all(r in reasons for r in ("suspicious_count", "broken_words", "repeated_artifacts"))
    assert n.assess("short", {"min_characters": 1})["classification"] == "likely_usable"
    for limits in ({"unknown": 1}, {"symbol_ratio": 2}, {"broken_words": -1}, {"min_characters": float("nan")}):
        with pytest.raises(ValueError):
            n.assess("text", limits)


def test_hash_tampering_and_object_mismatch(tmp_path):
    fetched = n.fetch(tmp_path, "extracted-text", "28929106", "28929107", FIXTURES / "ocr-synthetic.json")
    path = Path(fetched["artifact_path"])
    path.write_bytes(b'{}')
    with pytest.raises(ValueError, match="hash mismatch"):
        n.extract(path)
    payload = json.loads((FIXTURES / "ocr-synthetic.json").read_bytes())
    payload["object_id"] = "999"
    other = tmp_path / "other.json"
    other.write_bytes(n.encoded(payload))
    assert n.extract(other, FIXTURES / "records.json")["status"] == "unsupported_schema"


def test_cli_offline_no_database_or_source_changes(tmp_path, monkeypatch, capsys):
    import sys
    from uap_oracle import cli, db
    monkeypatch.setattr(db, "connect", Mock(side_effect=AssertionError("database write")))
    monkeypatch.delenv("NARA_API_KEY", raising=False)
    before = {p: p.read_bytes() for p in FIXTURES.iterdir()}
    def call(*args):
        monkeypatch.setattr(sys, "argv", ["uap", "nara", *args, "--data-root", str(tmp_path)])
        cli.main()
        return json.loads(capsys.readouterr().out)
    fetched = call("fetch", "--case-naid", "28929106", "--fixture", str(FIXTURES / "records.json"))
    extracted = call("extract", "--input", fetched["artifact_path"])
    scored = call("score", "--input", extracted["output"])
    assert scored["results"][0]["reasons"] == ["missing_text"]
    assert before == {p: p.read_bytes() for p in FIXTURES.iterdir()}
    assert not (tmp_path / "assets").exists()


@pytest.mark.parametrize("case,obj", [("../123", None), ("123", "../../x"), ("0", None)])
def test_unsafe_identifiers_rejected(tmp_path, case, obj):
    with pytest.raises(ValueError):
        n.fetch(tmp_path, "records", case, obj, FIXTURES / "records.json")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("record", [{"naId": 123, "digitalObjects": [{"objectId": {}}]},
                                     {"naId": 123, "title": []},
                                     {"naId": 123, "digitalObjects": [{"objectUrl": []}]}])
def test_unexpected_record_types(tmp_path, record):
    path = tmp_path / "record.json"
    path.write_bytes(n.encoded({"body": {"hits": {"hits": [{"_source": {"record": record}}]}}}))
    assert n.extract(path)["status"] == "unsupported_schema"


def test_retry_recovery_and_invalid_json(tmp_path, monkeypatch):
    monkeypatch.setenv("NARA_API_KEY", "test-secret")
    response = Mock(status=200)
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    response.read.return_value = b'{}'
    opener = Mock()
    opener.open.side_effect = [URLError("offline"), response]
    monkeypatch.setattr(n, "build_opener", Mock(return_value=opener))
    monkeypatch.setattr(n.time, "sleep", Mock())
    assert n.request_json("records/search", {}) == (b'{}', 200)
    assert opener.open.call_count == 2
    monkeypatch.setattr(n, "request_json", Mock(return_value=(b'<html>bad gateway</html>', 200)))
    with pytest.raises(ValueError):
        n.fetch(tmp_path, "records", "123")
    assert list(tmp_path.iterdir()) == []


@pytest.fixture
def acquired_ocr(tmp_path, monkeypatch):
    monkeypatch.delenv("NARA_API_KEY", raising=False)
    monkeypatch.setattr(n, "request_json", Mock(side_effect=AssertionError("network forbidden")))
    result = n.fetch(tmp_path, "extracted-text", "28929106", "28929107", FIXTURES / "ocr-real-schema.json")
    path = Path(result["artifact_path"])
    def rewrite(payload=None, changes=None):
        if payload is not None:
            path.write_bytes(n.encoded(payload))
        sidecar = path.with_suffix(".acquisition.json")
        acquisition = json.loads(sidecar.read_bytes())
        acquisition["content_sha256"] = n.sha_file(path)
        acquisition.update(changes or {})
        sidecar.write_bytes(n.encoded(acquisition))
    return path, rewrite


def test_real_ocr_verbatim_identity_and_provenance(acquired_ocr):
    path, _ = acquired_ocr
    before = {p: p.read_bytes() for p in path.parent.iterdir()}
    result = n.extract(path, FIXTURES / "records.json")
    row = result["records"][0]
    assert result["status"] == "ok" and row["status"] == "ok"
    assert row["case_naid"] == "28929106" and row["object_id"] == "28929107"
    assert row["text"] == json.loads(path.read_bytes())["digitalObjects"][0]["extractedText"]
    assert row["text"].startswith("\n") and row["text"].endswith("\n ")
    assert row["text_source"] == "nara_extracted_ocr"
    assert row["verification_status"] == "unverified"
    assert row["original_jpg_filename"] == "synthetic.jpg"
    assert result["adapter_version"] == "nara-extracted-text-v1"
    assert result["response_metadata"] == {"page": 1, "limit": 1, "total": 1}
    assert result["sources"][0]["content_sha256"] == n.sha_file(path)
    assert result["sources"][0]["acquisition"]["content_sha256"] == n.sha_file(path)
    assert "pdf_page_number" not in row and "viewer_page" not in row
    assert before == {p: p.read_bytes() for p in path.parent.iterdir()}


def test_real_ocr_selects_requested_object_after_other_objects(acquired_ocr):
    path, rewrite = acquired_ocr
    payload = json.loads(path.read_bytes())
    target = payload["digitalObjects"][0]
    payload["digitalObjects"] = [{"objectId": "28929108", "extractedText": "Other page"}, target]
    payload["limit"] = payload["total"] = 2
    rewrite(payload)
    result = n.extract(path)
    assert result["status"] == "ok" and len(result["records"]) == 1
    assert result["records"][0]["text"] == target["extractedText"]
    assert result["records"][0]["title"] is None


@pytest.mark.parametrize("text", [None, "", " \r\n\t", "absent"])
def test_real_ocr_missing_text_preserves_original(acquired_ocr, text):
    path, rewrite = acquired_ocr
    payload = json.loads(path.read_bytes())
    if text == "absent":
        payload["digitalObjects"][0].pop("extractedText")
    else:
        payload["digitalObjects"][0]["extractedText"] = text
    rewrite(payload)
    result = n.extract(path)
    assert result["status"] == "missing_text"
    assert result["records"][0]["status"] == "missing_text"
    assert result["records"][0]["verification_status"] == "unverified"
    assert result["records"][0]["text"] == (None if text == "absent" else text)
    assert result["sources"][0]["acquisition"]["object_id"] == "28929107"


@pytest.mark.parametrize("changes", [
    {"case_naid": "123"}, {"object_id": "123"}, {"object_id": None},
    {"endpoint": "contributions/"}, {"parameters": {"objectId": "123"}},
    {"parameters": {}}, {"parameters": None}])
def test_real_ocr_acquisition_identity_mismatch(acquired_ocr, changes):
    path, rewrite = acquired_ocr
    rewrite(changes=changes)
    result = n.extract(path)
    assert result["status"] == "identity_mismatch" and result["records"] == []


@pytest.mark.parametrize("change", ["case", "object", "duplicate", "empty"])
def test_real_ocr_response_identity_mismatch(acquired_ocr, change):
    path, rewrite = acquired_ocr
    payload = json.loads(path.read_bytes())
    if change == "case":
        payload["naId"] = "123"
    elif change == "object":
        payload["digitalObjects"][0]["objectId"] = "123"
    elif change == "duplicate":
        payload["digitalObjects"] *= 2
    else:
        payload["digitalObjects"] = []
    rewrite(payload)
    assert n.extract(path)["status"] == "identity_mismatch"


def test_real_ocr_requires_acquisition_and_rejects_hash_tampering(acquired_ocr):
    path, _ = acquired_ocr
    sidecar = path.with_suffix(".acquisition.json")
    metadata = sidecar.read_bytes()
    sidecar.unlink()
    assert n.extract(path)["status"] == "identity_mismatch"
    sidecar.write_bytes(metadata)
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="hash mismatch"):
        n.extract(path)


@pytest.mark.parametrize("field,value", [("digitalObjects", {}), ("digitalObjects", [None]),
                                        ("page", "1"), ("total", -1)])
def test_real_ocr_unsupported_envelope(acquired_ocr, field, value):
    path, rewrite = acquired_ocr
    payload = json.loads(path.read_bytes())
    payload[field] = value
    rewrite(payload)
    assert n.extract(path)["status"] == "unsupported_schema"


def test_real_ocr_unsupported_text_and_metadata_mismatch(acquired_ocr):
    path, rewrite = acquired_ocr
    payload = json.loads(path.read_bytes())
    payload["digitalObjects"][0]["extractedText"] = {"unverified": "shape"}
    rewrite(payload)
    assert n.extract(path)["status"] == "unsupported_schema"
    payload["digitalObjects"][0]["extractedText"] = "text"
    payload["naId"] = "123"
    rewrite(payload, {"case_naid": "123", "endpoint": "extractedText/123"})
    assert n.extract(path, FIXTURES / "records.json")["status"] == "identity_mismatch"


def test_real_ocr_cli_offline_and_failure_exit(acquired_ocr, tmp_path, monkeypatch, capsys):
    import sys
    from uap_oracle import cli, db
    path, rewrite = acquired_ocr
    monkeypatch.setattr(db, "connect", Mock(side_effect=AssertionError("database forbidden")))
    monkeypatch.setattr(sys, "argv", ["uap", "nara", "extract", "--input", str(path), "--data-root", str(tmp_path)])
    cli.main()
    result = json.loads(capsys.readouterr().out)
    assert json.loads(Path(result["output"]).read_bytes())["status"] == "ok"
    rewrite(changes={"object_id": "123"})
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 1
    assert json.loads(capsys.readouterr().out)["status"] == "identity_mismatch"


def test_usable_diagnostic_does_not_verify_transcription(acquired_ocr, tmp_path):
    path, rewrite = acquired_ocr
    payload = json.loads(path.read_bytes())
    payload['digitalObjects'][0]['extractedText'] = 'The witness reported a light above the horizon. ' * 3
    rewrite(payload)
    extraction = n.extract(path)
    output = n.save_derived(tmp_path, '', extraction)
    before = output.read_bytes()
    result = n.run(argparse.Namespace(nara_command='score', input=output, text_file=False,
                                     thresholds=None, data_root=tmp_path))
    assert result['results'][0]['classification'] == 'likely_usable'
    assert output.read_bytes() == before
    assert json.loads(before)['records'][0]['verification_status'] == 'unverified'


@pytest.mark.parametrize('text,category', [
    ('Readable source text about a reported light above the horizon. ' * 3, 'likely_usable'),
    ('short report', 'needs_review'), ('@#$%' * 30, 'likely_failure')])
def test_scoring_categories_are_diagnostic_and_never_reject_or_verify(
        acquired_ocr, tmp_path, monkeypatch, capsys, text, category):
    import sys
    from uap_oracle import cli, db
    from uap_oracle.generation import OllamaProvider
    path, rewrite = acquired_ocr
    payload = json.loads(path.read_bytes())
    payload['digitalObjects'][0]['extractedText'] = text
    rewrite(payload)
    output = n.save_derived(tmp_path, '', n.extract(path))
    before = output.read_bytes()
    monkeypatch.setattr(db, 'connect', Mock(side_effect=AssertionError('database forbidden')))
    monkeypatch.setattr(OllamaProvider, 'generate', Mock(side_effect=AssertionError('model forbidden')))
    monkeypatch.setattr(sys, 'argv', ['uap', 'nara', 'score', '--input', str(output), '--data-root', str(tmp_path)])
    cli.main()  # Even likely_failure is a successful diagnostic, not a rejection.
    result = json.loads(capsys.readouterr().out)
    assert result['diagnostic_only'] is True
    assert result['results'][0]['classification'] == category
    assert output.read_bytes() == before
    assert json.loads(before)['records'][0]['verification_status'] == 'unverified'


def test_frozen_diagnostic_thresholds():
    assert n.DEFAULT_THRESHOLDS == {'min_characters': 80, 'symbol_ratio': 0.20,
                                   'suspicious_count': 3, 'broken_words': 3, 'repeated_artifacts': 3}


def test_api_size_cap_and_retry_after(monkeypatch):
    monkeypatch.setenv('NARA_API_KEY','test-secret')
    response=Mock(status=200)
    response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
    response.read.return_value=b'oversized'
    opener=Mock();opener.open.return_value=response
    monkeypatch.setattr(n,'build_opener',Mock(return_value=opener))
    with pytest.raises(n.RequestFailure,match='byte limit'):
        n.request_json('records/search',{},max_bytes=4)
    response.read.assert_called_once_with(5)
    response.read.return_value=b'{}'
    opener.open.side_effect=[HTTPError('url',429,'private',{'Retry-After':'5'},None),response]
    sleep=Mock();monkeypatch.setattr(n.time,'sleep',sleep)
    starts=Mock()
    assert n.request_json('records/search',{},before_request=starts)==(b'{}',200)
    assert starts.call_count==2 and sleep.call_args.args==(5,)
    with pytest.raises(n.RequestFailure,match='later operator retry'):
        n.retry_delay({'Retry-After':'3600'},0)


def test_atomic_writer_rejects_symlink(tmp_path):
    target=tmp_path/'original';target.write_bytes(b'original')
    link=tmp_path/'link';link.symlink_to(target)
    with pytest.raises(ValueError,match='symlink'):n.immutable_write(link,b'changed')
    assert target.read_bytes()==b'original'
