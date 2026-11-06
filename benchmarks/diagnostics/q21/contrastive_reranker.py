"""Read-only controlled Q21 reranker probes; no benchmark rewrites or reindexing."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.extract import extract_pages
from uap_oracle.rerank import rerank_model, rerank_results, reranker_identity
from uap_oracle.sentences import sentence_spans

ROOT = Path.cwd()
OUT = ROOT / 'benchmarks/results' / ('q21-contrastive-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
COL = 'nara-493468575'
TARGET = '237UAP00611.pdf'
OPPOSITE = '237UAP00632.pdf'
DISTRACTOR = '237UAP00606.pdf'
FILENAMES = [TARGET, OPPOSITE, DISTRACTOR]
DATASET = ROOT / 'benchmarks/faa_questions.json'
raw_dataset = DATASET.read_bytes()
q21 = next(q['question'] for q in json.loads(raw_dataset)['questions'] if q['number'] == 21)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def state():
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables = {table: sha(json.dumps(conn.execute(f'SELECT row_to_json(t)::text FROM {table} t ORDER BY row_to_json(t)::text').fetchall()).encode())
                  for table in ['collections','documents','pages','chunks','chunk_embeddings','sentence_embeddings','assets','processing_runs','processing_events']}
        assets = conn.execute("SELECT a.storage_uri,a.sha256 FROM assets a JOIN documents d USING(document_id) "
                              "WHERE d.collection_id=%s AND a.asset_type='original_pdf' ORDER BY a.asset_id", (COL,)).fetchall()
    files = list((ROOT/'src').rglob('*.py')) + list((ROOT/'migrations').glob('*.sql'))
    files += [DATASET, ROOT/'pyproject.toml', ROOT/'uv.lock']
    return {'tables': tables, 'files': {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sorted(files)},
            'assets': [{'path': p,'expected_sha256': h,'actual_sha256': sha(Path(p).read_bytes())} for p,h in assets]}


before = state()
with connect() as conn:
    conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
    rows = conn.execute(
        'SELECT d.original_filename,d.document_id,c.chunk_id,c.text,c.metadata,c.page_start,c.page_end,'
        'p.text,a.storage_uri,a.sha256 FROM documents d JOIN chunks c USING(document_id) '
        "JOIN pages p USING(document_id) JOIN assets a USING(document_id) WHERE d.collection_id=%s "
        "AND d.original_filename=ANY(%s) AND a.asset_type='original_pdf' ORDER BY d.original_filename,c.chunk_index",
        (COL, FILENAMES)).fetchall()
keys = ['filename','document_id','chunk_id','text','metadata','page_start','page_end','page_text','asset_path','asset_sha256']
sources = {r[0]:dict(zip(keys,r)) for r in rows}
assert len(rows) == len(sources) == 3
assert all(s['page_start'] == s['page_end'] == 1 and len(s['metadata']['page_spans']) == 1 for s in sources.values())
for source in sources.values():
    base = source['metadata']['page_spans'][0]
    assert source['page_text'][base['char_start']:base['char_end']] == source['text']
    raw = Path(source['asset_path']).read_bytes()
    assert sha(raw) == source['asset_sha256']
    assert extract_pages(raw)[0]['text'] == source['page_text']

api = search(q=q21, limit=10, collection_id=COL, retrieval='narrative-sentences', reranker='minilm-v1', candidate_limit=10)
assert next(i for i,x in enumerate(api['results'],1) if x['source']['original_filename']==TARGET) == 9
api_items = {x['source']['original_filename']:x for x in api['results'] if x['source']['original_filename'] in FILENAMES}
assert set(api_items) == set(FILENAMES)

queries = {
    'original_forward': {'text':q21, 'intended_source':TARGET, 'kind':'unchanged benchmark control'},
    'explicit_forward': {'text':'UAP observed on ATC radar but not on TCAS.', 'intended_source':TARGET, 'kind':'diagnostic query paraphrase'},
    'natural_reverse': {'text':'Are there reports where aircraft received collision-avoidance alerts, but air traffic control radar did not detect the reported traffic?',
                        'intended_source':OPPOSITE, 'kind':'diagnostic reverse pattern: alerts and absent radar returns'},
    'explicit_reverse': {'text':'TCAS RA received but no returns on ATC radar.', 'intended_source':OPPOSITE,
                         'kind':'diagnostic reverse pattern: source terminology'},
    'sensor_swapped_reverse': {'text':'UAP observed on TCAS but not on ATC radar.', 'intended_source':OPPOSITE,
                               'kind':'minimal sensor-name swap of explicit_forward; alerts are not proof of UAP detection'},
}


def span(source, start, end):
    base=source['metadata']['page_spans'][0]
    page_span={'page_number':1,'char_start':base['char_start']+start,'char_end':base['char_start']+end}
    text=source['text'][start:end]
    assert source['page_text'][page_span['char_start']:page_span['char_end']]==text
    return {'chunk_char_start':start,'chunk_char_end':end,'page_spans':[page_span],'text':text}


def evidence_span(source):
    sentences = list(sentence_spans(source['text']))
    if source['filename']==TARGET:
        i = next(i for i,(a,b) in enumerate(sentences) if source['text'][a:b]=='UAP NOT OBSERVED ON TCAS.')
        a,b=sentences[i][0],sentences[i+1][1]
        assert source['text'][sentences[i+1][0]:b]=='HOWEVER, UAP WAS OBSERVED ON ATC FACILITY RADAR.'
    elif source['filename']==OPPOSITE:
        i = next(i for i,(a,b) in enumerate(sentences) if source['text'][a:b].startswith('UNITED 1687 ALSO REPORTED RECEIVING TCAS RA'))
        a,b=sentences[i][0],sentences[i+1][1]
        assert 'NO PRIMARY OR SECONDARY RADAR RETURNS' in source['text'][a:b]
    else:
        a,b = next((a,b) for a,b in sentences if source['text'][a:b].startswith('UAP NOT OBSERVED ON ATC'))
    return span(source,a,b)


representations = {
    'full_narratives': {fn:span(sources[fn],0,len(sources[fn]['text'])) for fn in FILENAMES},
    'evidence_spans': {fn:evidence_span(sources[fn]) for fn in FILENAMES},
}
identity=reranker_identity('minilm-v1')
results=[]
for query_name, query in queries.items():
    for rep_name, rep in representations.items():
        candidates = [{**api_items[fn], 'passage':rep[fn]['text']} for fn in FILENAMES]
        scored, metadata=rerank_results(query['text'], candidates, 3)
        values={x['source']['original_filename']:x['rerank_score'] for x in scored}
        intended=query['intended_source']
        other=OPPOSITE if intended==TARGET else TARGET
        results.append({'query':query_name, 'representation':rep_name, 'scores':values,
                        'ranking':[x['source']['original_filename'] for x in scored],
                        'intended_source':intended,'intended_source_rank':next(i for i,x in enumerate(scored,1) if x['source']['original_filename']==intended),
                        'target_minus_opposite':values[TARGET]-values[OPPOSITE],
                        'intended_minus_other':values[intended]-values[other],
                        'metadata':{k:v for k,v in metadata.items() if k!='candidates'}})
# The three-document original/full scores must reproduce the API's ten-document run.
control=next(x for x in results if x['query']=='original_forward' and x['representation']=='full_narratives')
assert max(abs(control['scores'][fn]-api_items[fn]['rerank_score']) for fn in FILENAMES)<1e-5
# Cross-encoder scores should not depend on candidate order or batch composition.
encoder=rerank_model()
pairs=[(queries[x['query']]['text'],representations[x['representation']][fn]['text']) for x in results for fn in FILENAMES]
batched=list(encoder.rerank_pairs(pairs,batch_size=16))
expected=[x['scores'][fn] for x in results for fn in FILENAMES]
max_diff=max(abs(a-b) for a,b in zip(batched,expected,strict=True))
assert max_diff<1e-4
checks={'original_control_reproduces_api_scores':True,'q21_current_rank':9,
        'current_candidate_rank':api_items[TARGET]['retrieval_rank'],
        'all_source_spans_verified':True,'all_three_fresh_extractions_match':True,
        'max_batched_score_difference':max_diff,
        'max_pair_tokens':max(max(x['metadata']['pair_token_counts']) for x in results)}
after=state()
assert before==after and DATASET.read_bytes()==raw_dataset
checks['protected_state_unchanged']=True
output={'queries':queries,'representations':representations,'sources':sources,'model':identity,
        'results':results,'checks':checks,'state_before':before,'state_after':after,'api_control':api,
        'dataset_sha256':sha(raw_dataset),'execution':'fixed three-document comparison, no first-stage retrieval for probe queries',
        'script_sha256':sha(Path(__file__).read_bytes()),
        'git_status':subprocess.run(['git','status','--short'],capture_output=True,text=True,check=True).stdout}
(OUT/'results.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'output':str(OUT),'checks':checks,'results':[{k:v for k,v in x.items() if k!='metadata'} for x in results]},indent=2))
