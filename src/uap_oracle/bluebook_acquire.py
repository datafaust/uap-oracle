"""Manifest-driven Blue Book acquisition. Planning is offline; execution is explicit."""
import argparse
from collections import Counter
from datetime import UTC, datetime
import csv
import fcntl
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, build_opener

import pymupdf

from . import nara_api as api

FIRST_BATCH = ('28929106', '28930727', '28938318', '28974949', '29000814',
               '28938894', '302537019', '302531385', '28941920', '28989289')
VERSION = 'bluebook-acquisition-v1'
MAX_IMAGE_BYTES = 30 * 1024 * 1024


def safe_path(root, relative):
    rel = Path(relative)
    if rel.is_absolute() or '..' in rel.parts or '\\' in str(relative):
        raise ValueError('unsafe relative artifact path')
    path = root / rel
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('symlink in artifact path')
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('artifact path escapes root')
    return path


def image_url(url):
    if not isinstance(url, str) or any(c.isspace() or ord(c) < 32 for c in url):
        raise ValueError('invalid image URL')
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or parsed.netloc != 'catalog.archives.gov'
            or parsed.query or parsed.fragment or '\\' in url
            or any(p in ('.', '..') for p in unquote(parsed.path).split('/'))
            or any(ord(c) < 32 or c == '\\' for c in unquote(parsed.path))):
        raise ValueError('image URL must use exact HTTPS catalog.archives.gov without redirects/credentials/ports')
    suffix = Path(parsed.path).suffix.lower()
    if suffix not in ('.jpg', '.jp2'):
        raise ValueError('only original JPG and JP2 objects are supported')
    return suffix


def validate_image(data, suffix):
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError('image exceeds byte limit')
    magic = b'\xff\xd8\xff' if suffix == '.jpg' else b'\x00\x00\x00\x0cjP  \r\n\x87\n'
    if not data.startswith(magic) or (suffix == '.jpg' and not data.endswith(b'\xff\xd9')):
        raise ValueError('image signature/completeness does not match source format')
    if suffix == '.jp2':
        position, boxes = 0, set()
        while position < len(data):
            if position + 8 > len(data):
                raise ValueError('truncated JP2 box header')
            size = int.from_bytes(data[position:position+4], 'big')
            kind = data[position+4:position+8]
            header = 8
            if size == 1:
                if position + 16 > len(data):
                    raise ValueError('truncated JP2 extended box header')
                size, header = int.from_bytes(data[position+8:position+16], 'big'), 16
            if size == 0:
                size = len(data) - position
            if size < header or position + size > len(data):
                raise ValueError('truncated/invalid JP2 box length')
            if kind == b'jp2c' and data[position+size-2:position+size] != b'\xff\xd9':
                raise ValueError('JP2 codestream incomplete')
            boxes.add(kind)
            position += size
        if not {b'ftyp', b'jp2h', b'jp2c'} <= boxes:
            raise ValueError('required JP2 boxes missing')
    with pymupdf.open(stream=data, filetype=suffix[1:]) as document:
        images = document[0].get_image_info()
    if len(images) != 1:
        raise ValueError('expected exactly one source image')
    info = images[0]
    if (info['width'] <= 0 or info['height'] <= 0
            or info['width'] * info['height'] > 100_000_000):
        raise ValueError('invalid or excessive image dimensions')
    # Force full decode, including native JP2, without conversion or a new dependency.
    pix = pymupdf.Pixmap(data)
    if (pix.width, pix.height) != (info['width'], info['height']):
        raise ValueError('image decoder dimensions disagree')
    return {'width': pix.width, 'height': pix.height, 'size_bytes': len(data), 'sha256': api.digest(data)}


