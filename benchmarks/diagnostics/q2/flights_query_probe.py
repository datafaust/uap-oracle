"""Q2 reverse wording probe: query aircraft -> flights; split source wording stays flight."""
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
OUT=ROOT/'benchmarks/results'/('q2-flights-query-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
SPACING=ROOT/'benchmarks/results/q2-spacing-sentences-20261106T193455957447Z/results.json'
prior=json.loads(SPACING.read_text())
DOCUMENT_PROBE=ROOT/'benchmarks/results/q2-flight-aircraft-20261106T194738871303Z/results.json'
document_probe=json.loads(DOCUMENT_PROBE.read_text())
DATASET=ROOT/'benchmarks/faa_questions.json';raw_dataset=DATASET.read_bytes()
original_query=next(q['question'] for q in json.loads(raw_dataset)['questions'] if q['number']==2)
assert original_query.count('aircraft')==1
variant_query=original_query.replace('aircraft','flights')
COL='nara-493468575';TARGET='237UAP00003.pdf'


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


before=state();snapshot=corpus_snapshot(COL);version=model_version()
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
chunks=[dict(zip(['filename','document_id','chunk_id','text','metadata'],row[:-1])) for row in rows]
assert len(chunks)==len({x['document_id'] for x in chunks})==57
assert all(len(x['metadata']['page_spans'])==1 and x['metadata']['page_spans'][0]['page_number']==1 for x in chunks)
filenames=[x['filename'] for x in chunks];ti=filenames.index(TARGET);ci={x['chunk_id']:i for i,x in enumerate(chunks)}
for x in chunks:
 s=x['metadata']['page_spans'][0];assert x['text']==pages[(x['document_id'],1)][s['char_start']:s['char_end']]
view=next(v for v in prior['views']['both'] if v['filename']==TARGET)
assert chunks[ti]['text']==document_probe['original_narrative']
assert view['text']==document_probe['split_control'] and 'following his flight.' in view['text']
text=view['text'];mapping=view['derived_to_original_char'];base=chunks[ti]['metadata']['page_spans'][0]['char_start']
items=[];vectors=[]
for i,row in enumerate(rows):
 if i!=ti:
  items.append({'owner':i,'representation':'narrative','embedding_text':row[3]});vectors.append(row[-1].to_numpy())
for row in sr:
 i=ci[row[0]]
 if i!=ti:
  items.append({'owner':i,'representation':'sentence','embedding_text':row[1]});vectors.append(row[-1].to_numpy())
new=[]
for kind,a,b in [('narrative',0,len(text))]+[('sentence',a,b) for a,b in sentence_spans(text)]:
 positions=[x for x in mapping[a:b] if x is not None];lo,hi=min(positions),max(positions)+1
 raw=chunks[ti]['text'][lo:hi];assert raw==pages[(chunks[ti]['document_id'],1)][base+lo:base+hi]
 new.append({'owner':ti,'representation':kind,'embedding_text':text[a:b],'derived_spacing_only':True,
             'original_chunk_span':[lo,hi],'page_spans':[{'page_number':1,'char_start':base+lo,'char_end':base+hi}],
             'original_source_span':raw})
m=model();vectors.extend(list(m.embed([x['embedding_text'] for x in new])));items.extend(new)
V=np.array(vectors);V=V/np.linalg.norm(V,axis=1,keepdims=True);owners=np.array([x['owner'] for x in items])
queries={'original':original_query,'flights':variant_query}
preparations={name:prepare_query(q,'aviation-v1') for name,q in queries.items()}
assert all(p['matched_terms']==[] and p['embedding_text']==queries[name] for name,p in preparations.items())
retrieval={}
for name,p in preparations.items():
 v=np.asarray(next(m.query_embed(p['embedding_text'])));v=v/np.linalg.norm(v);scores=V@v
 values=[];winners=[]
 for i in range(len(chunks)):
  js=np.flatnonzero(owners==i);best=int(js[np.argmax(scores[js])]);values.append(float(scores[best]));winners.append(items[best])
 ranked=sorted(range(len(chunks)),key=lambda i:(-values[i],filenames[i],chunks[i]['document_id']))
 retrieval[name]={'scores':values,'order':ranked,'winners':winners}
assert retrieval['original']['order'].index(ti)+1==14
assert abs(retrieval['original']['scores'][ti]-document_probe['runs']['control']['cosine_score'])<1e-6


def candidate(i,score):
 return {'chunk_id':chunks[i]['chunk_id'],'document_id':chunks[i]['document_id'],'page_start':1,'page_end':1,
         'source':{'original_filename':filenames[i]},'score':score,'passage':text if i==ti else chunks[i]['text']}


runs={}
for name,retrieval_query,rerank_query in [('control','original','original'),('embedding_query_only','flights','original'),
                                         ('rerank_query_only','original','flights'),('both','flights','flights')]:
 index=retrieval[retrieval_query];pool=index['order'][:10]
 scored,metadata=rerank_results(queries[rerank_query],[candidate(i,index['scores'][i]) for i in pool],10)
 position=next((rank for rank,x in enumerate(scored,1) if x['source']['original_filename']==TARGET),None)
 for x in scored:
  i=filenames.index(x['source']['original_filename']);x['rerank_input']=x.pop('passage');x['passage']=chunks[i]['text']
  x['source_content_substituted']=False;x['spacing_corrected_input']=i==ti
 if name=='control':
  old=document_probe['runs']['control']
  assert [x['source']['original_filename'] for x in metadata['candidates']]==[x['source']['original_filename'] for x in old['reranking']['candidates']]
  assert max(abs(a['rerank_score']-b['rerank_score']) for a,b in zip(metadata['candidates'],old['reranking']['candidates']))<1e-4
 runs[name]={'retrieval_query':queries[retrieval_query],'rerank_query':queries[rerank_query],
             'retrieval_rank':index['order'].index(ti)+1,'cosine_score':index['scores'][ti],
             'retrieval_match':index['winners'][ti],'rerank_pool_rank':position,
             'top5_hit':position is not None and position<=5,'ranked_pool':scored,'top5':scored[:5],
             'top10_retrieval':[{'filename':filenames[i],'cosine_score':index['scores'][i]} for i in pool],'reranking':metadata}
 print(name,'retrieval',runs[name]['retrieval_rank'],'reranked',position,flush=True)
# Label-aware diagnostic only, to hold candidate composition fixed across query wording.
fixed_pool=retrieval['original']['order'][:10];assert ti not in fixed_pool
forced={}
for name,q in queries.items():
 candidates=[candidate(i,retrieval['original']['scores'][i]) for i in fixed_pool]+[candidate(ti,retrieval['original']['scores'][ti])]
 scored,metadata=rerank_results(q,candidates,11)
 pos=next(i for i,x in enumerate(scored,1) if x['source']['original_filename']==TARGET)
 forced[name]={'query':q,'diagnostic_only':True,'target_manually_injected_using_label':True,
               'target_rank_in_11':pos,'target_score':scored[pos-1]['rerank_score'],
               'ranking':[{'filename':x['source']['original_filename'],'score':x['rerank_score']} for x in scored],
               'metadata':{k:v for k,v in metadata.items() if k!='candidates'}}
assert abs(forced['original']['target_score']-document_probe['forced_fixed_pool']['split_flight']['target_score'])<1e-4
after=state();assert before==after and corpus_snapshot(COL)==snapshot
output={'query_variants':queries,'query_preparation':preparations,'original_narrative':chunks[ti]['text'],
        'split_search_view':text,'source_word_unchanged':'flight','runs':runs,'forced_fixed_pool':forced,
        'previous_document_probe_summary':{name:{k:x[k] for k in ['retrieval_rank','cosine_score','rerank_pool_rank','final_top5_hit']} for name,x in document_probe['runs'].items()},
        'corpus':snapshot,'embedding_model':MODEL_NAME,'embedding_version':version,'reranker':reranker_identity('minilm-v1'),
        'dataset_sha256':sha(raw_dataset),'protected_state_unchanged':True,'state_before':before,'state_after':after,
        'execution':'Q2-only diagnostic query substitution; split source wording retained, 57 docs, top-ten MiniLM, five returned',
        'script_sha256':sha(Path(__file__).read_bytes()),
        'git_status':subprocess.run(['git','status','--short'],capture_output=True,text=True,check=True).stdout}
(OUT/'results.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'output':str(OUT),'runs':{name:{k:x[k] for k in ['retrieval_rank','cosine_score','rerank_pool_rank','top5_hit']} for name,x in runs.items()},
                  'forced':{name:{k:x[k] for k in ['target_rank_in_11','target_score']} for name,x in forced.items()}},indent=2),flush=True)
