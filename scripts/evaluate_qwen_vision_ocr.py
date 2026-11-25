"""File-only null-OCR experiment. No acquisition, application or database imports.

Run from the repository root. All artifacts must live under ignored data/experiments.
Only the existing local Ollama service is contacted; no model pulls or configuration
updates. Outputs are derived, unverified alternatives, never ingestion inputs.
"""
import argparse
import base64
import csv
import hashlib
import json
from pathlib import Path
import time
from urllib.request import ProxyHandler, Request, build_opener

from PIL import Image, __version__ as pillow_version


MODEL = "qwen3.8-27b-16k:latest"
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 16384, "num_predict": 4096}
PROMPT = """Transcribe only text visibly present in this archival page, in reading order.
Preserve original spelling, names, numbers, punctuation and line breaks where practical.
Include readable handwriting and stamps. Do not correct, summarize, complete, or infer
missing text. Use [illegible] for unreadable text and [redacted] for blacked-out text.
For uncertain readings use [unclear: visible candidate?]. Do not invent hidden names.
For diagrams transcribe visible labels only; do not describe or interpret the drawing.
If no readable text is present return exactly [NO READABLE TEXT]. Return transcription
only, with no introduction, explanation or Markdown fences."""
RATIONALES = {
    "28938026": "JPG: severe contrast loss and blacked-out/faded typescript",
    "28989299": "JPG: near-blank abstention control; source-byte proof missing",
    "302537020": "JP2: legible typed form with rotated stamp and handwritten numbers",
    "302537021": "JP2: typed letter with cursive annotation and signature",
    "302559510": "JP2: very faint typed summary form",
    "302559511": "JP2: readable typed letter, redactions, handwritten heading, noisy paper",
    "302581594": "JP2: typed summary with numbers and handwritten annotation",
    "302581595": "JP2: dense printed form with handwritten answers and diagram",
    "302581596": "JP2: diagram-heavy page with sparse cursive labels",
    "302581598": "JP2: dense weather form and faint cursive narrative",
}


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(path, value):
    # Refuse accidental overwrites of previous experimental evidence.
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def local_api(route, payload=None):
    request = Request("http://127.0.0.1:11434/api/" + route,
                      data=json.dumps(payload).encode() if payload is not None else None,
                      headers={"Content-Type": "application/json"})
    # No environment proxy and no redirects to external hosts.
    from urllib.request import HTTPRedirectHandler

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            raise ValueError("Ollama redirect refused")

    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=900) as response:
        return json.load(response)


def snapshot(data, output):
    # Preserve all existing evidence and assets, excluding volatile caches/logs and
    # this experiment's own output tree. No SQL connection is made.
    return {str(p.relative_to(data)): {"sha256": sha(p), "size": p.stat().st_size,
                                     "mtime_ns": p.stat().st_mtime_ns}
            for folder in ("raw", "derived", "acquisition", "assets", "manual-transcriptions",
                           "reference-transcriptions")
            for p in sorted((data / folder).rglob("*")) if p.is_file()}


