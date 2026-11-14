"""Offline scorer audit: existing provenance gates, unchanged rules and metrics.

No source text is copied into the report. Outputs use ignored NARA quality storage.
"""

import argparse
from collections import Counter
import csv
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys

from uap_oracle import nara_api as n
from uap_oracle import ocr_correction_experiment as benchmark

# Descriptive reporting convention, not a scorer setting or a production gate.
SUBSTANTIAL_WORD_ERROR = 0.20


def compare(text, reference):
    quality = n.assess(text)
    metrics = benchmark.recognition_metrics(text, reference)
    return {"quality": quality, "reference_quality": n.assess(reference), "metrics": metrics,
            "false_negative": quality["classification"] == "likely_usable"
            and metrics["order_independent"]["error_rate"] >= SUBSTANTIAL_WORD_ERROR}


def evaluate(root, extraction_path, registry):
    inputs = root / "manual-transcriptions"
    pilot = root / "derived/bluebook-pilot"
    # Snapshot original inputs before validation; do not snapshot newly derived outputs.
    originals = [p for folder in (inputs, registry.parent, root / "raw/nara/api")
                 for p in folder.rglob("*") if p.is_file()]
    originals += list(pilot.glob("*/manifest.json")) + list((pilot / "source-verification").glob("*.json"))
    originals += [pilot / "pilot-page-map.csv"]
    before = {p: n.sha_file(p) for p in originals}
    pages, inventory = benchmark.eligible_pairs(inputs, registry.parent, registry,
                                               root / "raw/nara/597821", pilot)
    before.update({Path(p["jpg"]): p["jpg_sha256"] for p in pages})
    rows, references = [], {}
    for page in pages:
        reference, attestation = benchmark.load_reference(registry, page, require_complete=True)
        references[(page["case_naid"], page["object_id"])] = (page, reference)
        rows.append({"id": page["id"], "kind": "existing_ocr",
                     "provenance": {k: v for k, v in page.items() if k != "text"},
                     "reference_path": str(registry.parent / attestation["path"]),
                     "reference_sha256": attestation["text_sha256"], **compare(page["text"], reference)})
    normalized = json.loads(extraction_path.read_bytes())
    sources = normalized["sources"]
    # Revalidate raw acquisition and normalized content without a request or rewrite.
    expected = n.extract(Path(sources[0]["artifact_path"]),
                         Path(sources[1]["artifact_path"]) if len(sources) > 1 else None)
    if normalized != expected or normalized.get("status") != "ok" or len(normalized["records"]) != 1:
        raise ValueError("normalized extraction differs from verified raw acquisition")
    row = normalized["records"][0]
    if row["text_source"] != "nara_extracted_ocr":
        raise ValueError("API input must be extracted OCR")
    page, reference = references[(row["case_naid"], row["object_id"])]
    env = dict(os.environ)
    env.pop("NARA_API_KEY", None)
    completed = subprocess.run([sys.executable, "-m", "uap_oracle.cli", "nara", "score",
                                "--input", str(extraction_path), "--data-root", str(root)],
                               env=env, check=True, capture_output=True, text=True)
    cli_score = json.loads(completed.stdout)
    comparison = compare(row["text"], reference)
    if any(cli_score["results"][0][k] != v for k, v in comparison["quality"].items()):
        raise ValueError("CLI score differs from the unchanged assessment function")
    api = {"id": page["id"], "kind": "api_ocr", "case_naid": row["case_naid"],
           "object_id": row["object_id"], "sources": sources,
           "extraction_path": str(extraction_path), "extraction_sha256": n.sha_file(extraction_path),
           "score_path": cli_score["output"], "text_sha256": n.digest(row["text"].encode()),
           "reference_sha256": n.digest(reference.encode()),
           **comparison}
    if before != {p: n.sha_file(p) for p in before}:
        raise ValueError("original input changed during evaluation")
    return {"experiment": "nara-quality-human-reference-v1", "inventory": inventory,
            "registry_path": str(registry), "registry_sha256": n.sha_file(registry),
            "scorer_code_sha256": n.sha_file(Path(n.__file__)),
            "metrics_code_sha256": n.sha_file(Path(benchmark.__file__)),
            "report_code_sha256": n.sha_file(Path(__file__)),
            "substantial_error_definition": {"metric": "order_independent.error_rate",
                                             "at_least": SUBSTANTIAL_WORD_ERROR},
            "inputs_unchanged": True, "pages": rows, "api": api}


