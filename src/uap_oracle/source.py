"""NARA series metadata and safe local PDF input handling."""

import hashlib
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

import yaml

MAX_PDF_BYTES = 100 * 1024 * 1024


def faa_narrative_span(text: str) -> tuple[int, int, str]:
    """Select a verbatim narrative in a recognized FAA layout; otherwise keep the page.

    Offsets are Python character offsets into unchanged page text, end-exclusive.
    Unknown/continuation pages and empty narratives retain all text for review.
    """
    if text.lstrip().startswith("SKYWATCH INCIDENT REPORT"):
        heading = "REMARKS"
    elif text.lstrip().startswith("Washington Operations Center"):
        heading = "DESCRIPTION"
    else:
        return 0, len(text), "full_page_unknown_layout"
    match = re.search(rf"(?m)^\s*{heading}[ \t]*\r?$", text)
    if not match:
        return 0, len(text), "full_page_missing_narrative"
    start, end = match.end(), len(text)
    if heading == "REMARKS":
        footer = re.search(r"(?m)^SKYWATCH INCIDENT REPORT[ \t]*\|", text[start:])
        if footer:
            end = start + footer.start()
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    if start == end:
        return 0, len(text), "full_page_empty_narrative"
    return start, end, "narrative"


@dataclass(frozen=True)
class PdfInput:
    name: str
    size: int
    path: Path | None = None
    archive: Path | None = None

    def read(self) -> bytes:
        if self.path is not None:
            with self.path.open("rb") as stream:
                data = stream.read(MAX_PDF_BYTES + 1)
        else:
            with zipfile.ZipFile(self.archive) as zf:
                with zf.open(self.name) as stream:
                    data = stream.read(MAX_PDF_BYTES + 1)
        if len(data) > MAX_PDF_BYTES:
            raise ValueError(f"PDF exceeds {MAX_PDF_BYTES} bytes")
        if not data.startswith(b"%PDF-"):
            raise ValueError("file does not begin with a PDF header")
        return data


def safe_member(name: str) -> bool:
    parts = name.rstrip("/").split("/")
    return bool(parts) and not name.startswith("/") and not any(
        part in ("", ".", "..") or "\\" in part or ":" in part or any(ord(c) < 32 for c in part)
        for part in parts
    )


def inventory(pdf_dir: Path | None = None, archive: Path | None = None) -> list[PdfInput]:
    if (pdf_dir is None) == (archive is None):
        raise ValueError("provide exactly one of --pdf-dir or --zip")
    if archive:
        with zipfile.ZipFile(archive) as zf:
            files = []
            seen = set()
            for entry in zf.infolist():
                if not safe_member(entry.filename):
                    raise ValueError(f"unsafe ZIP member: {entry.filename!r}")
                if entry.is_dir():
                    continue
                if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError(f"symlink ZIP member: {entry.filename}")
                if entry.filename in seen:
                    raise ValueError(f"duplicate ZIP member: {entry.filename}")
                seen.add(entry.filename)
                if entry.filename.lower().endswith(".pdf"):
                    if entry.file_size > MAX_PDF_BYTES:
                        raise ValueError(f"oversized ZIP member: {entry.filename}")
                    files.append(PdfInput(entry.filename, entry.file_size, archive=archive))
            return sorted(files, key=lambda x: x.name)
    root = pdf_dir.resolve()
    files = []
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() == ".pdf":
            if p.is_symlink() or not p.resolve().is_relative_to(root):
                raise ValueError(f"unsafe PDF path: {p}")
            files.append(PdfInput(p.relative_to(root).as_posix(), p.stat().st_size, path=p))
    return sorted(files, key=lambda x: x.name)


def load_source(config_path: Path, source_id: str):
    sources = yaml.safe_load(config_path.read_text())["sources"]
    return next(x for x in sources if x["id"] == source_id)


def load_collection(metadata_path: Path, source: dict) -> dict:
    raw = json.loads(metadata_path.read_text())
    if not isinstance(raw, list) or len(raw) != 1 or raw[0].get("naId") != source["naid"]:
        raise ValueError("expected one matching NARA series metadata record")
    item = raw[0]
    ancestor = next((x for x in item.get("ancestors", []) if x.get("levelOfDescription") == "recordGroup"), {})
    return {
        "collection_id": source["id"], "source_system": source["provider"].upper(),
        "naid": item["naId"], "title": item["title"], "source_agency": source.get("agency"),
        "description_level": item.get("levelOfDescription"),
        "record_group_number": str(ancestor["recordGroupNumber"]) if ancestor.get("recordGroupNumber") else None,
        "coverage_start": item.get("coverageStartDate", {}).get("logicalDate"),
        "coverage_end": item.get("coverageEndDate", {}).get("logicalDate"),
        "expected_item_count": item.get("itemCount"),
        "access_restriction": json.dumps(item.get("accessRestriction")),
        "use_restriction": json.dumps(item.get("useRestriction")),
        "catalog_url": source.get("catalog_url"),
        "metadata_source_url": source.get("metadata", {}).get("url"),
        "raw_metadata": raw,
    }


def stable_id(*parts: str) -> str:
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()[:24]


def document_fields(text: str) -> tuple[str | None, str | None, dict]:
    """Conservative convenience fields; original page text remains authoritative."""
    date_match = re.search(r"(?m)^Date:\s*(\d{1,2}/\d{1,2}/\d{4})\b([^\n]*)", text)
    title_match = re.search(r"(?m)^Title:\s*([^\n]+)", text)
    latitudes = re.findall(r"\bLatitude:\s*([^\n]+)", text)
    title = title_match.group(1).strip() if title_match else None
    if title_match and title.endswith("-"):
        continuation = re.match(r"\s*(\d{4})\b", text[title_match.end():])
        if continuation:
            title += continuation.group(1)
    date = None
    if date_match:
        from datetime import datetime
        try:
            date = datetime.strptime(date_match.group(1), "%m/%d/%Y").date().isoformat()
        except ValueError:
            pass
    return title, date, {
        "derived_from": "native_or_ocr_page_text",
        "raw_date_line": date_match.group(0) if date_match else None,
        "raw_title_line": title_match.group(0) if title_match else None,
        "raw_latitude_values": [x.strip() for x in latitudes],
    }
