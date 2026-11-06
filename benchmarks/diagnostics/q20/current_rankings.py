"""Read-only Q20 current-search and full first-stage rank inspection."""
import json
from pathlib import Path
from uap_oracle.api import search
from uap_oracle.db import connect
q='Are there sightings reported by military fighter pilots?'
settings=dict(q=q,collection_id='nara-493468575',glossary='aviation-v1',retrieval='narrative-sentences',text_view='reviewed-spacing-v1',query_policy='follow-flights-v1')
current=search(**settings,limit=5,reranker='minilm-v1',candidate_limit=10)
# Policy cannot run without MiniLM; Q20 does not match it, so disabling it reproduces its first stage.
first=search(**{**settings,'query_policy':'off'},limit=50,reranker='off',candidate_limit=10)
with connect() as conn:
 conn.execute('SET TRANSACTION READ ONLY')
 target=conn.execute("SELECT c.chunk_id,c.text,c.metadata,c.page_start,c.page_end FROM chunks c JOIN documents d USING(document_id) WHERE d.collection_id=%s AND d.original_filename=%s ORDER BY c.chunk_index",(settings['collection_id'],'237UAP00605.pdf')).fetchall()
rank=next((i for i,r in enumerate(first['results'],1) if r['source']['original_filename']=='237UAP00605.pdf'),None)
result={'settings':settings,'current':current,'first_stage':first,'target_first_stage_rank':rank,'target_chunks':target}
out=Path('benchmarks/results/q20-current-inspection.json');out.write_text(json.dumps(result,indent=2)+'\n')
for i,r in enumerate(current['results'],1):
 print('FINAL',i,r['source']['original_filename'],'retrieval',r['retrieval_rank'],'cosine',r['score'],'minilm',r['rerank_score']);print(r['passage'])
print('FIRST STAGE TOP10')
for i,r in enumerate(first['results'][:10],1): print(i,r['source']['original_filename'],r['score'],r['match']['text'])
print('TARGET RANK',rank)
if rank: print('TARGET MATCH',json.dumps(first['results'][rank-1],indent=2))
print('TARGET CHUNKS',json.dumps(target,indent=2))
print('POLICY',current['query_policy'])
