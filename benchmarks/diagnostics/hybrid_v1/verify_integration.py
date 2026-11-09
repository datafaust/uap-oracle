"""One integration regression pass against saved outputs; not a new quality study.

HF_HUB_OFFLINE=1 uv run python benchmarks/diagnostics/hybrid_v1/verify_integration.py
Requires the unchanged local corpus, cached models and frozen experiment artifacts.
No ingestion, writes, parameter selection, repeated timings or relevance rescoring.
"""
import os
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['PGOPTIONS'] = '-c default_transaction_read_only=on'
import hashlib
import json
import runpy
import traceback
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from uap_oracle import api
from uap_oracle.hybrid import LexicalIndex, fuse_candidates, HYBRID_OPTIONS
from uap_oracle.settings import MODEL_CACHE

ROOT=Path(__file__).resolve().parents[3]
FROZEN=ROOT/'benchmarks/results/hybrid-v1/20261109T164821038655Z'
PRIOR=ROOT/'benchmarks/results/fresh-v2-defaults-vs-reference/20261109T151845030197Z'
DATASET=ROOT/'benchmarks/faa_questions_fresh_v2.json'
EXPECTED='c20e54402c2f8d8795d03cbf152afa482c53e15cd966830bbba036be4c6dbb4a'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def save(path,value):path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')


def matching(actual,expected,*,hybrid=False):
    """New explanatory metadata is allowed; every saved behavior field must match."""
    if isinstance(expected,dict):
        return all(k=='elapsed_ms' or (hybrid and k=='grouping') or k in actual and matching(actual[k],v,hybrid=hybrid) for k,v in expected.items())
    if isinstance(expected,list):
        return len(actual)==len(expected) and all(matching(a,b,hybrid=hybrid) for a,b in zip(actual,expected,strict=True))
    return actual==expected


def main():
    assert sha(DATASET)==EXPECTED
    out=ROOT/'benchmarks/results/hybrid-v1-integration'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True,exist_ok=False);print('ARTIFACTS',out,flush=True)
    helpers=runpy.run_path(str(ROOT/'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    model_paths={p for p in MODEL_CACHE.rglob('*') if p.is_file() and '.locks' not in p.parts}
    inputs={p for folder in (FROZEN,PRIOR,ROOT/'benchmarks/reviews') for p in folder.rglob('*.json') if p.is_file()}
    def state():
        return dict(protected=helpers['protected_state'](),models={str(p.relative_to(ROOT)):sha(p) for p in sorted(model_paths)},
                    frozen_artifacts={str(p.relative_to(ROOT)):sha(p) for p in sorted(inputs)},dataset_sha256=sha(DATASET))
    try:
        before=state();save(out/'state-before.json',before)
        dataset=read(DATASET)
        traces=read(FROZEN/'traces-experimental.json')
        lexical=LexicalIndex(read(FROZEN/'lexical-inputs.json'))
        for q,row in zip(dataset['questions'],traces,strict=True):
            retrieval=row['trace']['retrievals'][0]
            assert lexical.retrieve(q['question'])==retrieval['lexical']
            selected,count=fuse_candidates(retrieval['vector'],retrieval['lexical'])
            assert selected==retrieval['pool'] and count==len(retrieval['fusion'])
        save(out/'offline-candidate-equivalence.json',dict(questions=20,lexical_scores_and_order=True,fusion_and_parents=True))
        print('OFFLINE BRANCH EQUIVALENCE 20/20',flush=True)
        client=TestClient(api.app)
        runs={};input_matches=[]
        for arm,folder,name,params in (
            ('defaults',PRIOR,'defaults',{}),('reference',PRIOR,'reference',HYBRID_OPTIONS),
            ('hybrid',FROZEN,'experimental',dict(search_mode='hybrid-v1'))):
            expected=read(folder/f'rep-1-{name}'/'results.json')['questions']
            run=dict(questions=[])
            # Capture the real prepared reranker inputs without substituting retrieval/scoring.
            original_score=api._score;captured=[]
            def capture(query,candidates,limit):
                captured.append(dict(query=query,passages=[c.get('derived_search_text',c['passage']) for c in candidates],
                    chunks=[c['chunk_id'] for c in candidates]))
                return original_score(query,candidates,limit)
            with patch.object(api,'_score',capture):
                with (out/f'{arm}-responses.jsonl').open('x') as stream:
                    for i,q in enumerate(dataset['questions']):
                        response=client.get('/api/search',params=dict(q=q['question'],limit=5,collection_id=dataset['collection_id'],**params))
                        entry=dict(number=q['number'],status_code=response.status_code,response=response.json())
                        stream.write(json.dumps(entry,ensure_ascii=False)+'\n');stream.flush()
                        assert response.status_code==200,entry
                        actual=response.json()
                        keys=('query','query_hint','query_preparation','text_view','query_policy','retrieval','results','reranking')
                        assert all(matching(actual[k],expected[i][k],hybrid=arm=='hybrid') for k in keys),f'{arm} Q{q["number"]} differs'
                        if arm=='hybrid':
                            saved=traces[i]['trace']['reranker_inputs']
                            got=captured[-len(saved):]
                            assert got==[dict(query=c['query'],passages=c['prepared_passages'],chunks=[r['chunk_id'] for r in c['candidates']]) for c in saved]
                            input_matches.append(q['number'])
                        run['questions'].append({**q,**actual})
            runs[arm]=run;save(out/f'{arm}.json',run)
            print('API EQUIVALENCE',arm,'20/20',flush=True)
        citations={arm:helpers['verify_citations'](run) for arm,run in runs.items()}
        save(out/'citations.json',citations)
        after=state();save(out/'state-after.json',after);assert before==after
        save(out/'verification.json',dict(offline_branch_equivalence_questions=20,api_equivalence_questions_per_mode=20,
            api_modes=['defaults','reference','hybrid-v1'],hybrid_reranker_input_equivalence_questions=input_matches,
            returned_passages_verified=sum(c['returned_passages'] for c in citations.values()),
            returned_and_candidate_references_verified=sum(c['returned_and_candidate_references'] for c in citations.values()),
            unique_original_routes_verified=len(set().union(*(set(c['served_asset_hashes']) for c in citations.values()))),
            protected_state_unchanged=True,new_quality_metrics=False,new_latency_benchmark=False))
        print('COMPLETE',out,flush=True)
    except BaseException:
        (out/'failure.txt').write_text(traceback.format_exc());raise


if __name__=='__main__':main()
