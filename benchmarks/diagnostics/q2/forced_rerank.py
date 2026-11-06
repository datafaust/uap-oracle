"""Diagnostic-only: inject Q2's labeled source into a fixed pool, without counting a retrieval gain."""
import json
from pathlib import Path

from uap_oracle.db import connect
from uap_oracle.rerank import rerank_results

path=Path('benchmarks/results/q2-spacing-sentences-20261106T193455957447Z/results.json')
run=json.loads(path.read_text())
q=next(q for q in run['runs']['control']['questions'] if q['number']==2)
with connect() as conn:
    conn.execute('SET TRANSACTION READ ONLY')
    chunks={id:text for id,text in conn.execute('SELECT chunk_id,text FROM chunks')}
pool=[{**item,'passage':chunks[item['chunk_id']]} for item in q['reranking']['candidates']]
assert all(item['source']['original_filename']!='237UAP00003.pdf' for item in pool)
target=q['target']['retrieval_match']
with connect() as conn:
    conn.execute('SET TRANSACTION READ ONLY')
    chunk_id,doc_id=conn.execute("SELECT c.chunk_id,c.document_id FROM chunks c JOIN documents d USING(document_id) "
                                "WHERE d.collection_id='nara-493468575' AND d.original_filename='237UAP00003.pdf'").fetchone()
results={}
for view in ['original','both']:
    text=next(v['text'] for v in run['views'][view] if v['filename']=='237UAP00003.pdf')
    extra={'chunk_id':chunk_id,'document_id':doc_id,'page_start':1,'page_end':1,
           'source':{'original_filename':'237UAP00003.pdf'},'score':None,'passage':text}
    scored,metadata=rerank_results(q['question'],pool+[extra],11)
    rank=next(i for i,x in enumerate(scored,1) if x['document_id']==doc_id)
    results[view]={'target_rank_in_11':rank,'target_score':scored[rank-1]['rerank_score'],
                   'ranking':[{'filename':x['source']['original_filename'],'rerank_score':x['rerank_score']} for x in scored],
                   'metadata':{k:v for k,v in metadata.items() if k!='candidates'}}
output={'diagnostic_only':True,'target_manually_injected_using_label':True,
        'pool_policy':'unchanged original ten candidates plus known Q2 target; not a fair retrieval metric',
        'query':q['question'],'results':results}
(path.parent/'forced_pool.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps(results,indent=2))
