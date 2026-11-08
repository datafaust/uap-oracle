"""Pinned MiniLM/BGE INT8 comparison on frozen expanded-corpus diagnostic pools."""
import json
import math
import runpy
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch

from fastembed.rerank.cross_encoder import TextCrossEncoder
from tokenizers import Tokenizer

from uap_oracle.db import connect
from uap_oracle.rerank import rerank_model, reranker_identity
from uap_oracle.settings import MODEL_CACHE
from uap_oracle.text_views import spacing_view

BASE=Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
Q20=Path('benchmarks/results/q20-forced-pool/20261108T030111813005Z/results.json')
Q14=Path('benchmarks/results/q14-wording-conditions/20261108T023946960948Z/results.json')
Q21=Path('benchmarks/results/q21-reranker-preparation-20261107T130408022748Z/results.json')
BGE_REV='6f5ff65298512715a1e669753bc754d2bc8f367b'
BGE_NAME='BAAI/bge-reranker-v2-m3-int8'
BGE_SHA='912fc1215c2dbff6499700534bd8d31253af01573861abbfc43afd1fab6cce5d'


def main():
    helpers=runpy.run_path('benchmarks/diagnostics/q14/expanded_control.py')
    before=helpers['state']()
    saved=json.loads(BASE.read_text())
    q20=json.loads(Q20.read_text())
    q14=json.loads(Q14.read_text())
    q21=json.loads(Q21.read_text())
    out=Path('benchmarks/results/expanded-reranker-comparison')/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    cases=[]
    # Each original or synthetic Q20 passage was independently inserted as #11.
    for r in q20['results']:
        pool=sorted(r['ranking'],key=lambda c:c['retrieval_rank'])
        cases.append({'id':'q20_'+r['scenario'],'group':'q20','query':q20['query'],
                      'synthetic':r['synthetic'],'pool':pool,
                      'target_id':pool[-1]['document_id'],
                      'expected_minilm':{c['chunk_id']:c['rerank_score'] for c in r['ranking']}})
    for r in q14['runs']:
        if r['condition']!='control':
            continue
        pool=r['inputs']
        target=next(c for c in pool if c['source']['original_filename']=='237UAP00604.pdf')
        cases.append({'id':'q14_'+r['scenario'],'group':'q14','query':r['query'],
                      'synthetic':r['synthetic'],'pool':pool,'target_id':target['document_id'],
                      'expected_minilm':{c['chunk_id']:c['rerank_score'] for c in r['ranking']}})
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        chunks={r[0]:r for r in conn.execute('SELECT chunk_id,document_id,text,page_start,page_end,metadata FROM chunks')}
        for q in (q for q in saved['questions'] if q['number']==21):
            pool=[{**c,'passage':chunks[c['chunk_id']][2]} for c in q['reranking']['candidates']]
            target=next(c for c in pool if c['source']['original_filename']=='237UAP00611.pdf')
            for key,query in [('original',q['question']),('literal_reverse',q21['queries']['literal_reverse']),
                              ('alert_reverse',q21['queries']['alert_reverse']),
                              ('concise_forward',q21['concise_queries']['forward']),
                              ('concise_reverse',q21['concise_queries']['literal_reverse'])]:
                cases.append({'id':'q21_'+key,'group':'q21','query':query,'synthetic':False,
                              'pool':pool,'target_id':target['document_id'],
                              'expected_minilm':{c['chunk_id']:c['rerank_score'] for c in pool} if key=='original' else None})
        verified=set()
        for case in cases:
            if case['synthetic']:
                continue
            for c in case['pool']:
                row=chunks[c['chunk_id']]
                assert (row[1],row[2],row[3],row[4])==(c['document_id'],c['passage'],c['page_start'],c['page_end'])
                assert not spacing_view(c['passage'])[2]
                parts=[]
                for span in row[5]['page_spans']:
                    page=conn.execute('SELECT text FROM pages WHERE document_id=%s AND page_number=%s',
                                      (row[1],span['page_number'])).fetchone()[0]
                    assert row[3]<=span['page_number']<=row[4]
                    parts.append(page[span['char_start']:span['char_end']])
                assert '\n'.join(parts)==row[2]
                asset=conn.execute("SELECT storage_uri,sha256 FROM assets WHERE document_id=%s AND asset_type='original_pdf'",(row[1],)).fetchone()
                assert helpers['sha'](Path(asset[0]).read_bytes())==asset[1]==c['source']['sha256']
                verified.add(c['chunk_id'])
    model_path=MODEL_CACHE/'rerank-experiments'/'models--onnx-community--bge-reranker-v2-m3-ONNX'/'snapshots'/BGE_REV
    assert helpers['sha']((model_path/'onnx/model_int8.onnx').read_bytes())==BGE_SHA
    start=perf_counter()
    mini=rerank_model()
    mini_init=(perf_counter()-start)*1000
    start=perf_counter()
    bge=TextCrossEncoder(BGE_NAME,specific_model_path=str(model_path),cache_dir=str(MODEL_CACHE/'rerank-experiments'),
                        providers=['CPUExecutionProvider'],threads=2)
    bge_init=(perf_counter()-start)*1000
    models={'minilm':mini,'bge_int8':bge}
    identities={'minilm':{**reranker_identity('minilm-v1'),'initialization_ms':mini_init},
                'bge_int8':{'model':BGE_NAME,'revision':BGE_REV,'model_sha256':BGE_SHA,'precision':'INT8',
                            'runtime':'fastembed-'+version('fastembed'),'onnxruntime':version('onnxruntime'),
                            'provider':'CPUExecutionProvider','threads':2,'initialization_ms':bge_init}}
    tokenizers={}
    for name,encoder in models.items():
        tokenizers[name]=Tokenizer.from_str(encoder.model.tokenizer.to_str())
        tokenizers[name].no_truncation()
        tokenizers[name].no_padding()
        identities[name]['tokenizer_truncation']=encoder.model.tokenizer.truncation

    def score(name,case):
        encoder=models[name]
        texts=[c['passage'] for c in case['pool']]
        # Count and validate outside timed inference.
        expected=[tokenizers[name].encode(case['query'],text).ids for text in texts]
        limit=identities[name]['tokenizer_truncation']['max_length']
        assert max(map(len,expected))<=limit
        captured=[]
        tokenize=encoder.model.tokenize

        def capture(pairs,**kwargs):
            encoded=tokenize(pairs,**kwargs)
            captured.extend(zip(pairs,encoded))
            return encoded

        with patch.object(encoder.model,'tokenize',side_effect=capture):
            start=perf_counter()
            values=[float(v) for v in encoder.rerank(case['query'],texts,batch_size=16)]
            elapsed=(perf_counter()-start)*1000
        assert len(values)==len(texts)==len(captured) and all(math.isfinite(v) for v in values)
        for ((query,text),encoding),ids,original in zip(captured,expected,texts,strict=True):
            assert query==case['query'] and text==original
            active=[t for t,m in zip(encoding.ids,encoding.attention_mask,strict=True) if m]
            assert active==ids and not encoding.overflowing
        ranking=sorted(range(len(texts)),key=lambda i:(-values[i],i))
        ordered=[{'pool_position':i+1,'chunk_id':case['pool'][i]['chunk_id'],
                  'document_id':case['pool'][i]['document_id'],
                  'filename':case['pool'][i]['source']['original_filename'],'score':values[i]} for i in ranking]
        target_rank,target=next((i,c) for i,c in enumerate(ordered,1) if c['document_id']==case['target_id'])
        if name=='minilm' and case.get('expected_minilm'):
            assert all(abs(values[i]-case['expected_minilm'][c['chunk_id']])<1e-4 for i,c in enumerate(case['pool']))
        return {'ranking':ordered,'target_rank':target_rank,'target_score':target['score'],
                'inference_ms':elapsed,'pair_token_counts':list(map(len,expected)),
                'all_runtime_token_ids_match_untruncated_input':True}

    # One full warmup call per model, excluded from reported timings.
    for name in models:
        score(name,cases[0])
    results=[]
    for index,case in enumerate(cases):
        result={'case_id':case['id'],'models':{}}
        # Alternate execution order to reduce systematic order bias.
        order=('minilm','bge_int8') if index%2==0 else ('bge_int8','minilm')
        for name in order:
            result['models'][name]=score(name,case)
        results.append(result)
        print(case['id'],{k:{'rank':v['target_rank'],'ms':round(v['inference_ms'],1)} for k,v in result['models'].items()},flush=True)
        (out/'checkpoint.json').write_text(json.dumps({'models':identities,'cases':cases,'results':results},indent=2)+'\n')
    latency=[]
    originals=('q20_real_source','q14_real_source','q21_original')
    for case in (c for c in cases if c['id'] in originals):
        samples={name:[] for name in models}
        deviations={name:0.0 for name in models}
        expected_scores={name:{c['chunk_id']:c['score'] for c in next(r for r in results if r['case_id']==case['id'])['models'][name]['ranking']} for name in models}
        for iteration in range(3):
            for name in (('minilm','bge_int8') if iteration%2==0 else ('bge_int8','minilm')):
                sample=score(name,case)
                samples[name].append(sample['inference_ms'])
                deviations[name]=max(deviations[name],max(abs(c['score']-expected_scores[name][c['chunk_id']]) for c in sample['ranking']))
        row={'case_id':case['id'],'samples_ms':samples,'median_ms':{k:median(v) for k,v in samples.items()},
             'max_repeat_score_difference':deviations}
        latency.append(row)
        print('LATENCY',case['id'],row['median_ms'],flush=True)
    after=helpers['state']()
    assert before==after
    output={'diagnostic_only':True,'forced_inclusion_not_a_retrieval_benchmark_hit':True,
            'synthetic_cases_are_not_source_evidence':True,'models':identities,
            'input_artifact_sha256':{str(p):helpers['sha'](p.read_bytes()) for p in (BASE,Q20,Q14,Q21)},
            'cases':cases,'results':results,'warm_latency':latency,'verified_real_chunks':len(verified),
            'timing_policy':'Warm sequential CPU inference with runtime tokenization; no model loading, retrieval, untruncated verification, HTTP or serialization. Fixed pool order, batch_size=16. Three repeats per original case, alternating model order.',
            'q21_reverse_caveat':'00632 has collision-avoidance alerts and no ATC returns; not a verified positive label for literal TCAS UAP detection. Literal reverse primarily checks contradictory 00611 demotion.',
            'protected_state_unchanged':True,'state_before':before,'state_after':after}
    (out/'results.json').write_text(json.dumps(output,indent=2)+'\n')
    print('SAVED',out,flush=True)


if __name__=='__main__':
    main()
