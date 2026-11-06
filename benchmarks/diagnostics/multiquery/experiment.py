"""Read-only original + bounded flights variant; union candidates, MiniLM, fixed RRF."""
import hashlib
import json
import re
import subprocess
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.evaluate import corpus_snapshot, label_ranks, metrics, validate_dataset
from uap_oracle.glossary import prepare_query
from uap_oracle.rerank import rerank_results, reranker_identity
from uap_oracle.sentences import SENTENCE_VERSION, sentence_spans
from uap_oracle.settings import MODEL_NAME

ROOT=Path.cwd()
OUT=ROOT/'benchmarks/results'/('multiquery-flights-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
DATASET=ROOT/'benchmarks/faa_questions.json';raw_dataset=DATASET.read_bytes();dataset=json.loads(raw_dataset)
COL=dataset['collection_id'];K=60;PER_QUERY=10;RETURN=5
SPACING=ROOT/'benchmarks/results/q2-spacing-sentences-20261106T193455957447Z/results.json'
prior=json.loads(SPACING.read_text())
TOKEN=re.compile(r'\baircraft\b',re.I)
INTENT=re.compile(r'\b(?:follow(?:s|ed|ing)?|track(?:s|ed|ing)?)\b',re.I)


def variants(question):
    """No question IDs, filenames, labels or retrieved text used for expansion."""
    if TOKEN.search(question) and INTENT.search(question):
        alternative=TOKEN.sub(lambda m:'Flights' if m.group()[0].isupper() else 'flights',question)
        return [question,alternative]
    return [question]


assert variants('return mentions of aircraft being followed.') == ['return mentions of aircraft being followed.','return mentions of flights being followed.']
assert variants('UFO tracking aircraft') == ['UFO tracking aircraft','UFO tracking flights']
assert variants('aircraft not being followed')[1]=='flights not being followed'
assert variants('aircraft with navigation lights')==['aircraft with navigation lights']
assert variants('spacecraft being followed')==['spacecraft being followed']


def sha(data):return hashlib.sha256(data).hexdigest()


def state():
    with connect() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables={t:sha(json.dumps(c.execute(f'SELECT row_to_json(t)::text FROM {t} t ORDER BY row_to_json(t)::text').fetchall()).encode())
                for t in ['collections','documents','pages','chunks','chunk_embeddings','sentence_embeddings','assets','processing_runs','processing_events']}
        assets=c.execute("SELECT a.storage_uri,a.sha256 FROM assets a JOIN documents d USING(document_id) WHERE d.collection_id=%s AND a.asset_type='original_pdf' ORDER BY a.asset_id",(COL,)).fetchall()
    files=sorted((ROOT/'src').rglob('*.py'))+sorted((ROOT/'migrations').glob('*.sql'))
    files += [DATASET,ROOT/'README.md',ROOT/'docs/decisions.md',ROOT/'pyproject.toml',ROOT/'uv.lock']
    return {'tables':tables,'protected_files':{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in files},
            'assets':[{'path':p,'expected':h,'actual':sha(Path(p).read_bytes())} for p,h in assets]}


before=state();validate_dataset(dataset);snapshot=corpus_snapshot(COL);version=model_version()
assert snapshot==prior['corpus'] and sha(raw_dataset)==prior['dataset_sha256']
with connect() as c:
    c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY');register_vector(c)
    rows=c.execute('SELECT d.original_filename,d.document_id,c.chunk_id,c.text,c.metadata,e.embedding FROM documents d '
                   'JOIN chunks c USING(document_id) JOIN chunk_embeddings e USING(chunk_id) '
                   'WHERE d.collection_id=%s AND e.embedding_model=%s AND e.embedding_version=%s ORDER BY d.original_filename,c.chunk_index',
                   (COL,MODEL_NAME,version)).fetchall()
    sr=c.execute('SELECT s.chunk_id,s.text,s.chunk_char_start,s.chunk_char_end,s.embedding FROM sentence_embeddings s '
                 'JOIN chunks c USING(chunk_id) JOIN documents d USING(document_id) '
                 'WHERE d.collection_id=%s AND s.embedding_model=%s AND s.embedding_version=%s AND s.representation_version=%s '
                 'ORDER BY d.original_filename,c.chunk_index,s.sentence_index',(COL,MODEL_NAME,version,SENTENCE_VERSION)).fetchall()
    pages={(d,n):t for d,n,t in c.execute('SELECT p.document_id,p.page_number,p.text FROM pages p JOIN documents d USING(document_id) WHERE d.collection_id=%s',(COL,))}
chunks=[dict(zip(['filename','document_id','chunk_id','text','metadata'],r[:-1])) for r in rows]
assert len(chunks)==len({x['document_id'] for x in chunks})==57
assert all(len(x['metadata']['page_spans'])==1 and x['metadata']['page_spans'][0]['page_number']==1 for x in chunks)
filenames=[x['filename'] for x in chunks];ci={x['chunk_id']:i for i,x in enumerate(chunks)}
ti=filenames.index('237UAP00003.pdf')
view=next(x for x in prior['views']['both'] if x['filename']==filenames[ti])
assert next(x['text'] for x in prior['views']['original'] if x['filename']==filenames[ti])==chunks[ti]['text']
search_texts=[x['text'] for x in chunks];search_texts[ti]=view['text']
assert 'following his flight.' in search_texts[ti] and 'following his aircraft' not in search_texts[ti]
for x in chunks:
    s=x['metadata']['page_spans'][0]
    assert x['text']==pages[(x['document_id'],1)][s['char_start']:s['char_end']]
items=[];vectors=[]
for i,row in enumerate(rows):
    if i!=ti:items.append({'owner':i,'kind':'narrative','embedding_text':row[3]});vectors.append(row[-1].to_numpy())
for row in sr:
    i=ci[row[0]]
    if i!=ti:items.append({'owner':i,'kind':'sentence','embedding_text':row[1]});vectors.append(row[-1].to_numpy())
new=[]
for kind,a,b in [('narrative',0,len(view['text']))]+[('sentence',a,b) for a,b in sentence_spans(view['text'])]:
    positions=[p for p in view['derived_to_original_char'][a:b] if p is not None];lo,hi=min(positions),max(positions)+1
    base=chunks[ti]['metadata']['page_spans'][0]['char_start']
    assert chunks[ti]['text'][lo:hi]==pages[(chunks[ti]['document_id'],1)][base+lo:base+hi]
    new.append({'owner':ti,'kind':kind,'embedding_text':view['text'][a:b],'spacing_derived':True,
                'original_chunk_span':[lo,hi],'page_spans':[{'page_number':1,'char_start':base+lo,'char_end':base+hi}]})
m=model();reranker_identity('minilm-v1')
vectors.extend(list(m.embed([x['embedding_text'] for x in new])));items.extend(new)
V=np.array(vectors);V=V/np.linalg.norm(V,axis=1,keepdims=True);owners=np.array([x['owner'] for x in items])


def retrieve(question):
    start=perf_counter();prep=prepare_query(question,'aviation-v1')
    v=np.asarray(next(m.query_embed(prep['embedding_text'])));v=v/np.linalg.norm(v);scores=V@v
    values=[];winners=[]
    for i in range(len(chunks)):
        js=np.flatnonzero(owners==i);best=int(js[np.argmax(scores[js])]);values.append(float(scores[best]));winners.append(items[best])
    order=sorted(range(len(chunks)),key=lambda i:(-values[i],filenames[i],chunks[i]['document_id']))
    return {'query':question,'preparation':prep,'scores':values,'order':order,'top10':order[:PER_QUERY],
            'matches':winners,'elapsed_ms':(perf_counter()-start)*1000}


def candidates(ids,original):
    return [{'chunk_id':chunks[i]['chunk_id'],'document_id':chunks[i]['document_id'],'page_start':1,'page_end':1,
             'source':{'original_filename':filenames[i]},'score':original['scores'][i],
             'original_retrieval_rank':original['order'].index(i)+1,'passage':search_texts[i]} for i in ids]


def score_pool(question,ids,original):
    scored,metadata=rerank_results(question,candidates(ids,original),len(ids))
    return scored,metadata


def rrf(rankings):
    assert rankings
    score={id:sum(1/(K+ranking.index(id)+1) for ranking in rankings) for id in rankings[0]}
    assert all(set(x)==set(rankings[0]) for x in rankings)
    original_rank={id:i for i,id in enumerate(rankings[0],1)}
    order=sorted(score,key=lambda id:(-score[id],original_rank[id],id))
    return order,score


assert rrf([['x','y']])[1]['x']>rrf([['x','y']])[1]['y']
# Ties intentionally preserve the original-query reranker ordering.
assert rrf([['x','y'],['y','x']])[0]==['x','y']


def record(q,selected,pool_ids,elapsed,detail):
    results=[]
    for rank,x in enumerate(selected[:RETURN],1):
        y=deepcopy(x);i=ci[y['chunk_id']]
        y['rank']=rank
        y['rerank_input']=y.pop('passage');y['passage']=chunks[i]['text'];y['spacing_corrected_model_input']=i==ti
        assert y['rerank_input']==search_texts[i] and y['passage']==chunks[i]['text']
        results.append(y)
    assert len(results)==len({x['document_id'] for x in results})==RETURN
    known=label_ranks(q['known_supporting_sources'],results)
    pool=candidates(pool_ids,detail['retrieval'][0])
    candidate_known=label_ranks(q['known_supporting_sources'],pool)
    return {'number':q['number'],'question':q['question'],'status':'ok','results':results,
            'known_source_ranks':known,'first_known_rank':min((x['rank'] for x in known if x['rank']),default=None),
            'candidate_known_source_ranks':candidate_known,'candidate_count':len(pool_ids),
            'elapsed_ms':elapsed,'detail':detail}


runs={name:{'questions':[]} for name in ['single_query','union_original_rerank','multiquery_rrf']}
expanded=[]
for qi,q in enumerate(dataset['questions']):
    formulations=variants(q['question']);retrieval=[retrieve(s) for s in formulations];original=retrieval[0]
    baseline,base_meta=score_pool(q['question'],original['top10'],original)
    old=prior['runs']['both']['questions'][qi]
    assert [x['chunk_id'] for x in baseline[:RETURN]]==[x['chunk_id'] for x in old['results']]
    assert [x['source']['original_filename'] for x in base_meta['candidates']]==[x['source']['original_filename'] for x in old['reranking']['candidates']]
    assert max(abs(a['rerank_score']-b['rerank_score']) for a,b in zip(base_meta['candidates'],old['reranking']['candidates']))<1e-4
    base_detail={'formulations':[q['question']],'retrieval':[original],'rerankings':[base_meta],'expanded':False}
    base_record=record(q,baseline,original['top10'],original['elapsed_ms']+base_meta['elapsed_ms'],base_detail)
    runs['single_query']['questions'].append(base_record)
    if len(formulations)==1:
        for name in ['union_original_rerank','multiquery_rrf']:
            runs[name]['questions'].append(deepcopy(base_record))
    else:
        expanded.append(q['number'])
        union=list(dict.fromkeys(i for r in retrieval for i in r['top10']))
        assert len(union)==len(set(union))<=20 and set(original['top10'])<=set(union)
        first,first_meta=score_pool(formulations[0],union,original)
        second,second_meta=score_pool(formulations[1],union,original)
        common={'formulations':formulations,'retrieval':retrieval,'expanded':True,
                'union_filenames':[filenames[i] for i in union],'union_policy':'original ten then unseen variant ten, no pre-rerank truncation'}
        retrieval_ms=sum(r['elapsed_ms'] for r in retrieval)
        ablation=record(q,first,union,retrieval_ms+first_meta['elapsed_ms'],{**common,'rerankings':[first_meta]})
        runs['union_original_rerank']['questions'].append(ablation)
        start=perf_counter()
        rankings=[[x['chunk_id'] for x in values] for values in [first,second]]
        fused_order,fused_scores=rrf(rankings)
        rows_by_id={x['chunk_id']:x for x in first}
        fused=[]
        for id in fused_order:
            x=deepcopy(rows_by_id[id]);x['fusion_score']=fused_scores[id]
            x['rerank_ranks']=[ranking.index(id)+1 for ranking in rankings]
            x['rerank_scores']=[next(z['rerank_score'] for z in scored if z['chunk_id']==id) for scored in [first,second]]
            fused.append(x)
        fusion_ms=(perf_counter()-start)*1000
        full=record(q,fused,union,retrieval_ms+first_meta['elapsed_ms']+second_meta['elapsed_ms']+fusion_ms,
                    {**common,'rerankings':[first_meta,second_meta],'rrf_k':K,'weights':[1,1],
                     'ranking_score':'fusion_score','fusion_ms':fusion_ms})
        runs['multiquery_rrf']['questions'].append(full)
    print('Question',q['number'],'formulations',formulations,'first-known',
          {name:run['questions'][-1]['first_known_rank'] for name,run in runs.items()},flush=True)
    (OUT/'checkpoint.json').write_text(json.dumps({'expanded_questions':expanded,'runs':runs},indent=2,ensure_ascii=False)+'\n')


def latency(values):
    values=sorted(values)
    return {'median':median(values),'mean':sum(values)/len(values),'p95':values[min(len(values)-1,int(.95*len(values)))],
            'sum':sum(values)}


for name,run in runs.items():
    run['metrics']=metrics(run['questions'],RETURN)
    run['latency_ms']=latency([q['elapsed_ms'] for q in run['questions']])
    run['changes_vs_single']=[{'number':a['number'],'before':a['first_known_rank'],'after':b['first_known_rank']}
                              for a,b in zip(runs['single_query']['questions'],run['questions']) if a['first_known_rank']!=b['first_known_rank']]
    run['source_rank_changes_vs_single']=[{'number':a['number'],'before':a['known_source_ranks'],'after':b['known_source_ranks']}
                                         for a,b in zip(runs['single_query']['questions'],run['questions']) if a['known_source_ranks']!=b['known_source_ranks']]
    run['candidate_known_source_hits']=sum(any(x['rank'] for x in q['candidate_known_source_ranks']) for q in run['questions'])
after=state();assert before==after and corpus_snapshot(COL)==snapshot
output={'profile':'follow-track-aircraft-flights-v1','variant_rule':{'aircraft_pattern':TOKEN.pattern,'intent_pattern':INTENT.pattern,
        'replacement':'flights','maximum_variants':1,'uses_labels_or_question_ids':False},
        'fusion':{'method':'RRF after reranking the full union under each formulation','k':K,'weights':[1,1],
                  'ties':'original-query rerank position then id','parameter_search':False},
        'per_query_candidates':PER_QUERY,'max_union_candidates':20,'returned_documents':RETURN,
        'expanded_questions':expanded,'runs':runs,'spacing_policy':{'same_reviewed_insertion_rules_as_control':True,
        'changed_document':filenames[ti],'source_noun_retained':'flight'},'corpus':snapshot,'dataset_id':dataset['dataset_id'],
        'dataset_sha256':sha(raw_dataset),'embedding_model':MODEL_NAME,'embedding_version':version,
        'reranker':reranker_identity('minilm-v1'),'state_before':before,'state_after':after,'protected_state_unchanged':True,
        'timing_policy':'in-memory embedding/search and MiniLM, initialization/index construction/DB/HTTP excluded; shared measurements for ablations and untriggered questions',
        'script_sha256':sha(Path(__file__).read_bytes()),
        'git_status':subprocess.run(['git','status','--short'],capture_output=True,text=True,check=True).stdout}
(OUT/'results.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'output':str(OUT),'expanded_questions':expanded,
                  'runs':{name:{k:run[k] for k in ['metrics','latency_ms','changes_vs_single','candidate_known_source_hits']} for name,run in runs.items()}},indent=2),flush=True)
