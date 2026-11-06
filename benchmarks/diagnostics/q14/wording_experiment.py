"""Read-only Q14 wording probes and development benchmark for one derived query hint."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import uap_oracle.api as api
from uap_oracle.db import connect
from uap_oracle.evaluate import evaluate

out=Path('benchmarks/results')/('q14-wording-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
out.mkdir(parents=True)
q='Are there reports of unidentified aircraft appearing to fight one another?'
target='237UAP00604.pdf'
settings=dict(collection_id='nara-493468575',glossary='aviation-v1',retrieval='narrative-sentences',text_view='reviewed-spacing-v1',query_policy='off',candidate_limit=10)
prepare=api.prepare_query
pattern=re.compile(r'\bfight one another\b',re.I)
hint=' Related wording: aircraft dogfighting.'

def expanded(query,profile):
    prepared=prepare(query,profile)
    if pattern.search(query):
        prepared={**prepared,'embedding_text':prepared['embedding_text']+hint,'derived':True,
                  'diagnostic_expansion':{'rule':pattern.pattern,'append':hint}}
    return prepared

def state():
    with connect() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables={t:hashlib.sha256(json.dumps(c.execute(f'SELECT row_to_json(t)::text FROM {t} t ORDER BY row_to_json(t)::text').fetchall()).encode()).hexdigest()
                for t in ['collections','documents','pages','chunks','chunk_embeddings','sentence_embeddings','assets','processing_runs','processing_events']}
    files=[Path('benchmarks/faa_questions.json'),*Path('src').rglob('*.py')]
    return {'tables':tables,'files':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}

def inspect(name,query,expand=False):
    api.prepare_query=expanded if expand else prepare
    first=api.search(q=query,limit=50,reranker='off',**settings)
    ranked=api.search(q=query,limit=5,reranker='minilm-v1',**settings)
    rank=next((i for i,r in enumerate(first['results'],1) if r['source']['original_filename']==target),None)
    final=next((i for i,r in enumerate(ranked['results'],1) if r['source']['original_filename']==target),None)
    row=first['results'][rank-1] if rank else None
    result={'name':name,'query':query,'first_stage':first,'reranked':ranked,'target_initial_rank':rank,
            'target_cosine':row['score'] if row else None,'target_final_rank':final}
    print(json.dumps({k:v for k,v in result.items() if k not in ['first_stage','reranked']}),flush=True)
    return result

before=state()
probes=[inspect('original',q),inspect('dogfighting replacement',q.replace('fight one another','dogfight')),
        inspect('literal dogfighting variant','Are there reports of unidentified aircraft dogfighting?'),
        inspect('embedding-only expansion',q,True)]
api.prepare_query=prepare
# Promising expansion: validate against all unchanged questions and current optional settings.
if probes[-1]['target_initial_rank'] < probes[0]['target_initial_rank']:
    api.prepare_query=expanded
    folder,errors=evaluate(Path('benchmarks/faa_questions.json'),5,out/'benchmark',
                           'aviation-v1','narrative-sentences','minilm-v1',10,
                           'follow-flights-v1','reviewed-spacing-v1')
    api.prepare_query=prepare
    benchmark=str(folder/'results.json')
else:
    benchmark=None
result={'settings':settings,'probes':probes,'benchmark':benchmark,'expansion_rule':pattern.pattern,
        'expansion_hint':hint,'scope':'diagnostic in-process query preparation override only; no production rule',
        'state_before':before,'state_after':state()}
result['protected_state_unchanged']=result['state_before']==result['state_after']
assert result['protected_state_unchanged']
(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print('SAVED',out,flush=True)
