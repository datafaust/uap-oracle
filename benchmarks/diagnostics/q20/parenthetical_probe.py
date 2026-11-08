"""Q20 parenthetical annotations on fixed source/role probes; no index writes."""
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
from uap_oracle.text_views import retrieve_spacing

PRIOR=Path('benchmarks/results/q20-abbreviation-probe/20261108T025442881453Z/results.json')


def transform(text,condition):
    if condition in ('annotate_usaf','annotate_both'):
        text=re.sub(r'\bUSAF\b','USAF (military)',text)
    if condition in ('annotate_f16','annotate_both'):
        text=re.sub(r'\bF16\b','F16 (military fighter aircraft)',text)
    return text


def main():
    helpers=runpy.run_path('benchmarks/diagnostics/q14/expanded_control.py')
    before=helpers['state']()
    prior=json.loads(PRIOR.read_text())
    assert prior['protected_state_unchanged']
    assert prior['model_version']==model_version()
    vector=np.asarray(next(model().query_embed(prior['embedding_query'])),dtype=np.float64)
    vector/=np.linalg.norm(vector)
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        ranked=retrieve_spacing(conn,vector,model_version(),'nara-493468575','narrative-sentences',176)
    target=prior['target']
    competitors=[c for c in ranked if c['document_id']!=target['document_id']]
    assert [c['chunk_id'] for c in competitors]==[c['chunk_id'] for c in prior['fixed_competitors']]
    assert all(abs(a['score']-b['score'])<1e-6 for a,b in zip(competitors,prior['fixed_competitors'],strict=True))
    assert next(c for c in ranked if c['chunk_id']==target['chunk_id'])['passage']==target['passage']
    scenarios={r['scenario']:r['passage'] for r in prior['results'] if r['condition']=='control'}
    conditions=('control','annotate_usaf','annotate_f16','annotate_both')
    results=[]
    for scenario,text in scenarios.items():
        for condition in conditions:
            passage=transform(text,condition)
            reps=[{'kind':'narrative','text':passage}]+[
                {'kind':'sentence','text':passage[a:b]} for a,b in sentence_spans(passage)]
            for rep,vec in zip(reps,embed([r['text'] for r in reps]),strict=True):
                arr=np.asarray(vec,dtype=np.float64)
                rep['score']=float(np.dot(vector,arr)/np.linalg.norm(arr))
            best=max(reps,key=lambda r:r['score'])
            rank=1+sum(c['score']>best['score'] or (c['score']==best['score'] and
                       c['source']['original_filename']<target['source']['original_filename']) for c in competitors)
            if condition=='control':
                old=next(r for r in prior['results'] if r['condition']=='control' and r['scenario']==scenario)
                assert rank==old['hypothetical_rank_against_fixed_175_competitors']
                assert abs(best['score']-old['winning_representation']['score'])<1e-6
            row={'scenario':scenario,'condition':condition,'passage':passage,'representations':reps,
                 'winning_representation':best,'hypothetical_rank_against_fixed_175_competitors':rank,
                 'in_hypothetical_top10':rank<=10}
            results.append(row)
            print(scenario,condition,'rank',rank,'score',round(best['score'],6),'winner',best['kind'])
    screen=[]
    for condition in conditions:
        rows=[r for r in results if r['condition']==condition]
        real=next(r for r in rows if r['scenario']=='real_source')
        contrasts=[r for r in rows if r['scenario']!='real_source']
        gaps={r['scenario']:real['winning_representation']['score']-r['winning_representation']['score'] for r in contrasts}
        unsupported=[r['scenario'] for r in contrasts if r['in_hypothetical_top10']]
        screen.append({'condition':condition,'real_source_in_top10':real['in_hypothetical_top10'],
                       'positive_minus_contrast_scores':gaps,'unsupported_synthetic_top10':unsupported,
                       'passes_focused_screen':real['in_hypothetical_top10'] and not unsupported})
    after=helpers['state']()
    assert before==after
    out=Path('benchmarks/results/q20-parenthetical-probe')/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    result={'diagnostic_only':True,'annotations_are_derived_not_original_source_evidence':True,
            'synthetic_cases_are_not_real_reports_or_labels':True,'hypothetical_ranks_are_not_benchmark_hits':True,
            'previous_experiment':str(PRIOR),'previous_sha256':helpers['sha'](PRIOR.read_bytes()),
            'query':prior['query'],'embedding_query':prior['embedding_query'],'model':prior['model'],
            'model_version':model_version(),'target':target,'fixed_competitors':competitors,
            'cutoff_score':prior['cutoff_score'],'results':results,'screen':screen,
            'protected_state_unchanged':True,'state_before':before,'state_after':after}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Saved',out)
    print('Screen',json.dumps(screen,indent=2))


if __name__=='__main__':
    main()
