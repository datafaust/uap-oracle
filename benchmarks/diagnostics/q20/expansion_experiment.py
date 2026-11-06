"""Read-only military query expansion probes; original query retained for MiniLM."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
import uap_oracle.api as api
from uap_oracle.db import connect
from uap_oracle.evaluate import evaluate

out=Path('benchmarks/results')/('q20-expansion-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
out.mkdir(parents=True)
q='Are there sightings reported by military fighter pilots?'
settings=dict(collection_id='nara-493468575',glossary='aviation-v1',retrieval='narrative-sentences',text_view='reviewed-spacing-v1',query_hint='dogfighting-v1',candidate_limit=10)
target='237UAP00605.pdf'
prepare=api.prepare_query
hints=[('', 'control'),
 (' Related wording: military fighter aircraft; Air Force; USAF; Navy; USN.', 'broad military terminology'),
 (' Related wording: military fighter pilots reporting UAP; USAF F-16; Navy fighter aircraft.', 'military reporting and fighter example'),
 (' Related wording: USAF F16 reported an unidentified aerial phenomenon.', 'source terminology diagnostic')]
active=''

def expanded(query,profile):
    result=prepare(query,profile)
    if active and re.search(r'\bmilitary\b',query,re.I) and re.search(r'\bfighter pilots\b',query,re.I):
        result={**result,'embedding_text':result['embedding_text']+active,'derived':True,
                'diagnostic_military_expansion':active}
    return result

def state():
    with connect() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables={t:hashlib.sha256(json.dumps(c.execute(f'SELECT row_to_json(t)::text FROM {t} t ORDER BY row_to_json(t)::text').fetchall()).encode()).hexdigest() for t in ['collections','documents','pages','chunks','chunk_embeddings','sentence_embeddings','assets','processing_runs','processing_events']}
    files=[Path('benchmarks/faa_questions.json'),*Path('src').rglob('*.py')]
    return {'tables':tables,'files':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}

before=state();api.prepare_query=expanded;probes=[]
for hint,name in hints:
    active=hint
    first=api.search(q=q,limit=50,reranker='off',query_policy='off',**settings)
    final=api.search(q=q,limit=5,reranker='minilm-v1',query_policy='follow-flights-v1',**settings)
    rank=next(i for i,r in enumerate(first['results'],1) if r['source']['original_filename']==target)
    final_rank=next((i for i,r in enumerate(final['results'],1) if r['source']['original_filename']==target),None)
    record={'name':name,'hint':hint,'target_initial_rank':rank,'target_cosine':first['results'][rank-1]['score'],'target_final_rank':final_rank,'first_stage':first,'reranked':final}
    probes.append(record)
    print(json.dumps({k:v for k,v in record.items() if k not in ['first_stage','reranked']}),flush=True)
# Prefer the first/broadest hint that enters the candidate pool, rather than the best source-specific score.
chosen=next((p for p in probes[1:] if p['target_initial_rank']<=10),None)
benchmark=None
if chosen:
    active=chosen['hint']
    folder,errors=evaluate(Path('benchmarks/faa_questions.json'),5,out/'benchmark','aviation-v1','narrative-sentences','minilm-v1',10,'follow-flights-v1','reviewed-spacing-v1','dogfighting-v1')
    benchmark=str(folder/'results.json')
api.prepare_query=prepare
after=state();assert before==after
result={'question':q,'settings':settings,'probes':probes,'benchmark':benchmark,'selected_hint':chosen['hint'] if chosen else None,'selection':'first broadest tested hint entering top10','scope':'temporary in-process query preparation override; no application/index changes','state_before':before,'state_after':after,'protected_state_unchanged':True}
(out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print('SAVED',out)
