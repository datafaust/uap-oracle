"""Read-only Q2 probe: replace only the split-view word 'flight' with 'aircraft'."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.evaluate import corpus_snapshot
from uap_oracle.glossary import prepare_query
from uap_oracle.rerank import rerank_results, reranker_identity
from uap_oracle.sentences import SENTENCE_VERSION, sentence_spans
from uap_oracle.settings import MODEL_NAME

ROOT=Path.cwd()
OUT=ROOT/'benchmarks/results'/('q2-flight-aircraft-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
PRIOR_PATH=ROOT/'benchmarks/results/q2-spacing-sentences-20261106T193455957447Z/results.json'
prior=json.loads(PRIOR_PATH.read_text())
COL='nara-493468575';TARGET='237UAP00003.pdf'
raw_dataset=(ROOT/'benchmarks/faa_questions.json').read_bytes()
question=next(q['question'] for q in json.loads(raw_dataset)['questions'] if q['number']==2)


def sha(data):return hashlib.sha256(data).hexdigest()


def state():
 with connect() as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
  tables={t:sha(json.dumps(c.execute(f'SELECT row_to_json(t)::text FROM {t} t ORDER BY row_to_json(t)::text').fetchall()).encode())
          for t in ['collections','documents','pages','chunks','chunk_embeddings','sentence_embeddings','assets','processing_runs','processing_events']}
  assets=c.execute("SELECT a.storage_uri,a.sha256 FROM assets a JOIN documents d USING(document_id) WHERE d.collection_id=%s AND a.asset_type='original_pdf' ORDER BY a.asset_id",(COL,)).fetchall()
 files=sorted((ROOT/'src').rglob('*.py'))+sorted((ROOT/'migrations').glob('*.sql'))
 files += [ROOT/'benchmarks/faa_questions.json',ROOT/'README.md',ROOT/'docs/decisions.md',ROOT/'pyproject.toml',ROOT/'uv.lock']
 return {'tables':tables,'protected_files':{str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in files},
         'assets':[{'path':p,'expected':h,'actual':sha(Path(p).read_bytes())} for p,h in assets]}


before=state();snapshot=corpus_snapshot(COL);version=model_version()
assert snapshot==prior['corpus'] and sha(raw_dataset)==prior['dataset_sha256']
with connect() as c:
 c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY');register_vector(c)
 rows=c.execute('SELECT d.original_filename,d.document_id,c.chunk_id,c.text,c.metadata,c.page_start,c.page_end,e.embedding '
                'FROM documents d JOIN chunks c USING(document_id) JOIN chunk_embeddings e USING(chunk_id) '
                'WHERE d.collection_id=%s AND e.embedding_model=%s AND e.embedding_version=%s ORDER BY d.original_filename,c.chunk_index',
                (COL,MODEL_NAME,version)).fetchall()
 chunks=[dict(zip(['filename','document_id','chunk_id','text','metadata','page_start','page_end'],r[:-1])) for r in rows]
 narrative_vectors=np.array([r[-1].to_numpy() for r in rows])
 sentences=c.execute('SELECT s.chunk_id,s.text,s.chunk_char_start,s.chunk_char_end,s.embedding FROM sentence_embeddings s '
                     'JOIN chunks c USING(chunk_id) JOIN documents d USING(document_id) '
                     'WHERE d.collection_id=%s AND s.embedding_model=%s AND s.embedding_version=%s AND s.representation_version=%s '
                     'ORDER BY d.original_filename,c.chunk_index,s.sentence_index',(COL,MODEL_NAME,version,SENTENCE_VERSION)).fetchall()
 pages={(d,n):t for d,n,t in c.execute('SELECT p.document_id,p.page_number,p.text FROM pages p JOIN documents d USING(document_id) WHERE d.collection_id=%s',(COL,))}
assert len(chunks)==len({x['document_id'] for x in chunks})==57
assert all(x['page_start']==x['page_end']==1 and len(x['metadata']['page_spans'])==1 for x in chunks)
filenames=[x['filename'] for x in chunks];ti=filenames.index(TARGET);target=chunks[ti]
chunk_index={x['chunk_id']:i for i,x in enumerate(chunks)}
for x in chunks:
 s=x['metadata']['page_spans'][0]
 assert x['text']==pages[(x['document_id'],1)][s['char_start']:s['char_end']]
split_view=next(x for x in prior['views']['both'] if x['filename']==TARGET)
assert next(x['text'] for x in prior['views']['original'] if x['filename']==TARGET)==target['text']
control=split_view['text']
assert control.count('following his flight')==1
replacement=control.replace('following his flight','following his aircraft')
word_start=control.index('flight',control.index('following his flight'))
word_end=word_start+len('flight')
raw_positions=split_view['derived_to_original_char'][word_start:word_end]
assert all(x is not None for x in raw_positions)
raw_start,raw_end=min(raw_positions),max(raw_positions)+1
base=target['metadata']['page_spans'][0]['char_start']
substitution={'old_word':'flight','new_word':'aircraft','control_derived_span':[word_start,word_end],
              'hypothetical_derived_span':[word_start,word_start+len('aircraft')],
              'original_chunk_anchor':[raw_start,raw_end],'original_page_anchor':[base+raw_start,base+raw_end],
              'provenance':'hypothetical semantic substitution; not verbatim source text'}
assert target['text'][raw_start:raw_end]=='flight'
assert replacement[:word_start]==control[:word_start] and replacement[word_start+8:]==control[word_end:]
control_spans=list(sentence_spans(control));replacement_spans=list(sentence_spans(replacement))
assert len(control_spans)==len(replacement_spans)==4
m=model();preparation=prepare_query(question,'aviation-v1')
q=np.asarray(next(m.query_embed(preparation['embedding_text'])));q=q/np.linalg.norm(q)


def normalize(a):return a/np.linalg.norm(a,axis=1,keepdims=True)


def origin(a,b):
 positions=[x for x in split_view['derived_to_original_char'][a:b] if x is not None]
 lo,hi=min(positions),max(positions)+1
 assert pages[(target['document_id'],1)][base+lo:base+hi]==target['text'][lo:hi]
 return {'original_chunk_span':[lo,hi],'page_spans':[{'page_number':1,'char_start':base+lo,'char_end':base+hi}],
         'original_source_text':target['text'][lo:hi]}


unchanged_items=[];unchanged_vectors=[]
for i,x in enumerate(chunks):
 if i!=ti:
  unchanged_items.append({'owner':i,'representation':'narrative','embedding_text':x['text']});unchanged_vectors.append(narrative_vectors[i])
for row in sentences:
 i=chunk_index[row[0]]
 if i!=ti:
  unchanged_items.append({'owner':i,'representation':'sentence','embedding_text':row[1]});unchanged_vectors.append(row[-1].to_numpy())
indexes={}
for name,text,spans in [('split_flight',control,control_spans),('split_aircraft',replacement,replacement_spans)]:
 target_items=[{'owner':ti,'representation':'narrative','embedding_text':text,'derived':True,
                'hypothetical_substitution':name=='split_aircraft',**origin(0,len(control))}]
 for (a,b),(c,d) in zip(control_spans,spans,strict=True):
  expected=control[a:b].replace('following his flight','following his aircraft') if name=='split_aircraft' else control[a:b]
  assert text[c:d]==expected
  target_items.append({'owner':ti,'representation':'sentence','embedding_text':text[c:d],
                       'derived':True,'hypothetical_substitution':text[c:d]!=control[a:b],**origin(a,b)})
 new_vectors=np.array(list(m.embed([x['embedding_text'] for x in target_items])))
 items=unchanged_items+target_items;vectors=normalize(np.array(unchanged_vectors+list(new_vectors)))
 scores=vectors@q
 owners=np.array([x['owner'] for x in items]);doc_values=[];winners=[]
 for i in range(len(chunks)):
  js=np.flatnonzero(owners==i);best=int(js[np.argmax(scores[js])]);doc_values.append(float(scores[best]));winners.append(items[best])
 ranked=sorted(range(len(chunks)),key=lambda i:(-doc_values[i],filenames[i],chunks[i]['document_id']))
 indexes[name]={'scores':doc_values,'order':ranked,'winners':winners,
                'target_representations':[{**item,'cosine_score':float(scores[len(unchanged_items)+j])} for j,item in enumerate(target_items)]}
prior_q2=next(x for x in prior['runs']['both']['questions'] if x['number']==2)
assert indexes['split_flight']['order'].index(ti)+1==14
assert abs(indexes['split_flight']['scores'][ti]-prior_q2['target']['cosine_score'])<1e-6
texts={'split_flight':control,'split_aircraft':replacement}


def candidate(i,score,text_view):
 return {'chunk_id':chunks[i]['chunk_id'],'document_id':chunks[i]['document_id'],'page_start':1,'page_end':1,
         'source':{'original_filename':filenames[i]},'score':score,
         'passage':texts[text_view] if i==ti else chunks[i]['text']}


conditions=[('control','split_flight','split_flight'),('index_only','split_aircraft','split_flight'),
            ('rerank_only','split_flight','split_aircraft'),('both','split_aircraft','split_aircraft')]
runs={}
for name,index_view,rerank_view in conditions:
 index=indexes[index_view];pool=index['order'][:10]
 candidates=[candidate(i,index['scores'][i],rerank_view) for i in pool]
 ranked,metadata=rerank_results(question,candidates,10)
 target_position=next((i for i,x in enumerate(ranked,1) if x['source']['original_filename']==TARGET),None)
 if name=='control':
  assert [x['source']['original_filename'] for x in metadata['candidates']]==[x['source']['original_filename'] for x in prior_q2['reranking']['candidates']]
  assert [x['source']['original_filename'] for x in ranked[:5]]==[x['source']['original_filename'] for x in prior_q2['results']]
  assert max(abs(x['rerank_score']-y['rerank_score']) for x,y in zip(metadata['candidates'],prior_q2['reranking']['candidates']))<1e-4
 # Distinguish actual citations from hypothetical model input.
 for x in ranked:
  i=filenames.index(x['source']['original_filename'])
  x['rerank_input']=x.pop('passage');x['passage']=chunks[i]['text']
  x['rerank_input_hypothetical']=i==ti and rerank_view=='split_aircraft'
 runs[name]={'index_view':index_view,'rerank_view':rerank_view,'retrieval_rank':index['order'].index(ti)+1,
             'cosine_score':index['scores'][ti],'retrieval_match':index['winners'][ti],
             'rerank_pool_rank':target_position,'final_top5_hit':target_position is not None and target_position<=5,
             'top10_retrieval':[{'filename':filenames[i],'score':index['scores'][i]} for i in pool],
             'ranked_pool':ranked,'top5':ranked[:5],'reranking':metadata}
 print(name,'retrieval',runs[name]['retrieval_rank'],'reranked',target_position,flush=True)
# Fixed original-ten + target isolates MiniLM's word sensitivity without retrieval changes.
fixed_pool=indexes['split_flight']['order'][:10]
assert ti not in fixed_pool
forced={}
for view in texts:
 pool=[candidate(i,indexes['split_flight']['scores'][i],view) for i in fixed_pool]
 pool.append(candidate(ti,indexes['split_flight']['scores'][ti],view))
 scored,metadata=rerank_results(question,pool,11)
 pos=next(i for i,x in enumerate(scored,1) if x['source']['original_filename']==TARGET)
 forced[view]={'diagnostic_only':True,'target_manually_injected_using_label':True,'target_rank_in_11':pos,
               'target_score':scored[pos-1]['rerank_score'],
               'ranking':[{'filename':x['source']['original_filename'],'score':x['rerank_score']} for x in scored],
               'metadata':{k:v for k,v in metadata.items() if k!='candidates'}}
 assert all(x['source']['original_filename']!=TARGET or x['passage']==texts[view] for x in scored)
after=state();assert before==after and corpus_snapshot(COL)==snapshot
output={'question':question,'query_preparation':preparation,'substitution':substitution,
        'original_narrative':target['text'],'split_control':control,'hypothetical_aircraft_text':replacement,
        'target_chunk_id':target['chunk_id'],'source_filename':TARGET,'source_page':1,
        'indexes':{name:{'target_representations':index['target_representations']} for name,index in indexes.items()},
        'runs':runs,'forced_fixed_pool':forced,'embedding_model':MODEL_NAME,'embedding_version':version,
        'reranker':reranker_identity('minilm-v1'),'corpus':snapshot,'dataset_sha256':sha(raw_dataset),
        'protected_state_unchanged':True,'state_before':before,'state_after':after,
        'execution':'Q2 only, target-only hypothetical substitution; fixed corpus otherwise, max narrative/sentence scores, top-10 MiniLM, return five',
        'script_sha256':sha(Path(__file__).read_bytes()),
        'git_status':subprocess.run(['git','status','--short'],capture_output=True,text=True,check=True).stdout}
(OUT/'results.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'output':str(OUT),'runs':{name:{k:x[k] for k in ['retrieval_rank','cosine_score','rerank_pool_rank','final_top5_hit']} for name,x in runs.items()},
                  'forced_pool':{name:{k:x[k] for k in ['target_rank_in_11','target_score']} for name,x in forced.items()}},indent=2),flush=True)
