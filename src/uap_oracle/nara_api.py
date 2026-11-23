"""Bounded, file-only NARA acquisition and explicitly provisional text adapters."""

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .bluebook_pilot import sha_file

VERSION = "nara-api-v1"
BASE = "https://catalog.archives.gov/api/v2/"
SOURCES = ("nara_extracted_ocr", "nara_community_transcription", "local_reference_transcription")
DEFAULT_THRESHOLDS = {"min_characters": 80, "symbol_ratio": 0.20,
                      "suspicious_count": 3, "broken_words": 3, "repeated_artifacts": 3}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def immutable_write(path, data):
    """Publish complete bytes atomically without replacing existing artifacts."""
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("symlink in artifact path")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise ValueError("immutable artifact conflict") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def identifier(value):
    if not isinstance(value, (str, int)) or isinstance(value, bool) or not re.fullmatch(r"[1-9][0-9]*", str(value)):
        raise ValueError("NAID and object ID must be positive decimal identifiers")
    return str(value)


def endpoint(kind, case, obj):
    case = identifier(case)
    if obj is not None:
        obj = identifier(obj)
    if kind == "records":
        return "records/search", {"naId_is": case}
    # Candidate endpoints: keep all unverified routing here.
    if kind == "extracted-text" and obj:
        return f"extractedText/{case}", {"objectId": obj}
    if kind == "contributions":
        return "contributions/", {"targetNaId": case, **({"targetObjectId": obj} if obj else {})}
    raise ValueError("extracted-text requires --object-id; unknown endpoint kind")


class NoRedirect(HTTPRedirectHandler):
    # Do not forward the API key to a redirect target.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RequestFailure(ValueError):
    def __init__(self, message, *, http_status=None, retryable=False):
        super().__init__(message)
        self.http_status = http_status
        self.retryable = retryable


def retry_delay(headers, attempt):
    """Respect Retry-After; long server holds pause the job rather than retry early."""
    value = headers.get("Retry-After") if headers else None
    if value is None:
        return min(2 ** attempt, 4)
    try:
        seconds = float(value)
    except ValueError:
        try:
            seconds = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return min(2 ** attempt, 4)
    if not math.isfinite(seconds) or seconds > 120:
        raise RequestFailure("NARA Retry-After requires a later operator retry", retryable=True)
    return max(0, seconds)


def request_json(route, params, *, timeout=30, retries=2, max_bytes=16 * 1024 * 1024,
                 before_request=None):
    if not 0 <= retries <= 2 or timeout <= 0 or max_bytes <= 0:
        raise ValueError("invalid request bounds")
    key = os.environ.get("NARA_API_KEY", "").strip()
    if not key:
        raise ValueError("NARA_API_KEY is required for live retrieval; use --fixture offline")
    request = Request(BASE + route + "?" + urlencode(params),
                      headers={"x-api-key": key, "Content-Type": "application/json", "Accept": "application/json"}, method="GET")
    opener = build_opener(NoRedirect())
    for attempt in range(retries + 1):
        if before_request:
            before_request()
        delay = min(2 ** attempt, 4)
        try:
            with opener.open(request, timeout=timeout) as response:
                if response.status != 200:
                    raise RequestFailure("unexpected NARA response status", http_status=response.status)
                data = response.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise RequestFailure("NARA response exceeds byte limit")
                return data, response.status
        except HTTPError as exc:
            status = exc.code
            headers = exc.headers
            exc.close()
            if status not in (429, 500, 502, 503, 504) or attempt == retries:
                raise RequestFailure(f"NARA HTTP {status}; check credentials/endpoint or retry later",
                                     http_status=status, retryable=status in (429, 500, 502, 503, 504)) from None
            delay = retry_delay(headers, attempt)
        except (URLError, TimeoutError, OSError):
            if attempt == retries:
                raise RequestFailure("NARA request failed after bounded retries (network/timeout)",
                                     retryable=True) from None
        time.sleep(delay)