def request_image(url, *, before_request=None, max_bytes=MAX_IMAGE_BYTES):
    """Legacy bounds, hardened URL/redirect policy; no API key on image GETs."""
    suffix = image_url(url)
    if not 0 < max_bytes <= MAX_IMAGE_BYTES:
        raise ValueError('invalid image byte limit')
    opener = build_opener(api.NoRedirect())
    request = Request(url, headers={'User-Agent': 'UAP-Oracle-Research/1.0'})
    for attempt in range(3):
        if before_request:
            before_request()
        delay = 2 * (attempt + 1)
        try:
            with opener.open(request, timeout=60) as response:
                if response.status != 200 or response.geturl() != url:
                    raise ValueError('unexpected image status or redirected URL')
                data = response.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise ValueError('image exceeds byte limit')
            validate_image(data, suffix)
            return data
        except HTTPError as exc:
            status, headers = exc.code, exc.headers
            exc.close()
            if status not in (429, 500, 502, 503, 504) or attempt == 2:
                raise api.RequestFailure(f'image HTTP {status}', http_status=status,
                                         retryable=status in (429, 500, 502, 503, 504)) from None
            delay = api.retry_delay(headers, attempt)
        except (URLError, TimeoutError, OSError):
            if attempt == 2:
                raise api.RequestFailure('image network/timeout after bounded retries', retryable=True) from None
        time.sleep(delay)


def download_image(url, destination):
    """Safe compatibility entry for the old sampler; never overwrite an existing file."""
    if destination.exists() or destination.is_symlink():
        raise ValueError('existing image requires manifest provenance checks; use bluebook acquisition workflow')
    suffix = image_url(url)
    if destination.suffix.lower() != suffix:
        raise ValueError('destination must preserve source format')
    data = request_image(url)
    api.immutable_write(destination, data)
    return len(data)


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def load_selection(cases_path, pages_path, data_root, selected):
    cases, rows = read_csv(cases_path), read_csv(pages_path)
    ids = [api.identifier(c['case_naid']) for c in cases]
    if len(ids) != len(set(ids)) or not selected or len(selected) != len(set(selected)) or not set(selected) <= set(ids):
        raise ValueError('case selection must be a nonempty unique subset of approved manifest')
    catalog_path = safe_path(data_root, 'raw/nara/597821/catalog-export-597821-repaired.json')
    catalog = json.loads(catalog_path.read_bytes())
    by_id = {}
    for record in catalog:
        case = str(record['naId'])
        if case in by_id:
            raise ValueError('ambiguous catalog case')
        by_id[case] = record
    objects, urls, ordinals = set(), set(), set()
    for row in rows:
        case, obj = api.identifier(row['case_naid']), api.identifier(row['object_id'])
        ordinal = int(row['case_page_candidate'])
        suffix = image_url(row['original_url'])
        filename = row['original_filename']
        if (case not in ids or obj in objects or row['original_url'] in urls or (case, ordinal) in ordinals
                or not 1 <= ordinal <= len(by_id[case]['digitalObjects'])
                or not filename or Path(filename).name != filename or '\\' in filename
                or any(ord(c) < 32 for c in filename)
                or Path(filename).suffix.lower() != suffix):
            raise ValueError('duplicate/unsafe object identity or ordinal in manifest')
        original = by_id[case]['digitalObjects'][ordinal-1]
        if (str(original['objectId']), original['objectFilename'], original['objectUrl']) != (
                obj, filename, row['original_url']):
            raise ValueError('object manifest differs from catalog identity/order/URL')
        expected_local = f'raw/nara/597821/samples/{case}/page-{ordinal:03d}{suffix}'
        if row['local_jpg'] and row['local_jpg'] != expected_local:
            raise ValueError('local image mapping differs from manifest case ordinal')
        objects.add(obj); urls.add(row['original_url']); ordinals.add((case, ordinal))
    for c in cases:
        case = c['case_naid']
        if (sum(r['case_naid'] == case for r in rows) != int(c['digital_object_count'])
                or len(by_id[case]['digitalObjects']) != int(c['digital_object_count'])):
            raise ValueError('case/object counts differ')
    # Explicit first-batch order, otherwise caller uses approved manifest order.
    ordered = [r for c in selected for r in sorted((r for r in rows if r['case_naid'] == c),
                                                key=lambda r: int(r['case_page_candidate']))]
    hashes = {name: api.sha_file(path) for name, path in (
        ('case_manifest', cases_path), ('object_manifest', pages_path), ('catalog', catalog_path))}
    return ordered, hashes


