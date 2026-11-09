"""Frozen Navy/USN ranking tests and role/conjunction screen; no index writes."""
import copy
import json
import re
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pymupdf

from uap_oracle.db import connect
from uap_oracle.rerank import rerank_model, rerank_results, reranker_identity
from uap_oracle.token_budget import untruncated

ROOT = Path(__file__).resolve().parents[3]
PRIOR = ROOT/'benchmarks/results/q24-forced-pool/20261109T004708482369Z/results.json'
DESIGN = ROOT/'benchmarks/q24-navy-terminology-design-20261108.md'
CASES = Path(__file__).with_name('navy_cases.json')
LABELS = ROOT/'benchmarks/faa_questions_v7.json'
TARGET = '237UAP00626.pdf'
CONDITIONS = ('control','query_definition','passage_expansion')
DEFINITION = ' USN = United States Navy.'


def transform(text,condition):
    return re.sub(r'\bUSN\b','United States Navy (USN)',text,flags=re.I) if condition=='passage_expansion' else text


def main():
    helpers = runpy.run_path(str(ROOT/'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    sha = helpers['sha']
    prior = json.loads(PRIOR.read_text())
    cases = json.loads(CASES.read_text())['cases']
    assert len(cases)==len({c['id'] for c in cases})==16
    for family in ('template','plain'):
        group = [c for c in cases if c['family']==family]
        assert len(group)==8 and sum(c['expected_positive'] for c in group)==1
    before = helpers['protected_state']()
    assert before['tables']==prior['state_after']['tables']
    paths = [PRIOR,DESIGN,CASES,LABELS,Path(__file__).resolve()]
    frozen = {str(p):sha(p.read_bytes()) for p in paths}
    query = prior['question']
    label = next(q for q in json.loads(LABELS.read_text())['questions'] if q['number']==24)
    assert query==label['question']
    identity = reranker_identity('minilm-v1')
    for key in ('model','revision','runtime','provider','threads','max_pair_tokens'):
        assert identity[key]==prior['model'][key]
    pool = sorted(prior['forced']['ranking'],key=lambda c:c['retrieval_rank'])
    assert len(pool)==len({c['document_id'] for c in pool})==11
    assert pool[-1]['source']['original_filename']==TARGET
    changed_real = [c['source']['original_filename'] for c in pool if transform(c['passage'],'passage_expansion')!=c['passage']]
    assert changed_real==[TARGET]
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        text,metadata,did = conn.execute('SELECT text,metadata,document_id FROM chunks WHERE chunk_id=%s',(pool[-1]['chunk_id'],)).fetchone()
        assert text==pool[-1]['passage']
        pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s',(did,)))
        assert text=='\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in metadata['page_spans'])
        assert all(e in text for s in label['known_supporting_sources'] if s['filename']==TARGET for e in s['evidence'])
        uri,digest = conn.execute("SELECT storage_uri,sha256 FROM assets WHERE document_id=%s AND asset_type='original_pdf'",(did,)).fetchone()
        assert sha(Path(uri).read_bytes())==digest==pool[-1]['source']['sha256']
        with pymupdf.open(uri) as pdf:
            assert pdf[0].get_text(sort=True)==pages[1]
    base_path = ROOT/'benchmarks/results/token-safe-575-reference/20261108T191834108334Z/v4-label-score.json'
    base = json.loads(base_path.read_text())
    q = next(q for q in base['questions'] if q['number']==24)
    citations = helpers['verify_citations']({'questions':[{**q,'reranking':{'candidates':pool}}]})
    out = ROOT/'benchmarks/results/q24-navy-terminology'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out/'frozen-inputs.json').write_text(json.dumps(dict(frozen_files=frozen,design=DESIGN.read_text(),
        query=query,model=identity,conditions=CONDITIONS,query_definition=DEFINITION,
        passage_rule='case-insensitive whole-word USN -> United States Navy (USN)',
        real_pool=pool,synthetic_cases=cases),indent=2)+'\n')
    print('FROZEN',out,flush=True)
    encoder = rerank_model().model
    tokenizer = untruncated(encoder.tokenizer)
    original = encoder.tokenize
    captures = []
    active_call = None

    def capture(pairs,**kwargs):
        encodings = original(pairs,**kwargs)
        for (question,passage),encoding in zip(pairs,encodings,strict=True):
            ids = [i for i,m in zip(encoding.ids,encoding.attention_mask,strict=True) if m]
            assert ids==tokenizer.encode(question,passage).ids and not encoding.overflowing
            assert len(ids)<=identity['max_pair_tokens']
            captures.append(dict(call=active_call,query=question,passage_sha256=sha(passage.encode()),
                                 tokens=len(ids),active_token_ids=ids,matches_untruncated=True))
        return encodings

    def score(condition,scenario,inputs):
        nonlocal active_call
        active_call = condition+':'+scenario
        model_query = query+(DEFINITION if condition=='query_definition' else '')
        prepared = [{**c,'passage':transform(c['passage'],condition)} for c in inputs]
        ranking,metadata = rerank_results(model_query,prepared,11)
        return dict(condition=condition,scenario=scenario,query=model_query,inputs=prepared,ranking=ranking,metadata=metadata)

    real_runs,runs = [],[]
    with patch.object(encoder,'tokenize',capture):
        for condition in CONDITIONS:
            real = score(condition,'real_pool',pool)
            if condition=='control':
                expected = prior['forced']['ranking']
                assert [c['chunk_id'] for c in real['ranking']]==[c['chunk_id'] for c in expected]
                control_delta = max(abs(a['rerank_score']-b['rerank_score']) for a,b in zip(real['ranking'],expected,strict=True))
                assert control_delta<1e-4
            rank,target = next((i,c) for i,c in enumerate(real['ranking'],1) if c['source']['original_filename']==TARGET)
            assert condition!='control' or rank==8
            competitors = [c for c in real['ranking'] if c['source']['original_filename']!=TARGET]
            real.update(target_rank=rank,target_score=target['rerank_score'],target_in_top5=rank<=5,
                        margin_over_fifth_other=target['rerank_score']-competitors[4]['rerank_score'])
            real_runs.append(real)
            scores = {c['chunk_id']:c['rerank_score'] for c in competitors}
            for case in cases:
                sid = 'synthetic:q24:'+case['id']
                synthetic = dict(chunk_id=sid,document_id=sid,passage=case['text'],page_start=None,page_end=None,
                    source={'kind':'synthetic','case_id':case['id']},score=None)
                row = score(condition,case['id'],copy.deepcopy(pool[:10])+[synthetic])
                rank,result = next((i,c) for i,c in enumerate(row['ranking'],1) if c['document_id']==sid)
                other = [c for c in row['ranking'] if c['document_id']!=sid]
                delta = max(abs(c['rerank_score']-scores[c['chunk_id']]) for c in other)
                assert delta<1e-4
                row.update(case=case,synthetic_rank=rank,synthetic_score=result['rerank_score'],synthetic_in_top5=rank<=5,
                    margin_over_fifth_real_competitor=result['rerank_score']-other[4]['rerank_score'],max_shared_score_difference=delta)
                runs.append(row)
    controls = {c['chunk_id']:c['rerank_score'] for c in real_runs[0]['ranking'] if c['source']['original_filename']!=TARGET}
    source_deltas = {c['chunk_id']:abs(c['rerank_score']-controls[c['chunk_id']]) for c in real_runs[2]['ranking'] if c['source']['original_filename']!=TARGET}
    assert max(source_deltas.values())<1e-4
    comparisons,screens = [],[]
    for condition in CONDITIONS:
        rows = {r['case']['id']:r for r in runs if r['condition']==condition}
        pairs = []
        for family in ('template','plain'):
            positive = rows[family+'_positive']
            for negative in (r for r in rows.values() if r['case']['family']==family and not r['case']['expected_positive']):
                margin = positive['synthetic_score']-negative['synthetic_score']
                pairs.append(dict(condition=condition,family=family,positive=positive['case']['id'],
                    negative=negative['case']['id'],positive_minus_negative=margin,positive_above_negative=margin>0))
        comparisons.extend(pairs)
        unsupported = [cid for cid,r in rows.items() if not r['case']['expected_positive'] and r['synthetic_in_top5']]
        control_rows = {r['case']['id']:r for r in runs if r['condition']=='control'}
        new = [cid for cid in unsupported if not control_rows[cid]['synthetic_in_top5']]
        checks = dict(real_source_in_top5=next(r['target_in_top5'] for r in real_runs if r['condition']==condition),
            both_synthetic_positives_in_top5=all(r['synthetic_in_top5'] for r in rows.values() if r['case']['expected_positive']),
            all_positive_negative_pairs_correct=all(p['positive_above_negative'] for p in pairs),
            all_unsupported_outside_top5=not unsupported)
        screens.append(dict(condition=condition,checks=checks,passes_all=all(checks.values()),
            unsupported_top5=unsupported,newly_promoted_unsupported_vs_control=new,
            positive_negative_comparisons_correct=sum(p['positive_above_negative'] for p in pairs),comparison_count=len(pairs)))
    after = helpers['protected_state']()
    assert before==after and frozen=={str(p):sha(p.read_bytes()) for p in paths}
    assert len(captures)==561
    report = dict(question=query,diagnostic_only=True,model=identity,frozen_files=frozen,conditions=CONDITIONS,
        real_runs=real_runs,synthetic_runs=runs,pairwise_comparisons=comparisons,screens=screens,
        max_saved_control_score_difference=control_delta,source_expansion_unaffected_real_score_differences=source_deltas,
        source_citation_checks=citations,target_page_spans=metadata['page_spans'],runtime_pairs=captures,
        protected_state_unchanged=True,state_before=before,state_after=after,
        scope='Fixed eleven-item pools, three independent conditions and frozen synthetic checks; no retrieval/embedding, production/source/index/label changes or full benchmark.')
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print('SAVED',out,flush=True)
    for r in real_runs:
        print('REAL',r['condition'],r['target_rank'],r['target_score'],r['margin_over_fifth_other'],flush=True)
    for r in runs:
        print('SYNTHETIC',r['condition'],r['case']['id'],r['synthetic_rank'],round(r['synthetic_score'],6),flush=True)
    print('SCREENS',json.dumps(screens,indent=2),flush=True)
    print('RUNTIME',len(captures),'MAX TOKENS',max(c['tokens'] for c in captures),'CONTROL DELTA',control_delta,flush=True)


if __name__=='__main__':
    main()
