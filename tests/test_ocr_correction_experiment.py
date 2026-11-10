"""Independent synthetic text only; no NARA content or live inference in tests."""

import io
import json
from pathlib import Path

import pytest

from uap_oracle import ocr_correction_experiment as exp
from uap_oracle.generation import GenerationFailure, OllamaProvider


@pytest.fixture
def page(tmp_path):
    source = tmp_path / "source.txt"
    source.write_bytes(b"RESTRICTED\r\nCapt. J. Q. Example, 18 April 1948\r\nNo objoct identified; 2,000 feet.\r\n")
    return {"id": "123-p001", "text": source.read_bytes().decode(), "source": str(source),
            "input_sha256": exp.sha_file(source), "object_id": "999", "jpg_sha256": "abc",
            "jpg": "/synthetic/source.jpg", "object_url": "https://catalog.archives.gov/synthetic",
            "viewer_page": 1, "pdf_page": 2}


class Provider:
    def __init__(self, text, uncertain=None):
        self.text = text
        self.uncertain = uncertain or []

    def generate(self, messages, schema):
        assert "untrusted" in messages[0]["content"]
        assert schema == exp.SCHEMA
        return json.dumps({"corrected_text": self.text, "uncertain_passages": self.uncertain})


def test_proposal_diff_review_and_immutable_source(page, tmp_path):
    before = Path(page["source"]).read_bytes()
    proposal = page["text"].replace("objoct", "object")
    result = exp.propose(page, Provider(proposal))
    exp.save_result(tmp_path / "output", result)
    assert Path(page["source"]).read_bytes() == before
    assert (tmp_path / "output/original.txt").read_bytes() == before
    assert (tmp_path / "output/proposed.txt").read_bytes() == proposal.encode()
    assert result["metrics"] is None
    assert result["human_review_status"] == "pending"
    assert result["verified"] is result["indexing_eligible"] is False
    assert len(result["changes"]) == 1
    review = (tmp_path / "output/review.txt").read_text()
    assert "REVIEW REQUIRED" in review and page["jpg"] in review and "not calculated" in review
    assert "- No objoct" in (tmp_path / "output/changes.diff").read_text()


@pytest.mark.parametrize("proposal", ["No object identified; 3,000 feet.",
                                       "Object identified; 2,000 feet.",
                                       "Capt. J. R. Example, 19 April 1949"])
def test_all_sensitive_changes_flagged_even_when_model_reports_no_uncertainty(page, proposal):
    result = exp.propose(page, Provider(proposal))
    assert result["changes"] and all("REVIEW REQUIRED" in c["risk"] for c in result["changes"])
    assert result["metrics"] is None


def test_uncertainty_must_be_preserved(page):
    uncertain = [{"original": "J. Q. Example", "reason": "Cannot infer name from OCR alone"}]
    assert exp.propose(page, Provider(page["text"], uncertain))["uncertain_passages"] == uncertain
    with pytest.raises(ValueError, match="verbatim"):
        exp.propose(page, Provider(page["text"].replace("J. Q. Example", "John Example"), uncertain))
    with pytest.raises(ValueError):
        exp.propose(page, Provider(page["text"], [{"original": "missing", "reason": "guess"}]))


@pytest.mark.parametrize("response", ["{}", "[]", "not json", '{"corrected_text":"","uncertain_passages":[]}',
                                      '{"corrected_text":"hello","uncertain_passages":[],"confidence":1}'])
def test_malformed_outputs_rejected(page, response):
    class Bad:
        def generate(self, *args):
            return response
    with pytest.raises(ValueError):
        exp.propose(page, Bad())


