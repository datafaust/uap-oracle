"""Original Q25 through API retrieval/reranking at candidate depths 10, 25, 50."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from pgvector.psycopg import register_vector
from tokenizers import Tokenizer

from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.rerank import rerank_model, rerank_results
from uap_oracle.text_views import retrieve_spacing

BASELINE = Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
AUDIT = Path('benchmarks/results/q25-representation-audit/20261108T140726185202Z/results.json')
TARGET = '237UAP00636.pdf'


def main():
    helpers = runpy.run_path('benchmarks/diagnostics/q2/expanded_representation_probe.py')
    before = helpers['state']()
    prior = json.loads(AUDIT.read_text())
    assert before == prior['state_after']
    saved = json.loads(BASELINE.read_text())
    q = next(q for q in saved['questions'] if q['number'] == 25)
    assert model_version() == prior['version']
    vector = next(model().query_embed(q['query_preparation']['embedding_text']))
    verified = []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        full = retrieve_spacing(conn, vector, model_version(), saved['collection_id'],
                                'narrative-sentences', 176)
        assert [r['chunk_id'] for r in full] == [r['chunk_id'] for r in prior['rankings']['combined']]
        assert max(abs(a['score'] - b['score']) for a, b in zip(full, prior['rankings']['combined'])) < 1e-6
        for item in full[:50]:
            row = conn.execute('SELECT c.text,c.metadata,c.document_id,c.page_start,c.page_end,'
                               'd.original_filename,d.sha256,a.storage_uri,a.sha256 '
                               'FROM chunks c JOIN documents d USING(document_id) JOIN assets a USING(document_id) '
                               "WHERE c.chunk_id=%s AND a.asset_type='original_pdf'", (item['chunk_id'],)).fetchone()
            text, metadata, did, start, end, filename, docsha, uri, assetsha = row
            assert text == item['passage']
            assert (did, start, end, filename) == (item['document_id'], item['page_start'], item['page_end'],
                                                   item['source']['original_filename'])
            assert docsha == assetsha == item['source']['sha256'] == helpers['digest'](Path(uri).read_bytes())
            pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (did,)))
            assert all(start <= s['page_number'] <= end for s in metadata['page_spans'])
            assert '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']]
                             for s in metadata['page_spans']) == text
            verified.append({'chunk_id': item['chunk_id'], 'filename': filename, 'sha256': assetsha})
    encoder = rerank_model()
    # One unmeasured ten-passage inference warmup; same actual API passage preparation.
    rerank_results(q['question'], [{**r, 'passage': r.get('derived_search_text', r['passage'])}
                                 for r in full[:10]], 5)
    tokenizer = Tokenizer.from_str(encoder.model.tokenizer.to_str())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    original_tokenize = encoder.model.tokenize
    runs = []
    for depth in (10, 25, 50):
        captured = []

        def capture(pairs, **kwargs):
            encodings = original_tokenize(pairs, **kwargs)
            for (query, passage), enc in zip(pairs, encodings, strict=True):
                captured.append({'query': query, 'passage': passage,
                                 'active_token_ids': [t for t, m in zip(enc.ids, enc.attention_mask, strict=True) if m],
                                 'overflow_count': len(enc.overflowing)})
            return encodings

        with patch.object(encoder.model, 'tokenize', side_effect=capture):
            started = perf_counter()
            response = search(q=q['question'], limit=5, collection_id=saved['collection_id'],
                              glossary='aviation-v1', retrieval='narrative-sentences',
                              reranker='minilm-v1', candidate_limit=depth,
                              query_policy='follow-flights-v1', text_view='reviewed-spacing-v1',
                              query_hint='aviation-v1')
            elapsed_ms = (perf_counter() - started) * 1000
        assert response['query_preparation'] == q['query_preparation']
        assert not response['query_policy']['matched']
        candidates = response['reranking']['candidates']
        assert len(candidates) == len(captured) == depth
        assert [c['chunk_id'] for c in candidates] == [r['chunk_id'] for r in full[:depth]]
        for c, item, inp in zip(candidates, full[:depth], captured, strict=True):
            assert abs(c['score'] - item['score']) < 1e-6
            assert inp['query'] == q['question']
            assert inp['passage'] == item.get('derived_search_text', item['passage'])
            expected = tokenizer.encode(inp['query'], inp['passage']).ids
            assert expected == inp['active_token_ids'] and inp['overflow_count'] == 0
            inp['untruncated_pair_tokens'] = len(expected)
            inp['token_ids_equal_untruncated'] = True
        ordered = sorted(candidates, key=lambda c: (-c['rerank_score'], c['retrieval_rank']))
        assert [c['chunk_id'] for c in ordered[:5]] == [r['chunk_id'] for r in response['results']]
        if depth == 10:
            assert [r['chunk_id'] for r in response['results']] == [r['chunk_id'] for r in q['results']]
            assert max(abs(a['rerank_score'] - b['rerank_score'])
                       for a, b in zip(candidates, q['reranking']['candidates'])) < 1e-4
        target_rank = next((i for i, c in enumerate(ordered, 1)
                            if c['source']['original_filename'] == TARGET), None)
        runs.append({'candidate_limit': depth, 'response': response, 'full_reranked_pool': ordered,
                     'target_pool_rank': next((i for i, c in enumerate(candidates, 1)
                                              if c['source']['original_filename'] == TARGET), None),
                     'target_reranked_rank': target_rank, 'target_in_final_five': target_rank is not None and target_rank <= 5,
                     'api_function_elapsed_ms': elapsed_ms, 'captured_inputs': captured})
    drift = []
    for a, b in zip(runs, runs[1:]):
        b_scores = {c['chunk_id']: c['rerank_score'] for c in b['full_reranked_pool']}
        drift.append({'depths': [a['candidate_limit'], b['candidate_limit']],
                      'maximum_common_candidate_score_change': max(abs(c['rerank_score'] - b_scores[c['chunk_id']])
                                                                  for c in a['full_reranked_pool'])})
    after = helpers['state']()
    assert before == after
    result = {'diagnostic_only': True, 'question': q['question'], 'baseline': str(BASELINE),
              'baseline_sha256': helpers['digest'](BASELINE.read_bytes()), 'audit': str(AUDIT),
              'embedding_version': model_version(), 'full_retrieval': full, 'runs': runs,
              'common_candidate_score_changes': drift, 'verified_source_chunks': verified,
              'timing_policy': 'One warm call per depth, sequential 10/25/50; excludes model initialization '
                               'and post-call input validation; includes token capture overhead; API function, not HTTP',
              'warmup': 'One unmeasured ten-passage reranker call',
              'controls': {'saved_ten_candidate_control_reproduced': True,
                           'all_depths_match_full_retrieval_prefix': True, 'all_runtime_token_ids_untruncated': True,
                           'all_50_chunks_page_spans_and_original_hashes_verified': True},
              'protected_state_unchanged': True, 'state_before': before, 'state_after': after}
    out = Path('benchmarks/results/q25-candidate-depth') / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print('Saved', out)
    for r in runs:
        print('DEPTH', r['candidate_limit'], 'target pool', r['target_pool_rank'],
              'target reranked', r['target_reranked_rank'], 'API ms', r['api_function_elapsed_ms'],
              'rerank ms', r['response']['reranking']['elapsed_ms'])
        print('TOP5', [(i, c['source']['original_filename'], c['retrieval_rank'], c['rerank_score'])
                       for i, c in enumerate(r['full_reranked_pool'][:5], 1)])
        if r['target_reranked_rank']:
            print('TARGET', r['full_reranked_pool'][r['target_reranked_rank'] - 1])
    print('Score changes', drift)
    print('Max tokens', max(i['untruncated_pair_tokens'] for r in runs for i in r['captured_inputs']))
    print('Protected state unchanged')


if __name__ == '__main__':
    main()
