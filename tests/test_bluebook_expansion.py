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


@pytest.fixture
def explicit_inputs(inputs, tmp_path):
    """Two saved acquisitions: usable text and an explicit, fully sourced null hold."""
    root = inputs['data_root']
    selected = expansion.acquisition.read_csv(inputs['inventory'])
    first = selected[0]
    enriched_path = save(root / 'derived/enriched.json', api.extract(
        root / first['ocr_response'], root / first['metadata_response']))
    # Synthetic saved diagnostic, not a real OCR quality claim.
    score = save(root / 'derived/score.json', {
        'diagnostic_only': True, 'source': api.provenance(enriched_path),
        'results': [{'case_naid': first['case_naid'], 'object_id': first['object_id'],
                     'text_source': 'nara_extracted_ocr', 'classification': 'likely_usable',
                     'thresholds': api.DEFAULT_THRESHOLDS}]})
    first.update(extraction_path=str(enriched_path.relative_to(root)), extraction_sha256=api.sha_file(enriched_path),
                 score_path=str(score.relative_to(root)), score_sha256=api.sha_file(score), quality='likely_usable')
    second = dict(first, object_id='28989299', catalog_ordinal='2', original_filename='2.jpg',
                  catalog_url='https://catalog.archives.gov/medialive/2.jpg',
                  api_url='https://catalog.archives.gov/medialive/2.jpg', text_characters='', text_sha256='',
                  quality='unavailable', score_path='', score_sha256='', reason='null_text')
    raw = expansion.acquisition.cached_api(root, 'extracted-text', second['case_naid'], second['object_id'])
    image = root / 'acquisition/bluebook-50/images/28989289/28989299.jpg'
    image.write_bytes((root / first['image_path']).read_bytes())
    row = expansion.acquisition.read_csv(inputs['object_manifest'])[1]
    receipt = save(image.with_suffix('.acquisition.json'), {
        'identity': expansion.acquisition.image_identity(row),
        'image': expansion.acquisition.validate_image(image.read_bytes(), '.jpg'),
        'path': str(image), 'method': 'catalog_url_bytes_sha256', 'retrieved_at': 'synthetic'})
    original = save(root / 'derived/null-original.json', api.extract(raw))
    enriched = save(root / 'derived/null-enriched.json', api.extract(raw, root / first['metadata_response']))
    for field, path, hash_field in (
            ('ocr_response', raw, 'ocr_sha256'), ('image_path', image, 'image_sha256'),
            ('image_receipt', receipt, 'image_receipt_sha256'),
            ('original_normalized_path', original, 'original_normalized_sha256'),
            ('extraction_path', enriched, 'extraction_sha256')):
        second[field] = str(path.relative_to(root))
        second[hash_field] = api.sha_file(path)
    second['ocr_receipt_sha256'] = api.sha_file(raw.with_suffix('.acquisition.json'))
    csv_file(inputs['inventory'], selected)
    return {**inputs, 'held_inventory': csv_file(tmp_path / 'holds.csv', [second])}


def test_explicit_null_hold_contract_and_unrenumbered_page(explicit_inputs, tmp_path, monkeypatch):
    def forbidden(*a, **k):
        raise AssertionError('preflight attempted processing')
    monkeypatch.setattr(api, 'assess', forbidden)
    monkeypatch.setattr(indexer, 'ingest', forbidden)
    monkeypatch.setattr(indexer, 'derived_pdf', forbidden)
    result = expansion.build_expansion(**explicit_inputs)
    report = indexer.preflight_index(result, explicit_inputs['data_root'], tmp_path / 'output')
    assert report['counts'] == dict(eligible=1, skipped=1, blocked=0, already_indexed=0)
    assert report['skipped'][0]['case_page_number'] == 2
    assert report['skipped'][0]['reason'] == 'null_text'
    assert result['contract']['inputs']['held_inventory']['sha256'] == api.sha_file(explicit_inputs['held_inventory'])
    changed = copy.deepcopy(result)
    changed['held'] = []
    with pytest.raises(ValueError, match='contract'):
        indexer.validate_index(changed, explicit_inputs['data_root'], tmp_path / 'output')


@pytest.mark.parametrize('problem', ['missing_hold', 'overlap', 'reason', 'score_hash', 'classification',
                                     'score_identity', 'thresholds', 'enriched_text', 'hold_outside_selection'])
