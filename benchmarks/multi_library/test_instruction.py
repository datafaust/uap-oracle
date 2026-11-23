"""Offline integrity checks for the controlled instruction replay; no inference."""
import json
from pathlib import Path

import pytest

from test_benchmark import load
from uap_oracle.evaluate import digest


def test_saved_instruction_replay_changes_only_system_instruction():
    folder = Path(__file__).parent
    baseline_path = Path('data/evaluations/multi-library-compact-rank-20261123/live/run.json')
    replay_path = Path('data/evaluations/multi-library-targeted-instruction-20261123/live/run.json')
    if not baseline_path.exists() or not replay_path.exists():
        pytest.skip('Ignored saved runs required; never recreate with live calls')
    baseline = json.loads(baseline_path.read_bytes())
    replay = json.loads(replay_path.read_bytes())
    for path, review in [(baseline_path, 'compact_rank_reviews.json'),
                         (replay_path, 'instruction_reviews.json')]:
        assert digest(path.read_bytes()) == json.loads((folder / review).read_text())['run_sha256']
    assert replay['dataset_sha256'] == baseline['dataset_sha256'] == digest((folder / 'questions.json').read_bytes())
    for key in ('provider', 'corpus_before', 'corpus_after', 'asset_checks'):
        assert replay[key] == baseline[key]
    assert replay['corpus_unchanged']
    for name, value in baseline['implementation_sha256'].items():
        if name != 'answering.py':
            assert replay['implementation_sha256'][name] == value
    addition = ('Answer the specific question using supported evidence. Avoid incidental names, dates, '
                'numbers, or other details unnecessary to the answer. Do not silently correct uncertain source text.\n')
    for old, new in zip(baseline['questions'], replay['questions'], strict=True):
        assert new['http_status'] == 200 and new['provider_calls'] == 1
        assert [s['response'] for s in new['searches']] == [s['response'] for s in old['searches']]
        for key in ('evidence', 'libraries'):
            assert new['response'][key] == old['response'][key]
        assert new['provider_messages'][1:] == old['provider_messages'][1:]
        system = new['provider_messages'][0]['content']
        assert system.count(addition) == 1
        assert system.replace(addition, '') == old['provider_messages'][0]['content']
        assert new['evidence_bytes'] == old['evidence_bytes'] <= 10000
    reviews = json.loads((folder / 'instruction_reviews.json').read_text())
    metrics = json.loads((folder / 'instruction_metrics.json').read_text())
    assert metrics == {'run_sha256': reviews['run_sha256'], 'metrics': load('score').score(replay, reviews)}
