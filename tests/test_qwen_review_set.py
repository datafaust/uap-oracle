"""Review sampling and packaging: no inference, network or database."""
import json
from pathlib import Path
import sys

from PIL import Image
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import build_qwen_review_set as review


def test_selection_reproducible_order_independent_and_quality_blind():
    rows = [dict(object_id=str(i), image_format='JP2' if i % 2 else 'JPG',
                 page_kind=['typed', 'form', 'diagram'][i % 3]) for i in range(40)]
    first, eligible = review.select_pages(rows, {'0', '1'}, 15, 20261128)
    changed = [dict(r, transcript='bad OCR', quality_warnings='failure') for r in reversed(rows)]
    second, _ = review.select_pages(changed, {'0', '1'}, 15, 20261128)
    assert [r['object_id'] for r in first] == [r['object_id'] for r in second]
    assert len(first) == len({r['object_id'] for r in first}) == 15
    assert not {'0', '1'} & {r['object_id'] for r in first}
    assert {(r['image_format'], r['page_kind']) for r in first} == {(r['image_format'], r['page_kind']) for r in eligible}


def test_invalid_selection():
    row = dict(object_id='1', image_format='JP2', page_kind='typed')
    with pytest.raises(ValueError, match='Duplicate'):
        review.select_pages([row, row], set(), 1, 1)
    with pytest.raises(ValueError, match='Count'):
        review.select_pages([row], {'1'}, 1, 1)


@pytest.fixture
def inputs(tmp_path):
    source = tmp_path / 'source'; source.mkdir()
    rows, catalog = [], []
    for i, fmt in enumerate(('JPG', 'JP2')):
        obj = str(i)
        image = source / f'{obj}.{fmt.lower()}'
        Image.new('RGB', (8, 10), 'white').save(image)
        display = image
        if fmt == 'JP2':
            display = source / f'{obj}.png'
            with Image.open(image) as im:
                im.convert('RGB').save(display)
        text = '</script> & exact\n'
        txt = source / f'{obj}.txt'; txt.write_text(text)
        result = dict(case_naid=obj, object_id=obj, case_page_number='1',
                      input_sha256=review.sha(image), submitted_sha256=review.sha(display),
                      response=dict(model='fixture-qwen', message=dict(content=text)))
        response = source / f'{obj}.json'; response.write_text(json.dumps(result))
        row = dict(case_naid=obj, object_id=obj, case_page_number='1', page_number=1,
                   image_format=fmt, page_kind='typed', case_title='Fixture',
                   original_filename=image.name, original_url='https://example.invalid/scan',
                   original_nara_image_url='https://example.invalid/scan',
                   source_bytes_verified=False, provenance_status='remote_bytes_unverified_control',
                   known_ocr_issues='', transcript=text, proof_href='', review_decision='',
                   reviewer='', review_notes='', decision_options='Accept / Needs correction / Unusable')
        for key, hash_key, path in [('image_href','image_sha256',image),
                                   ('display_href','display_sha256',display),
                                   ('transcript_href','transcript_sha256',txt),
                                   ('response_href','response_sha256',response)]:
            row[key] = path.name; row[hash_key] = review.sha(path)
        rows.append(row)
        catalog.append(dict(naId=obj, digitalObjects=[dict(objectId=obj,
                       objectFilename=image.name, objectUrl=row['original_url'])]))
    manifest = source / 'review-manifest.json'; manifest.write_text(json.dumps(rows))
    exclude = source / 'selection.json'; exclude.write_text('[]')
    cat = source / 'catalog.json'; cat.write_text(json.dumps(catalog))
    return source, manifest, exclude, cat


