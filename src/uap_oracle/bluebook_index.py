"""Validate and index hash-bound NARA OCR mappings through the existing pipeline."""
import hashlib
import json
from pathlib import Path

from .bluebook_pilot import derived_pdf, sha_file
from .ingest import PreparedPdfInput, ingest
from .nara_api import extract

COLLECTION = "nara-597821-ocr-pilot"
VERSION = "nara-ocr-pilot-v1"


def checked_json(path, expected):
    path = Path(path)
    if sha_file(path) != expected:
        raise ValueError(f"hash mismatch: {path}")
    return json.loads(path.read_bytes())


def prepare_page(entry, case, manifest, raw_root, output, *, dry_run=False):
    """Fail closed on broken provenance; never derive page order from API order."""
    case_id, object_id = str(case['case_naid']), str(entry['object_id'])
    sources = manifest['identity']['case']['pages']
    matches = [p for p in sources if str(p['nara_object']['objectId']) == object_id]
    if len(matches) != 1:
        raise ValueError('missing/ambiguous manifest object')
    source = matches[0]
    number = entry['local_pdf_page_number']
    if (source['case_naid'] != case_id or source['pdf_page_number'] != number
            or source['mapping_status'] != 'verified_catalog_url_sha256'
            or source['sha256'] != entry['original_jpg_sha256']):
        raise ValueError('case/page/JPG mapping mismatch')
    jpg = (raw_root / source['local_path']).resolve()
    if not jpg.is_relative_to(raw_root.resolve()) or sha_file(jpg) != source['sha256']:
        raise ValueError('unsafe JPG path or JPG hash mismatch')
    # Reuse only the existing URL/bytes proof; this never performs network I/O.
    proof = next((p for p in manifest['source_verification']
                  if p['identity']['objectId'] == source['nara_object']['objectId']), None)
    expected_identity = {'case_naid': case_id, **{k: source['nara_object'][k]
                         for k in ('objectId', 'objectFilename', 'objectUrl')}, 'sha256': source['sha256']}
    if (not proof or proof['identity'] != expected_identity
            or proof['remote_sha256'] != source['sha256']
            or proof['method'] != 'catalog_url_bytes_sha256'):
        raise ValueError('missing/mismatched original JPG source proof')
    original = checked_json(entry['extraction_path'], entry['extraction_sha256'])
    normalized = entry.get('normalized_record', original)
    if 'normalized_record' in entry:
        if (extract(Path(original['sources'][0]['artifact_path'])) != original
                or normalized_digest(normalized) != entry['normalized_sha256']):
            raise ValueError('original/enriched normalized OCR mismatch')
    if normalized.get('status') != 'ok' or len(normalized.get('records', [])) != 1:
        raise ValueError('expected one successful normalized OCR record')
    row = normalized['records'][0]
    if (str(row['case_naid']) != case_id or str(row['object_id']) != object_id
            or row.get('verification_status') != 'unverified' or row['status'] != 'ok'
            or row['text_source'] != 'nara_extracted_ocr' or not row['text'].strip()
            or row['original_jpg_filename'] != source['nara_object']['objectFilename']):
        raise ValueError('normalized identity/status/filename mismatch or empty text')
    for origin in normalized['sources']:
        checked_json(origin['artifact_path'], origin['content_sha256'])
    raw = normalized['sources'][0]
    if raw != entry['raw']:
        raise ValueError('acquisition provenance mismatch')
    # Reuse the acquisition adapter to bind the exact OCR text to the raw response.
    rebuilt = extract(Path(raw['artifact_path']), Path(normalized['sources'][1]['artifact_path']))
    if rebuilt != normalized:
        raise ValueError('normalized OCR differs from source acquisition')
    if hashlib.sha256(row['text'].encode()).hexdigest() != entry['text_sha256']:
        raise ValueError('text hash mismatch')
    provenance = {**source, 'pdf_page_number': 1, 'case_page_number': number,
                  'object_id': object_id, 'verification_status': 'unverified',
                  'normalized_path': entry['extraction_path'],
                  'normalized_sha256': entry['extraction_sha256'],
                  'text_sha256': entry['text_sha256'], 'sources': normalized['sources'],
                  'api_jpg_url': row['original_jpg_url']}
    if 'normalized_record' in entry:
        provenance.update(normalized_record=normalized,
                          enriched_normalized_sha256=entry['normalized_sha256'],
                          quality=entry['quality'])
    if 'acquisition_receipt' in source:
        checked_json(source['acquisition_receipt'], source['acquisition_receipt_sha256'])
    if dry_run:
        return provenance
    # Source bytes/URL are verified only for the older manifest URL. Keep the
    # newer API URL distinct; no image download or equivalence claim is made.
    version = VERSION + ':' + hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
    output.mkdir(parents=True, exist_ok=True)
    pdf = output / f"{case_id}-{object_id}-{source['sha256']}.pdf"
    data = derived_pdf(raw_root, [source])
    if not pdf.exists():
        pdf.write_bytes(data)
    elif pdf.read_bytes() != data:
        raise ValueError(f'derived PDF differs: {pdf}')
    return PreparedPdfInput(
        name=f'{case_id}/{object_id}.derived.pdf', size=len(data), path=pdf,
        pages=[{'page_number': 1, 'text': row['text'], 'extraction_method': 'nara_api_ocr',
                'extraction_version': version, 'extraction_status': 'unverified',
                'quality_metadata': provenance}],
        title=row['title'], metadata={'case_naid': case_id, **provenance},
        asset_metadata={'source_pages': [provenance], 'verification_status': 'unverified'},
        extraction_version=version)


