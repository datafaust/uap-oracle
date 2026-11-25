"""Offline checks: no inference, acquisition or database access."""
import importlib.util
import json
from pathlib import Path
import sys

from PIL import Image
import pytest

SCRIPTS = Path(__file__).parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('recovery', SCRIPTS / 'recover_qwen_vision_ocr.py')
recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)


def test_quality_routes_repetition_blank_and_malformed_without_editing():
    response = {'done': True, 'done_reason': 'stop', 'message': {'role': 'assistant'}}
    assert 'model_reports_no_readable_text' in recovery.warnings('[NO READABLE TEXT]', response)
    assert 'empty' in recovery.warnings('', response)
    assert 'excessive_repetition' in recovery.warnings('[illegible]\n[redacted]\n' * 30, response)
    assert 'malformed_response' in recovery.warnings('```text```', response)
    assert 'incomplete_or_token_cap' in recovery.warnings('candidate', dict(response, done_reason='length'))
    assert 'long_over_12000_characters' in recovery.warnings('a' * 12001, response)


def saved_fixture(tmp_path):
    scan = tmp_path / 'scan.jpg'
    Image.new('RGB', (4, 5), 'white').save(scan)
    row = dict(case_naid='123', object_id='456', case_page_number='2',
               image_path='scan.jpg', image_sha256=recovery.experiment.sha(scan))
    result = {k:row[k] for k in ('case_naid', 'object_id', 'case_page_number')}
    result.update(input_sha256=row['image_sha256'], submitted_path=str(scan),
                  submitted_sha256=row['image_sha256'], success=True,
                  response={'done':True, 'message':{'content':'raw text\n'}})
    (tmp_path / '456.json').write_text(json.dumps(result))
    return row


def test_raw_response_recovers_missing_txt_without_inference(tmp_path, monkeypatch):
    row = saved_fixture(tmp_path)
    monkeypatch.setattr(recovery.experiment, 'local_api', lambda *a: pytest.fail('inference forbidden'))
    recovery.validate_saved(row, tmp_path, tmp_path)
    assert (tmp_path / '456.txt').read_bytes() == b'raw text\n'
    (tmp_path / '456.txt').write_text('changed')
    with pytest.raises(AssertionError):
        recovery.validate_saved(row, tmp_path, tmp_path)


def test_saved_identity_and_input_hash_are_required(tmp_path):
    row = saved_fixture(tmp_path)
    row['case_page_number'] = '3'
    with pytest.raises(AssertionError):
        recovery.validate_saved(row, tmp_path, tmp_path)


def test_started_request_is_never_repeated(tmp_path, monkeypatch):
    scan = tmp_path / 'scan.jpg'
    Image.new('RGB', (4, 5), 'white').save(scan)
    row = dict(case_naid='123', object_id='456', case_page_number='2',
               image_path='scan.jpg', image_sha256=recovery.experiment.sha(scan))
    (tmp_path / 'run.json').write_text('{}')
    (tmp_path / '456.started.json').write_text('{}')
    monkeypatch.setattr(recovery.experiment, 'local_api', lambda *a: pytest.fail('duplicate inference'))
    recovery.infer(row, tmp_path, tmp_path)
    result = json.loads((tmp_path / '456.json').read_text())
    assert result['success'] is False
    assert 'FileExistsError' in result['error']
    assert (tmp_path / '456.started.json').read_text() == '{}'


def test_raw_failure_is_preserved_and_started_marker_precedes_request(tmp_path, monkeypatch):
    row = saved_fixture(tmp_path)
    (tmp_path / '456.json').unlink()
    (tmp_path / 'run.json').write_text('{}')
    def fail(*args):
        assert (tmp_path / '456.started.json').exists()
        raise TimeoutError('ambiguous response')
    monkeypatch.setattr(recovery.experiment, 'local_api', fail)
    recovery.infer(row, tmp_path, tmp_path)
    result = json.loads((tmp_path / '456.json').read_text())
    assert not result['success'] and 'TimeoutError' in result['error']
    assert (tmp_path / '456.started.json').exists()
