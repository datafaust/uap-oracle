"""Offline batch/continuation checks; no model, downloads or database."""
import json
from pathlib import Path
import sys

import pytest
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import recover_qwen_vision_overlay as runner


def test_batch_is_bounded_sequential_and_skips_saved(tmp_path, monkeypatch):
    rows = [dict(object_id=str(i), recovery_state='eligible') for i in range(12)]
    rows.insert(0, dict(object_id='old', recovery_state='recovered_saved'))
    calls = []
    def infer(row, data, output):
        calls.append(row['object_id'])
        (output / (row['object_id'] + '.json')).write_text(json.dumps(dict(success=True,
            response=dict(model=runner.experiment.MODEL, done_reason='stop',
                          message=dict(role='assistant', content='candidate')))))
    monkeypatch.setattr(runner.recovery, 'infer', infer)
    assert runner.infer_batch(rows, tmp_path, tmp_path, 10) == 10
    assert calls == [str(i) for i in range(10)]


@pytest.mark.parametrize('hold', ['failed_no_automatic_retry', 'ambiguous_interruption_no_automatic_retry'])
def test_holds_block_entire_batch(tmp_path, monkeypatch, hold):
    monkeypatch.setattr(runner.recovery, 'infer', lambda *a: pytest.fail('must not infer'))
    with pytest.raises(AssertionError, match='operator investigation'):
        runner.infer_batch([dict(recovery_state='eligible'), dict(recovery_state=hold)], tmp_path, tmp_path, 10)


@pytest.mark.parametrize('response', [dict(success=False),
    dict(success=True, response=dict(model='wrong')),
    dict(success=True, response=dict(model=runner.experiment.MODEL, done_reason='error', message=dict(role='assistant'))),
    dict(success=True, response=dict(model=runner.experiment.MODEL, done_reason='stop', message=dict(role='assistant', content=' ')))])
def test_model_failure_stops_before_next_page(tmp_path, monkeypatch, response):
    calls = []
    def infer(row, data, output):
        calls.append(row['object_id'])
        (output / (row['object_id'] + '.json')).write_text(json.dumps(response))
    monkeypatch.setattr(runner.recovery, 'infer', infer)
    with pytest.raises(AssertionError):
        runner.infer_batch([dict(object_id=str(i), recovery_state='eligible') for i in range(2)], tmp_path, tmp_path, 10)
    assert calls == ['0']


def test_reconcile_reuses_complete_and_holds_interruption(tmp_path, monkeypatch):
    ids = sorted(runner.overlay.recovered_ids())[:2]
    rows = [dict(object_id=obj, case_naid='case', case_page_number='1', image_sha256='image', ocr_sha256='null') for obj in ids]
    (tmp_path / 'run.json').write_text('{}')
    result = dict(success=True, source_mapping=rows[0].copy(),
        run_sha256=runner.experiment.sha(tmp_path / 'run.json'), response=dict(model=runner.experiment.MODEL,
        done_reason='stop', message=dict(role='assistant', content='candidate')))
    (tmp_path / f'{ids[0]}.json').write_text(json.dumps(result))
    (tmp_path / f'{ids[1]}.started.json').write_text('{}')
    monkeypatch.setattr(runner.experiment, 'validate_row', lambda *a: True)
    monkeypatch.setattr(runner.recovery, 'validate_saved', lambda *a: result)
    monkeypatch.setattr(runner.experiment, 'local_api', lambda *a: pytest.fail('no inference on reconcile'))
    runner.reconcile(rows, tmp_path, tmp_path)
    assert [r['recovery_state'] for r in rows] == ['recovered_saved', 'ambiguous_interruption_no_automatic_retry']
    result['run_sha256'] = 'wrong'
    (tmp_path / f'{ids[0]}.json').write_text(json.dumps(result))
    with pytest.raises(AssertionError):
        runner.reconcile(rows, tmp_path, tmp_path)


def test_overlay_byte_change_fails_before_inference(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.overlay, 'build', lambda *a: (b'validated', b'readiness'))
    (tmp_path / 'overlay.json').write_bytes(b'tampered')
    with pytest.raises(AssertionError, match='Overlay changed'):
        runner.checked_overlay(tmp_path, tmp_path, tmp_path, tmp_path, tmp_path)


def test_remote_and_database_connections_are_blocked(monkeypatch):
    # Restore globally patched socket after the test.
    original = runner.socket.socket.connect
    monkeypatch.setattr(runner.socket.socket, 'connect', original)
    runner.local_connections_only()
    with runner.socket.socket() as sock:
        with pytest.raises(RuntimeError, match='Only local Ollama'):
            sock.connect(('127.0.0.1', 5432))
        with pytest.raises(RuntimeError, match='Only local Ollama'):
            sock.connect(('catalog.archives.gov', 443))


def test_combined_review_references_old_files_and_preserves_decisions(tmp_path, monkeypatch):
    previous = tmp_path / 'old/live'; previous.mkdir(parents=True)
    original_review = previous.parent / 'human-review'; original_review.mkdir()
    (original_review / 'review-manifest.csv').write_text('object_id,known_ocr_issues\n456,prior review hold\n')
    saved = tmp_path / 'saved'; saved.mkdir()
    output = tmp_path / 'new'; output.mkdir()
    target = output / 'human-review'; target.mkdir()
    (target / 'decisions.csv').write_text('operator-owned decisions')
    (saved / '456.txt').write_text('candidate')
    (saved / '456.json').write_text('{}')
    row = dict(object_id='456', case_naid='123', case_page_number='2', title='case',
        original_filename='scan.jp2', original_url='https://catalog.archives.gov/scan.jp2',
        image_path='scan.jp2', image_proof_path='', source_bytes_verified=True, recovery_state='recovered_saved')
    result = dict(response=dict(done=True, done_reason='stop', message=dict(role='assistant', content='candidate')),
        submitted_sha256='display', submitted_path=str(saved / 'scan.png'), wall_seconds=2)
    calls = []
    def validate(row, folder, data):
        calls.append(folder)
        return result
    monkeypatch.setattr(runner.recovery, 'validate_saved', validate)
    entries = runner.recovery.review([row], previous, output, tmp_path, {'456':saved},
        {'456':dict(page_kind='mixed_diagram_text', flags=['diagram_labels_only'], note='labels only')})
    assert calls == [saved]
    assert entries[0]['page_kind'] == 'mixed_diagram_text'
    assert 'prior review hold' in entries[0]['known_ocr_issues']
    assert 'diagram_labels_only' in entries[0]['quality_warnings']
    assert entries[0]['review_decision'] == ''
    assert entries[0]['decision_options'] == 'Accept / Needs correction / Unusable'
    assert (target / 'decisions.csv').read_text() == 'operator-owned decisions'
    assert len(json.loads((target / 'review-manifest.json').read_text())) == 1
