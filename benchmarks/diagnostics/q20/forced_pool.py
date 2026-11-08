"""Q20 forced-source reranking and separate synthetic role probes, not benchmark hits."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from tokenizers import Tokenizer

from uap_oracle.db import connect
from uap_oracle.rerank import rerank_model, rerank_results
from uap_oracle.text_views import spacing_view

BASELINE=Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
PROBES=Path('benchmarks/results/q20-abbreviation-probe/20261108T025442881453Z/results.json')


def main():
    helpers=runpy.run_path('benchmarks/diagnostics/q14/expanded_control.py')
    before=helpers['state']()
    baseline=json.loads(BASELINE.read_text())
    probes=json.loads(PROBES.read_text())
    q=next(x for x in baseline['questions'] if x['number']==20)
    assert probes['query']==q['question']
    pool=[]
    real_items=q['reranking']['candidates']+[probes['target']]
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for item in real_items:
            text,metadata,doc,start,end,name,asset_path,asset_hash=conn.execute(
                'SELECT c.text,c.metadata,c.document_id,c.page_start,c.page_end,'
                'd.original_filename,a.storage_uri,a.sha256 FROM chunks c '
                'JOIN documents d USING(document_id) JOIN assets a USING(document_id) '
                "WHERE c.chunk_id=%s AND a.asset_type='original_pdf'",(item['chunk_id'],)).fetchone()
            assert (doc,start,end,name)==(item['document_id'],item['page_start'],item['page_end'],item['source']['original_filename'])
            assert helpers['sha'](Path(asset_path).read_bytes())==asset_hash==item['source']['sha256']
            parts=[]
            for span in metadata['page_spans']:
                page=conn.execute('SELECT text FROM pages WHERE document_id=%s AND page_number=%s',
                                  (doc,span['page_number'])).fetchone()[0]
                assert start<=span['page_number']<=end
                parts.append(page[span['char_start']:span['char_end']])
            assert '\n'.join(parts)==text
            derived,_,edits=spacing_view(text)
            assert not edits
            pool.append({**item,'passage':derived})
    original_pool,target=pool[:10],pool[10]
    assert len({x['document_id'] for x in pool})==11
    scenarios={r['scenario']:r['passage'] for r in probes['results'] if r['condition']=='control'}
    assert scenarios['real_source']==target['passage']
    encoder=rerank_model()
    tokenizer=Tokenizer.from_str(encoder.model.tokenizer.to_str())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    tokenize=encoder.model.tokenize
    captured=[]

    def capture(pairs,**kwargs):
        encodings=tokenize(pairs,**kwargs)
        for pair,encoding in zip(pairs,encodings,strict=True):
            ids=[t for t,m in zip(encoding.ids,encoding.attention_mask,strict=True) if m]
            assert ids==tokenizer.encode(*pair).ids and not encoding.overflowing
            captured.append({'query':pair[0],'passage':pair[1],'active_token_count':len(ids),
                             'runtime_ids_match_untruncated_encoding':True})
        return encodings

    results=[]
    with patch.object(encoder.model,'tokenize',side_effect=capture):
        control,control_metadata=rerank_results(q['question'],original_pool,10)
        assert [x['chunk_id'] for x in control[:5]]==[x['chunk_id'] for x in q['results']]
        for a,b in zip(control_metadata['candidates'],q['reranking']['candidates'],strict=True):
            assert a['chunk_id']==b['chunk_id'] and abs(a['rerank_score']-b['rerank_score'])<1e-4
        for scenario,text in scenarios.items():
            if scenario=='real_source':
                extra=target
            else:
                # Synthetic IDs are separate from real chunk/asset citations.
                extra={'chunk_id':'synthetic-q20-'+scenario,'document_id':'synthetic-q20-'+scenario,
                       'page_start':1,'page_end':1,'score':None,'passage':text,
                       'source':{'original_filename':'SYNTHETIC: '+scenario},
                       'synthetic':True,'base_template_filename':'237UAP00605.pdf'}
            ranking,metadata=rerank_results(q['question'],original_pool+[extra],11)
            for a,b in zip(metadata['candidates'][:10],q['reranking']['candidates'],strict=True):
                assert a['chunk_id']==b['chunk_id'] and abs(a['rerank_score']-b['rerank_score'])<1e-4
            rank,hit=next((i,x) for i,x in enumerate(ranking,1) if x['document_id']==extra['document_id'])
            other=[x for x in ranking if x['document_id']!=extra['document_id']]
            result={'scenario':scenario,'synthetic':scenario!='real_source','ranking':ranking,
                    'metadata':metadata,'inserted_rank':rank,'inserted_score':hit['rerank_score'],
                    'inserted_in_top5':rank<=5,
                    'margin_over_fifth_original_candidate':hit['rerank_score']-other[4]['rerank_score']}
            results.append(result)
            print(scenario,'rank',rank,'score',round(hit['rerank_score'],6),
                  'margin',round(result['margin_over_fifth_original_candidate'],6))
            print('TOP5',[(i,x['source']['original_filename'],round(x['rerank_score'],6))
                          for i,x in enumerate(ranking[:5],1)])
    after=helpers['state']()
    assert before==after
    assert len(captured)==65
    out=Path('benchmarks/results/q20-forced-pool')/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    result={'diagnostic_only':True,'target_forced_using_known_label_not_a_benchmark_hit':True,
            'synthetic_replacements_are_not_real_sources':True,
            'baseline':str(BASELINE),'baseline_sha256':helpers['sha'](BASELINE.read_bytes()),
            'probe_artifact':str(PROBES),'probe_sha256':helpers['sha'](PROBES.read_bytes()),
            'query':q['question'],'original_ten_control_ranking':control,
            'original_ten_control_metadata':control_metadata,'results':results,
            'captured_runtime_inputs':captured,'max_pair_tokens':max(c['active_token_count'] for c in captured),
            'protected_state_unchanged':True,'state_before':before,'state_after':after}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Saved',out,'max tokens',result['max_pair_tokens'])


if __name__=='__main__':
    main()
