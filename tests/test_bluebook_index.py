import copy
import hashlib
import json
import os
import shutil
import uuid
from dataclasses import replace
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

from uap_oracle import bluebook_index as pilot
from uap_oracle.bluebook_pilot import sha_file
from uap_oracle.nara_api import extract


def save(path, value):
    path.write_text(json.dumps(value))
    return path


@pytest.fixture
def source(tmp_path):
    root = tmp_path / 'raw'
    root.mkdir()
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 72), 'Synthetic archival image')
        (root / 'page.jpg').write_bytes(page.get_pixmap().tobytes('jpeg'))
    obj = {'objectId': '11', 'objectFilename': '0500.jpg',
           'objectUrl': 'https://catalog.archives.gov/synthetic.jpg'}
    records = save(tmp_path / 'records.json', {'body': {'hits': {'hits': [
        {'_source': {'record': {'naId': 10, 'title': 'Synthetic case', 'digitalObjects': [obj]}}}]}}})
    raw = save(tmp_path / 'raw.json', {'naId': 10, 'page': 1, 'limit': 1, 'total': 1,
                                     'digitalObjects': [{'objectId': '11', 'extractedText':
                                      'The witness reported a bright light above the runway.'}]})
    save(raw.with_suffix('.acquisition.json'), {
        'case_naid': '10', 'object_id': '11', 'endpoint': 'extractedText/10',
        'parameters': {'objectId': '11'}, 'content_sha256': sha_file(raw)})
    normalized = save(tmp_path / 'normalized.json', extract(raw, records))
    payload = json.loads(normalized.read_text())
    image = {'case_naid': '10', 'pdf_page_number': 3, 'local_path': 'page.jpg',
             'nara_object': obj, 'mapping_status': 'verified_catalog_url_sha256',
             'sha256': sha_file(root / 'page.jpg'), 'width': 1190, 'height': 1684}
    manifest = {'identity': {'case': {'pages': [image]}}, 'source_verification': [{
        'identity': {'case_naid': '10', **obj, 'sha256': image['sha256']},
        'method': 'catalog_url_bytes_sha256', 'remote_sha256': image['sha256']}]}
    entry = {'object_id': '11', 'local_pdf_page_number': 3,
             'original_jpg_sha256': image['sha256'], 'extraction_path': str(normalized),
             'extraction_sha256': sha_file(normalized), 'raw': payload['sources'][0],
             'text_sha256': hashlib.sha256(payload['records'][0]['text'].encode()).hexdigest()}
    return entry, {'case_naid': '10'}, manifest, root, tmp_path / 'output'


def test_adapter_preserves_exact_text_and_source_page(source):
    entry, case, manifest, root, output = source
    before = sha_file(root / 'page.jpg')
    item = pilot.prepare_page(*source)
    assert item.pages[0]['text'] == json.loads(Path(entry['extraction_path']).read_text())['records'][0]['text']
    assert item.pages[0]['extraction_status'] == 'unverified'
    provenance = item.asset_metadata['source_pages'][0]
    assert (provenance['pdf_page_number'], provenance['case_page_number']) == (1, 3)
    assert provenance['object_id'] == '11'
    assert provenance['sources'] == json.loads(Path(entry['extraction_path']).read_text())['sources']
    with pymupdf.open(item.path) as pdf:
        assert len(pdf) == 1
        assert pdf.extract_image(pdf[0].get_images()[0][0])['image'] == (root / 'page.jpg').read_bytes()
    assert sha_file(root / 'page.jpg') == before
    assert pilot.prepare_page(*source) == item


def test_new_transcription_revision_changes_processing_identity(source):
    entry, _, _, _, _ = source
    original = pilot.prepare_page(*source)
    normalized = json.loads(Path(entry['extraction_path']).read_text())
    raw = Path(normalized['sources'][0]['artifact_path'])
    value = json.loads(raw.read_text())
    value['digitalObjects'][0]['extractedText'] += ' Additional synthetic source text.'
    save(raw, value)
    sidecar = raw.with_suffix('.acquisition.json')
    acquisition = json.loads(sidecar.read_text())
    acquisition['content_sha256'] = sha_file(raw)
    save(sidecar, acquisition)
    revised = extract(raw, Path(normalized['sources'][1]['artifact_path']))
    save(Path(entry['extraction_path']), revised)
    entry.update(extraction_sha256=sha_file(Path(entry['extraction_path'])),
                 raw=revised['sources'][0],
                 text_sha256=hashlib.sha256(revised['records'][0]['text'].encode()).hexdigest())
    changed = pilot.prepare_page(*source)
    assert changed.name == original.name and changed.read() == original.read()
    assert changed.extraction_version != original.extraction_version
    assert changed.pages[0]['text'] != original.pages[0]['text']


@pytest.mark.parametrize('problem', ['mapping', 'jpg', 'normalized', 'raw', 'proof', 'status', 'text'])
def test_rejects_broken_provenance(source, problem):
    entry, _, manifest, root, _ = source
    if problem == 'mapping':
        entry['local_pdf_page_number'] = 2
    elif problem == 'jpg':
        (root / 'page.jpg').write_bytes(b'tampered')
    elif problem == 'normalized':
        entry['extraction_sha256'] = 'bad'
    elif problem == 'raw':
        p = json.loads(Path(entry['extraction_path']).read_text())['sources'][0]['artifact_path']
        Path(p).write_text('{}')
    elif problem == 'proof':
        manifest['source_verification'] = []
    else:
        path = entry['extraction_path']
        value = json.loads(Path(path).read_text())
        if problem == 'status':
            value['records'][0]['verification_status'] = 'verified'
        else:
            value['records'][0]['text'] = 'Invented replacement text'
        save(Path(path), value)
        entry['extraction_sha256'] = sha_file(Path(path))
    with pytest.raises(ValueError):
        pilot.prepare_page(*source)


