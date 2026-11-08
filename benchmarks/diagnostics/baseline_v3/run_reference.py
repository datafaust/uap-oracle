"""Freeze the reference, evaluate v3 once, and summarize groups from that run."""
import json
import runpy
from pathlib import Path
from statistics import median

from uap_oracle.db import connect
from uap_oracle.embeddings import model_version
from uap_oracle.evaluate import corpus_snapshot, evaluate, metrics

REFERENCE = Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
DATASET = Path('benchmarks/faa_questions_v3.json')


def main():
    helpers = runpy.run_path('benchmarks/diagnostics/q2/expanded_representation_probe.py')
    before = helpers['state']()
    dataset = json.loads(DATASET.read_text())
    reference = json.loads(REFERENCE.read_text())
    dataset_hash = helpers['digest'](DATASET.read_bytes())
    assert len(dataset['questions']) == 50
    assert dataset['questions'][:26] == reference['dataset']['questions']
    snapshot = corpus_snapshot(dataset['collection_id'])
    assert snapshot == reference['corpus'], 'Reference corpus changed'
    assert model_version() == reference['embedding']['version']
    root = Path('src/uap_oracle')
    assert all(helpers['digest']((root / name).read_bytes()) == digest
               for name, digest in reference['implementation_sha256'].items())
    settings = dict(limit=5, glossary='aviation-v1', retrieval='narrative-sentences',
                    reranker='minilm-v1', candidate_limit=10, query_policy='follow-flights-v1',
                    text_view='reviewed-spacing-v1', query_hint='aviation-v1')
    print('Frozen: 176 documents, 177 pages; exact reference snapshot/code/model; 50 questions.', flush=True)
    out, errors = evaluate(DATASET, output_dir=Path('benchmarks/results/baseline-v3-176'), **settings)
    run = json.loads((out / 'results.json').read_text())
    assert errors == 0 and run['corpus_unchanged']
    assert run['dataset_sha256'] == dataset_hash == helpers['digest'](DATASET.read_bytes())
    for key in ('embedding', 'query_preparation', 'retrieval', 'query_policy', 'text_view', 'query_hint',
                'implementation_sha256', 'corpus'):
        assert run[key] == reference[key], key
    assert {k: v for k, v in run['reranking'].items() if k != 'initialization_ms'} == {
        k: v for k, v in reference['reranking'].items() if k != 'initialization_ms'}
    pairs = 0
    for current, old in zip(run['questions'][:26], reference['questions'], strict=True):
        assert current['query_preparation'] == old['query_preparation']
        assert [r['chunk_id'] for r in current['results']] == [r['chunk_id'] for r in old['results']]
        assert current['known_source_ranks'] == old['known_source_ranks']
        new_passes = current['reranking'].get('passes', [current['reranking']])
        old_passes = old['reranking'].get('passes', [old['reranking']])
        for new, previous in zip(new_passes, old_passes, strict=True):
            for a, b in zip(new['candidates'], previous['candidates'], strict=True):
                assert a['chunk_id'] == b['chunk_id']
                assert abs(a['score'] - b['score']) < 1e-6
                assert abs(a['rerank_score'] - b['rerank_score']) < 1e-4
                pairs += 1
    verified = []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        cache = {}
        for q in run['questions']:
            for r in q['results']:
                cid = r['chunk_id']
                if cid not in cache:
                    text, metadata, did, start, end, filename, docsha, uri, assetsha, asset_id = conn.execute(
                        'SELECT c.text,c.metadata,c.document_id,c.page_start,c.page_end,d.original_filename,'
                        'd.sha256,a.storage_uri,a.sha256,a.asset_id FROM chunks c '
                        'JOIN documents d USING(document_id) JOIN assets a USING(document_id) '
                        "WHERE c.chunk_id=%s AND a.asset_type='original_pdf'", (cid,)).fetchone()
                    pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (did,)))
                    assert text == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']]
                                             for s in metadata['page_spans'])
                    assert all(start <= s['page_number'] <= end for s in metadata['page_spans'])
                    assert docsha == assetsha == helpers['digest'](Path(uri).read_bytes())
                    cache[cid] = (text, did, start, end, filename, assetsha, asset_id)
                text, did, start, end, filename, sha, asset_id = cache[cid]
                assert r['passage'] == text
                assert (r['document_id'], r['page_start'], r['page_end'], r['source']['original_filename'],
                        r['source']['sha256'], r['source']['asset_url']) == (did, start, end, filename, sha, f'/api/assets/{asset_id}')
                verified.append({'question': q['number'], 'chunk_id': cid})
    groups = {}
    definitions = dataset['evaluation_groups'] + [{'group_id': 'all_50', 'question_numbers': list(range(1, 51))}]
    for group in definitions:
        records = [q for q in run['questions'] if q['number'] in group['question_numbers']]
        m = metrics(records, 5)
        groups[group['group_id']] = {
            'question_numbers': group['question_numbers'], 'metrics': m,
            'hits': {str(k): sum(any(s['rank'] is not None and s['rank'] <= k for s in q['known_source_ranks'])
                                for q in records) for k in (1, 3, 5)},
            'candidate_hits': sum(any(s['rank'] is not None for s in q['candidate_known_source_ranks']) for q in records),
            'misses': [q['number'] for q in records if q['first_known_rank'] is None],
            'median_query_ms': median(q['elapsed_ms'] for q in records)}
    q46 = next(q for q in run['questions'] if q['number'] == 46)
    q46_check = {'known_source_ranks': q46['known_source_ranks'], 'both_pages_in_returned_passages': all(
        any(r['source']['original_filename'] == s['filename'] and r['page_start'] <= s['page'] <= r['page_end']
            and all(quote in r['passage'] for quote in s['evidence']) for r in q46['results'])
        for s in q46['known_supporting_sources'])}
    after = helpers['state']()
    assert before == after
    checks = {'reference': str(REFERENCE), 'reference_sha256': helpers['digest'](REFERENCE.read_bytes()),
              'settings': settings, 'dataset_sha256': dataset_hash, 'groups': groups,
              'all_26_reference_lists_reproduced': True, 'reference_candidate_pairs_verified': pairs,
              'verified_returned_passage_count': len(verified), 'verified_unique_chunks': len(cache),
              'q46_separate_page_check': q46_check,
              'protected_state_unchanged': True, 'state_before': before, 'state_after': after}
    (out / 'grouped-results.json').write_text(json.dumps(checks, indent=2) + '\n')
    lines = ['# V3 grouped baseline', '', '| Group | Hits @1 | Hits @3 | Hits @5 | MRR @5 | Coverage @5 | Candidate hits |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for name, g in groups.items():
        n = g['metrics']['question_count']
        lines.append(f"| {name} | {g['hits']['1']}/{n} | {g['hits']['3']}/{n} | {g['hits']['5']}/{n} | "
                     f"{g['metrics']['mean_reciprocal_rank']:.4f} | {100*g['metrics']['mean_known_source_coverage']:.2f}% | {g['candidate_hits']}/{n} |")
    lines.extend(['', 'Groups derived from one saved evaluation; no additional searches.', '',
                  'Labels are incomplete and source-derived development data, not an independent holdout.', '',
                  'Q46 full evidence on both returned pages: ' + str(q46_check['both_pages_in_returned_passages'])])
    (out / 'grouped-summary.md').write_text('\n'.join(lines) + '\n')
    print('SAVED', out, flush=True)
    print(json.dumps(groups, indent=2))
    print('Q46', q46_check, 'Verified returned passages', len(verified), 'Protected state unchanged')


if __name__ == '__main__':
    main()
