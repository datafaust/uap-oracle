"""Read-only, image-labeled evaluation of the existing standard top-five search."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from uap_oracle.api import search
from uap_oracle.bluebook_pilot import sha_file
from uap_oracle.db import connect
from uap_oracle.evaluate import corpus_snapshot


def metrics(ranks):
    return {'questions': len(ranks),
            'hit_at_1': sum(r == 1 for r in ranks) / len(ranks),
            'hit_at_5': sum(r is not None for r in ranks) / len(ranks),
            'mrr_at_5': sum(1 / r if r is not None else 0 for r in ranks) / len(ranks)}


def first_rank(results, expected, *, case_only=False):
    return next((r['rank'] for r in results if any(
        r['case_naid'] == p['case_naid'] and (case_only or r['object_id'] == p['object_id'])
        for p in expected)), None)


def run(questions_path, output):
    dataset = json.loads(questions_path.read_bytes())
    questions = dataset['questions']
    if (Counter(q['category'] for q in questions) != {'direct': 5, 'semantic': 5, 'difficult': 5}
            or len({q['number'] for q in questions}) != 15):
        raise ValueError('expected 15 distinct questions, five per category')
    images = {p['jpg_path']: p['jpg_sha256'] for q in questions for p in q['expected_pages']}
    for path, digest in images.items():
        if sha_file(Path(path)) != digest:
            raise ValueError(f'original JPG hash differs: {path}')
    collection = dataset['collection_id']
    before = corpus_snapshot(collection)
    if (before['document_count'], before['chunk_count']) != (45, 58):
        raise ValueError('expected existing 45-page, 58-chunk pilot')
    # Labels are grounded in images. Validate identity against database provenance,
    # without requiring the correct words to exist in OCR (that would bias labels).
    with connect() as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        for q in questions:
            for p in q['expected_pages']:
                rows = conn.execute(
                    'SELECT quality_metadata FROM pages JOIN documents USING(document_id) '
                    'WHERE collection_id=%s AND original_filename=%s',
                    (collection, f"{p['case_naid']}/{p['object_id']}.derived.pdf")).fetchall()
                if len(rows) != 1 or any(rows[0][0][key] != p[key]
                                         for key in ('case_naid', 'object_id', 'case_page_number')):
                    raise ValueError(f'page identity differs: {p}')
                if rows[0][0]['sha256'] != p['jpg_sha256']:
                    raise ValueError('indexed JPG hash differs from label')
    records = []
    started = datetime.now(timezone.utc).isoformat()
    for q in questions:
        response = search(q=q['question'], limit=5, collection_id=collection)
        results = []
        for rank, item in enumerate(response['results'], 1):
            p, = item['source_pages']
            if p['verification_status'] != 'unverified':
                raise ValueError('unexpected transcription status')
            results.append({'rank': rank, 'case_naid': p['case_naid'], 'object_id': p['object_id'],
                            'case_page_number': p['case_page_number'], 'score': item['score'],
                            'chunk_id': item['chunk_id']})
        if len(results) != 5:
            raise ValueError('incomplete top-five result set')
        record = {**q, 'results': results,
                  'page_rank': first_rank(results, q['expected_pages']),
                  'case_rank': first_rank(results, q['expected_pages'], case_only=True),
                  'query_preparation': response['query_preparation']}
        records.append(record)
        print(f"Q{q['number']:02}: page={record['page_rank']}, case={record['case_rank']}", flush=True)
    if corpus_snapshot(collection) != before:
        raise RuntimeError('corpus changed during evaluation')
    if any(sha_file(Path(path)) != digest for path, digest in images.items()):
        raise RuntimeError('source JPG changed during evaluation')
    summaries = {}
    for group in ('all', 'direct', 'semantic', 'difficult'):
        subset = [r for r in records if group == 'all' or r['category'] == group]
        summaries[group] = {level: metrics([r[f'{level}_rank'] for r in subset])
                            for level in ('page', 'case')}
    result = {'started_at': started, 'dataset_sha256': sha_file(questions_path),
              'runner_sha256': sha_file(Path(__file__)),
              'implementation_sha256': {name: sha_file(Path('src/uap_oracle') / name)
                                        for name in ('api.py', 'settings.py', 'embeddings.py',
                                                     'chunk.py', 'retrieval.py', 'glossary.py')},
              'execution': 'existing API search, standard defaults, limit=5, pilot collection filter',
              'mrr_definition': 'MRR@5; absent relevant page/case contributes zero',
              'case_definition': 'first relevant catalog case in original five page slots; no deduplication or reranking',
              'corpus': {k: v for k, v in before.items() if k != 'documents'},
              'corpus_snapshot_sha256': hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
              'corpus_unchanged': True, 'label_jpgs_unchanged': True,
              'settings': {k: response[k] for k in ('retrieval', 'reranking', 'query_policy', 'text_view', 'query_hint')},
              'metrics': summaries, 'questions': records}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(summaries, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--questions', type=Path, default=Path('benchmarks/bluebook_ranking_15.json'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.questions, args.output)
