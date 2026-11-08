"""Q20 target-only abbreviation probes; hypothetical ranks are not benchmark hits."""
import json
import re
import runpy
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import embed, model, model_version
from uap_oracle.sentences import sentence_spans
from uap_oracle.settings import MODEL_NAME
from uap_oracle.text_views import retrieve_spacing


def transform(text, condition):
    if condition in ('expand_usaf','expand_both'):
        text=re.sub(r'\bUSAF\b','U.S. Air Force',text)
    if condition in ('expand_f16','expand_both'):
        text=re.sub(r'\bF16\b','F-16 fighter aircraft',text)
    return text


def main():
    helpers=runpy.run_path('benchmarks/diagnostics/q14/expanded_control.py')
    before=helpers['state']()
    baseline=Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
    run=json.loads(baseline.read_text())
    q=next(x for x in run['questions'] if x['number']==20)
    vector=np.asarray(next(model().query_embed(q['query_preparation']['embedding_text'])),dtype=np.float64)
    vector/=np.linalg.norm(vector)
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        ranked=retrieve_spacing(conn,vector,model_version(),run['collection_id'],'narrative-sentences',176)
    assert [c['chunk_id'] for c in ranked[:10]]==[c['chunk_id'] for c in q['reranking']['candidates']]
    target=next(c for c in ranked if c['source']['original_filename']=='237UAP00605.pdf')
    original=target['passage']
    assert original.count('USAF')==1 and original.count('F16')==1
    prefix=original[:original.index('EGLIN AFB')]
    suffix=original[original.index('DESCRIPTION OF UAP'):]
    civilian='EGLIN AFB ADVISED A CIVILIAN AIRCRAFT REPORTED AN UNIDENTIFIED AERIAL PHENOMENON AT UNKN ALTITUDE 10 S OF VPS. '
    scenarios={
        'real_source':original,
        'synthetic_fighter_nearby':prefix+civilian+'USAF RACER2, F16, WAS NEARBY BUT DID NOT REPORT A UAP. '+suffix,
        'synthetic_fighter_investigator':prefix+civilian+'USAF RACER2, F16, INVESTIGATED THE CIVILIAN REPORT BUT DID NOT OBSERVE THE UAP. '+suffix,
        'synthetic_negated_report':original.replace('F16, REPORTED','F16, DID NOT REPORT'),
        'synthetic_fighter_as_object':prefix+civilian+'THE REPORTED OBJECT WAS DESCRIBED AS A USAF F16. '+suffix,
    }
    competitors=[c for c in ranked if c['document_id']!=target['document_id']]
    conditions=('control','expand_usaf','expand_f16','expand_both')
    results=[]
    for scenario,text in scenarios.items():
        for condition in conditions:
            passage=transform(text,condition)
            reps=[{'kind':'narrative','text':passage}]+[
                {'kind':'sentence','text':passage[a:b]} for a,b in sentence_spans(passage)]
            for rep,vec in zip(reps,embed([r['text'] for r in reps]),strict=True):
                arr=np.asarray(vec,dtype=np.float64)
                rep['score']=float(np.dot(vector,arr)/np.linalg.norm(arr))
            best=max(reps,key=lambda x:x['score'])
            rank=1+sum(c['score']>best['score'] or (c['score']==best['score'] and
                       c['source']['original_filename']<target['source']['original_filename']) for c in competitors)
            if scenario=='real_source' and condition=='control':
                assert abs(best['score']-target['score'])<1e-6 and rank==25
            results.append({'scenario':scenario,'condition':condition,'passage':passage,
                            'representations':reps,'winning_representation':best,
                            'hypothetical_rank_against_fixed_175_competitors':rank,
                            'in_hypothetical_top10':rank<=10})
            print(scenario,condition,'rank',rank,'score',round(best['score'],6),
                  'winner',best['kind'],'sentences',len(reps)-1)
    screen=[]
    for condition in conditions:
        rows=[r for r in results if r['condition']==condition]
        real=next(r for r in rows if r['scenario']=='real_source')
        unsupported=[r['scenario'] for r in rows if r['scenario']!='real_source' and r['in_hypothetical_top10']]
        screen.append({'condition':condition,'real_source_in_top10':real['in_hypothetical_top10'],
                       'unsupported_synthetic_top10':unsupported,
                       'passes_focused_screen':real['in_hypothetical_top10'] and not unsupported})
    after=helpers['state']()
    assert before==after
    out=Path('benchmarks/results/q20-abbreviation-probe')/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    result={'diagnostic_only':True,'variants_are_derived_or_synthetic_not_source_evidence':True,
            'hypothetical_ranks_are_not_retrieval_benchmark_hits':True,
            'baseline':str(baseline),'baseline_sha256':helpers['sha'](baseline.read_bytes()),
            'query':q['question'],'embedding_query':q['query_preparation']['embedding_text'],
            'model':MODEL_NAME,'model_version':model_version(),'target':target,
            'fixed_competitors':competitors,'cutoff_score':ranked[9]['score'],
            'results':results,'screen':screen,'protected_state_unchanged':True,
            'state_before':before,'state_after':after}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Saved',out)
    print('Screen',json.dumps(screen,indent=2))


if __name__=='__main__':
    main()
