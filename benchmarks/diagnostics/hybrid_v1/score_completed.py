"""Offline scoring of the frozen hybrid experiment after completed human review.

uv run python benchmarks/diagnostics/hybrid_v1/score_completed.py
No database connections, model initialization, or retrieval calls.
"""
import hashlib
import json
import runpy
import subprocess
import tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT/'benchmarks/results/hybrid-v1/20261109T164821038655Z'
REVIEW = ROOT/'benchmarks/reviews/hybrid-v1-20261109T164821038655Z'
OLD = ROOT/'benchmarks/reviews/fresh-v2-20261109T151845030197Z'
DATASET = ROOT/'benchmarks/faa_questions_fresh_v2.json'
EXPECTED = 'c20e54402c2f8d8795d03cbf152afa482c53e15cd966830bbba036be4c6dbb4a'
SCORE_PATH = ROOT/'benchmarks/diagnostics/fresh_v2/score_review.py'
score = runpy.run_path(str(SCORE_PATH))['score']


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_text())
def save(path, data): path.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')


def pair_key(card):
    fields=('question_number','question','chunk_id','document_id','passage','page_start','page_end','page_spans','source')
    return hashlib.sha256(json.dumps({k:card[k] for k in fields},sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def validated_review(packet, review, questions):
    cards={c['review_id']:c for c in packet['passages']}
    labels={j['review_id']:j for j in review['judgments']}
    assert len(cards)==len(packet['passages'])==len(labels)==len(review['judgments'])
    assert cards.keys()==labels.keys()
    for rid,c in cards.items():
        j=labels[rid];q=questions[c['question_number']]
        assert c['question']==q['question'] and c['relevance_criteria']==q['relevance_criteria']
        assert j['chunk_id']==c['chunk_id'] and j['question_number']==c['question_number']
        assert j['passage_sha256']==hashlib.sha256(c['passage'].encode()).hexdigest()
        assert j['grade'] in (0,1,2) and j['grade']==review['judgment_scale'][j['judgment']], 'Unjudged/invalid grade'
        assert j['reviewer_identity'] and j['rationale'] and j['confirmation_quote']
        assert datetime.fromisoformat(j['reviewed_at']).tzinfo
        if 'pair_sha256' in j: assert j['pair_sha256']==pair_key(c)
    return cards,labels


def common_pool(card_sets,label_sets):
    unique={}
    for cards,labels in zip(card_sets,label_sets,strict=True):
        for rid,c in cards.items():
            key=pair_key(c);entry=dict(card=c,grade=labels[rid]['grade'],review_id=rid)
            if key in unique: assert unique[key]['grade']==entry['grade'],'Conflicting exact-pair judgments'
            else: unique[key]=entry
    return unique


def groups(records):
    out={}
    for name,numbers in dict(ordinary=range(1,11),harder=range(11,21),all=range(1,21)).items():
        out[name]={}
        for arm,rows in records.items():
            chosen=[r for r in rows if r['number'] in numbers]
            eligible=[r for r in chosen if r['pooled_ndcg_at_5'] is not None]
            out[name][arm]=dict(question_count=len(chosen),ranked_passages=5*len(chosen),
                full_support_passages=sum(r['grades'].count(2) for r in chosen),
                partial_support_passages=sum(r['grades'].count(1) for r in chosen),
                unsupported_passages=sum(r['grades'].count(0) for r in chosen),
                questions_with_full_support=sum(r['full_support_hit_at_5'] for r in chosen),
                **{k:sum(r[k] for r in chosen)/len(chosen) for k in ('full_support_precision_at_5','partial_support_fraction_at_5','unsupported_fraction_at_5','full_support_mrr_at_5')},
                pooled_ndcg_at_5=sum(r['pooled_ndcg_at_5'] for r in eligible)/len(eligible) if eligible else None,
                ndcg_eligible_questions=[r['number'] for r in eligible],zero_ideal_questions=[r['number'] for r in chosen if r['pooled_ndcg_at_5'] is None])
    return out


def main():
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=ROOT/'benchmarks/results/hybrid-v1-scoring'/stamp;out.mkdir(parents=True,exist_ok=False)
    print('ARTIFACTS',out,flush=True)
    inputs={DATASET,SCORE_PATH,Path(__file__).resolve(),REVIEW/'packet.json',REVIEW/'human-judgments.json',REVIEW/'mapping-private.json',
        REVIEW/'review-completion.json',REVIEW/'handoff.json',REVIEW/'reuse-links.json',REVIEW/'artifact-index.json',
        OLD/'packet.json',OLD/'human-judgments.json',OLD/'mapping-private.json',OLD/'judged-results.json',
        RUN/'comparison.json',RUN/'preliminary-audit.json',RUN/'completion.json',RUN/'citations.json',RUN/'token-audit.json',
        RUN/'state-before.json',RUN/'state-after.json',RUN/'lexical-inputs.json'}
    inputs|={RUN/f'rep-{rep}-{arm}'/name for rep in range(1,6) for arm in ('control','experimental') for name in ('results.json','responses.jsonl')}
    original_index=read(REVIEW/'artifact-index.json')['files']
    archive=ROOT/'benchmarks/artifacts/hybrid-v1-20261109T164821038655Z.tar.gz'
    archive_checksums=archive.with_name('hybrid-v1-20261109T164821038655Z.sha256')
    inputs|={archive,archive_checksums}
    # Frozen retrieval/review artifacts must match live bytes. Later documentation
    # and application changes do not invalidate scoring of historical saved runs;
    # their original bytes are verified inside the immutable experiment archive.
    frozen_prefixes=(str(RUN.relative_to(ROOT)),str(OLD.relative_to(ROOT)),str(REVIEW.relative_to(ROOT)),
                     'benchmarks/results/fresh-v2-defaults-vs-reference/20261109T151845030197Z')
    frozen_paths={p:h for p,h in original_index.items() if p.startswith(frozen_prefixes)}
    inputs|={ROOT/p for p in frozen_paths}
    def fingerprints():return {str(p.relative_to(ROOT)):sha(p) for p in sorted(inputs)}
    before=fingerprints();save(out/'input-fingerprints-before.json',before)
    try:
        assert sha(DATASET)==EXPECTED
        expected_archive=next(line.split()[0] for line in archive_checksums.read_text().splitlines()
                              if line.split(maxsplit=1)[1]==str(archive.relative_to(ROOT)))
        assert sha(archive)==expected_archive
        with tarfile.open(archive) as tar:
            for path,expected in original_index.items():
                assert hashlib.sha256(tar.extractfile(path).read()).hexdigest()==expected,path
        for path,expected in frozen_paths.items():assert sha(ROOT/path)==expected,path
        assert read(RUN/'state-before.json')==read(RUN/'state-after.json')
        dataset=read(DATASET);questions={q['number']:q for q in dataset['questions']}
        packets=[read(base/'packet.json') for base in (OLD,REVIEW)]
        reviews=[read(base/'human-judgments.json') for base in (OLD,REVIEW)]
        validated=[]
        for base,p,r in zip((OLD,REVIEW),packets,reviews,strict=True):
            assert sha(base/'packet.json')==r['packet_sha256'] and r['dataset_sha256']==EXPECTED
            validated.append(validated_review(p,r,questions))
        old_cards,old_labels=validated[0];new_cards,new_labels=validated[1]
        assert len(old_cards)==164 and len(new_cards)==55
        completion=read(REVIEW/'review-completion.json')
        assert completion['human_judgments_sha256']==sha(REVIEW/'human-judgments.json')
        pool=common_pool([old_cards,new_cards],[old_labels,new_labels]);assert len(pool)==219
        pools={n:[e['grade'] for e in pool.values() if e['card']['question_number']==n] for n in questions}
        cards={**old_cards,**new_cards};labels={**old_labels,**new_labels}
        assert len(cards)==219
        canonical={r['chunk_id']:r for r in read(RUN/'lexical-inputs.json')}
        for c in cards.values():
            source=canonical[c['chunk_id']]
            assert all(c[k]==source[k] for k in ('document_id','passage','page_start','page_end','source'))
            assert c['page_spans']==source['match']['page_spans']
        mapping=read(REVIEW/'mapping-private.json');appearances={}
        for m in mapping:
            card=cards[m['review_id']];assert pair_key(card)==m['pair_sha256']
            assert (m['judgment_status']=='reused')==(m['review_id'] in old_cards)
            for a in m['appearances']:
                key=(a['configuration'],a['repetition'],a['question_number'],a['rank']);assert key not in appearances
                assert a['question_number']==card['question_number'] and a['chunk_id']==card['chunk_id']
                assert ROOT/a['response_path']==RUN/f"rep-{a['repetition']}-{a['configuration']}"/'results.json'
                appearances[key]=m['review_id']
        assert len(appearances)==1000
        records={}
        for arm in ('control','experimental'):
            previous=None
            for rep in range(1,6):
                path=RUN/f'rep-{rep}-{arm}'/'results.json';run=read(path)
                jsonl=[json.loads(line) for line in path.with_name('responses.jsonl').read_text().splitlines()]
                assert len(run['questions'])==len(jsonl)==20
                current=[]
                for q,raw in zip(run['questions'],jsonl,strict=True):
                    assert q==raw and q['status']=='ok' and len(q['results'])==5
                    assert q['question']==questions[q['number']]['question']
                    grades=[];rids=[]
                    for rank,r in enumerate(q['results'],1):
                        rid=appearances[(arm,rep,q['number'],rank)];card=cards[rid]
                        reconstructed={**card,**{k:r[k] for k in ('chunk_id','document_id','passage','page_start','page_end','source')}}
                        assert pair_key(reconstructed)==pair_key(card)
                        grades.append(labels[rid]['grade']);rids.append(rid)
                    current.append(dict(number=q['number'],question=q['question'],review_ids=rids,grades=grades,**score(grades,pools[q['number']])))
                if previous is not None:assert current==previous,'Repeated rankings/grades differ'
                previous=current
            records[arm]=previous
        per_question=[]
        for a,b in zip(records['control'],records['experimental'],strict=True):
            assert a['number']==b['number']
            outcome='gain' if b['full_support_hit_at_5'] and not a['full_support_hit_at_5'] else 'loss' if a['full_support_hit_at_5'] and not b['full_support_hit_at_5'] else 'retained' if a['full_support_hit_at_5'] else 'common_miss'
            per_question.append(dict(number=a['number'],question=a['question'],outcome=outcome,
                full_precision_delta=b['full_support_precision_at_5']-a['full_support_precision_at_5'],
                ndcg_delta=b['pooled_ndcg_at_5']-a['pooled_ndcg_at_5'] if a['pooled_ndcg_at_5'] is not None else None))
        result=dict(started_at=stamp,dataset_sha256=EXPECTED,
            definitions=dict(precision='grade 2 only divided by five; no full credit for partial support',
                ndcg='gains 0/1/3; per-question ideal from exact-pair deduplicated union of all 164 original and 55 new cards; separate PDF assets retained. Not corpus/candidate-pool nDCG. All-zero ideals undefined/excluded from both means.',
                repetitions='All five repeats checked identical; one paired twenty-query pass scored, not 100 independent questions.'),
            review_methods=[r['review_method'] for r in reviews],coverage=dict(old_cards=164,new_cards=55,common_pool_pairs=219,current_pairs=len(mapping),judged_top_five_slots=200,total_top_five_slots=200,verified_all_repeat_appearances=1000),
            groups=groups(records),questions=records,paired_outcomes=per_question,
            zero_ideal_pool_questions=[n for n,g in pools.items() if max(g)==0],
            partial_only_pool_questions=[n for n,g in pools.items() if max(g)==1],
            common_pool=[dict(pair_sha256=k,review_id=e['review_id'],question_number=e['card']['question_number'],grade=e['grade']) for k,e in pool.items()],
            contradiction_flags='Null flags are unadjudicated, not false; no contradiction-rate metric is calculated.',
            inference_runs=0,production_changes=False)
        save(out/'judged-results.json',result)
        after=fingerprints();save(out/'input-fingerprints-after.json',after);assert before==after
        save(out/'verification.json',dict(input_files_unchanged=True,original_index_files_verified=len(original_index),
            original_index_verification='Every indexed member verified inside checksummed frozen archive; live historical retrieval/review artifacts checked separately.',
            live_frozen_artifacts_verified=len(frozen_paths),
            review_records_verified=219,current_mapping_appearances_verified=1000,raw_jsonl_equal_to_saved_runs=True,
            saved_chunk_page_asset_provenance_verified=True,all_repetitions_identical=True,missing_judgments=0,
            database_access=False,model_initialization=False,new_retrieval=False,
            git_status=subprocess.check_output(['git','status','--short'],text=True)))
        print(json.dumps(dict(groups=result['groups'],paired_outcomes=per_question,zero_ideal=result['zero_ideal_pool_questions'],partial_only=result['partial_only_pool_questions']),indent=2))
    except BaseException:
        import traceback
        (out/'failure.txt').write_text(traceback.format_exc());raise


if __name__=='__main__':main()