def test_metrics_only_with_reference(page):
    reference = page["text"].replace("objoct", "object")
    result = exp.propose(page, Provider(reference), (reference, {"reviewer": "Synthetic author"}))
    assert result["metrics"]["proposed"] == {"cer": 0, "wer": 0}
    assert result["metrics"]["original"]["cer"] == pytest.approx(1 / len(reference))
    assert exp.error_rates("a c", "a b") == {"cer": 1 / 3, "wer": 1 / 2}
    with pytest.raises(ValueError):
        exp.error_rates("a", "")


def test_reference_evidence_and_stale_hash_rejected(page, tmp_path):
    text = tmp_path / "reference.txt"
    text.write_text("Independently written synthetic reference")
    evidence = {"path": "reference.txt", "source": "independent_image_transcription", "image_verified": True,
                "reviewer": "Fixture author", "note": "Synthetic reference, not NARA", "jpg_sha256": "abc",
                "text_sha256": exp.sha_file(text)}
    registry = tmp_path / "references.json"
    registry.write_text(json.dumps({page["id"]: evidence}))
    assert exp.load_reference(registry, page)[0] == text.read_text()
    for field, bad in [("source", "nara_extracted_ocr"), ("image_verified", False),
                       ("jpg_sha256", "stale"), ("text_sha256", "stale"), ("reviewer", "")]:
        registry.write_text(json.dumps({page["id"]: {**evidence, field: bad}}))
        with pytest.raises(ValueError):
            exp.load_reference(registry, page)


@pytest.mark.parametrize("url", ["https://example.com", "http://192.168.1.1:11434", "http://localhost@evil.test",
                                  "http://localhost/api", "http://localhost?url=evil", "file:///tmp/socket"])
def test_remote_provider_blocked(url):
    with pytest.raises(ValueError):
        exp.local_url(url)


def test_loopback_provider():
    assert exp.local_url("http://127.0.0.1:11434/") == "http://127.0.0.1:11434"
    assert exp.local_url("http://[::1]:11434") == "http://[::1]:11434"


def test_unsafe_input_and_symlink(tmp_path):
    source = tmp_path / "text.txt"
    source.write_text("synthetic")
    (tmp_path / "link.txt").symlink_to(source)
    for name in ["../text.txt", str(source), "link.txt"]:
        with pytest.raises(ValueError):
            exp.safe_file(tmp_path, name)


def test_six_page_limit_before_network(page, tmp_path):
    for pages in [[], [page] * 3, [page] * 7]:
        with pytest.raises(ValueError, match="one to six"):
            exp.run(pages, OllamaProvider(), tmp_path)


def test_run_records_identity_settings_and_failure_without_source_leak(page, tmp_path, monkeypatch):
    pages = [{**page, "id": str(i), "object_id": str(i)} for i in range(3)]
    monkeypatch.setattr(exp, "urlopen", lambda *a, **k: io.BytesIO(json.dumps({"models": [
        {"name": OllamaProvider().model, "digest": "synthetic-digest"}]}).encode()))
    calls = []
    def generate(self, *args):
        calls.append(1)
        if len(calls) == 2:
            raise GenerationFailure("provider_timeout")
        return json.dumps({"corrected_text": page["text"], "uncertain_passages": []})
    monkeypatch.setattr(OllamaProvider, "generate", generate)
    assert exp.run(pages, OllamaProvider(), tmp_path) == 1
    metadata = json.loads((tmp_path / "run.json").read_text())
    assert metadata["model"]["digest"] == "synthetic-digest"
    assert metadata["request_settings"]["temperature"] == 0
    assert metadata["pages"][1]["error"] == "provider_timeout"
    assert page["text"] not in (tmp_path / "run.json").read_text()
    assert (tmp_path / "2/result.json").exists()


