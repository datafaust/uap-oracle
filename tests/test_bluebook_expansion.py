import copy
import csv
import hashlib
import json
from pathlib import Path

import pymupdf
import pytest

from uap_oracle import bluebook_expansion as expansion
from uap_oracle import bluebook_index as indexer
from uap_oracle import nara_api as api


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(api.encoded(value))
    return path


def csv_file(path, rows):
    with path.open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


@pytest.fixture
def inputs(tmp_path):
    root = tmp_path / 'data'
    case = '28989289'
    objects = [{'objectId': obj, 'objectFilename': f'{i}.jpg',
                'objectUrl': f'https://catalog.archives.gov/medialive/{i}.jpg'}
               for i, obj in enumerate(('28989290', '28989299'), 1)]
    record = {'naId': int(case), 'title': 'Synthetic case', 'digitalObjects': objects}
    save(root / 'raw/nara/597821/catalog-export-597821-repaired.json', [record])
    metadata = api.fetch(root, 'records', case,
                         fixture=save(tmp_path / 'record.json', {'body': {'hits': {'hits': [{'_source': {'record': record}}]}}}))
    # Fixtures intentionally emulate already-acquired live receipts; no request runs.
    def live(path):
        receipt = path.with_suffix('.acquisition.json')
        value = json.loads(receipt.read_bytes())
        value.update(mode='live', http_status=200)
        save(receipt, value)
    metadata = Path(metadata['artifact_path'])
    live(metadata)
    rows, inventory = [], []
    for ordinal, obj in enumerate(objects, 1):
        raw = api.fetch(root, 'extracted-text', case, obj['objectId'], fixture=save(
            tmp_path / f'ocr{ordinal}.json', {'naId': int(case), 'page': 1, 'limit': 1, 'total': 1,
            'digitalObjects': [{'objectId': obj['objectId'], 'extractedText': 'Source text.' if ordinal == 1 else None}]}))
        raw = Path(raw['artifact_path'])
        live(raw)
        row = dict(case_naid=case, object_id=obj['objectId'], case_page_candidate=str(ordinal),
                   original_filename=obj['objectFilename'], original_url=obj['objectUrl'],
                   local_jpg='', jpg_sha256='')
        rows.append(row)
        if ordinal == 2:
            continue
        image_path = root / f'acquisition/bluebook-50/images/{case}/{obj["objectId"]}.jpg'
        image_path.parent.mkdir(parents=True)
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((72, 72), 'Synthetic source')
            image_path.write_bytes(pdf[0].get_pixmap().tobytes('jpeg'))
        info = expansion.acquisition.validate_image(image_path.read_bytes(), '.jpg')
        receipt = save(image_path.with_suffix('.acquisition.json'), {
            'identity': expansion.acquisition.image_identity(row), 'image': info,
            'path': str(image_path), 'method': 'catalog_url_bytes_sha256', 'retrieved_at': 'synthetic'})
        normalized = save(root / 'derived/original.json', api.extract(raw))
        target = dict(case_naid=case, object_id=obj['objectId'], catalog_ordinal='1',
                      original_filename=obj['objectFilename'], catalog_url=obj['objectUrl'], api_url=obj['objectUrl'],
                      verification_status='unverified', provenance='complete',
                      text_sha256=hashlib.sha256(b'Source text.').hexdigest(), text_characters='12', quality='needs_review')
        for field, path, hash_field in (
                ('metadata_response', metadata, 'metadata_sha256'), ('ocr_response', raw, 'ocr_sha256'),
                ('image_path', image_path, 'image_sha256'), ('image_receipt', receipt, 'image_receipt_sha256'),
                ('original_normalized_path', normalized, 'original_normalized_sha256')):
            target[field] = str(path.relative_to(root))
            target[hash_field] = api.sha_file(path)
        target['metadata_receipt_sha256'] = api.sha_file(metadata.with_suffix('.acquisition.json'))
        target['ocr_receipt_sha256'] = api.sha_file(raw.with_suffix('.acquisition.json'))
        inventory.append(target)
    return dict(data_root=root, inventory=csv_file(tmp_path / 'inventory.csv', inventory),
                case_manifest=csv_file(tmp_path / 'cases.csv', [dict(case_naid=case, digital_object_count='2')]),
                object_manifest=csv_file(tmp_path / 'objects.csv', rows),
                pilot_index=save(tmp_path / 'pilot.json', {'cases': []}))


