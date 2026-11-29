"""Offline experiment contracts: source integrity, sequential requests and review bindings."""
import copy
import json
from pathlib import Path
import subprocess
import sys

from PIL import Image
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import classify_bluebook_visual as visual


def classification():
    return dict(structure_labels=['Form/questionnaire'], visual_content_labels=['Diagram/sketch'],
                confidence='medium', uncertainties=['Faint sketch'], observations=['Fields and a line drawing'])


@pytest.mark.parametrize('change', [dict(structure_labels=['UFO']), dict(confidence='certain'),
    dict(visual_content_labels=['Diagram/sketch'] * 2), dict(observations=[]),
    dict(uncertainties='none'), dict(extra='invented')])
def test_reject_malformed_labels(change):
    with pytest.raises(ValueError):
        visual.validate_classification(dict(classification(), **change))


def test_truncated_and_non_json_output_rejected():
    with pytest.raises(ValueError, match='Incomplete'):
        visual.response_classification(dict(done=True, done_reason='length'))
    with pytest.raises(ValueError):
        visual.response_classification(dict(done=True, done_reason='stop', message=dict(content='```json\n{}\n```')))


@pytest.fixture
def experiment(tmp_path):
    root = tmp_path
    catalog_path = root / 'data/raw/nara/597821/catalog-export-597821-repaired.json'
    catalog_path.parent.mkdir(parents=True)
    image = root / 'scan.jpg'; Image.new('RGB', (12, 16), 'white').save(image)
    display = root / 'display.png'
    with Image.open(image) as original:
        original.convert('RGB').save(display)
    ocr = root / 'ocr.json'; ocr.write_text('{"extractedText": null}')
    txt = root / 'ocr.txt'; txt.write_text('unchanged OCR')
    response = root / 'response.json'; response.write_text('{}')
    rows, objects = [], []
    for i in range(1, 21):
        obj = dict(objectId=str(i), objectFilename=f'{i}.jpg', objectUrl=f'https://example.invalid/{i}.jpg')
        objects.append(obj)
        proof = root / f'{i}.proof.json'
        proof.write_text(json.dumps(dict(method='catalog_url_bytes_sha256', image=dict(sha256=visual.sha(image)),
            identity=dict(case_naid='1', object_id=str(i), original_filename=obj['objectFilename'], original_url=obj['objectUrl']))))
        rows.append(dict(experiment_order=i, case_naid='1', object_id=str(i), catalog_page_number=i,
            case_title='Fixture', original_filename=obj['objectFilename'], original_nara_source_url=obj['objectUrl'],
            source_image_path=image.name, source_image_sha256=visual.sha(image),
            source_proof_path=proof.name, source_proof_sha256=visual.sha(proof),
            nara_ocr=dict(response_path=ocr.name, response_sha256=visual.sha(ocr)),
            qwen_transcription=dict(display_path=display.name, display_sha256=visual.sha(display),
                transcript_path=txt.name, transcript_sha256=visual.sha(txt), response_path=response.name, response_sha256=visual.sha(response))))
    catalog_path.write_text(json.dumps([dict(naId='1', digitalObjects=objects)]))
    manifest = root / 'manifest.json'; manifest.write_text(json.dumps(dict(pages=rows)))
    ref = root / 'data/experiments/vision-ocr/recovered-72-20261124/run.json'; ref.parent.mkdir(parents=True)
    ref.write_text(json.dumps(dict(model=dict(digest='fixture'), options=visual.experiment.OPTIONS)))
    return root, manifest, root / 'data/experiments/classification'


def test_dry_run_no_network_no_output(experiment, monkeypatch):
    root, manifest, out = experiment
    monkeypatch.setattr(visual.experiment, 'local_api', lambda *a: pytest.fail('Network'))
    assert visual.run(root, manifest, out) == dict(validated_pages=20, inference=False)
    assert not out.exists()


@pytest.mark.parametrize('damage', ['hash', 'mapping', 'pixels', 'duplicate'])
def test_integrity_fails_before_output(experiment, damage):
    root, manifest, out = experiment
    rows = json.loads(manifest.read_text())
    if damage == 'hash':
        (root / 'scan.jpg').write_bytes(b'changed')
    elif damage == 'mapping':
        rows['pages'][0]['catalog_page_number'] = 2
    elif damage == 'pixels':
        Image.new('RGB', (12, 16), 'black').save(root / 'display.png')
        for r in rows['pages']:
            r['qwen_transcription']['display_sha256'] = visual.sha(root / 'display.png')
    else:
        rows['pages'][1]['object_id'] = rows['pages'][0]['object_id']
    manifest.write_text(json.dumps(rows))
    with pytest.raises(ValueError):
        visual.run(root, manifest, out)
    assert not out.exists()


