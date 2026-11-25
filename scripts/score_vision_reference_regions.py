"""Score pre-inference independent region references; never call inference or SQL."""
import argparse
import hashlib
import json
from pathlib import Path

from uap_oracle.ocr_correction_experiment import recognition_metrics


def score_region(generated, reference):
    """Use predetermined literal boundaries, not best-match text selection.

    Whitespace is collapsed on both sides; case and punctuation are retained.
    The first start and following end define the region. Boundary occurrence
    counts must match the independent reference (which can repeat its start).
    """
    text = " ".join(generated.split())
    expected = " ".join(reference["text"].split())
    for boundary in (reference["start"], reference["end"]):
        assert expected.count(boundary) > 0
        assert text.count(boundary) == expected.count(boundary)
    start = text.index(reference["start"])
    end = text.index(reference["end"], start) + len(reference["end"])
    region = text[start:end]
    return {"candidate_region": region, "reference_region": expected,
            "metrics": recognition_metrics(region, expected)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--references", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert args.output.resolve().is_relative_to(Path("data/experiments").resolve())
    assert args.references.stat().st_mtime_ns < (args.run / "run.json").stat().st_mtime_ns
    references = json.loads(args.references.read_bytes())
    result = {"reference_author": references["author"], "scope": references["scope"],
              "human_verified": False,
              "reference_sha256": hashlib.sha256(args.references.read_bytes()).hexdigest(),
              "results": {}}
    for obj, reference in references["references"].items():
        source = args.run / f"{obj}.txt"
        result["results"][obj] = dict(
            score_region(source.read_text(), reference),
            generated_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
