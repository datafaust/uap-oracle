"""Frozen Q3 ten-versus-twenty candidate comparison, final five fixed."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient
from pgvector.psycopg import register_vector

from uap_oracle.api import app
from uap_oracle.db import connect
from uap_oracle.embeddings import embed_queries, model_version
from uap_oracle.rerank import rerank_model, reranker_identity
from uap_oracle.text_views import retrieve_spacing
from uap_oracle.token_budget import untruncated

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / 'benchmarks/results/token-safe-575-reference/20261108T191834108334Z/v4-label-score.json'
TARGET = '237UAP00005.pdf'
AUDIT = ROOT / 'benchmarks/results/q3-initial-audit/20261109T005334382434Z/results.json'


def main():
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    before = helpers['protected_state']()
    files = [BASE, AUDIT, Path(__file__).resolve(), ROOT / 'benchmarks/q3-candidate-depth-design-20261108.md', ROOT / 'benchmarks/faa_questions_v7.json']
    frozen = {str(p): helpers['sha'](p.read_bytes()) for p in files}
    base = json.loads(BASE.read_text()); q = next(q for q in base['questions'] if q['number'] == 3)
    audit = json.loads(AUDIT.read_text())
    assert before['tables'] == audit['state_after']['tables']
    identity = reranker_identity('minilm-v1')
    for key in ('model', 'revision', 'runtime', 'provider', 'threads', 'max_pair_tokens'):
        assert identity[key] == q['reranking'][key]
    out = ROOT / 'benchmarks/results/q3-candidate-depth' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out/'frozen-inputs.json').write_text(json.dumps(dict(frozen_files=frozen, question=q['question'],
        model=identity, depths=[10,20], final_limit=5,
        design=(ROOT/'benchmarks/q3-candidate-depth-design-20261108.md').read_text()),indent=2)+'\n')
    print('FROZEN', out, flush=True)
    assert model_version() == base['embedding']['version']
    vector = embed_queries([q['query_preparation']['embedding_text']])[0]
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'); register_vector(conn)
        full = retrieve_spacing(conn, vector, model_version(), base['collection_id'], 'narrative-sentences', 575)
    assert len(full) == 575
    assert [r['source']['original_filename'] for r in full] == [r['filename'] for r in audit['rankings']['combined']]
    assert max(abs(a['score']-b['score']) for a,b in zip(full,audit['rankings']['combined'],strict=True)) < 1e-6
    for current, saved in zip(full[:10], q['reranking']['candidates'], strict=True):
        assert current['chunk_id'] == saved['chunk_id'] and abs(current['score']-saved['score']) < 1e-6
    target_rank = next(i for i,r in enumerate(full,1) if r['source']['original_filename'] == TARGET)
    assert target_rank == 19
    client = TestClient(app); encoder = rerank_model().model
    tokenizer = untruncated(encoder.tokenizer); original = encoder.tokenize
    runs = []
    for depth in (10, 20):
        captured = []
        def capture(pairs, **kwargs):
            encodings = original(pairs, **kwargs)
            for (query, passage), encoding in zip(pairs, encodings, strict=True):
                expected = tokenizer.encode(query, passage)
                active = [i for i, mask in zip(encoding.ids, encoding.attention_mask, strict=True) if mask]
                assert active == expected.ids
                assert not encoding.overflowing and len(active) <= identity['max_pair_tokens']
                captured.append({'query': query, 'passage_sha256': helpers['sha'](passage.encode()),
                                 'active_token_ids': active, 'tokens': len(active), 'matches_untruncated': True})
            return encodings
        start = perf_counter()
        with patch.object(encoder, 'tokenize', capture):
            response = client.get('/api/search', params=dict(q=q['question'], limit=5,
                collection_id=base['collection_id'], glossary='aviation-v1', retrieval='narrative-sentences',
                reranker='minilm-v1', candidate_limit=depth, query_policy='follow-flights-v1',
                text_view='reviewed-spacing-v1', query_hint='aviation-v1', context='off'))
        elapsed = (perf_counter()-start)*1000
        assert response.status_code == 200, response.text
        result = response.json(); candidates = result['reranking']['candidates']
        assert [r['chunk_id'] for r in candidates] == [r['chunk_id'] for r in full[:depth]]
        assert result['query_preparation'] == q['query_preparation']
        assert len(captured) == depth
        ranked = sorted(candidates, key=lambda r: (-r['rerank_score'], r['retrieval_rank']))
        position = next((i for i,r in enumerate(ranked,1) if r['source']['original_filename'] == TARGET), None)
        target = next((r for r in ranked if r['source']['original_filename'] == TARGET), None)
        others = [r for r in ranked if r['source']['original_filename'] != TARGET]
        margin = target['rerank_score']-others[4]['rerank_score'] if target else None
        if depth == 10:
            assert [r['chunk_id'] for r in result['results']] == [r['chunk_id'] for r in q['results']]
            assert max(abs(a['rerank_score']-b['rerank_score']) for a,b in zip(candidates,q['reranking']['candidates'],strict=True)) < 1e-4
        runs.append({'candidate_depth': depth, 'http_status': response.status_code, 'elapsed_ms': elapsed,
            'target_first_stage_rank': target_rank, 'target_reranked_pool_rank': position,
            'target_score': target['rerank_score'] if target else None,
            'target_margin_over_fifth_other': margin,
            'target_in_final_five': any(r['source']['original_filename'] == TARGET for r in result['results']),
            'response': result, 'runtime_pairs': captured})
    scores = [{r['chunk_id']: r['rerank_score'] for r in run['response']['reranking']['candidates']} for run in runs]
    maximum_delta = max(abs(value-scores[1][cid]) for cid,value in scores[0].items())
    assert maximum_delta < 1e-4
    # Verify every candidate (including non-returned target) and returned asset bytes.
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for result in full[:20]:
            text, metadata, did, start, end, uri, digest = conn.execute('SELECT c.text,c.metadata,c.document_id,c.page_start,c.page_end,a.storage_uri,a.sha256 '
                "FROM chunks c JOIN assets a USING(document_id) WHERE c.chunk_id=%s AND a.asset_type='original_pdf'", (result['chunk_id'],)).fetchone()
            pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (did,)))
            assert text == result['passage'] == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in metadata['page_spans'])
            assert (did,start,end) == (result['document_id'],result['page_start'],result['page_end'])
            assert digest == helpers['sha'](Path(uri).read_bytes()) == result['source']['sha256']
            with pymupdf.open(uri) as pdf:
                for page in {s['page_number'] for s in metadata['page_spans']}:
                    assert pdf[page-1].get_text(sort=True) == pages[page]
            response = client.get(result['source']['asset_url'])
            assert response.status_code == 200 and helpers['sha'](response.content) == digest
    after = helpers['protected_state'](); assert before == after
    assert frozen == {str(p): helpers['sha'](p.read_bytes()) for p in files}
    report = {'question': q['question'], 'target': TARGET, 'frozen_files': frozen, 'runs': runs,
        'shared_candidate_max_score_difference': maximum_delta, 'verified_candidate_assets_and_source_spans': 20,
        'protected_state_unchanged': True, 'state_before': before, 'state_after': after,
        'scope': 'Only candidate depth changes 10 to 20; final five fixed. Two actual endpoint calls; no tuning, labels, index or database writes.'}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print('SAVED',out)
    for run in runs:
        print(json.dumps({k:run[k] for k in ['candidate_depth','http_status','elapsed_ms','target_first_stage_rank','target_reranked_pool_rank','target_in_final_five']}))
        print('FINAL FIVE',[(r['source']['original_filename'],r['rerank_score']) for r in run['response']['results']])
    print('COMMON SCORE DELTA',maximum_delta)
    print('MAX PAIR TOKENS',max(p['tokens'] for run in runs for p in run['runtime_pairs']))


if __name__ == '__main__': main()
