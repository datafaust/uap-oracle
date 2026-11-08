"""Preserve dense candidates and add BM25, with a larger-dense budget control."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from pgvector.psycopg import register_vector
from tokenizers import Tokenizer

from uap_oracle.api import _score
from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.evaluate import metrics, validate_dataset
from uap_oracle.glossary import prepare_query
from uap_oracle.query_hints import apply_hint
from uap_oracle.query_policy import formulations, fuse_reranked, union_candidates
from uap_oracle.rerank import rerank_model, reranker_identity
from uap_oracle.text_views import retrieve_spacing

PREVIOUS = Path('benchmarks/results/hybrid-176/20261108T143305276022Z/results.json')
DESIGN = Path('benchmarks/hybrid-union-design-20261108.md')
METHODS = ('dense10', 'dense20', 'union10_10')


def identity(rows):
    return {r['document_id'] for r in rows}


def main():
    helpers = runpy.run_path('benchmarks/diagnostics/q2/expanded_representation_probe.py')
    shared = runpy.run_path('benchmarks/diagnostics/hybrid/experiment.py')
    previous = json.loads(PREVIOUS.read_text())
    before = helpers['state']()
    assert before == previous['state_after']
    saved = json.loads(Path(previous['baseline']).read_text())
    dataset_path = Path('benchmarks/faa_questions.json')
    dataset = json.loads(dataset_path.read_text())
    validate_dataset(dataset)
    assert helpers['digest'](dataset_path.read_bytes()) == previous['dataset_sha256']
    assert model_version() == previous['embedding_version']
    verified, docs = [], []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        q0 = previous['details'][0]['query_preparations'][0]['embedding_text']
        docs = retrieve_spacing(conn, next(model().query_embed(q0)), model_version(),
                                dataset['collection_id'], 'narrative-sentences', 176)
        assert len(docs) == len(identity(docs)) == 176
        for r in docs:
            text, metadata, uri, sha = conn.execute(
                'SELECT c.text,c.metadata,a.storage_uri,a.sha256 FROM chunks c JOIN assets a USING(document_id) '
                "WHERE c.chunk_id=%s AND a.asset_type='original_pdf'", (r['chunk_id'],)).fetchone()
            pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (r['document_id'],)))
            assert text == r['passage'] == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']]
                                                    for s in metadata['page_spans'])
            assert all(r['page_start'] <= s['page_number'] <= r['page_end'] for s in metadata['page_spans'])
            assert sha == r['source']['sha256'] == helpers['digest'](Path(uri).read_bytes())
            verified.append({'chunk_id': r['chunk_id'], 'filename': r['source']['original_filename'], 'sha256': sha})
    docs.sort(key=lambda r: r['source']['original_filename'])
    canonical = {r['chunk_id']: r for r in docs}
    encoder = rerank_model()
    _score(dataset['questions'][0]['question'], docs[:10], 5)  # unmeasured warmup
    tokenizer = Tokenizer.from_str(encoder.model.tokenizer.to_str())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    original_tokenize = encoder.model.tokenize
    captures = []

    def score(query, pool):
        captured = []

        def capture(pairs, **kwargs):
            encodings = original_tokenize(pairs, **kwargs)
            for (q, passage), e in zip(pairs, encodings, strict=True):
                captured.append({'query': q, 'passage': passage,
                                 'active_ids': [t for t, mask in zip(e.ids, e.attention_mask, strict=True) if mask],
                                 'overflow': len(e.overflowing)})
            return encodings

        with patch.object(encoder.model, 'tokenize', side_effect=capture):
            ranked, meta = _score(query, pool, len(pool))
        assert len(captured) == len(pool)
        for inp, candidate in zip(captured, pool, strict=True):
            passage = candidate.get('derived_search_text', candidate['passage'])
            expected = tokenizer.encode(query, passage).ids
            assert inp['query'] == query and inp['passage'] == passage
            assert inp.pop('active_ids') == expected and inp['overflow'] == 0
            inp['tokens'] = len(expected)
            inp['passage_sha256'] = helpers['digest'](passage.encode())
        captures.extend(captured)
        return ranked, meta

    runs = {name: [] for name in METHODS}
    details, reference_pairs = [], 0
    for q, old, baseline in zip(dataset['questions'], previous['details'], saved['questions'], strict=True):
        assert q['number'] == old['number'] == baseline['number']
        forms = formulations(q['question'], 'follow-flights-v1')
        assert forms == old['formulations']
        dense_lists, lexical_lists, preparations = [], [], []
        for i, query in enumerate(forms):
            prep = apply_hint(query, prepare_query(query, 'aviation-v1'), 'aviation-v1')
            assert prep == old['query_preparations'][i]
            with connect() as conn:
                conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                register_vector(conn)
                dense = retrieve_spacing(conn, next(model().query_embed(prep['embedding_text'])), model_version(),
                                         dataset['collection_id'], 'narrative-sentences', 176)
            lexical, _ = shared['bm25'](prep['embedding_text'], docs)
            for method, ranked in (('dense', dense), ('bm25', lexical)):
                expected = old['conditions'][method]['first_stage_rankings'][i]
                assert [r['chunk_id'] for r in ranked] == [r['chunk_id'] for r in expected]
                assert max(abs(a['score'] - b['score']) for a, b in zip(ranked, expected, strict=True)) < 1e-6
            dense_lists.append(dense)
            lexical_lists.append(lexical)
            preparations.append(prep)
        dense_pool = union_candidates([r[:10] for r in dense_lists])
        pools = {'dense10': dense_pool, 'dense20': union_candidates([r[:20] for r in dense_lists]),
                 'union10_10': union_candidates([*[r[:10] for r in dense_lists],
                                                *[r[:10] for r in lexical_lists]])}
        assert identity(dense_pool) <= identity(pools['union10_10'])
        assert identity(dense_pool) <= identity(pools['dense20'])
        conditions = {}
        for method, pool in pools.items():
            passes = [score(query, pool) for query in forms]
            post = passes[0][0] if len(forms) == 1 else fuse_reranked([r for r, _ in passes], len(pool))
            rec = shared['record'](q, post[:5], pool)
            runs[method].append(rec)
            if method == 'dense10':
                expected_passes = old['conditions']['dense']['reranking_passes']
                for (_, meta), expected in zip(passes, expected_passes, strict=True):
                    assert [r['chunk_id'] for r in meta['candidates']] == [r['chunk_id'] for r in expected['candidates']]
                    for a, b in zip(meta['candidates'], expected['candidates'], strict=True):
                        assert abs(a['rerank_score'] - b['rerank_score']) < 1e-4
                        reference_pairs += 1
                assert [r['chunk_id'] for r in post[:5]] == [r['chunk_id'] for r in baseline['results']]
            conditions[method] = {'candidate_pool': pool, 'reranked_pool': post,
                                   'reranking_passes': [m for _, m in passes],
                                   'reranking_ms': sum(m['elapsed_ms'] for _, m in passes),
                                   'scored_pairs': len(pool) * len(forms)}
        drifts = {}
        for method in ('dense20', 'union10_10'):
            changes = []
            for base_pass, new_pass in zip(conditions['dense10']['reranking_passes'], conditions[method]['reranking_passes'], strict=True):
                scores = {r['chunk_id']: r['rerank_score'] for r in new_pass['candidates']}
                changes.extend(abs(r['rerank_score'] - scores[r['chunk_id']]) for r in base_pass['candidates'])
            drifts[method] = max(changes)
        branch_ranks = []
        for r in pools['union10_10']:
            branch_ranks.append({'document_id': r['document_id'],
                                 'dense_ranks': [next((i for i, c in enumerate(rs, 1) if c['document_id'] == r['document_id']), None)
                                                 for rs in dense_lists],
                                 'bm25_ranks': [next((i for i, c in enumerate(rs, 1) if c['document_id'] == r['document_id']), None)
                                                 for rs in lexical_lists]})
        details.append({'number': q['number'], 'formulations': forms, 'query_preparations': preparations,
                        'conditions': conditions, 'union_branch_ranks': branch_ranks,
                        'dense_candidates_preserved': True, 'maximum_common_score_changes': drifts})
        print('Completed union benchmark Q', q['number'], flush=True)
    screen = []
    for case in previous['relationship_screen']:
        dense = case['conditions']['dense']['first_stage_top10']
        lexical = case['conditions']['bm25']['first_stage_top10']
        target = 'synthetic-' + case['id'] if case['synthetic'] else next(
            r['document_id'] for r in docs if r['source']['original_filename'] == '237UAP00611.pdf')
        pools = {'dense10': dense, 'union10_10': union_candidates([dense, lexical])}
        assert identity(dense) <= identity(pools['union10_10'])
        conditions = {}
        for method, pool in pools.items():
            for r in pool:
                if not r.get('synthetic'):
                    assert r['passage'] == canonical[r['chunk_id']]['passage']
                else:
                    assert r['source']['system'] == 'SYNTHETIC' and 'asset_url' not in r['source']
            ranked, meta = score(case['query'], pool)
            rank = next((i for i, r in enumerate(ranked, 1) if r['document_id'] == target), None)
            if method == 'dense10':
                assert rank == case['conditions']['dense']['post_target_rank']
                assert [r['chunk_id'] for r in ranked] == [r['chunk_id'] for r in case['conditions']['dense']['reranked_top10']]
                assert max(abs(a['rerank_score'] - b['rerank_score']) for a, b in
                           zip(ranked, case['conditions']['dense']['reranked_top10'], strict=True)) < 1e-4
            conditions[method] = {'candidate_count': len(pool), 'target_in_pool': target in identity(pool),
                                   'target_reranked_rank': rank, 'candidate_pool': pool,
                                   'reranked_pool': ranked, 'reranking_metadata': meta}
        screen.append({'id': case['id'], 'query': case['query'], 'synthetic': case['synthetic'],
                       'expected_target_support': case['expected_target_support'], 'conditions': conditions})
        print('Completed union screen', case['id'], flush=True)
    summaries = {}
    for method, records in runs.items():
        summaries[method] = {'metrics': metrics(records, 5),
                             'candidate_hit_count': sum(any(s['rank'] is not None for s in r['candidate_known_source_ranks']) for r in records),
                             'changes_vs_dense10': [{'number': b['number'], 'before': a['first_known_rank'], 'after': b['first_known_rank']}
                                                   for a, b in zip(runs['dense10'], records) if a['first_known_rank'] != b['first_known_rank']],
                             'unique_candidates_total': sum(r['candidate_count'] for r in records),
                             'scored_pairs': sum(x['conditions'][method]['scored_pairs'] for x in details)}
    after = helpers['state']()
    assert before == after
    result = {'diagnostic_only': True, 'design': str(DESIGN), 'design_sha256': helpers['digest'](DESIGN.read_bytes()),
              'previous': str(PREVIOUS), 'previous_sha256': helpers['digest'](PREVIOUS.read_bytes()),
              'embedding_version': model_version(), 'reranker_identity': reranker_identity('minilm-v1'),
              'dataset_sha256': previous['dataset_sha256'], 'summaries': summaries, 'runs': runs,
              'details': details, 'relationship_screen': screen, 'verified_sources': verified,
              'controls': {'all_dense10_candidates_preserved': True, 'dense_reference_pairs_verified': reference_pairs,
                           'all_26_dense10_lists_reproduced': True, 'all_first_stage_branches_reproduced': True},
              'runtime_token_checks': {'pairs': len(captures), 'maximum_tokens': max(r['tokens'] for r in captures),
                                       'all_ids_equal_untruncated': True, 'inputs': captures},
              'timing_policy': 'One warm sequential instrumented pass per condition; reranking stage only, excludes retrieval/HTTP/model loading',
              'protected_state_unchanged': True, 'state_before': before, 'state_after': after}
    out = Path('benchmarks/results/hybrid-union-176') / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print('SAVED', out)
    print(json.dumps(summaries, indent=2))


if __name__ == '__main__':
    main()
