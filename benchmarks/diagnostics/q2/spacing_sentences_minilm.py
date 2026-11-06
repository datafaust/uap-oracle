"""Read-only spacing probes in narrative+sentence retrieval with MiniLM top-10 reranking."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import numpy as np
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.evaluate import corpus_snapshot, label_ranks, metrics, validate_dataset
from uap_oracle.glossary import prepare_query
from uap_oracle.rerank import rerank_model, rerank_results, reranker_identity
from uap_oracle.sentences import SENTENCE_VERSION, sentence_spans
from uap_oracle.settings import MODEL_NAME

ROOT=Path.cwd()
OUT=ROOT/'benchmarks/results'/('q2-spacing-sentences-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
DATASET=ROOT/'benchmarks/faa_questions.json'
raw_dataset=DATASET.read_bytes();dataset=json.loads(raw_dataset);COL=dataset['collection_id']
TARGET='237UAP00003.pdf'
OLD=json.loads((ROOT/'benchmarks/results/rerank-minilm-20261106T185711343185Z/reranked10/20261106T185712869113Z/results.json').read_text())
RULES={
 'following':('notmovingbutisfollowinghisflight','not moving but is following his flight'),
 'boundary':(').PICobserved','). PIC observed'),
}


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


before=state();validate_dataset(dataset);corpus=corpus_snapshot(COL);version=model_version()
assert corpus==OLD['corpus'] and sha(raw_dataset)==OLD['dataset_sha256']
with connect() as c:
 c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY');register_vector(c)
 rows=c.execute('SELECT d.original_filename,d.document_id,c.chunk_id,c.text,c.metadata,c.page_start,c.page_end,e.embedding '
                'FROM documents d JOIN chunks c USING(document_id) JOIN chunk_embeddings e USING(chunk_id) '
                'WHERE d.collection_id=%s AND e.embedding_model=%s AND e.embedding_version=%s ORDER BY d.original_filename,c.chunk_index',
                (COL,MODEL_NAME,version)).fetchall()
 chunks=[dict(zip(['filename','document_id','chunk_id','text','metadata','page_start','page_end'],row[:-1])) for row in rows]
 narrative_raw=np.array([row[-1].to_numpy() for row in rows])
 sr=c.execute('SELECT s.chunk_id,s.sentence_id,s.text,s.chunk_char_start,s.chunk_char_end,s.embedding '
              'FROM sentence_embeddings s JOIN chunks c USING(chunk_id) JOIN documents d USING(document_id) '
              'WHERE d.collection_id=%s AND s.embedding_model=%s AND s.embedding_version=%s AND s.representation_version=%s '
              'ORDER BY d.original_filename,c.chunk_index,s.sentence_index',(COL,MODEL_NAME,version,SENTENCE_VERSION)).fetchall()
 pages={(doc,n):text for doc,n,text in c.execute('SELECT p.document_id,p.page_number,p.text FROM pages p JOIN documents d USING(document_id) WHERE d.collection_id=%s',(COL,))}
assert len(chunks)==len({x['document_id'] for x in chunks})==57
assert all(x['page_start']==x['page_end']==1 and len(x['metadata']['page_spans'])==1 for x in chunks)
filenames=[x['filename'] for x in chunks];ti=filenames.index(TARGET);chunk_index={x['chunk_id']:i for i,x in enumerate(chunks)}
for x in chunks:
 s=x['metadata']['page_spans'][0]
 assert x['text']==pages[(x['document_id'],1)][s['char_start']:s['char_end']]
m=model();reranker_identity('minilm-v1')
prepared=[prepare_query(q['question'],'aviation-v1') for q in dataset['questions']]


def normalized(values):return values/np.linalg.norm(values,axis=1,keepdims=True)


def embed(texts):return normalized(np.array(list(m.embed(texts))))


Q=normalized(np.array([next(m.query_embed(p['embedding_text'])) for p in prepared]))


def correct(text,rule_names):
 """Apply insertion-only reviewed rules, recording a map back to original chars."""
 derived=text;mapping=list(range(len(text)));edits=[]
 for name in rule_names:
  old,new=RULES[name];offset=0
  while (start:=derived.find(old,offset))!=-1:
   previous=mapping[start:start+len(old)];replacement=[];j=0
   for ch in new:
    if j<len(old) and ch==old[j]:replacement.append(previous[j]);j+=1
    else:
     assert ch==' '
     replacement.append(None)
   assert j==len(old)
   old_positions=[x for x in previous if x is not None]
   edits.append({'rule':name,'original_chunk_span':[min(old_positions),max(old_positions)+1],'before':old,'after':new})
   derived=derived[:start]+new+derived[start+len(old):]
   mapping=mapping[:start]+replacement+mapping[start+len(old):]
   offset=start+len(new)
 assert len(derived)==len(mapping)
 assert ''.join(ch for ch,pos in zip(derived,mapping) if pos is not None)==text
 return {'text':derived,'derived_to_original_char':mapping,'edits':edits}


views={name:[correct(x['text'],rules) for x in chunks] for name,rules in [
 ('original',[]),('following_only',['following']),('boundary_only',['boundary']),('both',['following','boundary'])]}
print('Changed documents:',{name:[filenames[i] for i,v in enumerate(items) if v['edits']] for name,items in views.items()},flush=True)


def item(owner,kind,text,a,b,mapping,sentence_id=None):
 positions=[x for x in mapping[a:b] if x is not None];lo,hi=min(positions),max(positions)+1
 base=chunks[owner]['metadata']['page_spans'][0]['char_start']
 raw=chunks[owner]['text'][lo:hi]
 assert raw==pages[(chunks[owner]['document_id'],1)][base+lo:base+hi]
 return {'owner':owner,'representation':kind,'embedding_text':text[a:b],
         'derived_char_start':a,'derived_char_end':b,'original_chunk_span':[lo,hi],
         'page_spans':[{'page_number':1,'char_start':base+lo,'char_end':base+hi}],
         'original_source_span_text':raw,'derived':text[a:b]!=raw,'sentence_id':sentence_id}


base_items=[item(i,'narrative',x['text'],0,len(x['text']),list(range(len(x['text'])))) for i,x in enumerate(chunks)]
base_vectors=list(normalized(narrative_raw))
for row in sr:
 i=chunk_index[row[0]];base_items.append(item(i,'sentence',chunks[i]['text'],row[3],row[4],list(range(len(chunks[i]['text']))),row[1]));base_vectors.append(normalized(np.array([row[-1].to_numpy()]))[0])
base_vectors=np.array(base_vectors)
indexes={}
for view_name,view in views.items():
 changed={i for i,v in enumerate(view) if v['edits']}
 keep=[j for j,x in enumerate(base_items) if x['owner'] not in changed]
 items=[base_items[j] for j in keep];vectors=[base_vectors[j] for j in keep]
 additions=[]
 for i in sorted(changed):
  v=view[i];additions.append(item(i,'narrative',v['text'],0,len(v['text']),v['derived_to_original_char']))
  for a,b in sentence_spans(v['text']):additions.append(item(i,'sentence',v['text'],a,b,v['derived_to_original_char']))
 if additions:
  vectors.extend(embed([x['embedding_text'] for x in additions]));items.extend(additions)
 scores=Q@np.array(vectors).T
 owners=np.array([x['owner'] for x in items]);doc_scores=[];winners=[]
 for i in range(len(chunks)):
  js=np.flatnonzero(owners==i);best=js[np.argmax(scores[:,js],axis=1)]
  doc_scores.append(scores[np.arange(len(dataset['questions'])),best]);winners.append(best)
 indexes[view_name]={'scores':np.array(doc_scores).T,'winners':np.array(winners).T,'items':items}


def order(scores):return sorted(range(len(chunks)),key=lambda i:(-float(scores[i]),filenames[i],chunks[i]['document_id']))


conditions=[('control','original','original'),('following_only','following_only','following_only'),
            ('boundary_only','boundary_only','boundary_only'),('both','both','both'),
            ('both_index_only','both','original'),('both_rerank_only','original','both')]
runs={}
for name,index_view,rerank_view in conditions:
 index=indexes[index_view];records=[]
 for qi,q in enumerate(dataset['questions']):
  values=index['scores'][qi];ranked=order(values);pool=ranked[:10]
  candidates=[{'chunk_id':chunks[i]['chunk_id'],'document_id':chunks[i]['document_id'],
               'page_start':chunks[i]['page_start'],'page_end':chunks[i]['page_end'],'score':float(values[i]),
               'source':{'original_filename':filenames[i]},'passage':views[rerank_view][i]['text']} for i in pool]
  start=perf_counter();selected,metadata=rerank_results(q['question'],candidates,5);elapsed=(perf_counter()-start)*1000
  final_all=sorted(metadata['candidates'],key=lambda x:(-x['rerank_score'],x['retrieval_rank']))
  for result in selected:
   owner=filenames.index(result['source']['original_filename'])
   result['rerank_input']=result.pop('passage');result['rerank_input_derived']=bool(views[rerank_view][owner]['edits'])
   result['passage']=chunks[owner]['text']
   result['retrieval_match']=index['items'][int(index['winners'][qi,owner])]
   assert result['passage']==chunks[owner]['text']
  assert len(selected)==len({x['document_id'] for x in selected})==5
  known=label_ranks(q['known_supporting_sources'],selected);candidate_known=label_ranks(q['known_supporting_sources'],candidates)
  target_pool_rank=ranked.index(ti)+1
  target_reranked_rank=next((i for i,x in enumerate(final_all,1) if x['source']['original_filename']==TARGET),None)
  target_score=next((x['rerank_score'] for x in final_all if x['source']['original_filename']==TARGET),None)
  records.append({'number':q['number'],'question':q['question'],'status':'ok','results':selected,
                  'known_source_ranks':known,'first_known_rank':min((x['rank'] for x in known if x['rank']),default=None),
                  'candidate_known_source_ranks':candidate_known,'reranking':metadata,'rerank_elapsed_ms':elapsed,
                  'target':{'retrieval_rank':target_pool_rank,'cosine_score':float(values[ti]),'rerank_pool_rank':target_reranked_rank,
                            'rerank_score':target_score,'retrieval_match':index['items'][int(index['winners'][qi,ti])]}})
  if name=='control':
   old=OLD['questions'][qi]
   assert [x['source']['original_filename'] for x in metadata['candidates']]==[x['source']['original_filename'] for x in old['reranking']['candidates']]
   assert [x['chunk_id'] for x in selected]==[x['chunk_id'] for x in old['results']]
   assert max(abs(a['rerank_score']-b['rerank_score']) for a,b in zip(metadata['candidates'],old['reranking']['candidates']))<1e-4
 q2=next(x for x in records if x['number']==2)
 # Direct target scoring isolates reranker readability even when retrieval excludes it.
 forced=[{'chunk_id':chunks[ti]['chunk_id'],'document_id':chunks[ti]['document_id'],'page_start':1,'page_end':1,
          'source':{'original_filename':TARGET},'score':q2['target']['cosine_score'],'passage':views[rerank_view][ti]['text']}]
 direct,_=rerank_results(q2['question'],forced,1)
 q2['target']['diagnostic_direct_rerank_score']=direct[0]['rerank_score']
 candidates_records=[{'status':x['status'],'known_source_ranks':x['candidate_known_source_ranks'],
                      'first_known_rank':min((s['rank'] for s in x['candidate_known_source_ranks'] if s['rank']),default=None)} for x in records]
 runs[name]={'index_view':index_view,'rerank_view':rerank_view,'questions':records,'metrics':metrics(records,5),
             'candidate_metrics':metrics(candidates_records,10),'q2_target':q2['target']}
 runs[name]['changes_vs_control']=[{'number':a['number'],'before':a['first_known_rank'],'after':b['first_known_rank']} for a,b in zip(runs['control']['questions'],records) if a['first_known_rank']!=b['first_known_rank']]
 runs[name]['result_list_changes_vs_control']=[a['number'] for a,b in zip(runs['control']['questions'],records) if [x['chunk_id'] for x in a['results']]!=[x['chunk_id'] for x in b['results']]]
 print(name,'Q2',q2['target']['retrieval_rank'],'->',q2['target']['rerank_pool_rank'],'metrics',runs[name]['metrics'],flush=True)
 (OUT/'checkpoint.json').write_text(json.dumps(runs,indent=2,ensure_ascii=False)+'\n')
after=state();assert before==after and corpus_snapshot(COL)==corpus
output={'rules':RULES,'application_policy':'literal rules applied uniformly to all 57 narratives; only matching documents change',
        'views':{name:[{'filename':filenames[i],**v} for i,v in enumerate(view) if v['edits'] or filenames[i]==TARGET] for name,view in views.items()},
        'runs':runs,'queries':prepared,'dataset_id':dataset['dataset_id'],'dataset_sha256':sha(raw_dataset),'corpus':corpus,
        'embedding_model':MODEL_NAME,'embedding_version':version,'reranker':reranker_identity('minilm-v1'),
        'sentence_version':SENTENCE_VERSION,'state_before':before,'state_after':after,'protected_state_unchanged':True,
        'script_sha256':sha(Path(__file__).read_bytes()),'git_status':subprocess.run(['git','status','--short'],capture_output=True,text=True,check=True).stdout}
(OUT/'results.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
print('OUTPUT',OUT,flush=True)
