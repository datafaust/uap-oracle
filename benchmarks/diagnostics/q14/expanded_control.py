"""Reproduce Q14's saved ten-candidate control and inspect actual tokenized input."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from tokenizers import Tokenizer

from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.rerank import rerank_model, rerank_results
from uap_oracle.text_views import spacing_view

BASELINE = Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
TABLES = ('collections', 'documents', 'pages', 'chunks', 'chunk_embeddings',
          'sentence_embeddings', 'assets', 'processing_runs', 'processing_events')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def state():
    with connect() as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        tables = {name: sha('\n'.join(sorted(r[0] for r in conn.execute(
            f'SELECT row_to_json(t)::text FROM {name} t'))).encode()) for name in TABLES}
    paths = list(Path('src').rglob('*.py')) + list(Path('migrations').glob('*.sql'))
    paths += [Path('benchmarks/faa_questions.json'), Path('pyproject.toml'), Path('uv.lock')]
    paths += list(Path('data/assets').rglob('*.pdf'))
    paths += list(Path('data/raw/nara/493468575/pdfs').glob('*.pdf'))
    return {'tables': tables, 'files': {str(p): sha(p.read_bytes()) for p in sorted(paths)}}


def main():
    before = state()
    run = json.loads(BASELINE.read_text())
    q = next(q for q in run['questions'] if q['number'] == 14)
    live = search(q=q['question'], limit=5, collection_id=run['collection_id'],
                  glossary='aviation-v1', retrieval='narrative-sentences',
                  reranker='minilm-v1', candidate_limit=10,
                  query_policy='follow-flights-v1', text_view='reviewed-spacing-v1',
                  query_hint='aviation-v1')
    assert live['query_preparation'] == q['query_preparation']
    assert not live['query_policy']['matched']
    assert [x['chunk_id'] for x in live['results']] == [x['chunk_id'] for x in q['results']]
    assert [x['chunk_id'] for x in live['reranking']['candidates']] == [x['chunk_id'] for x in q['reranking']['candidates']]
    pool = []
    with connect() as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        for candidate in q['reranking']['candidates']:
            row = conn.execute(
                'SELECT c.text,c.metadata,c.document_id,c.page_start,c.page_end,d.original_filename,'
                'd.sha256,a.storage_uri,a.sha256 FROM chunks c JOIN documents d USING(document_id) '
                'JOIN assets a USING(document_id) WHERE c.chunk_id=%s '
                "AND a.asset_type='original_pdf'", (candidate['chunk_id'],)).fetchone()
            text, metadata, doc, start, end, filename, original_sha, uri, asset_sha = row
            assert (doc,start,end,filename) == (candidate['document_id'],candidate['page_start'],
                                              candidate['page_end'],candidate['source']['original_filename'])
            assert original_sha == asset_sha == sha(Path(uri).read_bytes())
            parts = []
            for span in metadata['page_spans']:
                page = conn.execute('SELECT text FROM pages WHERE document_id=%s AND page_number=%s',
                                    (doc,span['page_number'])).fetchone()[0]
                assert start <= span['page_number'] <= end
                parts.append(page[span['char_start']:span['char_end']])
            assert '\n'.join(parts) == text
            derived, _, edits = spacing_view(text)
            assert not edits, 'Control pool unexpectedly requires derived text'
            pool.append({**candidate, 'passage': derived})

    encoder = rerank_model()
    tokenizer = Tokenizer.from_str(encoder.model.tokenizer.to_str())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    captured = []
    original_tokenize = encoder.model.tokenize

    def capture(pairs, **kwargs):
        encodings = original_tokenize(pairs, **kwargs)
        for (query, passage), encoding in zip(pairs, encodings, strict=True):
            expected = tokenizer.encode(query, passage)
            active_ids = [token for token,mask in zip(encoding.ids,encoding.attention_mask,strict=True) if mask]
            assert active_ids == expected.ids
            assert not encoding.overflowing
            captured.append({'query': query, 'passage': passage,
                             'passage_sha256': sha(passage.encode()),
                             'untruncated_pair_tokens': len(expected.ids),
                             'runtime_active_tokens': len(active_ids),
                             'token_ids_equal_untruncated_input': True,
                             'overflow_encodings': len(encoding.overflowing)})
        return encodings

    with patch.object(encoder.model, 'tokenize', side_effect=capture):
        ranked, metadata = rerank_results(q['question'], pool, 10)
    assert len(captured) == 10
    assert all(c['query'] == q['question'] for c in captured)
    assert [c['passage'] for c in captured] == [c['passage'] for c in pool]
    assert [c['untruncated_pair_tokens'] for c in captured] == q['reranking']['pair_token_counts']
    for current, stored, actual in zip(metadata['candidates'],q['reranking']['candidates'],
                                       live['reranking']['candidates'],strict=True):
        assert abs(current['rerank_score'] - stored['rerank_score']) < 1e-4
        assert abs(actual['rerank_score'] - stored['rerank_score']) < 1e-4
        assert abs(actual['score'] - stored['score']) < 1e-6
    expected_order = sorted(q['reranking']['candidates'],key=lambda c:(-c['rerank_score'],c['retrieval_rank']))
    assert [x['chunk_id'] for x in ranked] == [x['chunk_id'] for x in expected_order]
    rank, target = next((i,c) for i,c in enumerate(ranked,1)
                        if c['source']['original_filename']=='237UAP00604.pdf')
    assert rank == 7 and target['retrieval_rank'] == 9
    after = state()
    assert before == after
    out = Path('benchmarks/results/q14-expanded-control') / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    result = {'diagnostic_only': True, 'baseline': str(BASELINE), 'baseline_sha256': sha(BASELINE.read_bytes()),
              'question': q['question'], 'query_preparation': live['query_preparation'],
              'control_api_response': live, 'fixed_pool_ranking': ranked,
              'reranker_metadata': metadata, 'captured_model_inputs': captured,
              'target_final_rank': rank, 'target_retrieval_rank': target['retrieval_rank'],
              'all_scores_reproduced_tolerance': 1e-4, 'no_truncation': True,
              'state_before': before, 'state_after': after, 'protected_state_unchanged': True}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Saved',out)
    for i,c in enumerate(ranked,1):
        print(i,c['source']['original_filename'],'retrieval',c['retrieval_rank'],
              'score',round(c['rerank_score'],6),'tokens',metadata['pair_token_counts'][c['retrieval_rank']-1])
    print('Actual query:', captured[0]['query'])
    print('Target model input:',next(c for c in captured if c['passage']==target['passage']))
    print('Max pair tokens:', max(c['untruncated_pair_tokens'] for c in captured))
    print('Exact input token IDs, full candidate ordering, scores and protected state verified')


if __name__ == '__main__':
    main()
