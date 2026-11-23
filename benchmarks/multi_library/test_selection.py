"""Offline guards for provenance separation, byte budgeting and rank selection."""
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from test_benchmark import load
from uap_oracle import answering
from uap_oracle.ask_schemas import AskResponse, Evidence

experiment = load('selection')

def row(library, number, passage='Reported lights.', score=.5):
    return dict(document_id=f'd-{library}-{number}', chunk_id=f'c-{library}-{number}',
                title='Report', passage=passage, page_start=1, page_end=1,
                score=score, extraction_ok=False, asset_type='derived_pdf',
                source=dict(system='NARA', collection_id=library, collection_url=None,
                            document_url=None, original_filename=f'{number}.pdf',
                            sha256='a' * 64, asset_url=f'/api/assets/{library}-{number}'),
                source_pages=[dict(case_naid='case', object_id=str(number),
                                   pdf_page_number=1, case_page_number=number,
                                   verification_status='unverified', local_path='/private/path',
                                   sources=[{'acquisition': {'content_sha256': 'b' * 64}}])])


def test_projection_preserves_grounding_and_full_response_citations():
    groups = [[row('A', 1, 'Reported café lights.\nUncertain OCR.')]]
    original = deepcopy(groups)
    selected = experiment.equal_bytes(groups, compact=True)
    item = selected[0]
    model = experiment.model_view(item)
    assert model['passage'] == groups[0][0]['passage']
    assert model['collection_id'] == 'A'
    assert model['original_filename'] == '1.pdf'
    assert model['page_start'] == model['page_end'] == 1
    assert model['extraction_ok'] is False
    assert model['asset_type'] == 'derived_pdf'
    assert model['source_pages'] == [dict(case_naid='case', object_id='1',
        pdf_page_number=1, case_page_number=1, verification_status='unverified')]
    assert not {'source', 'document_id', 'chunk_id', 'score'} & model.keys()
    response = AskResponse(question='What was reported?', status='answered', evidence=selected,
                          answer={'text': 'Reported lights.', 'citations': [{'evidence_id': model['evidence_id']}]})
    assert response.evidence[0].source_pages == groups[0][0]['source_pages']
    assert response.evidence[0].source.sha256 == 'a' * 64
    assert groups == original
    assert answering.Evidence is Evidence  # Scoped experiment cannot persist a patch.


def test_rank_budget_is_exact_utf8_context_and_skips_whole_oversized_items():
    first = row('A', 1, 'é' * 20)
    size = experiment.context_bytes(answering.assemble_evidence([first]))
    with patch.object(answering, 'MAX_EVIDENCE_BYTES', size):
        selected = experiment.rank_balanced([[first, row('A', 2)]])
        assert [e.chunk_id for e in selected] == [first['chunk_id']]
        payload = experiment.context(selected)
        assert len(payload.encode('utf-8')) == size > len(payload)
    with patch.object(answering, 'MAX_EVIDENCE_BYTES', size - 1):
        selected = experiment.rank_balanced([[first, row('A', 2)]])
        assert [e.chunk_id for e in selected] == ['c-A-2']
        assert selected[0].passage == 'Reported lights.'


def test_rank_order_ignores_scores_and_handles_duplicates_empty_groups_and_top_five():
    groups = [[row('A', n, score=.01) for n in range(1, 7)],
              [], [row('B', 1, score=.99), row('B', 1), row('B', 2, score=.99)]]
    selected = experiment.rank_balanced(groups)
    assert [e.chunk_id for e in selected] == ['c-A-1', 'c-B-1', 'c-A-2', 'c-B-2',
                                             'c-A-3', 'c-A-4', 'c-A-5']
    assert experiment.rank_balanced([[], []]) == []
    for group in groups:
        for item in group:
            item['score'] = 1 - item['score']
    assert [e.evidence_id for e in experiment.rank_balanced(groups)] == [e.evidence_id for e in selected]