@pytest.mark.skipif(os.getenv('UAP_TEST_DB') != '1', reason='requires isolated local pgvector')
def test_prepared_ingestion_repeat_change_repair_and_http_provenance(source):
    from uap_oracle import api
    from uap_oracle.db import connect
    from uap_oracle.ingest import ingest
    from uap_oracle.settings import ASSET_DIR

    item = pilot.prepare_page(*source)
    collection_id = 'test-' + uuid.uuid4().hex
    collection = {'collection_id': collection_id, 'source_system': 'TEST',
                  'title': 'Synthetic OCR pilot', 'raw_metadata': {}}
    try:
        assert ingest(collection, [item], source_description='fixture')['processed'] == 1
        with connect() as conn:
            doc = conn.execute('SELECT document_id FROM documents WHERE collection_id=%s', (collection_id,)).fetchone()[0]
            before = conn.execute('SELECT chunk_id,text FROM chunks WHERE document_id=%s', (doc,)).fetchall()
        assert ingest(collection, [item], source_description='fixture')['skipped'] == 1
        with TestClient(api.app) as client:
            response = client.get('/api/search', params={'q': 'bright light above runway', 'collection_id': collection_id})
            assert response.status_code == 200
            result = response.json()['results'][0]
            assert not result['extraction_ok']
            p = result['source_pages'][0]
            assert (p['case_naid'], p['object_id'], p['case_page_number'], p['verification_status']) == ('10', '11', 3, 'unverified')
            assert result['source']['document_url'] is None
            asset = client.get(result['source']['asset_url'])
            assert asset.status_code == 200 and asset.content == item.read()
        # A newly supplied transcription revision changes the processing identity
        # even when original image/PDF bytes remain identical.
        pages = copy.deepcopy(item.pages)
        pages[0]['text'] = 'Revised synthetic transcription about an aircraft above an airport.'
        changed = replace(item, pages=pages, extraction_version=item.extraction_version + '-revision')
        assert ingest(collection, [changed], source_description='fixture')['processed'] == 1
        with connect() as conn:
            assert conn.execute('SELECT count(*) FROM documents WHERE collection_id=%s', (collection_id,)).fetchone()[0] == 1
            after = conn.execute('SELECT chunk_id,text FROM chunks WHERE document_id=%s', (doc,)).fetchall()
            assert len(after) == len(before) == 1 and after[0][1] == pages[0]['text']
            conn.execute('DELETE FROM chunk_embeddings WHERE chunk_id=%s', (after[0][0],))
        assert ingest(collection, [changed], source_description='fixture')['processed'] == 1
        assert ingest(collection, [changed], source_description='fixture')['skipped'] == 1
    finally:
        with connect() as conn:
            conn.execute('DELETE FROM documents WHERE collection_id=%s', (collection_id,))
            conn.execute('DELETE FROM processing_events WHERE run_id IN (SELECT run_id FROM processing_runs WHERE collection_id=%s)', (collection_id,))
            conn.execute('DELETE FROM processing_runs WHERE collection_id=%s', (collection_id,))
            conn.execute('DELETE FROM collections WHERE collection_id=%s', (collection_id,))
        shutil.rmtree(ASSET_DIR / collection_id, ignore_errors=True)


def fixture_index(source, tmp_path):
    entry, case, manifest, _, _ = source
    manifest['identity']['case']['issues'] = []
    path = save(tmp_path / 'manifest.json', manifest)
    return {'cases': [{**case, 'manifest_path': str(path), 'manifest_sha256': sha_file(path), 'pages': [entry]}]}


def test_preflight_one_page_no_writes_or_models(source, tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('side effect during preflight')
    monkeypatch.setattr(pilot, 'derived_pdf', forbidden)
    monkeypatch.setattr(pilot, 'ingest', forbidden)
    index = fixture_index(source, tmp_path)
    before = sorted(tmp_path.rglob('*'))
    report = pilot.preflight_index(index, source[3], source[4])
    assert report['counts'] == dict(eligible=1, skipped=0, blocked=0, already_indexed=0)
    assert report['eligible'][0]['case_page_number'] == 3
    assert not source[4].exists() and sorted(tmp_path.rglob('*')) == before
    report = pilot.preflight_index(index, source[3], source[4], already_indexed={('10', '11')})
    assert report['counts']['already_indexed'] == 1 and not report['eligible']


@pytest.mark.parametrize('problem', ['duplicate', 'incomplete', 'proof'])
def test_validate_entire_batch_before_output(source, tmp_path, problem):
    index = fixture_index(source, tmp_path)
    if problem == 'duplicate':
        index['cases'].append(copy.deepcopy(index['cases'][0]))
    elif problem == 'incomplete':
        index['cases'][0]['pages'] = []
    else:
        index['cases'][0]['pages'][0]['text_sha256'] = 'bad'
    path = save(tmp_path / 'index.json', index)
    with pytest.raises(ValueError):
        pilot.prepare(path, source[3], source[4])
    assert not source[4].exists()
