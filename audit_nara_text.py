#!/usr/bin/env python3
"""
Audit NARA-provided OCR/transcriptions for the existing 45-page Bluebook pilot.

Default manifest:
    uap-oracle/data/derived/bluebook-pilot/pilot-page-map.csv

Expected CSV columns:
    case_id,page_num,naid,object_id,source_file

Required:
    export NARA_API_KEY="YOUR_KEY"

Usage from the directory that contains uap-oracle/:
    python audit_nara_text.py

Or from inside uap-oracle/:
    python /path/to/audit_nara_text.py \
        --manifest data/derived/bluebook-pilot/pilot-page-map.csv \
        --output data/derived/nara-text-audit
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import requests

API_BASE = "https://catalog.archives.gov/api/v2"
DEFAULT_MANIFEST = Path("uap-oracle/data/derived/bluebook-pilot/pilot-page-map.csv")
DEFAULT_OUTPUT = Path("uap-oracle/data/derived/nara-text-audit")
RETRY_STATUSES = {429, 500, 502, 503, 504}


def get_json(session: requests.Session, url: str, *, params=None, attempts: int = 5) -> Any:
    last_error = None
    for attempt in range(attempts):
        try:
            response = session.get(url, params=params, timeout=60)
            if response.status_code == 200:
                return response.json()
            if response.status_code not in RETRY_STATUSES:
                response.raise_for_status()
            last_error = RuntimeError(
                f"{response.status_code} from {response.url}: {response.text[:300]}"
            )
        except (requests.RequestException, ValueError) as exc:
            last_error = exc

        if attempt < attempts - 1:
            time.sleep(2 ** attempt)

    raise RuntimeError(f"Request failed after {attempts} attempts: {last_error}")


def walk_dicts(value: Any):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_dicts(child)


def first_text(d: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = d.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def normalize_id(value: Any) -> str | None:
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def extract_extracted_text(payload: Any, wanted_object_id: str) -> list[dict[str, Any]]:
    results = []
    seen = set()

    for d in walk_dicts(payload):
        object_id = normalize_id(
            d.get("objectId")
            or d.get("objectID")
            or d.get("digitalObjectId")
            or d.get("targetObjectId")
        )

        if object_id and object_id != wanted_object_id:
            continue

        text = first_text(
            d,
            ("extractedText", "extracted_text", "ocrText", "ocr", "text"),
        )
        if not text:
            continue

        fingerprint = (object_id, text)
        if fingerprint in seen:
            continue
        seen.add(fingerprint)

        results.append(
            {
                "object_id": object_id,
                "text": text,
                "producer": (
                    d.get("contributor")
                    or d.get("producer")
                    or d.get("source")
                    or d.get("partnerName")
                ),
                "raw": d,
            }
        )

    return results


def extract_transcriptions(payload: Any) -> list[dict[str, Any]]:
    results = []
    seen = set()

    for d in walk_dicts(payload):
        contribution_type = str(d.get("contributionType", "")).lower()
        text = first_text(d, ("transcription", "contribution", "text"))

        if contribution_type and "transcription" not in contribution_type:
            continue
        if not text:
            continue

        contribution_id = normalize_id(d.get("contributionId") or d.get("id"))
        fingerprint = (contribution_id, text)
        if fingerprint in seen:
            continue
        seen.add(fingerprint)

        ai_value = d.get("aiMachineGenerated")
        if ai_value in (1, True, "1", "true", "True"):
            origin = "machine"
        elif ai_value in (0, False, "0", "false", "False"):
            origin = "human"
        else:
            origin = "unknown"

        results.append(
            {
                "contribution_id": contribution_id,
                "target_naid": normalize_id(d.get("targetNaId")),
                "target_object_id": normalize_id(d.get("targetObjectId")),
                "target_page_num": normalize_id(d.get("targetPageNum")),
                "origin": origin,
                "user_name": d.get("userName"),
                "nara_staff": d.get("naraStaff"),
                "reviewed": d.get("reviewed"),
                "status": d.get("status"),
                "text": text,
                "raw": d,
            }
        )

    return results


def transcription_matches_page(entry: dict[str, Any], object_id: str, page_num: str | None) -> bool:
    target_object = entry.get("target_object_id")
    target_page = entry.get("target_page_num")

    if target_object:
        return target_object == object_id
    if target_page and page_num:
        return target_page == page_num

    return False


def preview(texts: list[str], length: int = 220) -> str:
    text = "\n".join(t.strip() for t in texts if t.strip())
    text = " ".join(text.split())
    return text[:length] + "..." if len(text) > length else text


def load_manifest(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(
            f"Manifest not found: {path}\n"
            "If running from inside uap-oracle/, pass:\n"
            "  --manifest data/derived/bluebook-pilot/pilot-page-map.csv"
        )

    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    if not rows:
        raise ValueError("Manifest contains no rows.")

    required = {"case_id", "page_num", "naid", "object_id", "source_file"}
    missing = required - set(rows[0].keys())
    if missing:
        raise ValueError(f"Manifest is missing required columns: {sorted(missing)}")

    if len(rows) != 45:
        raise ValueError(f"Expected exactly 45 pilot pages, found {len(rows)}.")

    seen_pairs = set()

    for i, row in enumerate(rows, start=2):
        row["naid"] = row["naid"].strip()
        row["object_id"] = row["object_id"].strip()
        row["page_num"] = row["page_num"].strip()

        if not row["naid"] or not row["object_id"]:
            raise ValueError(f"Manifest row {i} is missing naid or object_id.")

        pair = (row["naid"], row["object_id"])
        if pair in seen_pairs:
            raise ValueError(f"Duplicate NAID/object_id mapping at row {i}: {pair}")
        seen_pairs.add(pair)

    return rows


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit NARA human transcriptions and machine-extracted text for the 45-page Bluebook pilot."
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    api_key = os.environ.get("NARA_API_KEY")
    if not api_key:
        print(
            'ERROR: NARA_API_KEY is not set.\nExample: export NARA_API_KEY="YOUR_KEY"',
            file=sys.stderr,
        )
        return 2

    try:
        rows = load_manifest(args.manifest)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    output_dir = args.output
    raw_dir = output_dir / "raw"
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update(
        {
            "x-api-key": api_key,
            "Accept": "application/json",
            "User-Agent": "uap-oracle-bluebook-nara-text-audit/1.0",
        }
    )

    rows_by_naid = defaultdict(list)
    for row in rows:
        rows_by_naid[row["naid"]].append(row)

    transcription_cache = {}

    for naid in sorted(rows_by_naid):
        print(f"Fetching transcriptions for NAID {naid}...")

        payload = get_json(session, f"{API_BASE}/transcriptions/naId/{naid}")
        (raw_dir / f"{naid}-transcriptions.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        transcription_cache[naid] = extract_transcriptions(payload)
        time.sleep(0.2)

    audit_rows = []
    detailed_results = []

    for index, row in enumerate(rows, start=1):
        naid = row["naid"]
        object_id = row["object_id"]
        page_num = row["page_num"] or None

        print(f"[{index}/{len(rows)}] NAID={naid} object={object_id}")

        extracted_payload = get_json(
            session,
            f"{API_BASE}/extractedText/{naid}",
            params={"objectId": object_id, "limit": 100},
        )

        (raw_dir / f"{naid}-{object_id}-extracted-text.json").write_text(
            json.dumps(extracted_payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        extracted = extract_extracted_text(extracted_payload, object_id)

        transcriptions = [
            item
            for item in transcription_cache.get(naid, [])
            if transcription_matches_page(item, object_id, page_num)
            and str(item.get("status", "active")).lower() != "inactive"
        ]

        human = [item for item in transcriptions if item["origin"] == "human"]
        machine_transcriptions = [
            item for item in transcriptions if item["origin"] == "machine"
        ]
        unknown = [item for item in transcriptions if item["origin"] == "unknown"]

        if human:
            best_available = "human_transcription"
        elif machine_transcriptions:
            best_available = "machine_transcription"
        elif extracted:
            best_available = "machine_extracted_text"
        elif unknown:
            best_available = "unknown_transcription"
        else:
            best_available = "none"

        detailed_results.append(
            {
                **row,
                "has_human_transcription": bool(human),
                "has_machine_transcription": bool(machine_transcriptions),
                "has_machine_extracted_text": bool(extracted),
                "has_unknown_transcription": bool(unknown),
                "best_available": best_available,
                "human_transcriptions": human,
                "machine_transcriptions": machine_transcriptions,
                "unknown_transcriptions": unknown,
                "extracted_text": extracted,
            }
        )

        audit_rows.append(
            {
                "case_id": row["case_id"],
                "page_num": row["page_num"],
                "naid": naid,
                "object_id": object_id,
                "source_file": row["source_file"],
                "human_transcription": "yes" if human else "no",
                "machine_transcription": "yes" if machine_transcriptions else "no",
                "machine_extracted_text": "yes" if extracted else "no",
                "unknown_transcription": "yes" if unknown else "no",
                "best_available": best_available,
                "human_preview": preview([x["text"] for x in human]),
                "extracted_text_preview": preview([x["text"] for x in extracted]),
            }
        )

        time.sleep(0.2)

    csv_path = output_dir / "nara_text_audit.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(audit_rows[0].keys()))
        writer.writeheader()
        writer.writerows(audit_rows)

    json_path = output_dir / "nara_text_audit.json"
    json_path.write_text(
        json.dumps(detailed_results, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    counts = Counter(row["best_available"] for row in audit_rows)

    print("\n=== NARA TEXT AVAILABILITY ===")
    print(f"Pages audited:               {len(audit_rows)}")
    print(f"Human transcription:         {sum(r['human_transcription'] == 'yes' for r in audit_rows)}")
    print(f"Machine extracted text:      {sum(r['machine_extracted_text'] == 'yes' for r in audit_rows)}")
    print(f"Machine transcription:       {sum(r['machine_transcription'] == 'yes' for r in audit_rows)}")
    print(f"Unknown-origin transcription:{sum(r['unknown_transcription'] == 'yes' for r in audit_rows):2d}")

    print("\nBest available source:")
    for key in (
        "human_transcription",
        "machine_transcription",
        "machine_extracted_text",
        "unknown_transcription",
        "none",
    ):
        print(f"  {key:24} {counts[key]}")

    print(f"\nCSV:  {csv_path}")
    print(f"JSON: {json_path}")
    print(f"Raw:  {raw_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