def test_frozen_replay_source_and_previously_cited_evidence_retention():
    path = Path('data/evaluations/multi-library-rag-20261123/live/run.json')
    if not path.exists():
        pytest.skip('Ignored saved benchmark run required; never recreate it with live calls')
    folder = Path(__file__).parent
    raw = path.read_bytes()
    assert experiment.digest(raw) == json.loads((folder / 'reviews.json').read_text())['run_sha256']
    dataset = json.loads((folder / 'questions.json').read_text())
    result = experiment.compare(json.loads(raw), dataset)
    assert result['baseline']['summary']['passages'] == 90
    assert result['compact_equal']['summary']['regressions'] == {4: ['radar']}
    rank = result['compact_rank']['summary']
    assert rank['passages'] == 131
    assert rank['gains'] == {5: ['lab'], 11: ['sketch'], 14: ['harmon']}
    assert rank['regressions'] == rank['previous_citation_regressions'] == {}
    assert rank['reversed_order_regressions'] == {}
    assert rank['order_invariant_question_count'] == 15
    assert result['compact_rank_request_order']['summary']['reversed_order_regressions'] == {4: ['radar']}


def test_runtime_matches_winning_strategy_on_frozen_run():
    path = Path('data/evaluations/multi-library-rag-20261123/live/run.json')
    if not path.exists():
        pytest.skip('Ignored baseline run required')
    for saved in json.loads(path.read_bytes())['questions']:
        groups = [s['response']['results'] for s in saved['searches']]
        expected = experiment.rank_balanced(groups)
        actual = answering.assemble_library_evidence(groups)
        assert actual == expected
        assert answering.serialize_model_evidence(actual) == experiment.context(expected)
        assert answering.assemble_library_evidence(groups[::-1]) == actual


def test_runtime_equal_rank_smaller_first_and_exact_budget():
    big, small = row('A', 1, 'é' * 30), row('B', 1, 'Short.')
    size = len(answering.serialize_model_evidence(answering.assemble_evidence([small])).encode('utf-8'))
    selected = answering.assemble_library_evidence([[big], [small]], max_bytes=size)
    assert [item.chunk_id for item in selected] == ['c-B-1']
    assert answering.assemble_library_evidence([[small]], max_bytes=size - 1) == []
    assert selected == answering.assemble_library_evidence([[small], [big]], max_bytes=size)


def test_saved_qwen_replay_preserves_full_provenance_and_prompt_budget():
    path = Path('data/evaluations/multi-library-compact-rank-20261123/live/run.json')
    if not path.exists():
        pytest.skip('Ignored Qwen replay required; never generate in tests')
    reviews = json.loads(Path(__file__).with_name('compact_rank_reviews.json').read_text())
    assert experiment.digest(path.read_bytes()) == reviews['run_sha256']
    run = json.loads(path.read_bytes())
    baseline = json.loads(Path('data/evaluations/multi-library-rag-20261123/live/run.json').read_bytes())
    assert run['provider'] == baseline['provider']
    assert run['corpus_before'] == baseline['corpus_before']
    assert run['corpus_unchanged']
    for old, new in zip(baseline['questions'], run['questions'], strict=True):
        assert [s['response'] for s in old['searches']] == [s['response'] for s in new['searches']]
        groups = [s['response']['results'] for s in new['searches']]
        selected = answering.assemble_library_evidence(groups)
        assert new['response']['evidence'] == [e.model_dump() for e in selected]
        payload = answering.serialize_model_evidence(selected)
        assert new['provider_messages'][1]['content'].endswith('"evidence": ' + payload + '}')
        assert len(payload.encode('utf-8')) == new['evidence_bytes'] <= 10000
        assert new['provider_calls'] == 1 and new['http_status'] == 200
        assert all(s['collection_id'] == e['source']['collection_id']
                   for s in new['searches'] for e in s['response']['results'])
        previous_ids = {c['evidence_id'] for c in (old['response']['answer'] or {}).get('citations', [])}
        assert previous_ids <= {e.evidence_id for e in selected}
