"""Synthetic fixtures only; no source records or model calls."""
import base64
import json

import pytest

from uap_oracle import vision_ocr_experiment as exp
from uap_oracle.generation import GenerationFailure, OllamaProvider


def test_markdown_normalization_preserves_duplicate_values():
    text = '| Name | Value |\n| :--- | ---: |\n| Example | 12 |\n| Example | 12 |\n'
    norm = exp.normalize_tables(text)
    assert norm.split() == ['Name', 'Value', 'Example', '12', 'Example', '12']
    metrics = exp.recognition_metrics(norm, '12 Example Value Name Example 12')
    assert metrics['order_independent']['errors'] == 0
    assert metrics['strict']['wer'] > 0
    assert exp.normalize_tables('A \\| B\n') == 'A \\| B\n'
    assert exp.normalize_tables('No object; 12-13\n') == 'No object; 12-13\n'


@pytest.mark.parametrize('model', exp.MODELS)
def test_only_original_image_sent(monkeypatch, tmp_path, model):
    image = tmp_path / 'original.jpg'
    image.write_bytes(b'synthetic JPG bytes')
    page = {'jpg': str(image), 'jpg_sha256': exp.sha_file(image), 'text': 'SECRET BASELINE'}
    def api(provider, route, payload):
        assert route == 'chat'
        message, = payload['messages']
        assert base64.b64decode(message['images'][0]) == image.read_bytes()
        assert 'SECRET' not in json.dumps(payload)
        assert message['content'] == exp.PROMPTS[model]
        assert payload['options']['num_gpu'] == 99
        assert payload['stream'] is payload['think'] is False
        assert 'format' not in payload
        return {'done': True, 'message': {'content': 'Synthetic transcription'}}
    monkeypatch.setattr(exp, 'api', api)
    monkeypatch.setattr(exp, 'require_gpu', lambda _: {'gpu': 'synthetic'})
    assert exp.transcribe(OllamaProvider(model=model), page)[0] == 'Synthetic transcription'
    page['jpg_sha256'] = 'changed'
    with pytest.raises(ValueError, match='changed'):
        exp.transcribe(OllamaProvider(model=model), page)


@pytest.mark.parametrize('payload', [
    {'done': False}, {'done': True, 'done_reason': 'length', 'message': {'content': 'partial'}},
    {'done': True, 'message': {'content': ''}},
])
def test_incomplete_transcriptions_rejected(monkeypatch, tmp_path, payload):
    image = tmp_path / 'original.jpg'
    image.write_bytes(b'synthetic')
    monkeypatch.setattr(exp, 'api', lambda *args: payload)
    with pytest.raises(GenerationFailure):
        exp.transcribe(OllamaProvider(), {'jpg': str(image), 'jpg_sha256': exp.sha_file(image)})


@pytest.mark.parametrize('vram', [0, 50, 98])
def test_cpu_partial_and_unknown_gpu_blocked(monkeypatch, vram):
    monkeypatch.setattr(exp, 'gpu_snapshot', lambda _: {
        'ollama': {'models': [{'name': exp.MODELS[0], 'size': 100, 'size_vram': vram}]},
        'nvidia_smi': 'NVIDIA RTX 3090'})
    with pytest.raises(GenerationFailure, match='gpu_residency'):
        exp.require_gpu(OllamaProvider())


def test_all_references_validated_before_model_access(monkeypatch, tmp_path):
    monkeypatch.setattr(exp, 'load_reference', lambda *a, **kw: None)
    monkeypatch.setattr(exp, 'api', lambda *a: pytest.fail('model accessed'))
    with pytest.raises(ValueError, match='verified references'):
        exp.benchmark([{'id': '1-p001', 'object_id': '2'}], tmp_path / 'registry', {}, tmp_path,
                      'http://localhost:11434')


def test_model_order_smoke_blocker_and_no_download(monkeypatch, tmp_path):
    pages = [{'id': f'1-p00{i}', 'object_id': str(i), 'text': 'Alpha 12'} for i in (1, 2)]
    registry = tmp_path / 'registry.json'
    registry.write_text('{}')
    monkeypatch.setattr(exp, 'load_reference', lambda *a, **kw: ('Alpha 12', {}))
    calls = []
    resident = []
    def api(provider, route, payload=None):
        assert route in {'tags', 'version', 'show', 'ps', 'generate'}
        if route == 'tags':
            return {'models': [{'name': m, 'digest': 'synthetic'} for m in exp.MODELS]}
        if route == 'version':
            return {'version': 'synthetic'}
        if route == 'show':
            return {'capabilities': ['vision']}
        if route == 'ps':
            return {'models': resident}
        if route == 'generate':
            if payload['keep_alive'] == 0:
                resident.clear()
            else:
                assert not resident
                resident.append({'name': provider.model})
            return {}
    monkeypatch.setattr(exp, 'api', api)
    monkeypatch.setattr(exp, 'require_gpu', lambda _: {})
    def transcribe(provider, page):
        calls.append((provider.model, page['id']))
        return 'Alpha 12', {'elapsed_seconds': 1}
    monkeypatch.setattr(exp, 'transcribe', transcribe)
    assert not exp.benchmark(pages, registry, {}, tmp_path, 'http://localhost:11434')
    assert calls == [(m, p['id']) for p in pages for m in exp.MODELS]
    summary = json.loads((tmp_path / 'summary.json').read_text())
    assert summary['aggregate'][exp.MODELS[0]]['vision']['strict']['wer'] == 0
    assert not summary['verified'] and not summary['indexing_eligible']
    calls.clear()
    def fail(provider, page):
        calls.append((provider.model, page['id']))
        raise GenerationFailure('invalid_model_output')
    monkeypatch.setattr(exp, 'transcribe', fail)
    assert exp.benchmark(pages, registry, {}, tmp_path, 'http://localhost:11434')
    assert len(calls) == 2  # failed smoke tests block remaining pages
    assert not resident