def fetch(root, kind, case, obj=None, fixture=None, *, request_options=None):
    route, params = endpoint(kind, case, obj)
    data, status = (fixture.read_bytes(), None) if fixture else request_json(route, params, **(request_options or {}))
    payload = json.loads(data)
    if not isinstance(payload, (dict, list)):
        raise ValueError("API response must be a JSON object or array")
    # The documented response can wrap an upstream status code in HTTP 200.
    if isinstance(payload, dict) and "statusCode" in payload and payload["statusCode"] != 200:
        raise ValueError("NARA payload reports unsuccessful statusCode")
    content_hash = digest(data)
    identity = {"endpoint": route, "parameters": params, "case_naid": str(case),
                "object_id": str(obj) if obj else None, "mode": "fixture" if fixture else "live"}
    name = f"{case}-{obj or 'case'}-{digest(encoded(identity))[:16]}-{content_hash}"
    path = root / "raw/nara/api" / kind / f"{name}.json"
    metadata_path = path.with_suffix(".acquisition.json")
    metadata = {**identity, "retrieved_at": datetime.now(UTC).isoformat(), "http_status": status,
                "content_sha256": content_hash, "artifact_path": str(path.resolve()),
                "fixture_sha256": sha_file(fixture) if fixture else None}
    # First acquisition retained; validate an interrupted/duplicate receipt before reuse.
    if any(p.is_symlink() for p in (metadata_path, *metadata_path.parents)):
        raise ValueError("symlink in acquisition path")
    if metadata_path.exists():
        previous = json.loads(metadata_path.read_bytes())
        if (any(previous.get(k) != v for k, v in metadata.items() if k != "retrieved_at")
                or not previous.get("retrieved_at")):
            raise ValueError("existing acquisition receipt conflicts with request/response")
    else:
        immutable_write(metadata_path, encoded(metadata))
    # Receipt first: a crash can leave pending metadata, never new unbound raw bytes.
    # A subsequent fetch may recover the absent response; complete pairs skip in batch control.
    immutable_write(path, data)
    return {"artifact_path": str(path), "metadata_path": str(metadata_path), "content_sha256": content_hash}


def parse_records(payload):
    """Documented body.hits.hits[]._source.record envelope; no page ordering."""
    try:
        hits = payload["body"]["hits"]["hits"]
        if not isinstance(hits, list):
            raise ValueError
        records = [h["_source"]["record"] for h in hits]
        for record in records:
            if not isinstance(record, dict):
                raise ValueError
            identifier(record["naId"])
            if record.get("title") is not None and not isinstance(record["title"], str):
                raise ValueError
            objects = record.get("digitalObjects", [])
            if not isinstance(objects, list) or any(not isinstance(o, dict) for o in objects):
                raise ValueError
            for obj in objects:
                if obj.get("objectId") is not None:
                    identifier(obj["objectId"])
                if any(obj.get(k) is not None and not isinstance(obj[k], str)
                       for k in ("objectFilename", "objectUrl")):
                    raise ValueError
        return records
    except (KeyError, TypeError, ValueError):
        raise ValueError("unsupported_schema: expected documented record-search structure") from None


def parse_transcription(payload):
    """Synthetic contract ONLY. Replace with a separate real-schema adapter later."""
    if not isinstance(payload, dict) or payload.get("schema") != "uap-synthetic-transcription-v1":
        raise ValueError("unsupported_schema: OCR/community response not yet verified")
    if payload.get("text_source") not in SOURCES or not isinstance(payload.get("text"), str):
        raise ValueError("unsupported_schema: synthetic source/text missing or invalid")
    identifier(payload.get("case_naid"))
    identifier(payload.get("object_id"))
    return payload


class IdentityMismatch(ValueError):
    pass


