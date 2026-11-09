"""Offline artifact verification only: no database, inference, or relevance scoring.

uv run python benchmarks/diagnostics/hybrid_v1/verify_saved.py --run benchmarks/results/hybrid-v1/<stamp>
"""
import argparse
import hashlib
import json
from pathlib import Path
from candidates import fuse
from handoff import pair_key

ROOT=Path(__file__).resolve().parents[3]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run',type=Path,required=True);args=parser.parse_args()
    out=args.run;read=lambda p:json.loads(p.read_text())
    comparison=read(out/'comparison.json');cfg=read(out/'config.json')
    review=ROOT/comparison['review_path'];packet=read(review/'packet.json');mapping=read(review/'mapping-private.json')
    old=ROOT/'benchmarks/reviews/fresh-v2-20261109T151845030197Z'
    old_cards={c['review_id']:c for c in read(old/'packet.json')['passages']}
    judgments={j['review_id']:j for j in read(old/'human-judgments.json')['judgments']}
    new_cards={c['review_id']:c for c in packet['passages']}
    inputs={c['chunk_id']:c for c in read(out/'lexical-inputs.json')}
    # Page spans belong to stored chunks; fetch from original cards/new cards or narrative match.
    spans={c['chunk_id']:c['page_spans'] for c in list(old_cards.values())+list(new_cards.values())}
    questions={q['number']:q for q in read(out/'dataset.json')['questions']}
    assert hashlib.sha256((out/'dataset.json').read_bytes()).hexdigest()==cfg['dataset_sha256']
    assert read(out/'state-before.json')==read(out/'state-after.json')
    assert read(out/'corpus-before.json')==read(out/'corpus-after.json')
    assert len(mapping)==len({m['pair_sha256'] for m in mapping})
    assert len(new_cards)==len(packet['passages'])==55
    assert not set(new_cards)&set(old_cards)
    appearances={};runs={}
    for m in mapping:
        card=(old_cards if m['judgment_status']=='reused' else new_cards)[m['review_id']]
        assert pair_key(card)==m['pair_sha256']
        if m['judgment_status']=='reused':
            j=judgments[m['review_id']]
            assert j['passage_sha256']==hashlib.sha256(card['passage'].encode()).hexdigest()
            assert j['chunk_id']==card['chunk_id'] and j['question_number']==card['question_number']
            assert j['grade'] in (0,1,2)
        else:
            assert card['judgment']=='ambiguous/unjudged' and not card['rationale'] and not card['reviewer_identity']
            assert not card['reviewed_at'] and card['contradiction_flag'] is None
            assert not set(card)&{'configuration','model','rank','score','rerank_score','candidate_fusion','appearances'}
        for a in m['appearances']:
            key=(a['configuration'],a['repetition'],a['question_number'],a['rank']);assert key not in appearances
            appearances[key]=m['review_id']
            path=ROOT/a['response_path'];run=runs.setdefault(str(path),read(path))
            q=next(q for q in run['questions'] if q['number']==a['question_number'])
            r=q['results'][a['rank']-1]
            reconstructed=dict(question_number=q['number'],question=q['question'],page_spans=spans[r['chunk_id']],
                **{k:r[k] for k in ('chunk_id','document_id','passage','page_start','page_end','source')})
            assert pair_key(reconstructed)==pair_key(card)
            assert card['relevance_criteria']==questions[q['number']]['relevance_criteria']
    assert len(appearances)==1000
    counts={}
    captured={}
    for arm in ('control','experimental'):
        rows=read(out/f'traces-{arm}.json');counts[arm]=[];captured[arm]=rows
        for row in rows:
            for retrieval in row['trace']['retrievals']:
                assert len(retrieval['pool'])==10
                assert len({x['document_id'] for x in retrieval['pool']})==10
                if arm=='experimental':
                    selected,all_rows=fuse(retrieval['vector'],retrieval['lexical'],cfg['fusion'])
                    assert selected==retrieval['pool'] and all_rows==retrieval['fusion']
                    assert len(retrieval['vector'])<=50 and len(retrieval['lexical'])<=50
            for call in row['trace']['reranker_inputs']:
                assert len(call['candidates'])==len(call['prepared_passages'])
                assert call['prepared_passages']==[c.get('derived_search_text',c['passage']) for c in call['candidates']]
                counts[arm].append(len(call['candidates']))
            expected_pairs=[[call['query'],text] for call in row['trace']['reranker_inputs'] for text in call['prepared_passages']]
            actual_pairs=[pair for batch in row['trace']['runtime_tokens'] if batch['model']=='reranker' for pair in batch['inputs']]
            assert actual_pairs==expected_pairs
    for control,experimental in zip(captured['control'],captured['experimental'],strict=True):
        for key in ('query','query_preparation','query_policy','query_hint','text_view'):
            assert control['response'][key]==experimental['response'][key]
        embedding=lambda row:[batch for batch in row['trace']['runtime_tokens'] if batch['model']=='embedding']
        assert embedding(control)==embedding(experimental)
        def pairs(row):
            return {tuple(pair):ids for batch in row['trace']['runtime_tokens'] if batch['model']=='reranker'
                    for pair,ids in zip(batch['inputs'],batch['token_ids'],strict=True)}
        a,b=pairs(control),pairs(experimental)
        assert all(a[pair]==b[pair] for pair in a.keys()&b.keys())
    result=dict(verified_appearances=len(appearances),new_unjudged_cards=len(new_cards),reused_pairs=sum(m['judgment_status']=='reused' for m in mapping),
        common_pool_size=len(old_cards)+len(new_cards),reranker_pool_counts=counts,branch_fusion_reconstructed=True,
        packet_masking=True,provenance_identity=True,protected_state_unchanged=True,
        embedding_inputs_and_ids_identical_between_arms=True,exact_reranker_runtime_pairs_verified=True,
        note='No human grades assigned and no comparative graded relevance scores calculated.')
    (out/'saved-artifact-verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
