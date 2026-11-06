"""Run the opt-in reranker comparison and audit source/index integrity."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from uap_oracle.api import app
from uap_oracle.db import connect
from uap_oracle.evaluate import evaluate

ROOT = Path.cwd()
OUT = ROOT / 'benchmarks/results' / ('rerank-minilm-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
DATASET = ROOT / 'benchmarks/faa_questions.json'
COL = 'nara-493468575'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def state():
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables = {table: digest(json.dumps(conn.execute(f'SELECT row_to_json(t)::text FROM {table} t ORDER BY row_to_json(t)::text').fetchall()).encode())
                  for table in ['collections','documents','pages','chunks','chunk_embeddings','sentence_embeddings','assets','processing_runs','processing_events']}
        assets = conn.execute("SELECT a.asset_id,a.storage_uri,a.sha256 FROM assets a JOIN documents d USING(document_id) "
                              "WHERE d.collection_id=%s AND a.asset_type='original_pdf' ORDER BY a.asset_id", (COL,)).fetchall()
    return {'tables': tables, 'dataset_sha256': digest(DATASET.read_bytes()),
            'assets': [{'id': id, 'path': path, 'expected': sha, 'actual': digest(Path(path).read_bytes())} for id,path,sha in assets]}


before = state()
paths = {}
for name, profile in [('control', 'off'), ('reranked10', 'minilm-v1')]:
    folder, errors = evaluate(DATASET, 5, OUT / name, glossary='aviation-v1', retrieval='narrative-sentences',
                              reranker=profile, candidate_limit=10)
    assert not errors
    paths[name] = folder
runs = {name: json.loads((path/'results.json').read_text()) for name,path in paths.items()}
a,b = runs['control'],runs['reranked10']
assert a['corpus']==b['corpus'] and a['dataset_sha256']==b['dataset_sha256']
old=json.loads((ROOT/'benchmarks/results/sentence-enabled/20261106T184123867760Z/results.json').read_text())
assert all([x['chunk_id'] for x in q['results']]==[x['chunk_id'] for x in p['results']] for q,p in zip(a['questions'],old['questions']))
with connect() as conn:
    conn.execute('SET TRANSACTION READ ONLY')
    chunks = {id:(doc,text) for id,doc,text in conn.execute('SELECT chunk_id,document_id,text FROM chunks')}
    pages = {(doc,page):text for doc,page,text in conn.execute('SELECT document_id,page_number,text FROM pages')}
for run in runs.values():
    assert run['corpus_unchanged']
    for q in run['questions']:
        assert len(q['results']) == len({x['document_id'] for x in q['results']}) == 5
        for x in q['results']:
            assert chunks[x['chunk_id']] == (x['document_id'],x['passage'])
            if x['match']['representation']=='sentence':
                m=x['match']
                assert x['passage'][m['chunk_char_start']:m['chunk_char_end']]==m['text']
                assert m['text']=='\n'.join(pages[(x['document_id'],s['page_number'])][s['char_start']:s['char_end']] for s in m['page_spans'])
for qa,qb in zip(a['questions'],b['questions']):
    assert qa['query_preparation']==qb['query_preparation']
    pool=qb['reranking']['candidates']
    assert len(pool)==len({x['document_id'] for x in pool})==10
    assert [x['chunk_id'] for x in pool[:5]]==[x['chunk_id'] for x in qa['results']]
    for x in qb['results']:
        candidate=pool[x['retrieval_rank']-1]
        assert x['chunk_id']==candidate['chunk_id'] and x['score']==candidate['score']
        assert x['source']==candidate['source']
    assert all(x['rerank_score']>=y['rerank_score'] for x,y in zip(qb['results'],qb['results'][1:]))
client=TestClient(app)
for x in before['assets']:
    response=client.get('/api/assets/'+x['id'])
    assert response.status_code==200 and digest(response.content)==x['expected']
after=state()
assert before==after
changes=[{'number':qa['number'],'question':qa['question'],'before':qa['first_known_rank'],'after':qb['first_known_rank'],
          'candidate_ranks':qb['candidate_known_source_ranks']} for qa,qb in zip(a['questions'],b['questions'])
         if qa['first_known_rank']!=qb['first_known_rank']]
summary={'paths':{name:str(path.relative_to(ROOT)) for name,path in paths.items()},
         'metrics':{name:r['metrics'] for name,r in runs.items()},
         'latency_ms':{name:r['latency_ms'] for name,r in runs.items()},
         'candidate_metrics':b['candidate_metrics'],'changes':changes,
         'q21':b['questions'][20],'before':before,'after':after,
         'database_and_sources_unchanged':True,'all_260_returned_citations_checked':True,
         'all_57_asset_routes_hash_checked':True,'control_reproduces_previous_baseline':True,
         'candidate_pools_match_control_top5':True}
(OUT/'comparison.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'output':str(OUT),'metrics':summary['metrics'],'latencies':summary['latency_ms'],
                  'changes':changes,'q21_candidate_rank':b['questions'][20]['candidate_known_source_ranks'],
                  'q21_rank':b['questions'][20]['first_known_rank']},indent=2))