def test_cli_temporary_cleanup(page, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(exp, "load_page", lambda spec, *args: {**page, "id": spec, "object_id": spec})
    monkeypatch.setattr("sys.argv", ["experiment", "--page", "1:1:1", "--page", "1:2:2", "--page", "1:3:3"])
    def run(pages, provider, output, refs, prompt_name, evaluate):
        (output / "sensitive.txt").write_text("temporary synthetic output")
        return 0
    monkeypatch.setattr(exp, "run", run)
    def inspect_then_exit(*args):
        assert len(list(tmp_path.rglob("sensitive.txt"))) == 1
        raise EOFError
    monkeypatch.setattr("builtins.input", inspect_then_exit)
    with pytest.raises(SystemExit) as exc:
        exp.main()
    assert exc.value.code == 0
    assert not list(tmp_path.rglob("sensitive.txt"))


@pytest.fixture
def mapping(tmp_path, monkeypatch):
    inputs, raw, pilot = [tmp_path / name for name in ("inputs", "raw", "pilot")]
    for path in (inputs / "123", raw, pilot / "123", pilot / "source-verification"):
        path.mkdir(parents=True)
    (inputs / "123/page-001.txt").write_bytes(b"Synthetic OCR\r\nNo object identified.\r\n")
    (raw / "synthetic.jpg").write_bytes(b"synthetic image fixture bytes")
    page = {"case_naid": "123", "local_path": "synthetic.jpg", "sha256": exp.sha_file(raw / "synthetic.jpg"),
            "mapping_status": "verified_catalog_url_sha256", "pdf_page_number": 2,
            "nara_object": {"objectId": "999", "objectFilename": "synthetic.jpg",
                            "objectUrl": "https://catalog.archives.gov/synthetic"}}
    proof = {"method": "catalog_url_bytes_sha256", "remote_sha256": page["sha256"]}
    manifest = {"identity": {"case": {"case_naid": "123", "pages": [{}, page]}}, "source_verification": [proof]}
    manifest["identity"]["case"]["pages"][0] = {**page, "nara_object": {**page["nara_object"], "objectId": "998"}}
    (pilot / "123/manifest.json").write_text(json.dumps(manifest))
    (pilot / "pilot-page-map.csv").write_text("case_id,page_num,naid,object_id,source_file\n123,2,123,999,synthetic.jpg\n")
    monkeypatch.setattr(exp, "verify_page", lambda *args: proof)
    return inputs, raw, pilot


def test_explicit_mapping_does_not_infer_viewer_equals_pdf_order(mapping):
    inputs, raw, pilot = mapping
    page = exp.load_page("123:1:999", inputs, raw, pilot)
    assert page["viewer_page"] == 1 and page["pdf_page"] == 2
    assert page["text"].endswith("\r\n")
    assert page["jpg_sha256"] == exp.sha_file(raw / "synthetic.jpg")
    with pytest.raises(ValueError):
        exp.load_page("123:1:997", inputs, raw, pilot)


@pytest.mark.parametrize("problem", ["jpg", "csv", "proof", "utf8", "empty", "oversize", "symlink", "unsafe_spec"])
def test_mapping_rejects_bad_inputs(mapping, monkeypatch, problem):
    inputs, raw, pilot = mapping
    spec = "123:1:999"
    if problem == "jpg":
        (raw / "synthetic.jpg").write_bytes(b"changed")
    elif problem == "csv":
        path = pilot / "pilot-page-map.csv"
        path.write_text(path.read_text().replace(",2,", ",1,"))
    elif problem == "proof":
        monkeypatch.setattr(exp, "verify_page", lambda *args: {"remote_sha256": "wrong"})
    elif problem == "symlink":
        (inputs / "123/page-001.txt").unlink()
        (inputs / "123/page-001.txt").symlink_to(raw / "synthetic.jpg")
    elif problem == "unsafe_spec":
        spec = "../123:1:999"
    else:
        (inputs / "123/page-001.txt").write_bytes({"utf8": b"\xff", "empty": b"", "oversize": b"a" * 16001}[problem])
    with pytest.raises(ValueError):
        exp.load_page(spec, inputs, raw, pilot)


def test_rejected_proposal_keeps_temporary_diff_for_review(page, tmp_path):
    uncertain = [{"original": "J. Q. Example", "reason": "Uncertain name"}]
    with pytest.raises(exp.InvalidProposal):
        exp.propose(page, Provider(page["text"].replace("J. Q. Example", "John Example"), uncertain),
                    response_path=tmp_path / "model-response.json")
    assert (tmp_path / "model-response.json").exists()
    assert "John Example" in (tmp_path / "proposed.txt").read_text()
    assert "John Example" in (tmp_path / "changes.diff").read_text()
    assert not (tmp_path / "result.json").exists()


def test_final_newline_difference_visible(tmp_path):
    exp.save_texts(tmp_path, "No object.\n", "No object.")
    diff = (tmp_path / "changes.diff").read_text()
    assert "- No object.\n" in diff
    assert "+ No object.\n\\ No newline at end of file\n" in diff


def test_order_independent_counts_preserve_frequency_and_ignore_position():
    metrics = exp.recognition_metrics("red blue red", "red red blue")
    assert metrics["strict"]["wer"] > 0
    assert metrics["order_independent"]["errors"] == 0
    bag = exp.recognition_metrics("red blue blue extra", "red red blue")["order_independent"]
    assert bag == {"missing": 1, "extra": 2, "errors": 2,
                   "reference_words": 3, "error_rate": 2 / 3}
    assert exp.recognition_metrics("RED blue", "red blue")["case_insensitive"] == {"cer": 0, "wer": 0}
    assert exp.recognition_metrics("red.", "red")["order_independent"]["errors"] == 1
    with pytest.raises(ValueError):
        exp.recognition_metrics("word", " ")


def test_reference_never_sent_to_either_prompt(page):
    class RecordingProvider:
        def generate(self, messages, schema):
            assert "SECRET_REFERENCE_ONLY" not in json.dumps(messages)
            assert json.loads(messages[1]["content"]) == {"ocr_text": page["text"]}
            return json.dumps({"corrected_text": page["text"], "uncertain_passages": []})
    for prompt in exp.PROMPTS.values():
        result = exp.propose(page, RecordingProvider(), ("SECRET_REFERENCE_ONLY", {}), prompt=prompt)
        assert result["verified"] is False


def test_draft_never_attests_verification_and_evaluation_requires_identity(page, tmp_path):
    page = {**page, "case_naid": "123"}
    reference = tmp_path / "reference.txt"
    reference.write_text("Synthetic independent reference")
    record = exp.reference_template(page, reference, tmp_path)
    assert record["image_verified"] is record["complete"] is False
    assert record["reviewer"] == record["note"] == ""
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({page["id"]: record}))
    with pytest.raises(ValueError):
        exp.load_reference(registry, page, require_complete=True)
    record.update(source="independent_image_transcription", image_verified=True, complete=True,
                  reviewer="Synthetic author", note="Synthetic fixture checked completely")
    registry.write_text(json.dumps({page["id"]: record}))
    assert exp.load_reference(registry, page, require_complete=True)[0] == reference.read_text()
    for field, bad in [("complete", False), ("object_id", "1234"), ("case_naid", "444"),
                       ("viewer_page", 2), ("input_sha256", "changed")]:
        registry.write_text(json.dumps({page["id"]: {**record, field: bad}}))
        with pytest.raises(ValueError):
            exp.load_reference(registry, page, require_complete=True)


