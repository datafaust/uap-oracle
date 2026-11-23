"""Offline checks of benchmark identity matching and scoring denominators."""
import importlib.util
import json
from pathlib import Path

def load(name):
    spec = importlib.util.spec_from_file_location('multi_' + name, Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_labels_do_not_match_another_library_or_wrong_pdf_page():
    runner = load('run')
    dataset = {'sources': {'target': {'collection_id': 'A', 'filename': 'same.pdf', 'page': 2}}}
    question = {'expected_sources': ['target']}
    def row(cid, start, end):
        return {'source': {'collection_id': cid, 'original_filename': 'same.pdf'}, 'page_start': start, 'page_end': end}
    assert runner.source_hits(dataset, question, [row('B', 2, 2), row('A', 1, 1)]) == {'target': None}
    assert runner.source_hits(dataset, question, [row('A', 1, 1), row('A', 1, 3)]) == {'target': 2}


def test_frozen_question_mix_and_source_hash_fields():
    dataset = json.loads(Path(__file__).with_name('questions.json').read_text())
    from collections import Counter
    assert Counter(q['category'] for q in dataset['questions']) == {'faa': 4, 'bluebook': 4, 'cross': 4, 'insufficient': 3}
    assert [q['number'] for q in dataset['questions']] == list(range(1, 16))
    assert all(len(q['collection_ids']) == 2 for q in dataset['questions'])
    for q in dataset['questions']:
        assert 1 <= len(q['question']) <= 500
        assert all(key in dataset['sources'] for key in q['expected_sources'])
        if q['category'] == 'cross':
            assert len({dataset['sources'][key]['collection_id'] for key in q['expected_sources']}) == 2
    assert all(len(s['jpg_sha256'] if 'jpg_sha256' in s else s['sha256']) == 64 for s in dataset['sources'].values())


def test_score_separates_retrieval_selection_and_answer_judgments():
    scorer = load('score')
    rows = [{'number': n, 'response': {'status': 'insufficient_evidence'},
             'retrieved_source_ranks': {'a': None, 'b': None},
             'selected_source_positions': {'a': None, 'b': None},
             'candidates': [], 'searches': [{'collection_id': 'A', 'elapsed_ms': 1}],
             'total_ms': n, 'provider_calls': 1} for n in range(1, 16)]
    rows[0].update(retrieved_source_ranks={'a': 2, 'b': None})
    rows[1].update(retrieved_source_ranks={'a': 1, 'b': 3}, selected_source_positions={'a': 1, 'b': None})
    rows[2]['response']['status'] = 'answered'
    reviews = {'questions': [{'number': n, 'correctness': 'full' if n == 3 else 'miss',
                             'citation_support': 'full' if n == 3 else 'not_applicable',
                             'failure_tags': []} for n in range(1, 16)]}
    result = scorer.score({'questions': rows, 'corpus_before': {'A': {}}, 'corpus_unchanged': True, 'asset_checks': {}}, reviews)
    assert result['source_hit_any_answerable_of_12'] == 2
    assert result['source_hit_all_answerable_of_12'] == 1
    assert result['source_selected_all_answerable_of_12'] == 0
    assert result['known_source_excluded_questions'] == [1, 2]
    assert result['fully_correct_answerable_of_12'] == 1
    assert result['fully_supported_answers'] == result['answered_denominator'] == 1


def test_latency_uses_nearest_rank_p95():
    scorer = load('score')
    assert scorer.latency(list(range(1, 21))) == {'median_ms': 10.5, 'p95_ms': 19, 'max_ms': 20}
