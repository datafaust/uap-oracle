"""Read-only Q19 experiments. Run: uv run python benchmarks/diagnostics/q19/diagnose.py"""
import hashlib, json, re, math, inspect
from pathlib import Path
from collections import Counter
import numpy as np
from pgvector.psycopg import register_vector
from uap_oracle.db import connect
from uap_oracle.api import search
from uap_oracle.embeddings import model, model_version
from uap_oracle.glossary import prepare_query
from uap_oracle.evaluate import corpus_snapshot, metrics, label_ranks
from uap_oracle.extract import extract_pages

OUT=Path('benchmarks/results/q19-diagnostic-20261106')
OUT.mkdir(parents=True,exist_ok=True)
COL='nara-493468575'
data=Path('benchmarks/faa_questions.json').read_bytes(); dataset=json.loads(data)
def db_digest():
    with connect() as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        content={table:conn.execute(f'SELECT row_to_json(t)::text FROM {table} t ORDER BY row_to_json(t)::text').fetchall() for table in ['collections','documents','pages','chunks','chunk_embeddings','assets','processing_runs','processing_events']}
    return hashlib.sha256(json.dumps(content,sort_keys=True).encode()).hexdigest()
before_digest=db_digest()
before=corpus_snapshot(COL)
with connect() as conn:
    conn.execute('SET TRANSACTION READ ONLY'); register_vector(conn)
    cur=conn.execute('''SELECT d.original_filename,c.chunk_id,c.text,c.metadata,c.page_start,c.page_end,
    p.text AS page_text,e.embedding,a.storage_uri,a.sha256,d.source_url
    FROM documents d JOIN chunks c USING(document_id) JOIN pages p USING(document_id)
    JOIN chunk_embeddings e USING(chunk_id) JOIN assets a USING(document_id)
    WHERE d.collection_id=%s AND a.asset_type='original_pdf' ORDER BY d.original_filename''',(COL,))
    names=[x.name for x in cur.description]; rows=[dict(zip(names,r)) for r in cur]
m=model(); tok=m.model.tokenizer
stored=np.array([r.pop('embedding').to_numpy() for r in rows]); V=stored/np.linalg.norm(stored,axis=1,keepdims=True)
filenames=[r['original_filename'] for r in rows]; ti=filenames.index('237UAP00517.pdf'); target=rows[ti]
q19=dataset['questions'][18]['question']
texts=[prepare_query(q['question'])['embedding_text'] for q in dataset['questions']]
def embeddings(texts):
    a=np.array(list(m.embed(texts))); return a/np.linalg.norm(a,axis=1,keepdims=True)
Q=embeddings(texts); control=Q@V.T
api=search(q=q19,limit=50,collection_id=COL,glossary='aviation-v1')
def ranking(scores): return np.argsort(-scores,kind='stable').tolist()
def target_result(scores):
    order=ranking(scores)
    return {'rank':order.index(ti)+1,'score':float(scores[ti]),'top5':[{'filename':filenames[i],'score':float(scores[i])} for i in order[:5]]}
fresh_raw=np.array(list(m.embed([target['text']])))[0]
fresh=fresh_raw/np.linalg.norm(fresh_raw)
# Token counting uses cloned tokenizer, preserving runtime tokenizer configuration.
from tokenizers import Tokenizer
t=Tokenizer.from_str(tok.to_str()); t.no_truncation()
counts={k:len(t.encode(s).ids) for k,s in [('query',q19),('target',target['text'])]}
counts['corpus_max']=max(len(t.encode(r['text']).ids) for r in rows)
raw=Path(target['storage_uri']).read_bytes()
checks={'snapshot':before,'model_version':model_version(),'query_preparation':api['query_preparation'],
 'tokenizer_truncation':tok.truncation,'token_counts':counts,
 'fresh_stored_max_abs_difference':float(np.max(abs(fresh_raw-stored[ti]))),
 'all_chunk_spans_valid':all(r['text']==r['page_text'][r['metadata']['page_spans'][0]['char_start']:r['metadata']['page_spans'][0]['char_end']] for r in rows),
 'pdf_hash_matches':hashlib.sha256(raw).hexdigest()==target['sha256'],
 'fresh_extraction_matches':extract_pages(raw)[0]['text']==target['page_text'],
 'api_exact_top50_equal':[r['source']['original_filename'] for r in api['results']]==[filenames[i] for i in ranking(control[18])[:50]],
 'api_exact_max_score_difference':max(abs(r['score']-float(control[18,filenames.index(r['source']['original_filename'])])) for r in api['results']),
 'query_embed_implementation':inspect.getsource(m.model.query_embed)}
variants={'control':q19,'periodically':q19.replace('repeatedly','periodically'),
 'concise':'stationary light turning on and off',
 'source_wording':'A stationary white light that turned on and off periodically.',
 'instruction':'Represent this sentence for searching relevant passages: '+q19}
probes={name:target_result(v@V.T) for name,v in zip(variants,embeddings(list(variants.values())))}
# Deterministic sentence spans: punctuation followed by whitespace; no rewritten source text.
def sentences(s):
    spans=[]; start=0
    for match in re.finditer(r'[.!?](?=\s|$)',s):
        end=match.end()
        if s[start:end].strip():
            lo=start
            while s[lo].isspace():lo+=1
            spans.append((lo,end))
        start=end
    if s[start:].strip():
        while s[start].isspace():start+=1
        spans.append((start,len(s)))
    return spans
