import io
import json
from pathlib import Path

import pymupdf
import pytest

from uap_oracle import bluebook_pilot as pilot


@pytest.fixture
def sample(tmp_path):
    root = tmp_path / 'raw'
    records = []
    for c in range(1, 6):
        folder = root / 'samples' / str(c)
        folder.mkdir(parents=True)
        objects = []
        # Catalog order deliberately differs from filename and object-ID order.
        for n, filename in enumerate(('9000.jpg', '0001.jpg'), 1):
            with pymupdf.open() as pdf:
                page = pdf.new_page(width=120 + n, height=160)
                page.insert_text((10, 30), f'CASE {c} PAGE {n}')
                (folder / f'page-{n:03d}.jpg').write_bytes(page.get_pixmap().tobytes('jpeg'))
            objects.append({'objectId': str(300-n), 'objectFilename': filename,
                            'objectUrl': f'https://catalog.archives.gov/{c}/{n}'})
        record = {'naId': c, 'title': f'case {c}', 'digitalObjects': objects}
        records.append(record)
        if c != 1:
            (folder / 'metadata.json').write_text(json.dumps(record))
    (root / 'catalog-export-597821-repaired.json').write_text(json.dumps(records))
    selection = {'series_naid': '597821', 'cases': [
        {'case_naid': str(c), 'reason': 'fixture'} for c in range(1, 6)]}
    return root, tmp_path / 'derived', selection


def test_inventory_catalog_fallback_and_source_order(sample):
    root, _, _ = sample
    inv = pilot.inventory(root)
    case = inv['cases'][0]
    assert (inv['case_count'], inv['page_count']) == (5, 10)
    assert case['metadata_source'] == 'repaired_catalog_fallback'
    assert not case['issues']
    assert [p['nara_object']['objectFilename'] for p in case['pages']] == ['9000.jpg', '0001.jpg']
    assert [p['pdf_page_number'] for p in case['pages']] == [1, 2]
    assert all(p['mapping_status'] == 'ordinal_candidate_unverified' for p in case['pages'])


def test_pdf_order_original_bytes_and_determinism(sample):
    root, _, _ = sample
    pages = pilot.inventory(root)['cases'][0]['pages']
    before = {p: pilot.sha_file(p) for p in root.rglob('*.jpg')}
    data = pilot.derived_pdf(root, pages)
    assert pilot.derived_pdf(root, pages) == data
    with pymupdf.open(stream=data, filetype='pdf') as pdf:
        assert pdf.page_count == 2
        assert 'DERIVED' in pdf.metadata['title']
        for i, page in enumerate(pdf):
            image = pdf.extract_image(page.get_images()[0][0])['image']
            assert image == (root / pages[i]['local_path']).read_bytes()
            assert not page.get_text()
    assert before == {p: pilot.sha_file(p) for p in before}


def test_proof_rejects_positional_guess_and_hash_mismatch(sample, monkeypatch):
    root, output, _ = sample
    page = pilot.inventory(root)['cases'][0]['pages'][0]
    with pytest.raises(ValueError, match='no URL/hash proof'):
        pilot.verify_page(root, page, output, False)
    monkeypatch.setattr(pilot, 'urlopen', lambda *a, **kw: io.BytesIO(b'wrong image'))
    with pytest.raises(ValueError, match='source URL bytes differ'):
        pilot.verify_page(root, page, output, True)
    data = (root / page['local_path']).read_bytes()
    monkeypatch.setattr(pilot, 'urlopen', lambda *a, **kw: io.BytesIO(data))
    proof = pilot.verify_page(root, page, output, True)
    assert proof == pilot.verify_page(root, page, output, False)
    page['nara_object']['objectUrl'] += '-changed'
    with pytest.raises(ValueError, match='no URL/hash proof'):
        pilot.verify_page(root, page, output, False)


@pytest.mark.parametrize('problem', ['missing_page', 'metadata_difference', 'duplicate_object'])
def test_inconsistencies_reported_and_block_processing(sample, problem):
    root, output, selection = sample
    if problem == 'missing_page':
        (root / 'samples/1/page-002.jpg').unlink()
    else:
        path = root / ('samples/2/metadata.json' if problem == 'metadata_difference'
                       else 'catalog-export-597821-repaired.json')
        raw = json.loads(path.read_text())
        if problem == 'metadata_difference':
            raw['digitalObjects'].reverse()
            selection['cases'].reverse()  # inconsistent case must be attempted first
            selection['cases'][0], selection['cases'][3] = selection['cases'][3], selection['cases'][0]
        else:
            raw[0]['digitalObjects'][1]['objectId'] = raw[0]['digitalObjects'][0]['objectId']
        path.write_text(json.dumps(raw))
    inv = pilot.inventory(root)
    assert any(c['issues'] for c in inv['cases'])
    # Validate inventory regardless of whether Tesseract is installed.
    bad = next(c for c in inv['cases'] if c['issues'])
    selection['cases'].sort(key=lambda c: c['case_naid'] != bad['case_naid'])
    with pytest.raises(ValueError, match='see inventory.json'):
        pilot.run(root, output, selection)
    assert (output / 'inventory.json').exists()
    assert not list(output.rglob('*.pdf'))


def test_repeatability_and_tampered_output_recovery(sample, monkeypatch):
    root, output, selection = sample
    calls = []

    def remote(url, **kw):
        c, n = url.rsplit('/', 2)[-2:]
        return io.BytesIO((root / 'samples' / c / f'page-{int(n):03d}.jpg').read_bytes())

    def extract(data):
        calls.append(data)
        return [{'page_number': n, 'text': f'page {n}', 'extraction_method': 'ocr',
                 'extraction_version': 'fixture', 'extraction_status': 'ok', 'quality_metadata': {}}
                for n in (1, 2)]

    monkeypatch.setattr(pilot, 'urlopen', remote)
    monkeypatch.setattr(pilot, 'extract_pages', extract)
    first = pilot.run(root, output, selection, online=True)
    before = {p: (pilot.sha_file(p), p.stat().st_mtime_ns) for p in output.rglob('*')
              if p.is_file() and p.name not in ('inventory.json', 'summary.json')}
    assert first == pilot.run(root, output, selection)
    assert len(calls) == 5
    assert before == {p: (pilot.sha_file(p), p.stat().st_mtime_ns) for p in before}
    manifest = json.loads((output / '1/manifest.json').read_text())
    assert manifest['asset_type'] == 'derived_pdf'
    assert manifest['original_pdf_url'] is None
    pages = json.loads((output / '1/pages.json').read_text())
    assert pages[0]['source']['nara_object']['objectId'] == '299'
    assert pages[0]['source']['mapping_status'] == 'verified_catalog_url_sha256'
    (output / '1/page-001.txt').write_text('tampered')
    pilot.run(root, output, selection)
    assert len(calls) == 6
    assert (output / '1/page-001.txt').read_text() == 'page 1'


def test_overlapping_output_rejected(sample):
    root, _, selection = sample
    with pytest.raises(ValueError, match='separate'):
        pilot.run(root, root / 'generated', selection)


def test_duplicate_images_reported_without_losing_page_identity(sample):
    root, _, _ = sample
    first = root / 'samples/1/page-001.jpg'
    second = root / 'samples/1/page-002.jpg'
    second.write_bytes(first.read_bytes())
    inv = pilot.inventory(root)
    assert inv['duplicate_jpg_hashes'][pilot.sha_file(first)] == [['1', 1], ['1', 2]]
    pages = inv['cases'][0]['pages']
    assert len(pages) == 2
    assert pages[0]['nara_object']['objectId'] != pages[1]['nara_object']['objectId']