def audit_collection(root, collection_path, registry):
    """Recheck stored diagnostics and compare collected API text to eligible refs."""
    collection = json.loads(collection_path.read_bytes())
    pilot = root / "derived/bluebook-pilot"
    originals = [p for folder in (root / "raw/nara/api", root / "manual-transcriptions", registry.parent)
                 for p in folder.rglob("*") if p.is_file()]
    originals += [collection_path, pilot / "pilot-page-map.csv"]
    originals += list(pilot.glob("*/manifest.json")) + list((pilot / "source-verification").glob("*.json"))
    before = {p: n.sha_file(p) for p in originals}
    pages, inventory = benchmark.eligible_pairs(root / "manual-transcriptions", registry.parent,
                                               registry, root / "raw/nara/597821", pilot)
    references = {(p["case_naid"], p["object_id"]): (p, benchmark.load_reference(registry, p, True))
                  for p in pages}
    with (pilot / "pilot-page-map.csv").open(newline="") as stream:
        page_map = list(csv.DictReader(stream))
    assert n.sha_file(pilot / "pilot-page-map.csv") == collection["page_map_sha256"]
    rows = []
    for case in collection["cases"]:
        manifest_path = Path(case["manifest_path"])
        assert n.sha_file(manifest_path) == case["manifest_sha256"]
        manifest = json.loads(manifest_path.read_bytes())
        for item in case["pages"]:
            identity = (case["case_naid"], item["object_id"])
            local = [p for p in manifest["identity"]["case"]["pages"]
                     if p["nara_object"]["objectId"] == identity[1]]
            assert len(local) == 1 and local[0]["case_naid"] == identity[0]
            local = local[0]
            assert local["pdf_page_number"] == item["local_pdf_page_number"]
            matches = [r for r in page_map if (r["case_id"], r["object_id"]) == identity]
            assert len(matches) == 1 and int(matches[0]["page_num"]) == local["pdf_page_number"]
            assert matches[0]["source_file"] == local["nara_object"]["objectFilename"]
            jpg = root / "raw/nara/597821" / local["local_path"]
            assert n.sha_file(jpg) == local["sha256"] == item["original_jpg_sha256"]
            before[jpg] = local["sha256"]
            proof = benchmark.verify_page(root / "raw/nara/597821", local, pilot / "source-verification", False)
            assert proof in manifest["source_verification"]
            normalized_path = Path(item["extraction_path"])
            assert n.sha_file(normalized_path) == item["extraction_sha256"]
            normalized = json.loads(normalized_path.read_bytes())
            sources = normalized["sources"]
            assert normalized == n.extract(Path(sources[0]["artifact_path"]), Path(sources[1]["artifact_path"]))
            transcription = normalized["records"][0]
            assert (transcription["case_naid"], transcription["object_id"]) == identity
            assert transcription["verification_status"] == "unverified"
            assert n.digest(transcription["text"].encode()) == item["text_sha256"]
            score_path = Path(item["score_path"])
            saved = json.loads(score_path.read_bytes())
            assert saved["source"]["content_sha256"] == item["extraction_sha256"]
            quality = n.assess(transcription["text"])
            assert quality["thresholds"] == n.DEFAULT_THRESHOLDS
            assert all(saved["results"][0][k] == v for k, v in quality.items())
            before[normalized_path], before[score_path] = n.sha_file(normalized_path), n.sha_file(score_path)
            row = {"case_naid": identity[0], "object_id": identity[1],
                   "local_pdf_page_number": item["local_pdf_page_number"], "verification_status": "unverified",
                   "extraction_path": str(normalized_path), "extraction_sha256": item["extraction_sha256"],
                   "score_path": str(score_path), "score_sha256": before[score_path],
                   "jpg_path": str(jpg), "jpg_sha256": local["sha256"], "quality": quality}
            if identity in references:
                page, (reference, attestation) = references[identity]
                row.update(reference_id=page["id"], reference_sha256=attestation["text_sha256"],
                           comparison=compare(transcription["text"], reference))
            rows.append(row)
    assert len(rows) == len({(r["case_naid"], r["object_id"]) for r in rows}) == 45
    assert sum("comparison" in r for r in rows) == len(pages) == 5
    assert before == {p: n.sha_file(p) for p in before}
    return {"experiment": "nara-45-page-scoring-audit-v1", "diagnostic_only": True,
            "collection_path": str(collection_path), "collection_sha256": n.sha_file(collection_path),
            "registry_sha256": n.sha_file(registry), "inventory": inventory,
            "categories": dict(Counter(r["quality"]["classification"] for r in rows)),
            "triggered_rules": dict(Counter(reason for r in rows for reason in r["quality"]["reasons"])),
            "numerical_ranges": {key: {"min": min(r["quality"]["counts"][key] for r in rows),
                                       "max": max(r["quality"]["counts"][key] for r in rows),
                                       "sum": sum(r["quality"]["counts"][key] for r in rows)}
                                 for key in rows[0]["quality"]["counts"]},
            "thresholds": n.DEFAULT_THRESHOLDS, "assessment_sha256": n.digest(inspect.getsource(n.assess).encode()),
            "metrics_code_sha256": n.sha_file(Path(benchmark.__file__)),
            "report_code_sha256": n.sha_file(Path(__file__)), "inputs_unchanged": True, "pages": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--extraction", type=Path)
    inputs.add_argument("--collection", type=Path, help="audit the existing 45-page collection offline")
    parser.add_argument("--registry", type=Path, required=True)
    args = parser.parse_args()
    if args.collection:
        result = audit_collection(args.data_root, args.collection, args.registry)
        path = n.save_derived(args.data_root, "quality", result)
        print(json.dumps({"report": str(path), **{k: result[k] for k in
                         ("categories", "triggered_rules", "numerical_ranges", "inventory")}}, indent=2))
        return
    result = evaluate(args.data_root, args.extraction, args.registry)
    path = n.save_derived(args.data_root, "quality", result)
    print(json.dumps({"report": str(path), "inventory": result["inventory"]}, indent=2))
    for row in [*result["pages"], result["api"]]:
        print(json.dumps({"id": row["id"], "kind": row["kind"],
                          "classification": row["quality"]["classification"],
                          "cer": row["metrics"]["strict"]["cer"],
                          "wer": row["metrics"]["strict"]["wer"],
                          "order_independent_wer": row["metrics"]["order_independent"]["error_rate"],
                          "false_negative": row["false_negative"]}))


if __name__ == "__main__":
    main()