def test_sequential_package_and_refuse_overwrite(experiment, monkeypatch):
    root, manifest, out = experiment
    calls = []
    def api(route, payload=None):
        calls.append((route, copy.deepcopy(payload)))
        if route == 'tags':
            return dict(models=[dict(name=visual.experiment.MODEL, digest='fixture')])
        if route == 'version':
            return dict(version='fixture')
        # Each previous response is durably saved before the next request starts.
        count = len([c for c in calls if c[0] == 'chat'])
        assert (out / f'{count}.started.json').exists()
        if count > 1:
            assert (out / f'{count-1}.json').exists()
        return dict(done=True, done_reason='stop', model=visual.experiment.MODEL, message=dict(content=json.dumps(classification())))
    monkeypatch.setattr(visual.experiment, 'local_api', api)
    summary = visual.run(root, manifest, out, execute=True)
    assert summary['pages'] == 20 and summary['human_reviewed'] == 0
    assert (out / 'runner.executed.py').read_bytes() == Path(visual.__file__).read_bytes()
    assert summary['label_counts'] == {'Form/questionnaire':20, 'Diagram/sketch':20}
    requests = [p for r,p in calls if r == 'chat']
    assert len(requests) == 20 and all(p == requests[0] for p in requests)
    assert requests[0]['options'] == visual.experiment.OPTIONS and requests[0]['think'] is False
    assert (root / 'ocr.txt').read_text() == 'unchanged OCR'
    html = (out / 'human-review/index.html').read_text()
    assert "const binding = ['case_naid', 'object_id', 'image_sha256', 'classification_sha256']" in html
    assert 'qwen-visual-classification-review:v1:' in html
    assert '20 saved classifications' in html
    assert 'Export decisions.csv' in html and 'Import decisions.csv' in html
    assert 'exact response-to-TXT match' not in html
    assert 'classification_sha256' in (out / 'human-review/decisions.csv').read_text()
    with pytest.raises(ValueError, match='Output exists'):
        visual.run(root, manifest, out, execute=True)
    assert len([r for r,p in calls if r == 'chat']) == 20
    # Test the actual inlined CSV logic with its classification binding.
    logic = html.split("'use strict';const pages=")[0].split('<script>')[-1]
    entries = json.loads((out / 'human-review/review-manifest.json').read_text())
    assert all(r['classification_status'] == 'unverified' for r in entries)
    subprocess.run(['node', '-e', logic + '\n' + '''
const assert=require('node:assert/strict');
const pages=JSON.parse(process.argv[1]), id='classification-test';
let row={...pages[0], review_set_id:id, review_decision:'Needs correction',review_notes:'Structure: form; content: sketch, "faint"\nReview',reviewer:'human'};
row=ReviewDecisions.validate(row,pages,id);
const csv=ReviewDecisions.exportCSV({[ReviewDecisions.key(row)]:row},pages,id);
assert.equal(ReviewDecisions.importCSV(csv,{},pages,id)[ReviewDecisions.key(row)].review_notes,row.review_notes);
assert.throws(()=>ReviewDecisions.importCSV(csv.replace(row.classification_sha256,'0'.repeat(64)),{},pages,id),/mismatched/);
assert.throws(()=>ReviewDecisions.importCSV(csv,{},pages,'OCR-set'),/Different review set/);
'''.replace('"faint"\nReview', '"faint"\\nReview'), json.dumps(entries)], check=True)


def test_html_does_not_execute_observations(tmp_path):
    html = visual.review_html([dict(transcript='</script><script>alert(1)</script>')], tmp_path)
    assert '</script><script>alert(1)</script>' not in html
    assert '\\u003c/script\\u003e' in html


@pytest.mark.parametrize('failure', ['timeout', 'truncated'])
def test_failed_request_keeps_evidence_and_cannot_retry(experiment, monkeypatch, failure):
    root, manifest, out = experiment
    calls = []
    def api(route, payload=None):
        if route == 'tags':
            return dict(models=[dict(name=visual.experiment.MODEL, digest='fixture')])
        if route == 'version':
            return dict(version='fixture')
        calls.append(route)
        if failure == 'timeout':
            raise TimeoutError('ambiguous request')
        return dict(done=True, done_reason='length', message=dict(content='{'))
    monkeypatch.setattr(visual.experiment, 'local_api', api)
    with pytest.raises((TimeoutError, ValueError)):
        visual.run(root, manifest, out, execute=True)
    assert (out / '1.started.json').is_file() and not (out / '1.json').exists()
    assert (out / '1.raw.json').exists() == (failure == 'truncated')
    with pytest.raises(ValueError, match='Output exists'):
        visual.run(root, manifest, out, execute=True)
    assert calls == ['chat']
