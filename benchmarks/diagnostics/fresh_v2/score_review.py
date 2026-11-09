"""Score completed, user-confirmed passage grades against saved API outputs only."""
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STAMP = '20261109T151845030197Z'
REVIEW = ROOT / 'benchmarks/reviews' / f'fresh-v2-{STAMP}'
RUNS = ROOT / 'benchmarks/results/fresh-v2-defaults-vs-reference' / STAMP


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score(grades, pool_grades):
    assert len(grades) == 5 and all(g in (0, 1, 2) for g in grades + pool_grades)
    def dcg(values):
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(values[:5]))
    ideal = dcg(sorted(pool_grades, reverse=True))
    first = next((i for i, g in enumerate(grades, 1) if g == 2), None)
    return dict(full_support_precision_at_5=grades.count(2)/5,
                partial_support_fraction_at_5=grades.count(1)/5,
                unsupported_fraction_at_5=grades.count(0)/5,
                full_support_hit_at_5=first is not None,
                full_support_mrr_at_5=1/first if first else 0,
                first_full_support_rank=first,
                pooled_ndcg_at_5=dcg(grades)/ideal if ideal else None)


def main():
    packet_path = REVIEW/'packet.json'
    packet = json.loads(packet_path.read_text())
    judgments_path = REVIEW/'human-judgments.json'
    review = json.loads(judgments_path.read_text())
    assert sha(packet_path) == review['packet_sha256']
    assert sha(ROOT/'benchmarks/faa_questions_fresh_v2.json') == review['dataset_sha256']
    cards = {c['review_id']: c for c in packet['passages']}
    labels = {j['review_id']: j for j in review['judgments']}
    assert len(cards) == len(labels) == len(review['judgments']) == 164 and cards.keys() == labels.keys()
    mapping_path = REVIEW/'mapping-private.json'
    mapping = json.loads(mapping_path.read_text())
    assert {m['review_id'] for m in mapping} == cards.keys()
    appearances = {}
    pools = {}
    for rid, card in cards.items():
        j = labels[rid]
        assert j['chunk_id'] == card['chunk_id'] and j['question_number'] == card['question_number']
        assert j['passage_sha256'] == hashlib.sha256(card['passage'].encode()).hexdigest()
        assert j['grade'] == review['judgment_scale'][j['judgment']] and j['grade'] in (0,1,2)
        assert j['reviewer_identity'] and j['rationale'] and j['confirmation_quote']
        pools.setdefault(card['question_number'], []).append(j['grade'])
    for item in mapping:
        rid=item['review_id']; card=cards[rid]
        for a in item['appearances']:
            key=(a['configuration'],a['repetition'],card['question_number'],a['rank'])
            assert key not in appearances
            appearances[key]=rid
    assert len(appearances)==1000
    input_paths=[packet_path,judgments_path,mapping_path,Path(__file__).resolve()]
    records={arm:[] for arm in ('defaults','reference')}
    for arm in records:
        previous=None
        for rep in range(1,6):
            path=RUNS/f'rep-{rep}-{arm}/results.json';input_paths.append(path)
            run=json.loads(path.read_text());assert len(run['questions'])==20
            current=[]
            for q in run['questions']:
                assert q['status']=='ok' and len(q['results'])==5
                grades=[];rids=[]
                for rank,r in enumerate(q['results'],1):
                    rid=appearances[(arm,rep,q['number'],rank)];card=cards[rid]
                    assert (r['chunk_id'],r['passage'],r['source'],r['page_start'],r['page_end']) == (card['chunk_id'],card['passage'],card['source'],card['page_start'],card['page_end'])
                    grades.append(labels[rid]['grade']);rids.append(rid)
                current.append(dict(number=q['number'],question=q['question'],review_ids=rids,grades=grades,**score(grades,pools[q['number']])))
            if previous is not None:assert previous==current, 'Repetitions differ; report separately'
            previous=current
        records[arm]=previous
    groups={}
    for group,numbers in dict(ordinary=range(1,11),harder=range(11,21),all=range(1,21)).items():
        groups[group]={}
        for arm,rows in records.items():
            chosen=[q for q in rows if q['number'] in numbers]
            eligible=[q for q in chosen if q['pooled_ndcg_at_5'] is not None]
            groups[group][arm]=dict(question_count=len(chosen),
                full_support_passages=sum(q['grades'].count(2) for q in chosen),
                partial_support_passages=sum(q['grades'].count(1) for q in chosen),
                unsupported_passages=sum(q['grades'].count(0) for q in chosen),
                **{key:sum(q[key] for q in chosen)/len(chosen) for key in ('full_support_precision_at_5','partial_support_fraction_at_5','unsupported_fraction_at_5','full_support_hit_at_5','full_support_mrr_at_5')},
                pooled_ndcg_at_5=sum(q['pooled_ndcg_at_5'] for q in eligible)/len(eligible) if eligible else None,
                ndcg_eligible_questions=[q['number'] for q in eligible],
                zero_ideal_pool_questions=[q['number'] for q in chosen if q['pooled_ndcg_at_5'] is None])
    out=dict(input_fingerprints={str(p.relative_to(ROOT)):sha(p) for p in input_paths},
        review_method=review['review_method'],coverage=dict(distinct_cards_judged=164,total_cards=164,paired_top_five_appearances=200,all_repetition_appearances=1000,completed_questions=20),
        definitions=dict(full_support_precision='grade 2 only / five; partials receive zero full-support credit',
            ndcg='gains 0/1/3; IDCG from the common judged top-five union for each question; separate source assets retained. Not corpus-wide or candidate-pool nDCG. Zero-ideal pools undefined and excluded from both arm means, with common eligible questions reported.',
            repeats='all five repetitions validated identically; score one paired pass, not 100 independent questions'),
        groups=groups,questions=records,all_repetitions_identical=True)
    (REVIEW/'judged-results.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(groups,indent=2))


if __name__=='__main__':
    main()