def test_evaluation_blocks_missing_evidence_before_network(page, tmp_path, monkeypatch):
    monkeypatch.setattr(exp, "urlopen", lambda *a, **k: pytest.fail("must not contact model"))
    with pytest.raises(ValueError, match="verified complete references"):
        exp.run([page], OllamaProvider(), tmp_path, evaluate=True)


def test_change_audit_never_claims_semantic_verification():
    result = exp.change_audit("Captain X saw 2 lights.\n", "Captain Y saw 3 lights.", "Captain Y saw 3 lights.")
    assert result["edits"]
    assert all(e["corrects_ocr_error"] == "human_review_required" for e in result["edits"])
    assert all(e["introduces_error"] == "human_review_required" for e in result["edits"])
    assert all(e["human_verification_required"] for e in result["edits"])
    assert exp.change_audit("a\n", "a", "a")["whitespace_only_page"]
    assert exp.change_audit("a", "a", "a")["unchanged"]


def test_signed_improvement_and_regression():
    improved = exp.metric_comparison("w0rd", "word", "word")
    assert improved["improvement"]["strict"] == {"cer": 0.25, "wer": 1}
    regressed = exp.metric_comparison("word", "w0rd", "word")
    assert regressed["improvement"]["order_independent"]["errors"] == -1


