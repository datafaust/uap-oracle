"""Offline scorer audit: existing provenance gates, unchanged rules and metrics.

No source text is copied into the report. Outputs use ignored NARA quality storage.
"""

import argparse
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--extraction", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True)
    args = parser.parse_args()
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
