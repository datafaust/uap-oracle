"""Offline tests of reporting boundaries, using synthetic passages only."""
import importlib.util
from pathlib import Path

MODULE = Path(__file__).with_name('compare.py')
spec = importlib.util.spec_from_file_location('fresh_comparison', MODULE)
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)


def test_nearest_rank_p95_and_even_median():
    measured = comparison.latency(list(range(1, 101)))
    assert measured['p50'] == 50.5
    assert measured['p95'] == 95
    assert comparison.latency([7])['p95'] == 7


def test_filename_hit_cannot_replace_complete_evidence():
    q = {'known_supporting_sources': [{'filename': 'one.pdf', 'page': 2, 'evidence': ['initial', 'later']}],
         'results': [{'source': {'original_filename': 'one.pdf'}, 'page_start': 1, 'page_end': 2, 'passage': 'initial'}]}
    assert comparison.evidence_checks(q) == [{'filename': 'one.pdf', 'page': 2, 'source_hit': True, 'complete': False}]
    q['results'][0]['passage'] = 'initial then later'
    assert comparison.evidence_checks(q)[0]['complete']
    q['results'][0]['page_end'] = 1
    assert not comparison.evidence_checks(q)[0]['source_hit']


def test_separate_fragments_do_not_count_as_one_complete_passage():
    q = {'known_supporting_sources': [{'filename': 'one.pdf', 'page': 1, 'evidence': ['initial', 'later']}],
         'results': [{'source': {'original_filename': 'one.pdf'}, 'page_start': 1, 'page_end': 1, 'passage': x} for x in ['initial', 'later']]}
    assert not comparison.evidence_checks(q)[0]['complete']


def test_review_deduplicates_and_hides_configuration_rank_scores(tmp_path, monkeypatch):
    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, query):
            return [('c', [{'page_number': 1, 'char_start': 0, 'char_end': 7}])] if query.startswith('SELECT') else []
    monkeypatch.setattr(comparison, 'connect', Connection)
    q = {'number': 1, 'question': 'A question?', 'relevance_criteria': 'Required relation.'}
    r = dict(chunk_id='c', document_id='d', passage='initial', page_start=1, page_end=1, extraction_ok=True,
             source=dict(original_filename='one.pdf', sha256='abc', asset_url='/api/assets/a'), score=.73, rerank_score=2.9)
    run = {'questions': [{'number':1,'results':[r]}]}
    folder = tmp_path / 'review'
    result = comparison.review_packet({'questions':[q]}, {'defaults':[run]*5,'reference':[run]*5}, [], folder)
    assert result == dict(unique_query_passages=1, human_judged=0, judgment_coverage=0, ranked_appearances=10)
    import json
    packet = json.loads((folder/'packet.json').read_text())
    card = packet['passages'][0]
    assert card['judgment'] == 'ambiguous/unjudged' and not card['reviewer_identity']
    assert not ({'score','rerank_score','rank','configuration','appearances'} & card.keys())
    mapping = json.loads((folder/'mapping-private.json').read_text())
    assert {a['configuration'] for a in mapping[0]['appearances']} == {'defaults','reference'}
    assert len(mapping[0]['appearances']) == 10