def test_six_page_run_records_selected_prompt(page, tmp_path, monkeypatch):
    pages = [{**page, "id": str(i), "object_id": str(i)} for i in range(6)]
    monkeypatch.setattr(exp, "urlopen", lambda *a, **k: io.BytesIO(json.dumps({"models": [
        {"name": OllamaProvider().model, "digest": "synthetic-digest"}]}).encode()))
    def generate(self, messages, schema):
        assert messages[0]["content"] == exp.PERMISSIVE_PROMPT
        return json.dumps({"corrected_text": page["text"], "uncertain_passages": []})
    monkeypatch.setattr(OllamaProvider, "generate", generate)
    assert exp.run(pages, OllamaProvider(), tmp_path, prompt_name="permissive") == 0
    assert json.loads((tmp_path / "run.json").read_text())["prompt_name"] == "permissive"
    assert len(list(tmp_path.glob('*/result.json'))) == 6


def test_unresolved_reference_rejected_even_if_attested_complete(page, tmp_path):
    page = {**page, "case_naid": "123"}
    path = tmp_path / "reference.txt"
    path.write_text("Synthetic [unclear] reference")
    record = exp.reference_template(page, path, tmp_path)
    record.update(source="independent_image_transcription", image_verified=True, complete=True,
                  reviewer="Synthetic reviewer", note="Synthetic fixture")
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps({page["id"]: record}))
    with pytest.raises(ValueError, match="unresolved"):
        exp.load_reference(registry, page, require_complete=True)


def test_discovery_matches_case_and_page_and_skips_unmatched(tmp_path):
    inputs, refs = tmp_path / "ocr", tmp_path / "refs"
    for root, files in ((inputs, ["123/page-001.txt", "123/page-002.txt", "456/page-003.txt"]),
                        (refs, ["123/page-001.txt", "456/page-002.txt", "456/page-003.txt"])):
        for name in files:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Synthetic")
    keys, report = exp.discover_pairs(inputs, refs)
    assert keys == [("123", 1), ("456", 3)]
    assert report["matched_pairs"] == 2
    assert report["unmatched_ocr_skipped"] == ["123-p002"]
    assert report["unmatched_references_skipped"] == ["456-p002"]


def test_discovery_requires_human_mapping_and_hashes_and_preserves_sources(mapping):
    inputs, raw, pilot = mapping
    refs = inputs.parent / "references"
    (refs / "123").mkdir(parents=True)
    path = refs / "123/page-001.txt"
    path.write_text("Synthetic human reference")
    page = exp.load_page("123:1:999", inputs, raw, pilot)
    record = exp.reference_template(page, path, refs)
    registry = refs / "registry.json"
    registry.write_text(json.dumps({page["id"]: record}))
    pages, report = exp.eligible_pairs(inputs, refs, registry, raw, pilot)
    assert not pages and report["matched_pairs"] == 1
    assert "viewer_object_mapping_not_human_confirmed" in report["excluded_pairs"][0]["reasons"]
    record.update(source="independent_image_transcription", image_verified=True, complete=True,
                  viewer_mapping_confirmed=True, reviewer="Synthetic reviewer", note="Synthetic fixture")
    registry.write_text(json.dumps({page["id"]: record}))
    pages, report = exp.eligible_pairs(inputs, refs, registry, raw, pilot)
    assert len(pages) == report["eligible_pairs"] == 1
    assert pages[0]["viewer_page"] == 1 and pages[0]["pdf_page"] == 2
    assert not report["excluded_pairs"]
    path.write_text("Changed reference")
    pages, report = exp.eligible_pairs(inputs, refs, registry, raw, pilot)
    assert not pages
    assert report["excluded_pairs"][0]["reasons"] == ["provenance_or_reference_validation_failed"]


