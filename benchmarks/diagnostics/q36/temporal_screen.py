"""Frozen REMARKS Q36 semantic screen; synthetic cases never inherit citations."""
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
PRIOR = ROOT/'benchmarks/results/q36-remarks-layout/20261109T003150617489Z/results.json'
DESIGN = ROOT/'benchmarks/q36-temporal-screen-design-20261108.md'
CASES = Path(__file__).with_name('temporal_cases.json')
LABELS = ROOT/'benchmarks/faa_questions_v7.json'
TARGET = '237UAP00030.pdf'


def main():
    helpers = runpy.run_path(str(ROOT/'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    sha = helpers['sha']
    saved = json.loads(PRIOR.read_text())
    cases = json.loads(CASES.read_text())['cases']
    assert len(cases)==len({c['id'] for c in cases})==10
    for family in ('template','plain'):
        group = [c for c in cases if c['family']==family]
        assert len(group)==5 and sum(c['expected_positive'] for c in group)==1
    before = helpers['protected_state']()
    assert before['tables']==saved['state_after']['tables']
    files = [PRIOR,DESIGN,CASES,LABELS,Path(__file__).resolve()]
    frozen = {str(p):sha(p.read_bytes()) for p in files}
    identity = reranker_identity('minilm-v1')
    for key in ('model','revision','runtime','provider','threads','max_pair_tokens'):
        assert identity[key]==saved['reranking']['model'][key]
    query = saved['question']
    label = next(q for q in json.loads(LABELS.read_text())['questions'] if q['number']==36)
    assert query==label['question']
    real_pool = sorted(saved['reranking']['treatment'],key=lambda c:c['retrieval_rank'])
    assert len(real_pool)==len({c['document_id'] for c in real_pool})==11
    assert real_pool[-1]['source']['original_filename']==TARGET
    change = next(c for c in saved['affected_layouts'] if c['filename']==TARGET)
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        text,metadata,did = conn.execute('SELECT text,metadata,document_id FROM chunks WHERE chunk_id=%s',(change['chunk_id'],)).fetchone()
        assert text==change['original']
        pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s',(did,)))
        assert text=='\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in metadata['page_spans'])
        assert change['remarks']==pages[change['page']][change['char_start']:change['char_end']]==real_pool[-1]['passage']
        assert all(e in change['remarks'] for s in label['known_supporting_sources'] if s['filename']==TARGET for e in s['evidence'])
        uri,digest = conn.execute("SELECT storage_uri,sha256 FROM assets WHERE document_id=%s AND asset_type='original_pdf'",(did,)).fetchone()
        assert sha(Path(uri).read_bytes())==digest==change['asset_sha256']
        with pymupdf.open(uri) as pdf:
            assert pdf[change['page']-1].get_text(sort=True)==pages[change['page']]
    baseline = json.loads((ROOT/'benchmarks/results/token-safe-575-reference/20261108T191834108334Z/v4-label-score.json').read_text())
    q = next(q for q in baseline['questions'] if q['number']==36)
    citation_checks = helpers['verify_citations']({'questions':[{**q,'reranking':{'candidates':saved['reranking']['control']}}]})
    # Derived positive is verified separately above; only original parent inputs
    # are sent to the stored-chunk citation verifier.
    out = ROOT/'benchmarks/results/q36-temporal-screen'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out/'frozen-inputs.json').write_text(json.dumps(dict(frozen_files=frozen,design=DESIGN.read_text(),
        query=query,model=identity,real_pool=real_pool,synthetic_cases=cases),indent=2)+'\n')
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
        scenario = 'real_remarks_control'
        control,control_metadata = rerank_results(query,real_pool,11)
        expected = saved['reranking']['treatment']
        assert [c['chunk_id'] for c in control]==[c['chunk_id'] for c in expected]
        control_delta = max(abs(a['rerank_score']-b['rerank_score']) for a,b in zip(control,expected,strict=True))
        assert control_delta<1e-4 and control[0]['source']['original_filename']==TARGET
        competitor_scores = {c['chunk_id']:c['rerank_score'] for c in control if c['source']['original_filename']!=TARGET}
        for case in cases:
            scenario = case['id']
            sid = 'synthetic:q36:'+scenario
            synthetic = dict(chunk_id=sid,document_id=sid,passage=case['text'],page_start=None,page_end=None,
                             source={'kind':'synthetic','case_id':scenario},score=None)
            inputs = copy.deepcopy(real_pool[:10])+[synthetic]
            ranked,metadata = rerank_results(query,inputs,11)
            rank,result = next((i,c) for i,c in enumerate(ranked,1) if c['document_id']==sid)
            deltas = {c['chunk_id']:abs(c['rerank_score']-competitor_scores[c['chunk_id']]) for c in ranked if c['document_id']!=sid}
            assert max(deltas.values())<1e-4
            fifth = [c for c in ranked if c['document_id']!=sid][4]['rerank_score']
            runs.append(dict(case=case,inputs=inputs,ranking=ranked,metadata=metadata,
                synthetic_rank=rank,synthetic_score=result['rerank_score'],synthetic_in_top5=rank<=5,
                margin_over_fifth_real_competitor=result['rerank_score']-fifth,
                max_shared_score_difference=max(deltas.values())))
    comparisons = []
    for family in ('template','plain'):
        positive = next(r for r in runs if r['case']['family']==family and r['case']['expected_positive'])
        for negative in (r for r in runs if r['case']['family']==family and not r['case']['expected_positive']):
            margin = positive['synthetic_score']-negative['synthetic_score']
            comparisons.append(dict(family=family,positive=positive['case']['id'],negative=negative['case']['id'],
                                    positive_minus_negative=margin,positive_above_negative=margin>0))
    checks = dict(real_source_rank_one=control[0]['source']['original_filename']==TARGET,
        both_synthetic_positives_in_top5=all(r['synthetic_in_top5'] for r in runs if r['case']['expected_positive']),
        all_positive_negative_pairs_correct=all(c['positive_above_negative'] for c in comparisons),
        all_unsupported_outside_top5=all(not r['synthetic_in_top5'] for r in runs if not r['case']['expected_positive']))
    after = helpers['protected_state']()
    assert before==after and frozen=={str(p):sha(p.read_bytes()) for p in files}
    assert len(captures)==121
    report = dict(question=query,diagnostic_only=True,model=identity,frozen_files=frozen,
        control=dict(ranking=control,metadata=control_metadata,max_saved_score_difference=control_delta),
        runs=runs,pairwise_comparisons=comparisons,screen=dict(checks=checks,passes_all=all(checks.values()),
            unsupported_top5=[r['case']['id'] for r in runs if not r['case']['expected_positive'] and r['synthetic_in_top5']]),
        runtime_pairs=captures,source_checks=dict(original_citations=citation_checks,target_remarks_span=change,
            derived_evidence_verified=True),state_before=before,state_after=after,protected_state_unchanged=True,
        scope='One real REMARKS control plus ten independent synthetic replacements against ten fixed competitors; no retrieval/embeddings, source/index/label/default changes or full benchmark.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print('SAVED',out,flush=True)
    for r in runs:
        print(r['case']['id'],'rank',r['synthetic_rank'],'score',r['synthetic_score'],'margin',r['margin_over_fifth_real_competitor'],flush=True)
    print('PAIRWISE',json.dumps(comparisons,indent=2),flush=True)
    print('SCREEN',json.dumps(report['screen'],indent=2),flush=True)
    print('TOKEN PAIRS',len(captures),'MAX',max(c['tokens'] for c in captures),'CONTROL DELTA',control_delta,flush=True)


if __name__=='__main__':
    main()
