"""Controlled Q20 military-hint on/off comparison through the API search path."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path

from pgvector.psycopg import register_vector

from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.text_views import retrieve_spacing


def main():
    helpers=runpy.run_path('benchmarks/diagnostics/q14/expanded_control.py')
    before=helpers['state']()
    baseline=Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
    saved=json.loads(baseline.read_text())
    q=next(x for x in saved['questions'] if x['number']==20)
    runs=[]
    for hint in ('aviation-v1','off'):
        response=search(q=q['question'],limit=5,collection_id=saved['collection_id'],
                        glossary='aviation-v1',retrieval='narrative-sentences',
                        reranker='minilm-v1',candidate_limit=10,
                        query_policy='follow-flights-v1',text_view='reviewed-spacing-v1',
                        query_hint=hint)
        assert not response['query_policy']['matched']
        vector=next(model().query_embed(response['query_preparation']['embedding_text']))
        with connect() as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            register_vector(conn)
            ranked=retrieve_spacing(conn,vector,model_version(),saved['collection_id'],
                                    'narrative-sentences',176)
        assert [x['chunk_id'] for x in ranked[:10]]==[x['chunk_id'] for x in response['reranking']['candidates']]
        rank,target=next((i,x) for i,x in enumerate(ranked,1)
                         if x['source']['original_filename']=='237UAP00605.pdf')
        final_rank=next((i for i,x in enumerate(response['results'],1)
                         if x['document_id']==target['document_id']),None)
        if hint=='aviation-v1':
            assert response['query_preparation']==q['query_preparation']
            assert [x['chunk_id'] for x in response['results']]==[x['chunk_id'] for x in q['results']]
            for a,b in zip(response['reranking']['candidates'],q['reranking']['candidates'],strict=True):
                assert a['chunk_id']==b['chunk_id']
                assert abs(a['score']-b['score'])<1e-6
                assert abs(a['rerank_score']-b['rerank_score'])<1e-4
        runs.append({'hint':hint,'response':response,'full_retrieval':ranked,
                     'target_retrieval_rank':rank,'target_retrieval_score':target['score'],
                     'target_in_candidate_pool':rank<=10,'target_final_rank':final_rank,
                     'cutoff_score':ranked[9]['score']})
        print('\nHINT',hint,'target retrieval rank',rank,'score',target['score'],
              'in pool',rank<=10,'final rank',final_rank,'cutoff',ranked[9]['score'])
        print('EMBEDDING QUERY',response['query_preparation']['embedding_text'])
        print('CANDIDATES',[(i,x['source']['original_filename'],round(x['score'],6))
                            for i,x in enumerate(ranked[:10],1)])
        print('FINAL',[(i,x['source']['original_filename'],round(x['rerank_score'],6))
                       for i,x in enumerate(response['results'],1)])
    first,second=runs
    assert first['response']['reranking']['revision']==second['response']['reranking']['revision']
    assert first['response']['reranking']['query_input']==second['response']['reranking']['query_input']=='original_question'
    on_ids={x['chunk_id'] for x in first['full_retrieval'][:10]}
    off_ids={x['chunk_id'] for x in second['full_retrieval'][:10]}
    after=helpers['state']()
    assert before==after
    out=Path('benchmarks/results/q20-hint-comparison')/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out/'results.json').write_text(json.dumps({'diagnostic_only':True,'question':q['question'],
        'baseline':str(baseline),'baseline_sha256':helpers['sha'](baseline.read_bytes()),
        'runs':runs,'candidate_overlap':len(on_ids&off_ids),
        'protected_state_unchanged':True,'state_before':before,'state_after':after},indent=2)+'\n')
    print('Candidate overlap',len(on_ids&off_ids),'of 10')
    print('Saved',out,'; protected state unchanged')


if __name__=='__main__':
    main()