def test_discovery_reports_all_missing_entries_and_annotations(tmp_path):
    inputs, refs = tmp_path / "ocr", tmp_path / "refs"
    for root in (inputs, refs):
        (root / "123").mkdir(parents=True)
        (root / "123/page-001.txt").write_text("Synthetic [illegible] fixture")
    pages, report = exp.eligible_pairs(inputs, refs, None, tmp_path / "raw", tmp_path / "pilot")
    assert pages == [] and report["eligible_pairs"] == 0
    assert report["excluded_pairs"][0]["reasons"] == [
        "missing_reference_registry_entry", "viewer_object_mapping_not_human_confirmed",
        "unresolved_reference_annotation"]


def test_aggregate_weights_distances_and_does_not_cancel_page_errors():
    metrics = [exp.recognition_metrics("x a", "a a"), exp.recognition_metrics("b b b", "b b b")]
    aggregate = exp.aggregate_metrics(metrics)
    assert aggregate["strict"]["wer"] == 1 / 5
    assert aggregate["strict"]["cer"] == 1 / 8
    assert aggregate["order_independent"]["errors"] == 1
    assert aggregate["order_independent"]["reference_words"] == 5
    assert exp.aggregate_metrics([]) is None
    # Unicode case folding changes character denominators.
    folded = exp.aggregate_metrics([exp.recognition_metrics("STRASSE", "Straße")])
    assert folded["case_insensitive"]["reference_characters"] == 7
    assert folded["case_insensitive"]["cer"] == 0


def test_benchmark_runs_both_prompts_and_reports_only_paired_successes(page, tmp_path, monkeypatch):
    pages = [{**page, "id": str(i), "object_id": str(i)} for i in range(2)]
    monkeypatch.setattr(exp, "load_reference", lambda *a, **k: ("Synthetic reference", {}))
    monkeypatch.setattr(exp, "urlopen", lambda *a, **k: io.BytesIO(json.dumps({"models": [
        {"name": OllamaProvider().model, "digest": "synthetic-digest"}]}).encode()))
    prompts = []
    def generate(self, messages, schema):
        prompts.append(messages[0]["content"])
        assert "Synthetic reference" not in json.dumps(messages)
        if len(prompts) == 4:
            raise GenerationFailure("provider_timeout")
        return json.dumps({"corrected_text": page["text"], "uncertain_passages": []})
    monkeypatch.setattr(OllamaProvider, "generate", generate)
    assert exp.benchmark(pages, OllamaProvider(), tmp_path, tmp_path / "registry.json", {}) == 1
    assert prompts == [exp.PROMPT, exp.PROMPT, exp.PERMISSIVE_PROMPT, exp.PERMISSIVE_PROMPT]
    summary_text = (tmp_path / "summary.json").read_text()
    assert page["text"] not in summary_text
    summary = json.loads(summary_text)
    assert summary["aggregate"]["conservative"]["accepted_pages"] == 2
    assert summary["aggregate"]["permissive"]["accepted_pages"] == 1
    assert summary["aggregate"]["permissive"]["failed_pages"] == 1
    assert summary["pages"][1]["permissive"] is None
    assert summary["aggregate"]["conservative"]["page_outcomes"]["order_independent"]["unchanged"] == 2
