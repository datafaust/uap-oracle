"""File-only Blue Book OCR pilot. Never calls ingestion or labels PDFs original."""

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
from urllib.request import urlopen

import pymupdf

from .extract import extract_pages

VERSION = "bluebook-jpg-pilot-v1"
# Explicit derived physical size, not a claim about the source scan's DPI.
# Existing OCR renders at 2x: a 144-pixel/inch placement retains native pixel size.
PLACEMENT_DPI = 144


def sha_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def inventory(root):
    """Preserve source array order; ordinal local names are only candidate mappings.

    Remote hash verification is required before those candidates become provenance.
    Never sort digitalObjects by filename or identifier.
    """
    catalog_path = root / "catalog-export-597821-repaired.json"
    records = json.loads(catalog_path.read_text())
    index = defaultdict(list)
    for record in records:
        index[str(record["naId"])].append(record)
    cases = []
    hashes = defaultdict(list)
    for folder in sorted((root / "samples").iterdir()):
        if not folder.is_dir():
            continue
        issues = []
        matches = index[folder.name]
        if len(matches) != 1:
            cases.append({"case_naid": folder.name, "issues": ["catalog identity missing/ambiguous"], "pages": []})
            continue
        catalog = matches[0]
        metadata_path = folder / "metadata.json"
        record = json.loads(metadata_path.read_text()) if metadata_path.exists() else catalog
        if record != catalog:
            issues.append("metadata.json differs from repaired catalog; resolve before processing")
        if str(record.get("naId")) != folder.name:
            issues.append("folder/case NAID mismatch")
        objects = record.get("digitalObjects", [])
        expected = {f"page-{n:03d}.jpg" for n in range(1, len(objects) + 1)}
        actual = {p.name for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg")}
        if actual != expected:
            issues.append(f"local page set mismatch: missing={sorted(expected-actual)}, extra={sorted(actual-expected)}")
        pages = []
        ids = set()
        for n, obj in enumerate(objects, 1):
            local = folder / f"page-{n:03d}.jpg"
            if not all(obj.get(k) for k in ("objectId", "objectFilename", "objectUrl")):
                issues.append(f"page {n}: incomplete digital object")
            if obj.get("objectId") in ids:
                issues.append(f"page {n}: repeated digital object ID")
            ids.add(obj.get("objectId"))
            page = {"pdf_page_number": n, "case_naid": folder.name,
                    "asset_type": "original_nara_jpg", "local_path": str(local.relative_to(root)),
                    "local_filename": local.name, "nara_object": obj,
                    "mapping_status": "ordinal_candidate_unverified"}
            if local.is_file() and not local.is_symlink():
                try:
                    pix = pymupdf.Pixmap(str(local))
                    page.update(sha256=sha_file(local), size_bytes=local.stat().st_size,
                                width=pix.width, height=pix.height)
                    hashes[page["sha256"]].append([folder.name, n])
                except Exception as exc:
                    issues.append(f"page {n}: unreadable JPG: {exc}")
            else:
                issues.append(f"page {n}: missing/unsafe local JPG")
            pages.append(page)
        cases.append({"case_naid": folder.name, "title": record.get("title"),
                      "metadata_source": "metadata.json" if metadata_path.exists() else "repaired_catalog_fallback",
                      "metadata_sha256": sha_file(metadata_path) if metadata_path.exists() else None,
                      "raw_case_metadata": record, "issues": issues, "pages": pages})
    return {"series_naid": "597821", "catalog_path": catalog_path.name,
            "catalog_sha256": sha_file(catalog_path), "catalog_record_count": len(records),
            "case_count": len(cases), "page_count": sum(len(c["pages"]) for c in cases),
            "duplicate_jpg_hashes": {h: refs for h, refs in hashes.items() if len(refs) > 1},
            "cases": cases}


def verify_page(root, page, cache, online):
    """Bind local bytes to the exact catalog URL; reuse only matching proofs."""
    obj = page["nara_object"]
    identity = {"case_naid": page["case_naid"], "objectId": obj["objectId"],
                "objectFilename": obj["objectFilename"], "objectUrl": obj["objectUrl"],
                "sha256": page["sha256"]}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    proof_path = cache / f"{key}.json"
    if proof_path.exists() and json.loads(proof_path.read_text()).get("identity") == identity:
        return json.loads(proof_path.read_text())
    if not online:
        raise ValueError("no URL/hash proof; rerun with --verify-source (no positional guesses allowed)")
    url = obj["objectUrl"]
    if not url.startswith("https://catalog.archives.gov/"):
        raise ValueError(f"unexpected NARA image URL: {url}")
    digest = hashlib.sha256()
    with urlopen(url, timeout=90) as response:
        for block in iter(lambda: response.read(1024 * 1024), b""):
            digest.update(block)
    remote_hash = digest.hexdigest()
    if remote_hash != sha_file(root / page["local_path"]):
        raise ValueError(f"source URL bytes differ for {page['local_path']}; do not infer mapping")
    proof = {"identity": identity, "method": "catalog_url_bytes_sha256", "remote_sha256": remote_hash}
    write_json(proof_path, proof)
    return proof


def derived_pdf(root, pages):
    with pymupdf.open() as pdf:
        pdf.set_metadata({"title": f"DERIVED Blue Book case {pages[0]['case_naid']}",
                          "subject": "Locally assembled from original NARA JPGs; not a NARA original PDF",
                          "creator": VERSION})
        for item in pages:
            page = pdf.new_page(width=item["width"] * 72 / PLACEMENT_DPI,
                                height=item["height"] * 72 / PLACEMENT_DPI)
            page.insert_image(page.rect, filename=str(root / item["local_path"]))
        return pdf.tobytes(no_new_id=True)


def run(root, output, selection, *, online=False):
    if output.resolve().is_relative_to(root.resolve()) or root.resolve().is_relative_to(output.resolve()):
        raise ValueError("output and original input trees must be separate")
    output.mkdir(parents=True, exist_ok=True)
    inv = inventory(root)
    write_json(output / "inventory.json", inv)
    if selection.get("series_naid") != "597821" or len(selection["cases"]) != 5:
        raise ValueError("pilot selection must contain five cases from series 597821")
    wanted = [str(c["case_naid"]) for c in selection["cases"]]
    if len(set(wanted)) != 5 or any(not c.isdigit() for c in wanted):
        raise ValueError("case NAIDs must be five distinct numeric IDs")
    engine = subprocess.run(["tesseract", "--version"], capture_output=True, text=True, check=True).stdout
    languages = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, check=True).stdout
    # Hash trained data as well as the binary version; OCR cache must reflect model changes.
    tessdata = Path(languages.split('"')[1])
    environment = {"pymupdf": pymupdf.VersionBind, "tesseract": engine,
                   "traineddata": {p.name: sha_file(p) for p in sorted(tessdata.glob('*.traineddata'))},
                   "OMP_THREAD_LIMIT": os.environ.get("OMP_THREAD_LIMIT"),
                   "TESSDATA_PREFIX": os.environ.get("TESSDATA_PREFIX"),
                   "extract_code_sha256": sha_file(Path(__file__).with_name("extract.py")),
                   "pilot_code_sha256": sha_file(Path(__file__))}
    summary = []
    for chosen in selection["cases"]:
        naid = str(chosen["case_naid"])
        case = next((c for c in inv["cases"] if c["case_naid"] == naid), None)
        if not case or case["issues"] or not case["pages"]:
            raise ValueError(f"case {naid}: {case['issues'] if case else 'not in sample'}; see inventory.json")
        proofs = []
        for page in case["pages"]:
            proofs.append(verify_page(root, page, output / "source-verification", online))
            page["mapping_status"] = "verified_catalog_url_sha256"
        identity = {"version": VERSION, "placement_dpi": PLACEMENT_DPI,
                    "case": case, "catalog_sha256": inv["catalog_sha256"], "environment": environment}
        folder = output / naid
        manifest_path = folder / "manifest.json"
        if manifest_path.exists():
            old = json.loads(manifest_path.read_text())
            if old.get("identity") == identity and all(
                (folder / name).is_file() and sha_file(folder / name) == digest
                for name, digest in old["output_hashes"].items()
            ):
                print(f"{naid}: verified unchanged outputs; skipped", flush=True)
                summary.append(old["summary"])
                continue
        folder.mkdir(exist_ok=True)
        pdf_path = folder / f"{naid}.derived.pdf"
        pdf_path.write_bytes(derived_pdf(root, case["pages"]))
        print(f"{naid}: OCR {len(case['pages'])} pages", flush=True)
        extracted = extract_pages(pdf_path.read_bytes())
        if len(extracted) != len(case["pages"]):
            raise ValueError("PDF/extraction page count mismatch")
        for page, source in zip(extracted, case["pages"], strict=True):
            page["source"] = source
            page["asset_type"] = "derived_ocr_text"
            page["review_flags"] = (["empty_text"] if not page["text"].strip() else [])
            if page["extraction_status"] != "ok":
                page["review_flags"].append(page["extraction_status"])
            (folder / f"page-{page['page_number']:03d}.txt").write_text(page["text"])
        write_json(folder / "pages.json", extracted)
        result = {"case_naid": naid, "pages": len(extracted),
                  "statuses": {s: sum(p['extraction_status'] == s for p in extracted)
                               for s in ('ok', 'low_confidence', 'failed')},
                  "empty_pages": [p['page_number'] for p in extracted if not p['text'].strip()]}
        outputs = [pdf_path, folder / "pages.json", *sorted(folder.glob("page-*.txt"))]
        write_json(manifest_path, {"asset_type": "derived_pdf", "original_asset_type": "original_nara_jpg",
                   "original_pdf_url": None, "identity": identity, "source_verification": proofs,
                   "selection_reason": chosen["reason"], "summary": result,
                   "output_hashes": {p.name: sha_file(p) for p in outputs}})
        summary.append(result)
        print(f"{naid}: {result}", flush=True)
    write_json(output / "summary.json", {"selection": selection, "results": summary})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/raw/nara/597821"))
    parser.add_argument("--output", type=Path, default=Path("data/derived/bluebook-pilot"))
    parser.add_argument("--selection", type=Path, default=Path("config/bluebook-pilot.json"))
    parser.add_argument("--inventory-only", action="store_true")
    parser.add_argument("--verify-source", action="store_true", help="verify catalog URL bytes for uncached page mappings")
    args = parser.parse_args()
    data = Path("data").resolve()
    if not args.output.resolve().is_relative_to(data):
        parser.error("generated outputs must be under Git-ignored data/")
    if args.inventory_only:
        if args.output.resolve().is_relative_to(args.input.resolve()):
            parser.error("outputs must be separate from original inputs")
        write_json(args.output / "inventory.json", inventory(args.input))
    else:
        run(args.input, args.output, json.loads(args.selection.read_text()), online=args.verify_source)


if __name__ == "__main__":
    main()