def test_build_preserves_inputs_and_decisions_and_exact_text(inputs, tmp_path):
    source, manifest, excluded, catalog = inputs
    before = {p:review.sha(p) for p in source.iterdir()}
    out = tmp_path / 'set-02'
    summary = review.build(manifest, excluded, catalog, out, 2, 7)
    assert summary['selected_formats'] == {'JP2': 1, 'JPG': 1}
    assert {p:review.sha(p) for p in source.iterdir()} == before
    html = (out / 'index.html').read_text()
    assert '\\u003c/script\\u003e' in html and '__PAYLOAD__' not in html
    entries = json.loads((out / 'review-manifest.json').read_text())
    assert all((out / r['image_href']).is_file() for r in entries)
    decision = out / 'decisions.csv'; decision.write_text('human decision')
    with pytest.raises(ValueError, match='already exists'):
        review.build(manifest, excluded, catalog, out, 2, 7)
    assert decision.read_text() == 'human decision'
    again = review.build(manifest, excluded, catalog, tmp_path / 'again', 2, 7)
    assert again == summary


@pytest.mark.parametrize('damage', ['transcript', 'mapping', 'pixels'])
def test_mismatch_fails_before_output(inputs, tmp_path, damage):
    source, manifest, excluded, catalog = inputs
    rows = json.loads(manifest.read_text())
    if damage == 'transcript':
        (source / rows[0]['transcript_href']).write_text('changed')
    elif damage == 'mapping':
        cat = json.loads(catalog.read_text()); cat[0]['digitalObjects'][0]['objectId'] = 'wrong'
        catalog.write_text(json.dumps(cat))
    else:
        Image.new('RGB', (8, 10), 'black').save(source / '1.png')
        rows[1]['display_sha256'] = review.sha(source / '1.png')
        result_path = source / '1.json'; result = json.loads(result_path.read_text())
        result['submitted_sha256'] = rows[1]['display_sha256']; result_path.write_text(json.dumps(result))
        rows[1]['response_sha256'] = review.sha(result_path); manifest.write_text(json.dumps(rows))
    with pytest.raises(ValueError):
        review.build(manifest, excluded, catalog, tmp_path / 'out', 2, 7)
    assert not (tmp_path / 'out').exists()


def test_refresh_only_changes_html_and_retains_set_identity(inputs, tmp_path):
    from qwen_review_viewer import refresh, render
    source, manifest, excluded, catalog = inputs
    out = tmp_path / 'set-02'
    review.build(manifest, excluded, catalog, out, 2, 7)
    (out / 'decisions.csv').write_text('existing human decisions')
    before = {p: (review.sha(p), p.stat().st_mtime_ns) for p in out.iterdir() if p.name != 'index.html'}
    assert refresh(out, catalog) == 2
    assert before == {p: (review.sha(p), p.stat().st_mtime_ns) for p in before}
    html = (out / 'index.html').read_text()
    assert '__SET_ID__' not in html and '__REVIEW_SCRIPT__' not in html
    assert 'localStorage' in html and 'Export decisions.csv' in html
    rows = json.loads((out / 'review-manifest.json').read_text())
    assert html == render(rows, out, 7)
    assert render(rows, tmp_path / 'different-set', 7) != html


def test_legacy_set_one_manifest_adapter_does_not_change_evidence(inputs):
    from qwen_review_viewer import read_entries
    source, manifest, excluded, catalog = inputs
    rows = json.loads(manifest.read_text())
    legacy = []
    for row in rows:
        item = {k:v for k,v in row.items() if not k.endswith('_href') and k not in ('transcript','case_page_number','original_url')}
        for key, absolute in [('image_href','absolute_local_image_path'),
                              ('transcript_href','absolute_local_qwen_transcript_path'),
                              ('display_href','absolute_local_display_path'),
                              ('response_href','absolute_local_response_path')]:
            item[absolute] = str(source / row[key])
        legacy.append(item)
    manifest.write_text(json.dumps(dict(pages=legacy)))
    before = {p:review.sha(p) for p in source.iterdir()}
    adapted = read_entries(manifest)
    cat = {str(c['naId']):c for c in json.loads(catalog.read_text())}
    for row in adapted:
        review.validate_page(row, source, cat)
    assert before == {p:review.sha(p) for p in before}
