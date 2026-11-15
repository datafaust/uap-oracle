"""Index the explicit, hash-bound NARA OCR pilot through the existing pipeline."""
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


def prepare_page(entry, case, manifest, raw_root, output):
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
    normalized = checked_json(entry['extraction_path'], entry['extraction_sha256'])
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


def prepare(index_path, raw_root, output):
    if (output.resolve().is_relative_to(raw_root.resolve())
            or raw_root.resolve().is_relative_to(output.resolve())):
        raise ValueError('output and original input trees must be separate')
    index = json.loads(index_path.read_bytes())
    files, identities = [], set()
    for case in index['cases']:
        manifest = checked_json(case['manifest_path'], case['manifest_sha256'])
        if manifest['identity']['case']['issues']:
            raise ValueError('unresolved source manifest issues')
        if len(case['pages']) != len(manifest['identity']['case']['pages']):
            raise ValueError('incomplete case page set')
        for entry in case['pages']:
            identity = (str(case['case_naid']), str(entry['object_id']))
            if identity in identities:
                raise ValueError('duplicate case/object identity')
            identities.add(identity)
            files.append(prepare_page(entry, case, manifest, raw_root, output))
    if len(files) != 45 or len({c for c, _ in identities}) != 5:
        raise ValueError('pilot requires exactly 45 unique pages across five cases')
    return files


def index_pilot(index_path, raw_root, output):
    files = prepare(index_path, raw_root, output)
    collection = {'collection_id': COLLECTION, 'source_system': 'NARA', 'naid': None,
                  'title': 'Project Blue Book: unverified NARA API OCR retrieval pilot',
                  'catalog_url': 'https://catalog.archives.gov/id/597821',
                  'raw_metadata': {'series_naid': '597821', 'pilot': True}}
    return ingest(collection, files, source_description=str(index_path),
                  input_hashes={'index_sha256': sha_file(index_path), 'adapter_version': VERSION,
                                'transcription_status': 'unverified'})