def parse_extracted_ocr(payload, acquisition):
    """Verified direct response; select by acquired object ID, never array order."""
    if not isinstance(payload, dict) or not isinstance(payload.get("digitalObjects"), list):
        raise ValueError("expected extracted-text digitalObjects array")
    case = identifier(payload.get("naId"))
    for field in ("page", "limit", "total"):
        if type(payload.get(field)) is not int or payload[field] < (0 if field == "total" else 1):
            raise ValueError("invalid extracted-text response metadata")
    if not acquisition:
        raise IdentityMismatch("extracted OCR requires acquisition metadata")
    try:
        requested = identifier(acquisition.get("object_id"))
    except ValueError:
        raise IdentityMismatch("acquisition object ID missing or invalid") from None
    if (str(acquisition.get("case_naid")) != case
            or acquisition.get("endpoint") != f"extractedText/{case}"
            or not isinstance(acquisition.get("parameters"), dict)
            or str(acquisition["parameters"].get("objectId")) != requested):
        raise IdentityMismatch("response case or acquisition request identity differs")
    objects = {}
    for obj in payload["digitalObjects"]:
        if not isinstance(obj, dict):
            raise ValueError("invalid extracted-text digital object")
        object_id = identifier(obj.get("objectId"))
        if object_id in objects:
            raise IdentityMismatch("duplicate response object ID")
        objects[object_id] = obj
    if requested not in objects:
        raise IdentityMismatch("requested object absent from response")
    text = objects[requested].get("extractedText")
    if text is not None and not isinstance(text, str):
        raise ValueError("extractedText must be a string or null")
    return {"case_naid": case, "object_id": requested, "text": text,
            "text_source": "nara_extracted_ocr",
            "status": "ok" if text is not None and text.strip() else "missing_text"}


def provenance(path):
    result = {"artifact_path": str(path.resolve()), "content_sha256": sha_file(path)}
    sidecar = path.with_suffix(".acquisition.json")
    if sidecar.exists():
        acquisition = json.loads(sidecar.read_bytes())
        if acquisition.get("content_sha256") != result["content_sha256"]:
            raise ValueError("acquisition content hash mismatch")
        result["acquisition"] = acquisition
    return result


def extract(path, records_path=None):
    payload = json.loads(path.read_bytes())
    sources = [provenance(path)]
    details = {}
    try:
        if isinstance(payload, dict) and "body" in payload and isinstance(payload.get("body"), dict) and "hits" in payload["body"]:
            records = parse_records(payload)
            rows = []
            for record in records:
                for obj in record.get("digitalObjects", []) or [{}]:
                    rows.append({"case_naid": str(record["naId"]), "title": record.get("title"),
                                 "object_id": str(obj["objectId"]) if obj.get("objectId") is not None else None,
                                 "original_jpg_filename": obj.get("objectFilename"),
                                 "original_jpg_url": obj.get("objectUrl"), "text": None,
                                 "text_source": None, "status": "metadata_only"})
        else:
            real_ocr = isinstance(payload, dict) and "digitalObjects" in payload
            if real_ocr:
                text = parse_extracted_ocr(payload, sources[0].get("acquisition"))
                details = {"adapter_version": "nara-extracted-text-v1",
                           "response_metadata": {k: payload[k] for k in ("page", "limit", "total")}}
            else:
                text = parse_transcription(payload)
            record, obj = {}, {}
            if records_path:
                sources.append(provenance(records_path))
                matches = [r for r in parse_records(json.loads(records_path.read_bytes()))
                           if str(r["naId"]) == str(text["case_naid"])]
                if len(matches) != 1:
                    raise (IdentityMismatch if real_ocr else ValueError)("case metadata missing/ambiguous")
                record = matches[0]
                objects = [o for o in record.get("digitalObjects", [])
                           if str(o.get("objectId")) == str(text["object_id"])]
                if len(objects) != 1:
                    raise (IdentityMismatch if real_ocr else ValueError)("object metadata missing/ambiguous")
                obj = objects[0]
            rows = [{"case_naid": str(text["case_naid"]), "object_id": str(text["object_id"]),
                     "title": record.get("title"), "original_jpg_filename": obj.get("objectFilename"),
                     "original_jpg_url": obj.get("objectUrl"), "text": text["text"],
                     "text_source": text["text_source"],
                     "verification_status": "unverified",
                     "status": text["status"] if real_ocr else "synthetic_unverified"}]
        for row in rows:
            filename = row.get("original_jpg_filename")
            if filename and Path(filename).suffix.lower() == ".jp2":
                row["original_image_filename"] = row.pop("original_jpg_filename")
                row["original_image_url"] = row.pop("original_jpg_url")
                row["original_image_format"] = "jp2"
        status = "missing_text" if any(r["status"] == "missing_text" for r in rows) else "ok"
        return {"version": VERSION, "status": status, "sources": sources, "records": rows, **details,
                "mapping_status": "object_identity_only_no_viewer_or_pdf_order_inferred"}
    except ValueError as exc:
        return {"version": VERSION,
                "status": "identity_mismatch" if isinstance(exc, IdentityMismatch) else "unsupported_schema",
                "reason": str(exc),
                "sources": sources, "records": []}