def test_expansion_receipts_null_hold_and_exact_text(inputs, tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('preflight attempted side effect')
    monkeypatch.setattr(indexer, 'ingest', forbidden)
    monkeypatch.setattr(indexer, 'derived_pdf', forbidden)
    monkeypatch.setattr(expansion.acquisition, 'request_image', forbidden)
    result = expansion.build_expansion(**inputs)
    report = indexer.preflight_index(result, inputs['data_root'], tmp_path / 'output')
    assert report['counts'] == dict(eligible=1, skipped=1, blocked=0, already_indexed=0)
    page = report['eligible'][0]
    assert page['verification_status'] == 'unverified' and page['quality'] == 'needs_review'
    assert page['normalized_record']['records'][0]['text'] == 'Source text.'
    assert page['pdf_page_number'] == page['case_page_number'] == 1
    assert report['skipped'][0]['object_id'] == '28989299'
    assert report['skipped'][0]['raw']['acquisition']['object_id'] == '28989299'
    assert not (tmp_path / 'output').exists()
    assert expansion.build_expansion(**inputs) == result


@pytest.mark.parametrize('problem', ['receipt', 'overlap', 'omission', 'text', 'ordinal', 'path', 'metadata'])
def test_expansion_fail_closed(inputs, tmp_path, problem):
    rows = expansion.acquisition.read_csv(inputs['inventory'])
    if problem == 'receipt':
        path = inputs['data_root'] / rows[0]['image_receipt']
        value = json.loads(path.read_bytes())
        value['identity']['object_id'] = '999'
        save(path, value)
        rows[0]['image_receipt_sha256'] = api.sha_file(path)
    elif problem == 'overlap':
        save(inputs['pilot_index'], {'cases': [{'case_naid': '28989289', 'pages': [{'object_id': '28989290'}]}]})
    elif problem == 'omission':
        objects = expansion.acquisition.read_csv(inputs['object_manifest'])
        objects[1]['object_id'] = '123'
        csv_file(inputs['object_manifest'], objects)
    elif problem == 'text':
        rows[0]['text_sha256'] = 'bad'
    elif problem == 'ordinal':
        rows[0]['catalog_ordinal'] = '2'
    elif problem == 'path':
        rows[0]['image_path'] = '../escape.jpg'
    else:
        rows[0]['metadata_sha256'] = 'bad'
    csv_file(inputs['inventory'], rows)
    with pytest.raises((ValueError, OSError)):
        result = expansion.build_expansion(**inputs)
        indexer.validate_index(result, inputs['data_root'], tmp_path / 'output')
    assert not (tmp_path / 'output').exists()


def test_expansion_contract_rejects_hand_edited_mapping(inputs, tmp_path):
    result = expansion.build_expansion(**inputs)
    changed = copy.deepcopy(result)
    changed['held'] = []
    with pytest.raises(ValueError, match='contract'):
        indexer.validate_index(changed, inputs['data_root'], tmp_path / 'output')


def test_partial_contract_cannot_be_downgraded(inputs, tmp_path):
    result = expansion.build_expansion(**inputs)
    del result['version']
    with pytest.raises(ValueError, match='expansion contract'):
        indexer.validate_index(result, inputs['data_root'], tmp_path / 'output')


def test_cli_reports_blocked_objects_and_does_not_publish(inputs, tmp_path, monkeypatch, capsys):
    import sys
    # An invalid baseline must block even an otherwise-valid expansion; the
    # preparation index is published only after the pilot validation passes.
    destination = tmp_path / 'data/prepared.json'
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, 'argv', ['preflight', *[
        arg for key, value in inputs.items() for arg in ('--' + key.replace('_', '-'), str(value))],
        '--output', str(tmp_path / 'output'), '--prepare-index', str(destination)])
    with pytest.raises(SystemExit) as stopped:
        expansion.main()
    assert stopped.value.code == 1
    report = json.loads(capsys.readouterr().out)
    assert report['counts']['blocked'] == 1
    assert report['blocked'][0]['object_id'] == '28989290'
    assert not destination.exists()