def cached_api(root, kind, case, obj=None):
    """Trust complete live request/hash pairs, not filenames or successful JSON parsing alone."""
    route, params = api.endpoint(kind, case, obj)
    folder = safe_path(root, f'raw/nara/api/{kind}')
    found = []
    for path in sorted(folder.glob(f'{case}-{obj or "case"}-*.json')):
        if path.name.endswith('.acquisition.json'):
            continue
        path = safe_path(root, str(path.relative_to(root)))
        sidecar = safe_path(root, str(path.with_suffix('.acquisition.json').relative_to(root)))
        if not sidecar.exists():
            raise ValueError('raw API artifact without provenance receipt; review required, no refetch')
        meta = json.loads(sidecar.read_bytes())
        if meta.get('endpoint') != route or meta.get('parameters') != params:
            continue  # Historical parameter-specific acquisitions are not this request.
        if (meta.get('case_naid') != case or meta.get('object_id') != obj or meta.get('mode') != 'live'
                or meta.get('http_status') != 200 or meta.get('content_sha256') != api.sha_file(path)
                or meta.get('artifact_path') != str(path.resolve()) or not meta.get('retrieved_at')):
            raise ValueError('cached API identity/hash/provenance conflict')
        found.append(path)
    if len(found) > 1:
        raise ValueError('multiple API versions require explicit operator reconciliation')
    return found[0] if found else None


def metadata_check(path, rows):
    records = api.parse_records(json.loads(path.read_bytes()))
    matches = [r for r in records if str(r['naId']) == rows[0]['case_naid']]
    if len(matches) != 1:
        raise ValueError('API case identity missing/ambiguous')
    objects = matches[0].get('digitalObjects', [])
    if [(str(o.get('objectId')), o.get('objectFilename')) for o in objects] != [
            (r['object_id'], r['original_filename']) for r in rows]:
        raise ValueError('API object identities/order/filenames conflict with approved manifest')
    # Known API/catalog URL deltas are retained, never silently substituted.
    return [{'object_id': r['object_id'], 'catalog_url': r['original_url'], 'api_url': o.get('objectUrl')}
            for r, o in zip(rows, objects, strict=True) if o.get('objectUrl') != r['original_url']]


def image_identity(row):
    return {k: row[k] for k in ('case_naid', 'object_id', 'case_page_candidate', 'original_filename', 'original_url')}


def image_paths(row, output):
    base = f'images/{row["case_naid"]}/{row["object_id"]}'
    return safe_path(output, base + image_url(row['original_url'])), safe_path(output, base + '.acquisition.json')


def image_state(row, root, output):
    destination, receipt_path = image_paths(row, output)
    local = safe_path(root, row['local_jpg']) if row['local_jpg'] else destination
    if not local.exists():
        if row['local_jpg']:
            raise ValueError('approved existing image disappeared; review required')
        if receipt_path.exists():
            receipt = json.loads(receipt_path.read_bytes())
            if (receipt.get('identity') != image_identity(row) or receipt.get('path') != str(local.resolve())
                    or receipt.get('method') != 'catalog_url_bytes_sha256' or not receipt.get('retrieved_at')):
                raise ValueError('prepared image receipt identity conflict')
        return {'state': 'pending', 'reason': 'image_acquisition', 'path': str(local)}
    if local.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError('existing image exceeds byte limit')
    info = validate_image(local.read_bytes(), image_url(row['original_url']))
    if row['jpg_sha256'] and info['sha256'] != row['jpg_sha256']:
        raise ValueError('existing image hash differs from approved manifest')
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_bytes())
        if (receipt.get('identity') != image_identity(row) or receipt.get('image') != info
                or receipt.get('path') != str(local.resolve()) or not receipt.get('retrieved_at')
                or receipt.get('method') != 'catalog_url_bytes_sha256'):
            raise ValueError('image receipt identity/hash conflict')
        return {'state': 'completed', 'path': str(local), 'sha256': info['sha256'], 'receipt': str(receipt_path)}
    if row['local_jpg']:
        # Reuse actual pilot proofs, never the manifest's descriptive mapping_status alone.
        identity = {'case_naid': row['case_naid'], 'objectId': row['object_id'],
                    'objectFilename': row['original_filename'], 'objectUrl': row['original_url'], 'sha256': info['sha256']}
        proof = safe_path(root, f'derived/bluebook-pilot/source-verification/{api.digest(json.dumps(identity, sort_keys=True).encode())}.json')
        if proof.exists():
            value = json.loads(proof.read_bytes())
            if (value.get('identity') != identity or value.get('remote_sha256') != info['sha256']
                    or value.get('method') != 'catalog_url_bytes_sha256'):
                raise ValueError('cached pilot proof conflict')
            return {'state': 'completed', 'path': str(local), 'sha256': info['sha256'], 'receipt': str(proof)}
        return {'state': 'pending', 'reason': 'source_verification', 'path': str(local), 'sha256': info['sha256']}
    # Raw bytes without an acquisition receipt are never adopted as a verified source.
    raise ValueError('new image has no provenance receipt; review required')


