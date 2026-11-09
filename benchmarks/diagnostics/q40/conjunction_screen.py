"""Q40 fixed-depth conjunction screen; each synthetic case replaces source slot 12."""
import copy
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pymupdf

from uap_oracle.db import connect
from uap_oracle.rerank import rerank_model, rerank_results, reranker_identity
from uap_oracle.token_budget import untruncated

ROOT = Path(__file__).resolve().parents[3]
PRIOR = ROOT/'benchmarks/results/q40-candidate-depth/20261108T235137179074Z/results.json'
DESIGN = ROOT/'benchmarks/q40-conjunction-screen-design-20261108.md'
CASES = Path(__file__).with_name('conjunction_cases.json')
LABELS = ROOT/'benchmarks/faa_questions_v7.json'
TARGET = '237UAP00108.pdf'


def main():
    helpers = runpy.run_path(str(ROOT/'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    sha = helpers['sha']
    prior = json.loads(PRIOR.read_text())
    saved = next(r['response'] for r in prior['runs'] if r['candidate_depth']==15)
    cases = json.loads(CASES.read_text())['cases']
    assert len(cases)==len({c['id'] for c in cases})==20
    for family in ('template','plain'):
        group = [c for c in cases if c['family']==family]
        assert len(group)==10 and sum(c['expected_positive'] for c in group)==2
    before = helpers['protected_state']()
    assert before['tables']==prior['state_after']['tables']
    files = [PRIOR,DESIGN,CASES,LABELS,Path(__file__).resolve()]
    frozen = {str(p):sha(p.read_bytes()) for p in files}
    query = prior['question']
    label = next(q for q in json.loads(LABELS.read_text())['questions'] if q['number']==40)
    assert query==label['question']
    identity = reranker_identity('minilm-v1')
    for key in ('model','revision','runtime','provider','threads','max_pair_tokens'):
        assert identity[key]==saved['reranking'][key]
    pool = []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for c in sorted(saved['reranking']['candidates'],key=lambda c:c['retrieval_rank']):
            text,metadata,did = conn.execute('SELECT text,metadata,document_id FROM chunks WHERE chunk_id=%s',(c['chunk_id'],)).fetchone()
            pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s',(did,)))
            assert text=='\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in metadata['page_spans'])
            uri,digest = conn.execute("SELECT storage_uri,sha256 FROM assets WHERE document_id=%s AND asset_type='original_pdf'",(did,)).fetchone()
            assert sha(Path(uri).read_bytes())==digest==c['source']['sha256']
            with pymupdf.open(uri) as pdf:
                for page in {s['page_number'] for s in metadata['page_spans']}:
                    assert pdf[page-1].get_text(sort=True)==pages[page]
            pool.append({**c,'passage':text,'match':{'representation':'narrative','text':text}})
    assert len(pool)==len({c['document_id'] for c in pool})==15
    slot = next(i for i,c in enumerate(pool) if c['source']['original_filename']==TARGET)
    assert slot==11
    assert all(e in pool[slot]['passage'] for s in label['known_supporting_sources'] if s['filename']==TARGET for e in s['evidence'])
    citation_checks = helpers['verify_citations']({'questions':[{**saved,'number':40,'known_supporting_sources':label['known_supporting_sources'],
        'reranking':{'candidates':pool}}]})
    out = ROOT/'benchmarks/results/q40-conjunction-screen'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out/'frozen-inputs.json').write_text(json.dumps(dict(frozen_files=frozen,design=DESIGN.read_text(),
        query=query,model=identity,real_pool=pool,synthetic_cases=cases,source_slot=slot+1),indent=2)+'\n')
    print('FROZEN',out,flush=True)
    encoder = rerank_model().model
    original = encoder.tokenize
    tokenizer = untruncated(encoder.tokenizer)
    captures = []
    scenario = None

    def capture(pairs,**kwargs):
        encodings = original(pairs,**kwargs)
        for (question,passage),encoding in zip(pairs,encodings,strict=True):
            ids = [i for i,m in zip(encoding.ids,encoding.attention_mask,strict=True) if m]
            assert ids==tokenizer.encode(question,passage).ids and not encoding.overflowing
            assert len(ids)<=identity['max_pair_tokens']
            captures.append(dict(scenario=scenario,query=question,passage_sha256=sha(passage.encode()),
                tokens=len(ids),active_token_ids=ids,matches_untruncated=True))
        return encodings

    runs = []
    with patch.object(encoder,'tokenize',capture):
        scenario = 'real_depth15_control'
        control,control_metadata = rerank_results(query,pool,15)
        expected = sorted(saved['reranking']['candidates'],key=lambda c:(-c['rerank_score'],c['retrieval_rank']))
        assert [c['chunk_id'] for c in control]==[c['chunk_id'] for c in expected]
        control_delta = max(abs(a['rerank_score']-b['rerank_score']) for a,b in zip(control,expected,strict=True))
        assert control_delta<1e-4 and control[0]['source']['original_filename']==TARGET
        assert [c['chunk_id'] for c in control[:5]]==[c['chunk_id'] for c in saved['results']]
        competitor_scores = {c['chunk_id']:c['rerank_score'] for c in control if c['source']['original_filename']!=TARGET}
        for case in cases:
            scenario = case['id']
            sid = 'synthetic:q40:'+scenario
            synthetic = dict(chunk_id=sid,document_id=sid,passage=case['text'],page_start=None,page_end=None,
                source={'kind':'synthetic','case_id':scenario},score=None)
            inputs = copy.deepcopy(pool)
            inputs[slot] = synthetic
            ranked,metadata = rerank_results(query,inputs,15)
            rank,result = next((i,c) for i,c in enumerate(ranked,1) if c['document_id']==sid)
            others = [c for c in ranked if c['document_id']!=sid]
            delta = max(abs(c['rerank_score']-competitor_scores[c['chunk_id']]) for c in others)
            assert delta<1e-4
            runs.append(dict(case=case,inputs=inputs,ranking=ranked,metadata=metadata,
                synthetic_rank=rank,synthetic_score=result['rerank_score'],synthetic_in_top5=rank<=5,
                margin_over_fifth_real_competitor=result['rerank_score']-others[4]['rerank_score'],max_shared_score_difference=delta))
    comparisons = []
    for family in ('template','plain'):
        for positive in (r for r in runs if r['case']['family']==family and r['case']['expected_positive']):
            for negative in (r for r in runs if r['case']['family']==family and not r['case']['expected_positive']):
                margin = positive['synthetic_score']-negative['synthetic_score']
                comparisons.append(dict(family=family,positive=positive['case']['id'],negative=negative['case']['id'],
                    positive_minus_negative=margin,positive_above_negative=margin>0))
    checks = dict(real_source_rank_one=control[0]['source']['original_filename']==TARGET,
        all_synthetic_positives_in_top5=all(r['synthetic_in_top5'] for r in runs if r['case']['expected_positive']),
        all_positive_negative_pairs_correct=all(c['positive_above_negative'] for c in comparisons),
        all_unsupported_outside_top5=all(not r['synthetic_in_top5'] for r in runs if not r['case']['expected_positive']))
    after = helpers['protected_state']()
    assert before==after and frozen=={str(p):sha(p.read_bytes()) for p in files}
    assert len(captures)==315
    assert len(comparisons)==32
    report = dict(question=query,diagnostic_only=True,model=identity,frozen_files=frozen,source_slot=slot+1,
        control=dict(ranking=control,metadata=control_metadata,max_saved_score_difference=control_delta),
        runs=runs,pairwise_comparisons=comparisons,screen=dict(checks=checks,passes_all=all(checks.values()),
            positive_negative_comparisons_correct=sum(c['positive_above_negative'] for c in comparisons),comparison_count=len(comparisons),
            unsupported_top5=[r['case']['id'] for r in runs if not r['case']['expected_positive'] and r['synthetic_in_top5']]),
        runtime_pairs=captures,source_citation_checks=citation_checks,protected_state_unchanged=True,state_before=before,state_after=after,
        scope='Fixed depth15 pool: one real control plus twenty separate synthetic replacements in slot12; no retrieval/embedding, source/index/label/default changes or full benchmark.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print('SAVED',out,flush=True)
    for r in runs:
        print(r['case']['id'],'rank',r['synthetic_rank'],'score',r['synthetic_score'],'margin',r['margin_over_fifth_real_competitor'],flush=True)
    print('PAIRWISE',json.dumps(comparisons,indent=2),flush=True)
    print('SCREEN',json.dumps(report['screen'],indent=2),flush=True)
    print('TOKEN PAIRS',len(captures),'MAX',max(c['tokens'] for c in captures),'CONTROL DELTA',control_delta,flush=True)


if __name__=='__main__':
    main()