def assess(text, thresholds=None):
    """Diagnostic rules only: no accuracy attestation or processing decision."""
    if thresholds is not None and not isinstance(thresholds, dict):
        raise ValueError("quality thresholds must be a JSON object")
    limits = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    if set(limits) != set(DEFAULT_THRESHOLDS):
        raise ValueError("unknown quality threshold")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in limits.values()):
        raise ValueError("quality thresholds must be finite positive numbers")
    if limits["symbol_ratio"] > 1:
        raise ValueError("symbol_ratio must be <= 1")
    chars = len(text.strip())
    symbols = sum(not c.isalnum() and not c.isspace() and c not in ".,;:'\"!?()-/" for c in text)
    counts = {"characters": chars, "symbols": symbols, "symbol_ratio": symbols / max(len(text), 1),
              "suspicious_count": len(re.findall(r"[A-Za-z][0-9][A-Za-z]|\ufffd|[|]{2,}", text)),
              "broken_words": len(re.findall(r"\b\w+-\s*\n\s*\w+", text)),
              "repeated_artifacts": len(re.findall(r"([^\w\s])\1{2,}", text))}
    reasons = ["empty_text"] if not chars else []
    if chars < limits["min_characters"]:
        reasons.append("short_text")
    reasons += [key for key in ("symbol_ratio", "suspicious_count", "broken_words", "repeated_artifacts")
                if counts[key] >= limits[key]]
    status = "likely_failure" if not chars or counts["symbol_ratio"] >= max(0.6, limits["symbol_ratio"]) else (
        "needs_review" if reasons else "likely_usable")
    return {"classification": status, "counts": counts, "reasons": reasons, "thresholds": limits}


def save_derived(root, folder, value):
    data = encoded(value)
    path = root / "derived/nara-api" / folder / f"{digest(data)}.json"
    immutable_write(path, data)
    return path


def add_parser(sub):
    commands = sub.add_parser("nara").add_subparsers(dest="nara_command", required=True)
    for name in ("fetch", "extract", "score"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--data-root", type=Path, default=Path(os.getenv("UAP_DATA_ROOT", "data")))
        if name == "fetch":
            cmd.add_argument("--kind", choices=("records", "extracted-text", "contributions"), default="records")
            cmd.add_argument("--case-naid", required=True)
            cmd.add_argument("--object-id")
            cmd.add_argument("--fixture", type=Path)
        else:
            cmd.add_argument("--input", type=Path, required=True)
            if name == "extract":
                cmd.add_argument("--records", type=Path, help="optional record-search response for object metadata")
            else:
                cmd.add_argument("--thresholds", type=Path, help="JSON overrides for heuristic thresholds")
                cmd.add_argument("--text-file", action="store_true", help="score existing local text without copying it")


def run(args):
    if args.nara_command == "fetch":
        return fetch(args.data_root, args.kind, args.case_naid, args.object_id, args.fixture)
    if args.nara_command == "extract":
        result = extract(args.input, args.records)
        output = save_derived(args.data_root, "", result)
    else:
        thresholds = json.loads(args.thresholds.read_bytes()) if args.thresholds else None
        if args.text_file:
            records = [{"text": args.input.read_text(), "text_source": "local_text_unverified"}]
        else:
            value = json.loads(args.input.read_bytes())
            if not isinstance(value, dict) or value.get("version") != VERSION or value.get("status") != "ok":
                raise ValueError("score requires successful normalized extraction or --text-file")
            records = value.get("records")
            if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
                raise ValueError("normalized extraction records must be an array of objects")
        result = {"version": VERSION, "diagnostic_only": True,
                  "source": provenance(args.input), "results": []}
        for row in records:
            quality = assess(row["text"], thresholds) if isinstance(row.get("text"), str) else {
                "classification": "needs_review", "reasons": ["missing_text"], "counts": None}
            result["results"].append({"case_naid": row.get("case_naid"), "object_id": row.get("object_id"),
                                      "text_source": row.get("text_source"), **quality})
        output = save_derived(args.data_root, "quality", result)
    return {"output": str(output), **result}