@pytest.mark.parametrize('interrupt', [False, True])
@pytest.mark.parametrize('export_enabled', [False, True])
def test_cli_removes_temporary_artifacts_on_eof_and_interrupt(monkeypatch, tmp_path, interrupt, export_enabled):
    import sys
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, 'argv', ['vision-ocr', '--references', 'data/references/registry.json']
                        + (['--export-transcriptions'] if export_enabled else []))
    monkeypatch.setattr(exp, 'eligible_pairs', lambda *a: ([{'id': '123-p001', 'text': 'Synthetic text'}], {}))
    outputs = []
    def benchmark(pages, registry, inventory, output, base):
        outputs.append(output)
        (output / 'summary.json').write_text(json.dumps({
            'pages': [{'id': '123-p001'}],
            'models': {m: {'blocker': 'synthetic_failure'} for m in exp.MODELS}}))
        return False
    def eof(*args):
        exports = outputs[0] / 'exports'
        assert exports.exists() == export_enabled
        if export_enabled:
            assert (exports / '123-p001/nara-ocr.txt').read_bytes() == b'Synthetic text'
        if interrupt:
            raise KeyboardInterrupt
        raise EOFError
    monkeypatch.setattr(exp, 'benchmark', benchmark)
    monkeypatch.setattr('builtins.input', eof)
    with pytest.raises(SystemExit) as error:
        exp.main()
    assert error.value.code == (130 if interrupt else 0)
    assert list((tmp_path / 'data/experiments/vision-ocr').iterdir()) == []


def test_cli_all_excluded_before_model_access(monkeypatch):
    import sys
    monkeypatch.setattr(sys, 'argv', ['vision-ocr', '--references', 'data/references/registry.json'])
    monkeypatch.setattr(exp, 'eligible_pairs', lambda *a: ([], {'eligible_pairs': 0}))
    monkeypatch.setattr(exp, 'api', lambda *a: pytest.fail('model accessed'))
    with pytest.raises(SystemExit) as error:
        exp.main()
    assert error.value.code == 1


@pytest.mark.parametrize('installed', [False, True])
def test_missing_or_nonvision_models_reported_without_load_or_download(monkeypatch, tmp_path, installed):
    registry = tmp_path / 'registry.json'
    registry.write_text('{}')
    monkeypatch.setattr(exp, 'load_reference', lambda *a, **kw: ('Alpha', {}))
    def api(provider, route, payload=None):
        assert route in {'tags', 'version', 'show', 'ps'}
        if route == 'tags':
            return {'models': [{'name': m, 'digest': 'synthetic'} for m in exp.MODELS] if installed else []}
        if route == 'show':
            return {'capabilities': ['completion']}
        return {'models': []}
    monkeypatch.setattr(exp, 'api', api)
    assert exp.benchmark([{'id': '1-p001', 'object_id': '2', 'text': 'Alpha'}],
                         registry, {}, tmp_path, 'http://localhost:11434')
    summary = json.loads((tmp_path / 'summary.json').read_text())
    expected = 'vision_not_supported' if installed else 'model_not_installed'
    assert all(m['blocker'] == expected for m in summary['models'].values())


@pytest.mark.parametrize('failed_model', [None, *exp.MODELS])
def test_exports_preserve_exact_bytes_and_skip_failed_outputs(tmp_path, capsys, failed_model):
    baseline = '  SYNTHETIC café\r\n\r\nValue 12 12\t'
    model_text = '| Synthetic | Café |\r\n| --- | --- |\r\n  12 12\t\n'
    inputs = tmp_path / 'inputs'
    inputs.mkdir()
    for filename, content in [('ocr.txt', baseline.encode('utf-8')), ('original.jpg', b'synthetic image'),
                              ('reference.txt', b'Synthetic reference'), ('registry.json', b'{}')]:
        (inputs / filename).write_bytes(content)
    before = {p: p.read_bytes() for p in inputs.iterdir()}
    output = tmp_path / 'trial-synthetic'
    output.mkdir()
    page = {'id': '123-p001', 'text': baseline}
    row = {'id': page['id']}
    for model in exp.MODELS:
        folder = output / model.replace(':', '_') / page['id']
        folder.mkdir(parents=True)
        # Even an existing rejected diagnostic must not become an export.
        (folder / 'transcription.txt').write_bytes(model_text.encode('utf-8'))
        row[model] = {'failure': 'synthetic_failure'} if model == failed_model else {'metrics': {}}
    summary = output / 'summary.json'
    summary.write_text(json.dumps({'pages': [row], 'models': {m: {} for m in exp.MODELS}}))
    unchanged = {p: p.read_bytes() for p in output.rglob('*') if p.is_file()}
    exp.export_transcriptions([page], output)
    exported = output / 'exports' / page['id']
    assert (exported / 'nara-ocr.txt').read_bytes() == before[inputs / 'ocr.txt']
    for model, name in zip(exp.MODELS, ['qwen-vision.txt', 'glm-ocr.txt']):
        if model == failed_model:
            assert not (exported / name).exists()
        else:
            assert (exported / name).read_bytes() == model_text.encode('utf-8')
    assert all(p.read_bytes() == content for p, content in {**before, **unchanged}.items())
    printed = capsys.readouterr().out
    assert str((output / 'exports').resolve()) in printed
    if failed_model:
        assert f'{failed_model}: synthetic_failure; no file written.' in printed
