"""Offline experiment integrity checks; never call live Ollama or SQL."""
import importlib.util
import json
from pathlib import Path

import pytest


spec = importlib.util.spec_from_file_location(
    "vision_experiment", Path(__file__).parents[1] / "scripts/evaluate_qwen_vision_ocr.py")
experiment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(experiment)

score_spec = importlib.util.spec_from_file_location(
    "vision_reference_scorer", Path(__file__).parents[1] / "scripts/score_vision_reference_regions.py")
scorer = importlib.util.module_from_spec(score_spec)
score_spec.loader.exec_module(scorer)


def fixture_row(tmp_path):
    values = {
        "image_path": b"original scan bytes",
        "ocr_response": json.dumps({"naId": "123", "digitalObjects": [
            {"objectId": "456", "extractedText": None}]}).encode(),
        "metadata_response": b'{}',
    }
    row = {"case_naid": "123", "object_id": "456", "ocr_status": "null_text",
           "original_filename": "page.jp2", "original_url": "https://example.invalid/page.jp2",
           "image_status": "verified"}
    for field, value in values.items():
        path = tmp_path / field
        path.write_bytes(value)
        row[field] = path.name
        row[{"image_path": "image_sha256", "ocr_response": "ocr_sha256",
             "metadata_response": "metadata_sha256"}[field]] = experiment.sha(path)
    proof = {"identity": {k: row[k] for k in (
        "case_naid", "object_id", "original_filename", "original_url")},
        "image": {"sha256": row["image_sha256"]}, "method": "catalog_url_bytes_sha256"}
    path = tmp_path / "proof.json"
    path.write_text(json.dumps(proof))
    row.update(image_proof_path=path.name, image_proof_sha256=experiment.sha(path))
    return row


def test_null_identity_and_proof_are_required(tmp_path):
    row = fixture_row(tmp_path)
    assert experiment.validate_row(row, tmp_path)
    raw = json.loads((tmp_path / row["ocr_response"]).read_text())
    raw["digitalObjects"][0]["extractedText"] = "not null"
    (tmp_path / row["ocr_response"]).write_text(json.dumps(raw))
    row["ocr_sha256"] = experiment.sha(tmp_path / row["ocr_response"])
    with pytest.raises(AssertionError):
        experiment.validate_row(row, tmp_path)


def test_tampered_image_fails_before_inference(tmp_path):
    row = fixture_row(tmp_path)
    (tmp_path / row["image_path"]).write_bytes(b"changed")
    with pytest.raises(AssertionError):
        experiment.validate_row(row, tmp_path)


def test_unproved_abstention_control_is_never_attested(tmp_path):
    row = fixture_row(tmp_path)
    row["image_status"] = "available_unverified"
    row["image_proof_path"] = ""
    assert experiment.validate_row(row, tmp_path) is False


def test_preservation_detects_content_and_new_files(tmp_path):
    folder = tmp_path / "raw"
    folder.mkdir()
    source = folder / "scan"
    source.write_bytes(b"original")
    before = experiment.snapshot(tmp_path, tmp_path / "experiments")
    source.write_bytes(b"modified")
    (folder / "added").write_bytes(b"added")
    after = experiment.snapshot(tmp_path, tmp_path / "experiments")
    assert before["raw/scan"] != after["raw/scan"]
    assert "raw/added" in after.keys() - before.keys()


def test_saved_experiment_evidence_cannot_be_overwritten(tmp_path):
    target = tmp_path / "result.json"
    experiment.save(target, {"original": True})
    with pytest.raises(FileExistsError):
        experiment.save(target, {"original": False})


def test_region_scoring_preserves_numeric_errors_and_excludes_headers():
    reference = {"start": "Object", "end": "seconds.", "text": "Object 15 seconds."}
    result = scorer.score_region("HEADER\nObject 16\nseconds.\nSTAMP", reference)
    assert result["candidate_region"] == "Object 16 seconds."
    assert result["metrics"]["counts"]["strict"] == {
        "character_errors": 1, "reference_characters": 18,
        "word_errors": 1, "reference_words": 3}


def test_region_missing_or_duplicated_boundaries_are_rejected():
    reference = {"start": "Object", "end": "seconds.", "text": "Object 15 seconds."}
    for text in ("15 seconds.", "Object 15 seconds. Object 15 seconds."):
        with pytest.raises(AssertionError):
            scorer.score_region(text, reference)


def test_reference_can_repeat_its_start_without_losing_text():
    text = "Object was white. Object was small. Evaluated as meteor."
    reference = {"start": "Object was", "end": "meteor.", "text": text}
    result = scorer.score_region("HEADER " + text + " STAMP", reference)
    assert result["candidate_region"] == text
    assert result["metrics"]["strict"] == {"cer": 0, "wer": 0}
