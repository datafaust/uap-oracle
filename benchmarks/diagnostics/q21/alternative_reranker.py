"""Compare a fixed BGE INT8 reranker with MiniLM; no app/index/label changes."""
import hashlib
import json
import math
import subprocess
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter

from fastembed.rerank.cross_encoder import TextCrossEncoder
from tokenizers import Tokenizer

from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.evaluate import corpus_snapshot, label_ranks, metrics, validate_dataset
from uap_oracle.rerank import rerank_model, reranker_identity
from uap_oracle.settings import MODEL_CACHE

ROOT = Path.cwd()
OUT = ROOT / 'benchmarks/results' / ('q21-bge-followup-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
DATASET = ROOT / 'benchmarks/faa_questions.json'
raw_dataset = DATASET.read_bytes()
dataset = json.loads(raw_dataset)
COL = dataset['collection_id']
PRIOR = ROOT / 'benchmarks/results/q21-contrastive-20261106T190421082272Z/results.json'
prior = json.loads(PRIOR.read_text())
OLD_RUN = ROOT / 'benchmarks/results/rerank-minilm-20261106T185711343185Z/reranked10/20261106T185712869113Z/results.json'
old_run = json.loads(OLD_RUN.read_text())
BGE_REPO = 'onnx-community/bge-reranker-v2-m3-ONNX'
BGE_REV = '6f5ff65298512715a1e669753bc754d2bc8f367b'
BGE_NAME = 'BAAI/bge-reranker-v2-m3-int8'
BGE_PATH = MODEL_CACHE / 'rerank-experiments' / 'models--onnx-community--bge-reranker-v2-m3-ONNX' / 'snapshots' / BGE_REV


def sha(data):
    return hashlib.sha256(data).hexdigest()


def state():
    with connect() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables = {table: sha(json.dumps(c.execute(f'SELECT row_to_json(t)::text FROM {table} t ORDER BY row_to_json(t)::text').fetchall()).encode())
                  for table in ['collections','documents','pages','chunks','chunk_embeddings','sentence_embeddings','assets','processing_runs','processing_events']}
        assets = c.execute("SELECT a.asset_id,a.storage_uri,a.sha256 FROM assets a JOIN documents d USING(document_id) "
                           "WHERE d.collection_id=%s AND a.asset_type='original_pdf' ORDER BY a.asset_id", (COL,)).fetchall()
    files = sorted((ROOT/'src').rglob('*.py')) + sorted((ROOT/'migrations').glob('*.sql'))
    files += [DATASET, ROOT/'pyproject.toml', ROOT/'uv.lock', ROOT/'README.md', ROOT/'docs/decisions.md']
    return {'tables': tables, 'protected_files': {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in files},
            'assets': [{'id':i,'path':p,'expected':h,'actual':sha(Path(p).read_bytes())} for i,p,h in assets]}


before = state()
validate_dataset(dataset)
corpus = corpus_snapshot(COL)
assert corpus == old_run['corpus']
assert sha(raw_dataset) == prior['dataset_sha256'] == old_run['dataset_sha256']
with connect() as c:
    c.execute('SET TRANSACTION READ ONLY')
    chunks = {id:(doc,text,metadata) for id,doc,text,metadata in c.execute('SELECT chunk_id,document_id,text,metadata FROM chunks')}
    pages = {(doc,page):text for doc,page,text in c.execute('SELECT document_id,page_number,text FROM pages')}
for fn, source in prior['sources'].items():
    assert chunks[source['chunk_id']][:2] == (source['document_id'],source['text'])
for rep in prior['representations'].values():
    for fn, item in rep.items():
        source = prior['sources'][fn]
        assert source['text'][item['chunk_char_start']:item['chunk_char_end']] == item['text']
        assert item['text'] == '\n'.join(pages[(source['document_id'],s['page_number'])][s['char_start']:s['char_end']] for s in item['page_spans'])

start = perf_counter()
mini = rerank_model()
mini_init = (perf_counter()-start)*1000
start = perf_counter()
bge = TextCrossEncoder(BGE_NAME, specific_model_path=str(BGE_PATH), cache_dir=str(MODEL_CACHE/'rerank-experiments'),
                       providers=['CPUExecutionProvider'], threads=2)
bge_init = (perf_counter()-start)*1000
models = {'minilm':mini, 'bge_int8':bge}
identities = {'minilm':{**reranker_identity('minilm-v1'),'initialization_ms':mini_init},
              'bge_int8':{'model':BGE_NAME,'repository':BGE_REPO,'revision':BGE_REV,'precision':'INT8',
                          'runtime':f"fastembed-{version('fastembed')}",'onnxruntime':version('onnxruntime'),
                          'provider':'CPUExecutionProvider','threads':2,'initialization_ms':bge_init,
                          'model_file_sha256':sha((BGE_PATH/'onnx/model_int8.onnx').read_bytes())}}
tokenizers={name:Tokenizer.from_str(model.model.tokenizer.to_str()) for name,model in models.items()}
for name, t in tokenizers.items():
    identities[name]['tokenizer_truncation']=models[name].model.tokenizer.truncation
    t.no_truncation()


def score(name, query, passages):
    counts=[len(tokenizers[name].encode(query,text).ids) for text in passages]
    limit=identities[name]['tokenizer_truncation']['max_length']
    assert all(n<=limit for n in counts), (name,counts,limit)
    start=perf_counter()
    values=list(models[name].rerank(query,passages,batch_size=16))
    elapsed=(perf_counter()-start)*1000
    assert len(values)==len(passages) and all(math.isfinite(float(v)) for v in values)
    return [float(x) for x in values], counts, elapsed


screen=[]
filenames=list(prior['sources'])
# Fixed order explicitly matches prior diagnostics rather than database order.
filenames=['237UAP00611.pdf','237UAP00632.pdf','237UAP00606.pdf']
for old in prior['results']:
    query=prior['queries'][old['query']]['text']
    passages=[prior['representations'][old['representation']][fn]['text'] for fn in filenames]
    record={'query':old['query'],'representation':old['representation'],'models':{}}
    for name in models:
        values,counts,elapsed=score(name,query,passages)
        ranking=sorted(range(3),key=lambda i:(-values[i],i))
        record['models'][name]={'scores':dict(zip(filenames,values)),'ranking':[filenames[i] for i in ranking],
                               'pair_token_counts':counts,'elapsed_ms':elapsed}
        if name=='minilm':
            assert max(abs(values[i]-old['scores'][fn]) for i,fn in enumerate(filenames))<1e-4
    screen.append(record)
    print('Screen',old['query'],old['representation'], 'MiniLM:',record['models']['minilm']['ranking'][0],
          'BGE:',record['models']['bge_int8']['ranking'][0],flush=True)
(OUT/'screening.json').write_text(json.dumps({'models':identities,'queries':prior['queries'],'screening':screen},indent=2)+'\n')
# Measure, rather than assume, sensitivity to batching in the quantized artifact.
batch_check={}
pairs=[(prior['queries'][r['query']]['text'],prior['representations'][r['representation']][fn]['text']) for r in screen for fn in filenames]
for name,model in models.items():
    vals=[float(x) for x in model.rerank_pairs(pairs,batch_size=16)]
    expected=[r['models'][name]['scores'][fn] for r in screen for fn in filenames]
    batch_check[name]={'max_abs_score_difference':max(abs(a-b) for a,b in zip(vals,expected,strict=True)),
                       'changed_winners':[]}
    for i,r in enumerate(screen):
        scores=vals[i*3:i*3+3]
        winner=filenames[max(range(3),key=lambda j:scores[j])]
        if winner!=r['models'][name]['ranking'][0]:
            batch_check[name]['changed_winners'].append({'query':r['query'],'representation':r['representation'],'batched_winner':winner})

runs={name:{'questions':[]} for name in ['no_reranker','minilm','bge_int8']}
all_candidates=[]
for q, old_q in zip(dataset['questions'],old_run['questions'],strict=True):
    start=perf_counter()
    response=search(q=q['question'],limit=10,collection_id=COL,glossary='aviation-v1',retrieval='narrative-sentences',reranker='off')
    retrieval_ms=(perf_counter()-start)*1000
    candidates=response['results']
    assert len(candidates)==len({x['document_id'] for x in candidates})==10
    assert [x['chunk_id'] for x in candidates]==[x['chunk_id'] for x in old_q['reranking']['candidates']]
    assert response['query_preparation']==old_q['query_preparation']
    pool_labels=label_ranks(q['known_supporting_sources'],candidates)
    all_candidates.append({'number':q['number'],'query':q['question'],'query_preparation':response['query_preparation'],
                           'retrieval_ms':retrieval_ms,'results':candidates,'known_source_ranks':pool_labels})
    for name in runs:
        if name=='no_reranker':
            selected=[{**x,'retrieval_rank':i} for i,x in enumerate(candidates[:5],1)]
            elapsed=0.; counts=[]
        else:
            values,counts,elapsed=score(name,q['question'],[x['passage'] for x in candidates])
            ordered=sorted(range(10),key=lambda i:(-values[i],i))
            selected=[{**candidates[i],'retrieval_rank':i+1,'rerank_score':values[i]} for i in ordered[:5]]
            if name=='minilm':
                assert max(abs(values[i]-old_q['reranking']['candidates'][i]['rerank_score']) for i in range(10))<1e-4
            all_candidates[-1][name+'_scores']=values
        labels=label_ranks(q['known_supporting_sources'],selected)
        record={'number':q['number'],'question':q['question'],'status':'ok','results':selected,
                'known_source_ranks':labels,'first_known_rank':min((r['rank'] for r in labels if r['rank']),default=None),
                'candidate_known_source_ranks':pool_labels,'rerank_elapsed_ms':elapsed,
                'total_elapsed_ms':retrieval_ms+elapsed,'pair_token_counts':counts}
        assert len(selected)==len({x['document_id'] for x in selected})==5
        for x in selected:
            assert chunks[x['chunk_id']][:2]==(x['document_id'],x['passage'])
            if x['match']['representation']=='sentence':
                m=x['match']
                assert x['passage'][m['chunk_char_start']:m['chunk_char_end']]==m['text']
                assert m['text']=='\n'.join(pages[(x['document_id'],s['page_number'])][s['char_start']:s['char_end']] for s in m['page_spans'])
        runs[name]['questions'].append(record)
    print('Question',q['number'],'known ranks:',{name:run['questions'][-1]['first_known_rank'] for name,run in runs.items()},flush=True)


def latency(values):
    values=sorted(values)
    return {'median':median(values),'mean':sum(values)/len(values),'p95':values[min(len(values)-1,int(.95*len(values)))]}


for name,run in runs.items():
    run['metrics']=metrics(run['questions'],5)
    run['latency_ms']=latency([q['total_elapsed_ms'] for q in run['questions']])
    run['rerank_latency_ms']=latency([q['rerank_elapsed_ms'] for q in run['questions']])
    for comparator in ['no_reranker','minilm']:
        run['changes_vs_'+comparator]=[{'number':a['number'],'before':a['first_known_rank'],'after':b['first_known_rank']}
                                      for a,b in zip(runs[comparator]['questions'],run['questions']) if a['first_known_rank']!=b['first_known_rank']]
    run['q21']=next(q for q in run['questions'] if q['number']==21)
candidate_records=[{'status':'ok','known_source_ranks':q['known_source_ranks'],
                    'first_known_rank':min((x['rank'] for x in q['known_source_ranks'] if x['rank']),default=None)} for q in all_candidates]
after=state()
assert before==after and corpus_snapshot(COL)==corpus
output={'models':identities,'screening':screen,'queries':prior['queries'],'representations':prior['representations'],
        'screen_batch_check':batch_check,'runs':runs,'candidates':all_candidates,'candidate_metrics':metrics(candidate_records,10),
        'dataset_sha256':sha(raw_dataset),'dataset_id':dataset['dataset_id'],'corpus':corpus,
        'state_before':before,'state_after':after,'protected_state_unchanged':True,
        'execution':'fixed top-10 unique document pools; original query; full parent narratives; all 26 unchanged questions',
        'timing_policy':'sequential CPU calls, model initialization/download excluded; same measured retrieval time added to each model stage',
        'script_sha256':sha(Path(__file__).read_bytes()),
        'git_status':subprocess.run(['git','status','--short'],capture_output=True,text=True,check=True).stdout}
(OUT/'results.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'output':str(OUT),'screen_batch_check':batch_check,
                  'runs':{name:{'metrics':r['metrics'],'latency_ms':r['latency_ms'],'q21_first_known':r['q21']['first_known_rank'],
                                'changes_vs_minilm':r['changes_vs_minilm']} for name,r in runs.items()}},indent=2),flush=True)