def acquire_image(row, root, output, before_request):
    state = image_state(row, root, output)
    if state['state'] == 'completed':
        return state
    data = request_image(row['original_url'], before_request=before_request)
    info = validate_image(data, image_url(row['original_url']))
    if state.get('reason') == 'source_verification' and info['sha256'] != state['sha256']:
        raise ValueError('remote bytes differ from existing image; preserve original and review')
    destination, receipt_path = image_paths(row, output)
    local = Path(state['path'])
    receipt = {'version': VERSION, 'identity': image_identity(row), 'image': info, 'path': str(local.resolve()),
               'method': 'catalog_url_bytes_sha256', 'retrieved_at': datetime.now(UTC).isoformat()}
    # Receipt-first publication recovers a crash with metadata but no image safely.
    if receipt_path.exists():
        previous = json.loads(receipt_path.read_bytes())
        if {k:v for k,v in previous.items() if k != 'retrieved_at'} != {k:v for k,v in receipt.items() if k != 'retrieved_at'}:
            raise ValueError('prepared image receipt conflicts; preserve and review')
    else:
        api.immutable_write(receipt_path, api.encoded(receipt))
    if not row['local_jpg']:
        api.immutable_write(destination, data)
    return image_state(row, root, output)


def ocr_state(path, records_path=None):
    result = api.extract(path, records_path)
    state = {'ok': 'completed', 'missing_text': 'unavailable'}.get(result['status'], 'failed')
    return {'state': state, 'reason': result['status'], 'artifact_path': str(path),
            'sha256': api.sha_file(path), 'verification_status': 'unverified'}