def test_explicit_holds_fail_closed(explicit_inputs, tmp_path, problem):
    rows = expansion.acquisition.read_csv(explicit_inputs['inventory'])
    holds = expansion.acquisition.read_csv(explicit_inputs['held_inventory'])
    if problem == 'missing_hold':
        holds = []
    elif problem == 'overlap':
        holds = [dict(rows[0], reason='needs_review')]
    elif problem == 'reason':
        holds[0]['reason'] = 'needs_review'
    elif problem == 'score_hash':
        rows[0]['score_sha256'] = 'bad'
    elif problem == 'classification':
        rows[0]['quality'] = 'needs_review'
    elif problem in ('score_identity', 'thresholds'):
        path = explicit_inputs['data_root'] / rows[0]['score_path']
        score = json.loads(path.read_bytes())
        if problem == 'score_identity':
            score['results'][0]['object_id'] = '999'
        else:
            score['results'][0]['thresholds'] = {'min_characters': 1}
        save(path, score)
        rows[0]['score_sha256'] = api.sha_file(path)
    elif problem == 'enriched_text':
        path = explicit_inputs['data_root'] / rows[0]['extraction_path']
        enriched = json.loads(path.read_bytes())
        enriched['records'][0]['text'] = 'Altered'
        save(path, enriched)
        rows[0]['extraction_sha256'] = api.sha_file(path)
    else:
        holds[0]['object_id'] = '999'
    csv_file(explicit_inputs['inventory'], rows)
    if holds:
        csv_file(explicit_inputs['held_inventory'], holds)
    else:
        explicit_inputs['held_inventory'].write_text('case_naid,object_id\n')
    with pytest.raises(ValueError):
        result = expansion.build_expansion(**explicit_inputs)
        indexer.validate_index(result, explicit_inputs['data_root'], tmp_path / 'output')
    assert not (tmp_path / 'output').exists()


def test_review_hold_keeps_selected_catalog_ordinal(explicit_inputs, tmp_path):
    root = explicit_inputs['data_root']
    first = expansion.acquisition.read_csv(explicit_inputs['inventory'])[0]
    second = expansion.acquisition.read_csv(explicit_inputs['held_inventory'])[0]
    # Change only synthetic fixtures to exercise a review exclusion before an eligible page.
    raw = root / second['ocr_response']
    payload = json.loads(raw.read_bytes())
    payload['digitalObjects'][0]['extractedText'] = 'Second source text.'
    save(raw, payload)
    receipt = raw.with_suffix('.acquisition.json')
    value = json.loads(receipt.read_bytes())
    value['content_sha256'] = api.sha_file(raw)
    save(receipt, value)
    second.update(quality='likely_usable', reason='', text_characters='19',
                  text_sha256=api.digest(b'Second source text.'),
                  ocr_sha256=api.sha_file(raw), ocr_receipt_sha256=api.sha_file(receipt))
    for field, hash_field, result in (
            ('original_normalized_path', 'original_normalized_sha256', api.extract(raw)),
            ('extraction_path', 'extraction_sha256', api.extract(raw, root / second['metadata_response']))):
        path = save(root / second[field], result)
        second[hash_field] = api.sha_file(path)
    score = save(root / 'derived/second-score.json', {
        'diagnostic_only': True, 'source': api.provenance(root / second['extraction_path']),
        'results': [{'case_naid': second['case_naid'], 'object_id': second['object_id'],
                     'text_source': 'nara_extracted_ocr', 'classification': 'likely_usable',
                     'thresholds': api.DEFAULT_THRESHOLDS}]})
    second.update(score_path=str(score.relative_to(root)), score_sha256=api.sha_file(score))
    first.update(quality='needs_review', reason='needs_review')
    path = root / first['score_path']
    score = json.loads(path.read_bytes())
    score['results'][0]['classification'] = 'needs_review'
    save(path, score)
    first['score_sha256'] = api.sha_file(path)
    csv_file(explicit_inputs['inventory'], [second])
    csv_file(explicit_inputs['held_inventory'], [first])
    result = expansion.build_expansion(**explicit_inputs)
    report = indexer.preflight_index(result, root, tmp_path / 'output')
    assert report['counts'] == dict(eligible=1, skipped=1, blocked=0, already_indexed=0)
    assert report['eligible'][0]['case_page_number'] == 2
    assert report['eligible'][0]['pdf_page_number'] == 1
    assert report['skipped'][0]['reason'] == 'needs_review'
    # An explicit hold cannot be changed to likely_usable by editing the CSV alone.
    first['quality'] = 'likely_usable'
    csv_file(explicit_inputs['held_inventory'], [first])
    with pytest.raises(ValueError, match='classification'):
        expansion.build_expansion(**explicit_inputs)
