"""Summarize saved observations plus explicit, hash-bound agent judgments; no model calls."""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median

from uap_oracle.evaluate import digest


def latency(values):
    values = sorted(values)
    return {'median_ms': round(median(values), 2),
            'p95_ms': round(values[ceil(.95 * len(values)) - 1], 2),
            'max_ms': round(max(values), 2)}


def score(run, reviews):
    rows = run['questions']
    assert len(rows) == 15 and len(reviews['questions']) == 15
    judgments = {q['number']: q for q in reviews['questions']}
    assert set(judgments) == {q['number'] for q in rows}
    answerable = [r for r in rows if r['number'] <= 12]
    answered = [r for r in rows if r['response']['status'] == 'answered']
    metrics = {
        'questions': len(rows),
        'statuses': dict(Counter(r['response']['status'] for r in rows)),
        'fully_correct_including_abstentions': sum(judgments[r['number']]['correctness'] == 'full' for r in rows),
        'fully_correct_answerable_of_12': sum(judgments[r['number']]['correctness'] == 'full' for r in answerable),
        'fully_supported_answers': sum(judgments[r['number']]['citation_support'] == 'full' for r in answered),
        'answered_denominator': len(answered),
        'source_hit_any_answerable_of_12': sum(any(v is not None for v in r['retrieved_source_ranks'].values()) for r in answerable),
        'source_hit_all_answerable_of_12': sum(all(v is not None for v in r['retrieved_source_ranks'].values()) for r in answerable),
        'source_selected_all_answerable_of_12': sum(all(v is not None for v in r['selected_source_positions'].values()) for r in answerable),
        'known_source_excluded_questions': [r['number'] for r in rows if any(
            rank is not None and r['selected_source_positions'][key] is None
            for key, rank in r['retrieved_source_ranks'].items())],
        'failure_tags': dict(Counter(tag for q in judgments.values() for tag in q['failure_tags'])),
        'retrieved_passages': sum(len(r['candidates']) for r in rows),
        'selected_passages': sum(sum(c['selected'] for c in r['candidates']) for r in rows),
        'provider_calls': sum(r['provider_calls'] for r in rows),
        'total_latency': latency([r['total_ms'] for r in rows]),
        'warm_total_latency_q2_to_15': latency([r['total_ms'] for r in rows[1:]]),
        'retrieval_latency_sum_per_question': latency([sum(s['elapsed_ms'] for s in r['searches']) for r in rows]),
        'retrieval_latency_by_library': {cid: latency([s['elapsed_ms'] for r in rows for s in r['searches'] if s['collection_id'] == cid])
                                         for cid in run['corpus_before']},
        'corpus_unchanged': run['corpus_unchanged'],
        'verified_unique_pdf_assets': len(run['asset_checks']),
    }
    metrics['groups'] = {}
    for name, numbers in [('faa', range(1,5)), ('bluebook',range(5,9)), ('cross',range(9,13)), ('insufficient',range(13,16))]:
        group = [r for r in rows if r['number'] in numbers]
        metrics['groups'][name] = {'n': len(group),
            'fully_correct': sum(judgments[r['number']]['correctness'] == 'full' for r in group),
            'fully_supported_answers': sum(judgments[r['number']]['citation_support'] == 'full' for r in group),
            'answered': sum(r['response']['status'] == 'answered' for r in group)}
    return metrics


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--reviews', type=Path, default=Path('benchmarks/multi_library/reviews.json'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    reviews = json.loads(args.reviews.read_text())
    assert digest(args.run.read_bytes()) == reviews['run_sha256'], 'Judgments belong to another run'
    result = {'run_sha256': reviews['run_sha256'], 'metrics': score(json.loads(args.run.read_text()), reviews)}
    args.output.write_text(json.dumps(result, indent=2) + '\n')