def checkpoint(path, value):
    if 'operations' in value:
        value['case_states'] = {}
        for case in value['selected_cases']:
            states = {v['state'] for k,v in value['operations'].items() if k.startswith(case + '/')}
            value['case_states'][case] = next((s for s in ('failed','pending','unavailable') if s in states), 'completed')
    safe_path(path.parent, path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        stream.write(api.encoded(value)); stream.flush(); os.fsync(stream.fileno())
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


class Pacer:
    def __init__(self):
        self.last = None

    def wait(self):
        now = time.monotonic()
        if self.last is not None:
            time.sleep(max(0, self.last + 1 - now))
        self.last = time.monotonic()


def plan(rows, hashes, root, output, *, retry_failed=False, ocr_only=False, provenance_only=False):
    if ocr_only and provenance_only:
        raise ValueError('OCR-only and provenance-only scopes are mutually exclusive')
    items = {}
    for case in dict.fromkeys(r['case_naid'] for r in rows):
        group = [r for r in rows if r['case_naid'] == case]
        metadata = cached_api(root, 'records', case)
        deltas = metadata_check(metadata, group) if metadata else []
        if not ocr_only:
            items[f'{case}/metadata'] = {'state': 'completed' if metadata else 'pending',
                                        'artifact_path': str(metadata) if metadata else None, 'url_differences': deltas}
        for row in group:
            key = f'{case}/{row["object_id"]}'
            ocr = cached_api(root, 'extracted-text', case, row['object_id'])
            state = ocr_state(ocr, metadata) if ocr else {'state': 'pending', 'reason': 'not_acquired'}
            if provenance_only and state['state'] not in ('completed', 'unavailable'):
                raise ValueError('provenance-only requires validated cached OCR for every selected object')
            if not ocr_only and (not provenance_only or state['state'] == 'completed'):
                items[key + '/image'] = image_state(row, root, output)
            items[key + '/ocr'] = state
    value = {'version': VERSION, 'inputs_sha256': hashes, 'selected_cases': list(dict.fromkeys(r['case_naid'] for r in rows)),
             'objects': len(rows), 'operations': items}
    if ocr_only:
        value['request_scope'] = 'ocr_only'
    if provenance_only:
        value['request_scope'] = 'provenance_only'
    for key, state in items.items():
        failure_path = safe_path(output, f'failures/{key}.json')
        if state['state'] == 'pending' and failure_path.exists() and not retry_failed:
            failure = json.loads(failure_path.read_bytes())
            if failure.pop('operation', None) != key or failure.get('state') != 'failed':
                raise ValueError('failure checkpoint identity conflict')
            items[key] = failure
    ledger = ledger_path(value, output)
    if ledger.exists():
        prior = json.loads(ledger.read_bytes())
        if prior['inputs_sha256'] != hashes or prior['selected_cases'] != value['selected_cases']:
            raise ValueError('checkpoint input identity conflict')
        for key, state in prior['operations'].items():
            if state['state'] == 'failed' and items[key]['state'] == 'pending' and not retry_failed:
                items[key] = state
    return value


def ledger_path(value, output):
    identity = {'hashes': value['inputs_sha256'], 'cases': value['selected_cases']}
    if value.get('request_scope'):
        identity['request_scope'] = value['request_scope']
    name = api.digest(api.encoded(identity))
    return safe_path(output, f'batches/{name}.json')


def summary(value, verify_existing=False):
    ops = value['operations']
    images = [v for k,v in ops.items() if k.endswith('/image')]
    counts = Counter(v['state'] for v in ops.values())
    new = sum(v.get('reason') == 'image_acquisition' for v in images)
    verify = sum(v.get('reason') == 'source_verification' for v in images)
    ocr = sum(k.endswith('/ocr') and v['state'] == 'pending' for k,v in ops.items())
    meta = sum(k.endswith('/metadata') and v['state'] == 'pending' for k,v in ops.items())
    requests = 0 if counts['failed'] else new + ocr + meta + (verify if verify_existing else 0)
    return {'request_scope': value.get('request_scope', 'all'),
            'selected_cases': value['selected_cases'], 'expected_objects': value['objects'],
            'images_available': len(images)-new, 'images_requiring_acquisition': new,
            'ocr_responses_requiring_acquisition': ocr, 'metadata_responses_requiring_acquisition': meta,
            'images_requiring_source_verification': verify, 'estimated_requests': requests,
            'estimated_requests_with_verification': new+ocr+meta+verify, 'maximum_http_attempts': 3*requests,
            'operation_states': dict(sorted(counts.items())), 'blocked_on_failure': bool(counts['failed']), 'live_requests_made': 0}


def execute(rows, hashes, root, output, *, verify_existing=False, retry_failed=False, ocr_only=False, provenance_only=False):
    if ocr_only and verify_existing:
        raise ValueError('OCR-only execution cannot verify images')
    lock_path = safe_path(output, '.lock')
    output.mkdir(parents=True, exist_ok=True)
    with lock_path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        value = plan(rows, hashes, root, output, retry_failed=retry_failed, ocr_only=ocr_only, provenance_only=provenance_only)
        ledger = ledger_path(value, output)
        if any(s['state'] == 'failed' for s in value['operations'].values()):
            value['paused'] = 'failed operation requires review; use --retry-failed for requests without saved evidence'
            checkpoint(ledger, value)
            return value
        checkpoint(ledger, value)
        pacer = Pacer()
        for case in value['selected_cases']:
            group = [r for r in rows if r['case_naid'] == case]
            metadata = cached_api(root, 'records', case)
            actions = [(f'{case}/metadata', None)] + [(f'{case}/{r["object_id"]}/{kind}', r)
                       for r in group for kind in ('image', 'ocr')]
            if ocr_only:
                actions = [(key, row) for key, row in actions if key.endswith('/ocr')]
            if provenance_only:
                actions = [(key, row) for key, row in actions
                           if key in value['operations'] and not key.endswith('/ocr')]
            for key, row in actions:
                current = value['operations'][key]
                if current['state'] != 'pending' or (current.get('reason') == 'source_verification' and not verify_existing):
                    continue
                try:
                    if key.endswith('/metadata'):
                        fetched = api.fetch(root, 'records', case, request_options={'before_request': pacer.wait})
                        metadata = Path(fetched['artifact_path'])
                        state = {'state': 'completed', 'artifact_path': str(metadata),
                                 'url_differences': metadata_check(metadata, group)}
                    elif key.endswith('/image'):
                        state = acquire_image(row, root, output, pacer.wait)
                    else:
                        fetched = api.fetch(root, 'extracted-text', case, row['object_id'],
                                            request_options={'before_request': pacer.wait})
                        state = ocr_state(Path(fetched['artifact_path']), metadata)
                    value['operations'][key] = state
                    if state['state'] != 'failed':
                        safe_path(output, f'failures/{key}.json').unlink(missing_ok=True)
                    checkpoint(ledger, value)
                    if state['state'] == 'failed':
                        value['paused'] = 'schema/identity review required'
                        checkpoint(ledger, value)
                        return value
                except (ValueError, OSError, RuntimeError) as exc:
                    # Never serialize urllib bodies, URLs, credentials or arbitrary exception messages.
                    value['operations'][key] = {**current, 'state': 'failed', 'error_type': type(exc).__name__,
                        'retryable': getattr(exc, 'retryable', False), 'http_status': getattr(exc, 'http_status', None)}
                    value['paused'] = 'operation failed; review before --retry-failed'
                    checkpoint(safe_path(output, f'failures/{key}.json'),
                               {'operation': key, **value['operations'][key]})
                    checkpoint(ledger, value)
                    return value
            if not ocr_only and value['operations'][f'{case}/metadata']['state'] != 'completed':
                break
        return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case-manifest', type=Path, default=Path('docs/bluebook-sampling/bluebook-proposed-50.csv'))
    parser.add_argument('--object-manifest', type=Path, default=Path('docs/bluebook-sampling/bluebook-proposed-pages.csv'))
    parser.add_argument('--data-root', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--first-batch', action='store_true')
    group.add_argument('--cases', nargs='+')
    parser.add_argument('--execute', action='store_true', help='LIVE acquisition; omit for strictly read-only dry run')
    parser.add_argument('--verify-existing', action='store_true', help='allow additional bounded GETs to prove candidate images')
    parser.add_argument('--ocr-only', action='store_true', help='fetch only missing object OCR; never acquire metadata or images')
    parser.add_argument('--provenance-only', action='store_true',
                        help='metadata and text-bearing images only; requires cached OCR, never fetches OCR')
    parser.add_argument('--retry-failed', action='store_true', help='explicitly retry prior failed requests after review')
    args = parser.parse_args()
    if args.ocr_only and args.provenance_only:
        parser.error('--ocr-only cannot be combined with --provenance-only')
    if args.ocr_only and args.verify_existing:
        parser.error('--ocr-only cannot be combined with --verify-existing')
    root = args.data_root.absolute()
    output = args.output.absolute() if args.output else root / 'acquisition/bluebook-50'
    try:
        if not output.resolve().is_relative_to((root / 'acquisition').resolve()):
            raise ValueError('batch output must be under data-root/acquisition, separate from existing evidence')
        safe_path(output, '.lock')
        selected = list(FIRST_BATCH) if args.first_batch else [r['case_naid'] for r in read_csv(args.case_manifest)
                                                            if r['case_naid'] in args.cases]
        if args.cases and (len(args.cases) != len(set(args.cases)) or set(args.cases) != set(selected)):
            raise ValueError('unknown or duplicate requested case')
        rows, hashes = load_selection(args.case_manifest, args.object_manifest, root, selected)
        if args.execute:
            result = execute(rows, hashes, root, output, verify_existing=args.verify_existing,
                             retry_failed=args.retry_failed, ocr_only=args.ocr_only, provenance_only=args.provenance_only)
            print(json.dumps({'ledger': result, 'status': 'paused' if result.get('paused') else (
                'pending' if any(v['state'] == 'pending' for v in result['operations'].values()) else 'completed')}, indent=2))
            if result.get('paused'):
                raise SystemExit(1)
        else:
            value = plan(rows, hashes, root, output, retry_failed=args.retry_failed, ocr_only=args.ocr_only, provenance_only=args.provenance_only)
            print(json.dumps({'dry_run': True, 'inputs_sha256': hashes, **summary(value, args.verify_existing)}, indent=2))
    except (ValueError, OSError, KeyError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