def validate_row(row, data):
    assert row["ocr_status"] == "null_text"
    for field, hash_field in (("image_path", "image_sha256"),
                              ("ocr_response", "ocr_sha256"),
                              ("metadata_response", "metadata_sha256")):
        path = (data / row[field]).resolve()
        assert path.is_relative_to(data.resolve())
        assert sha(path) == row[hash_field], field
    raw = json.loads((data / row["ocr_response"]).read_bytes())
    assert str(raw["naId"]) == row["case_naid"]
    assert len(raw["digitalObjects"]) == 1
    obj = raw["digitalObjects"][0]
    assert str(obj["objectId"]) == row["object_id"] and obj["extractedText"] is None
    verified = row["image_status"] == "verified"
    if verified:
        proof_path = data / row["image_proof_path"]
        assert sha(proof_path) == row["image_proof_sha256"]
        proof = json.loads(proof_path.read_bytes())
        for k in ("case_naid", "object_id", "original_filename", "original_url"):
            assert str(proof["identity"][k]) == row[k]
        assert proof["image"]["sha256"] == row["image_sha256"]
        assert proof["method"] == "catalog_url_bytes_sha256"
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--inventory", type=Path,
                        default=Path("docs/bluebook-sampling/bluebook-50-progress.csv"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data, output = args.data.resolve(), args.output.resolve()
    assert output.is_relative_to(data / "experiments")
    output.mkdir(parents=True, exist_ok=True)
    assert not (output / "run.json").exists(), "Use a fresh output directory"
    rows = list(csv.DictReader(args.inventory.open()))
    assert sum(r["ocr_status"] == "null_text" for r in rows) == 87
    selected = [dict(next(r for r in rows if r["object_id"] == obj), rationale=reason)
                for obj, reason in RATIONALES.items()]
    before = snapshot(data, output)
    save(output / "before-files.json", before)
    for row in selected:
        row["source_bytes_verified"] = validate_row(row, data)
    catalog = json.loads((data / "raw/nara/597821/catalog-export-597821-repaired.json").read_bytes())
    for row in selected:
        case = next(c for c in catalog if str(c["naId"]) == row["case_naid"])
        assert case["title"] == row["title"]
        obj = case["digitalObjects"][int(row["case_page_number"]) - 1]
        assert str(obj["objectId"]) == row["object_id"]
        assert obj["objectFilename"] == row["original_filename"]
        assert obj["objectUrl"] == row["original_url"]
    save(output / "selection.json", selected)
    tags = local_api("tags")
    model = next(m for m in tags["models"] if m["name"] == MODEL)
    show = local_api("show", {"model": MODEL})
    assert "vision" in show["capabilities"]
    save(output / "run.json", {"model": model, "show": show, "version": local_api("version"),
                               "prompt": PROMPT, "options": OPTIONS, "think": False,
                               "stream": False, "pillow": pillow_version,
                               "inventory_sha256": sha(args.inventory),
                               "script_sha256": sha(__file__)})
    results = []
    try:
        for row in selected:  # Deliberately sequential, no retries or parallel inference.
            obj = row["object_id"]
            started = time.perf_counter()
            result = {"object_id": obj, "case_naid": row["case_naid"],
                      "case_page_number": row["case_page_number"],
                      "status": "unverified_experimental", "input_sha256": row["image_sha256"]}
            try:
                source = data / row["image_path"]
                with Image.open(source) as im:
                    result["original_dimensions"] = list(im.size)
                    result["original_format"] = im.format
                    if im.format == "JPEG2000":
                        source = output / f"{obj}-input.png"
                        im.convert("RGB").save(source)
                        with Image.open(source) as converted:
                            assert converted.size == im.size
                            assert converted.tobytes() == im.convert("RGB").tobytes()
                        result["conversion"] = "Pillow JPEG2000 decode -> RGB PNG; no resize/enhancement"
                result["submitted_path"] = str(source)
                result["submitted_sha256"] = sha(source)
                payload = {"model": MODEL, "messages": [{"role": "user", "content": PROMPT,
                           "images": [base64.b64encode(source.read_bytes()).decode()]}],
                           "stream": False, "think": False, "options": OPTIONS}
                response = local_api("chat", payload)
                result["response"] = response
                result["success"] = response.get("done") is True and bool(response.get("message", {}).get("content"))
                (output / f"{obj}.txt").write_text(response.get("message", {}).get("content", ""))
            except Exception as exc:
                result.update(success=False, error=f"{type(exc).__name__}: {exc}")
            result["wall_seconds"] = time.perf_counter() - started
            save(output / f"{obj}.json", result)
            results.append(result)
            print(obj, result["success"], round(result["wall_seconds"], 2), flush=True)
    finally:
        after = snapshot(data, output)
        changed = [p for p in set(before) | set(after) if before.get(p) != after.get(p)]
        save(output / "preservation.json", {"files_checked": len(before), "changed": sorted(changed)})
        assert not changed, "Protected evidence changed"
    save(output / "summary.json", [{k: v for k, v in r.items() if k != "response"} for r in results])


if __name__ == "__main__":
    main()