def normalized_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def validate_index(index, raw_root, output):
    """Validate the entire input before any derived-file or ingestion writes."""
    if index.get('version') == 'bluebook-qwen-v1':
        from .bluebook_qwen import validate_index as validate_qwen
        return [r['provenance'] for r in validate_qwen(index)]
    if (output.resolve().is_relative_to(raw_root.resolve())
            or raw_root.resolve().is_relative_to(output.resolve())):
        raise ValueError('output and original input trees must be separate')
    expansion = index.get('version') == 'bluebook-expansion-v1'
    if not expansion and (index.get('held') or any(
            c.get('manifest') or any('normalized_record' in p for p in c['pages']) for c in index['cases'])):
        raise ValueError('inline/partial mappings require an expansion contract')
    if expansion:
        from .bluebook_expansion import build_expansion
        contract = index['contract']
        for item in contract['inputs'].values():
            if sha_file(Path(item['path'])) != item['sha256']:
                raise ValueError('expansion contract input hash mismatch')
        rebuilt = build_expansion(Path(contract['data_root']), **{
            key: Path(value['path']) for key, value in contract['inputs'].items()})
        if rebuilt != index:
            raise ValueError('expansion differs from validated acquisition contract')
    identities, validated = set(), []
    for case in index['cases']:
        manifest = case.get('manifest') or checked_json(case['manifest_path'], case['manifest_sha256'])
        if manifest['identity']['case']['issues']:
            raise ValueError('unresolved source manifest issues')
        source_ids = [str(p['nara_object']['objectId']) for p in manifest['identity']['case']['pages']]
        page_ids = [str(p['object_id']) for p in case['pages']]
        if len(source_ids) != len(set(source_ids)) or set(source_ids) != set(page_ids):
            raise ValueError('incomplete/ambiguous case page set')
        for entry in case['pages']:
            identity = (str(case['case_naid']), str(entry['object_id']))
            if identity in identities:
                raise ValueError('duplicate case/object identity')
            identities.add(identity)
            validated.append(prepare_page(entry, case, manifest, raw_root, output, dry_run=True))
    if not identities:
        raise ValueError('empty index')
    return validated


def preflight_index(index, raw_root, output, *, already_indexed=()):
    protected = set(already_indexed)
    rows = validate_index(index, raw_root, output)
    result = {key: [] for key in ('eligible', 'skipped', 'blocked', 'already_indexed')}
    for row in rows:
        key = 'already_indexed' if (row['case_naid'], row['object_id']) in protected else 'eligible'
        result[key].append(row)
    result['skipped'] = index.get('held', [])
    result['counts'] = {key: len(value) for key, value in result.items()}
    return result


def prepare(index_path, raw_root, output):
    index = json.loads(index_path.read_bytes())
    if index.get('version') == 'bluebook-qwen-v1':
        from .bluebook_qwen import validate_index as validate_qwen, prepare_page as prepare_qwen
        return [prepare_qwen(row, output) for row in validate_qwen(index)]
    validate_index(index, raw_root, output)
    return [prepare_page(entry, case,
                        case.get('manifest') or checked_json(case['manifest_path'], case['manifest_sha256']),
                        raw_root, output)
            for case in index['cases'] for entry in case['pages']]


def index_pilot(index_path, raw_root, output):
    if json.loads(index_path.read_bytes()).get('version') == 'bluebook-qwen-v1':
        from .bluebook_qwen import index_qwen
        return index_qwen(index_path, raw_root, output)
    files = prepare(index_path, raw_root, output)
    collection = {'collection_id': COLLECTION, 'source_system': 'NARA', 'naid': None,
                  'title': 'Project Blue Book: unverified NARA API OCR retrieval pilot',
                  'catalog_url': 'https://catalog.archives.gov/id/597821',
                  'raw_metadata': {'series_naid': '597821', 'pilot': True}}
    return ingest(collection, files, source_description=str(index_path),
                  stop_on_failure=True,
                  input_hashes={'index_sha256': sha_file(index_path), 'adapter_version': VERSION,
                                'transcription_status': 'unverified'})