spans=[sentences(r['text']) for r in rows]
obs=next((a,b) for a,b in spans[ti] if 'STATIONARY WHITE LIGHT' in target['text'][a:b])
j=spans[ti].index(obs); window=(spans[ti][max(0,j-1)][0],spans[ti][min(len(spans[ti])-1,j+1)][1])
end=target['text'].find(' MULTIPLE ACFT',obs[1]); trimmed=(obs[0],end if end!=-1 else obs[1])
representations={}
for name,(a,b) in {'observation_sentence':obs,'adjacent_window':window,'without_operational_context':trimmed}.items():
    scores=control[18].copy(); scores[ti]=Q[18]@embeddings([target['text'][a:b]])[0]
    representations[name]={'span_in_chunk':[a,b],'text':target['text'][a:b],**target_result(scores)}
matrices={'control':control,'instruction':embeddings(['Represent this sentence for searching relevant passages: '+s for s in texts])@V.T}
allspans={}
for method in ['sentence_max','adjacent_window_max']:
    items=[]; owners=[]; provenance=[]
    for i,r in enumerate(rows):
        for j,(a,b) in enumerate(spans[i]):
            if method=='adjacent_window_max': a,b=spans[i][max(0,j-1)][0],spans[i][min(len(spans[i])-1,j+1)][1]
            items.append(r['text'][a:b]); owners.append(i); provenance.append({'filename':filenames[i],'chunk_span':[a,b],'page':r['page_start'],'page_span':[r['metadata']['page_spans'][0]['char_start']+a,r['metadata']['page_spans'][0]['char_start']+b]})
    sims=Q@embeddings(items).T
    matrices[method]=np.stack([sims[:,np.array(owners)==i].max(axis=1) for i in range(len(rows))],axis=1)
    allspans[method]=provenance
matrices['narrative_sentence_max']=np.maximum(control,matrices['sentence_max'])
# BM25 with no stemming, no stopword removal: on/off remain available.
def tokens(s): return re.findall(r'[a-z0-9]+',s.lower())
cts=[Counter(tokens(r['text'])) for r in rows]; lens=np.array([sum(c.values()) for c in cts]); avg=lens.mean(); n=len(rows)
idf={w:math.log(1+(n-sum(w in c for c in cts)+.5)/(sum(w in c for c in cts)+.5)) for w in set().union(*cts)}
lex=np.array([[sum(idf.get(w,0)*(c[w]*2.5)/(c[w]+1.5*(.25+.75*dl/avg)) for w in set(tokens(s))) for c,dl in zip(cts,lens)] for s in texts])
matrices['bm25']=lex
# Fixed equal-weight RRF; constants are diagnostic conditions, not fitted parameters.
for k in [10,60]:
    dense_ranks=np.argsort(np.argsort(-control,axis=1,kind='stable'),axis=1,kind='stable')+1
    lex_ranks=np.argsort(np.argsort(-lex,axis=1,kind='stable'),axis=1,kind='stable')+1
    matrices[f'rrf_{k}']=1/(k+dense_ranks)+1/(k+lex_ranks)
def evaluate(matrix):
    records=[]
    for q,scores in zip(dataset['questions'],matrix):
        results=[{'source':{'original_filename':filenames[i]},'page_start':rows[i]['page_start'],'page_end':rows[i]['page_end'],'score':float(scores[i])} for i in ranking(scores)[:5]]
        ranks=label_ranks(q['known_supporting_sources'],results)
        records.append({'number':q['number'],'status':'ok','results':results,'known_source_ranks':ranks,'first_known_rank':min((r['rank'] for r in ranks if r['rank']),default=None)})
    return {'metrics':metrics(records,5),'questions':records,'q19':target_result(matrix[18])}
runs={name:evaluate(a) for name,a in matrices.items()}
for name,run in runs.items():
    run['changes_vs_control']=[{'number':a['number'],'before':a['first_known_rank'],'after':b['first_known_rank']} for a,b in zip(runs['control']['questions'],run['questions']) if a['first_known_rank']!=b['first_known_rank']]
recall={}
for name,matrix in matrices.items():
    recall[name]={str(k):sum(any(filenames[i] in {s['filename'] for s in q['known_supporting_sources']} for i in ranking(scores)[:k]) for q,scores in zip(dataset['questions'],matrix)) for k in [10,20]}
# Strong content fingerprint before/after includes stored vectors and all relevant records.
checks['database_fingerprint_start']=before_digest
checks['database_fingerprint_end']=db_digest()
checks['database_unchanged']=checks['database_fingerprint_end']==before_digest
checks['snapshot_unchanged']=before==corpus_snapshot(COL)
checks['benchmark_unchanged']=data==Path('benchmarks/faa_questions.json').read_bytes()
saved=json.loads(Path('benchmarks/results/glossary-on/20261106T181545211300Z/results.json').read_text())
checks['all_control_top5_match_saved_baseline']=all([r['source']['original_filename'] for r in a['results']]==[r['source']['original_filename'] for r in b['results']] for a,b in zip(saved['questions'],runs['control']['questions']))
result={'checks':checks,'dataset_sha256':hashlib.sha256(data).hexdigest(),'query_variants':variants,'query_probes':probes,'target_only_representations':representations,'runs':runs,'candidate_hit_counts':recall,'rows':rows,'span_provenance':allspans,'api_q19':api}
(OUT/'results.json').write_text(json.dumps(result,indent=2,default=str)+'\n')
print(json.dumps({'checks':{k:v for k,v in checks.items() if k!='snapshot'},'probes':probes,'target_only':representations,'runs':{k:{'metrics':v['metrics'],'q19':v['q19'],'changes':v['changes_vs_control']} for k,v in runs.items()},'candidate_hits':recall},indent=2))
