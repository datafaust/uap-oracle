"""Read-only Q14 ranking inspection with the current optional settings."""
import json
from pathlib import Path
from uap_oracle.api import search
from uap_oracle.db import connect
q='Are there reports of unidentified aircraft appearing to fight one another?'
settings=dict(q=q,collection_id='nara-493468575',glossary='aviation-v1',retrieval='narrative-sentences',text_view='reviewed-spacing-v1',query_policy='follow-flights-v1')
current=search(**settings,limit=5,reranker='minilm-v1',candidate_limit=10)
initial=search(**{**settings,'query_policy':'off'},limit=50,reranker='off',candidate_limit=10)
rank=next((i for i,r in enumerate(initial['results'],1) if r['source']['original_filename']=='237UAP00604.pdf'),None)
with connect() as conn:
 conn.execute('SET TRANSACTION READ ONLY')
 chunks=conn.execute('SELECT c.chunk_id,c.text,c.metadata,c.page_start,c.page_end FROM chunks c JOIN documents d USING(document_id) WHERE d.collection_id=%s AND d.original_filename=%s ORDER BY c.chunk_index',(settings['collection_id'],'237UAP00604.pdf')).fetchall()
result=dict(settings=settings,current=current,initial=initial,target_initial_rank=rank,target_chunks=chunks)
Path('benchmarks/results/q14-current-inspection.json').write_text(json.dumps(result,indent=2)+'\n')
for i,r in enumerate(current['results'],1):
 print(f"FINAL {i}: {r['source']['original_filename']} | initial {r['retrieval_rank']} | cosine {r['score']:.6f} | MiniLM {r['rerank_score']:.6f}\n{r['passage']}\n")
print('TARGET INITIAL RANK',rank)
print('TARGET CHUNKS',json.dumps(chunks,indent=2))
print('TARGET IN MINILM POOL',[(r['retrieval_rank'],r['rerank_score']) for r in current['reranking']['candidates'] if r['source']['original_filename']=='237UAP00604.pdf'])
print('QUERY PREPARATION',current['query_preparation'])
print('POLICY',current['query_policy'])
