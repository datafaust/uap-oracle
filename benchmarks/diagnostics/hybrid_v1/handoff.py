"""Preliminary source-only analysis and masked review packet; no graded scorer."""
import hashlib
import json
import math
import random
from pathlib import Path
from statistics import median
from uap_oracle.db import connect
from uap_oracle.evaluate import metrics, label_ranks


def sha(value): return hashlib.sha256(value).hexdigest()
def save(path,data): path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')


def pair_key(card):
    fields=('question_number','question','chunk_id','document_id','passage','page_start','page_end','page_spans','source')
    return sha(json.dumps({k:card[k] for k in fields},sort_keys=True,ensure_ascii=False).encode())


def latency(values):
    ordered=sorted(values)
    return dict(n=len(values),p50=median(values),p95=ordered[math.ceil(.95*len(values))-1],p95_method='nearest rank ceil(.95*n)')


def evidence(q,items):
    rows=[]
    for s in q['known_supporting_sources']:
        matching=[r for r in items if r['source']['original_filename']==s['filename'] and r['page_start']<=s['page']<=r['page_end']]
        rows.append(dict(filename=s['filename'],page=s['page'],source_hit=bool(matching),
            complete=any(all(e in r['passage'] for e in s['evidence']) for r in matching)))
    return rows


def finish(root,out,dataset,runs,traces,sources,old_review):
    with connect() as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        chunks={r[0]:dict(passage=r[1],page_spans=r[2]['page_spans']) for r in conn.execute('SELECT chunk_id,text,metadata FROM chunks')}
        duplicates=[dict(sha256=h,filenames=names) for h,names in conn.execute('SELECT sha256,array_agg(original_filename ORDER BY original_filename) FROM documents GROUP BY sha256 HAVING count(*)>1')]
    # Match provenance and exact passage, never filenames alone or nearby chunks.
    old_packet=json.loads((old_review/'packet.json').read_text())
    old_judgments=json.loads((old_review/'human-judgments.json').read_text())
    old_mapping=json.loads((old_review/'mapping-private.json').read_text())
    old_results=json.loads((old_review/'judged-results.json').read_text())
    assert sha((old_review/'packet.json').read_bytes())==old_judgments['packet_sha256']
    assert old_judgments['dataset_sha256']==sha((root/'benchmarks/faa_questions_fresh_v2.json').read_bytes())
    labels={x['review_id']:x for x in old_judgments['judgments']}
    assert len(labels)==len(old_packet['passages'])==164
    assert {x['review_id'] for x in old_mapping}==set(labels)
    question_lookup={q['number']:q for q in dataset['questions']}
    known={}
    for card in old_packet['passages']:
        j=labels[card['review_id']]
        assert card['question']==question_lookup[card['question_number']]['question']
        assert card['relevance_criteria']==question_lookup[card['question_number']]['relevance_criteria']
        assert j['chunk_id']==card['chunk_id'] and j['question_number']==card['question_number']
        assert j['passage_sha256']==sha(card['passage'].encode()) and j['grade'] in (0,1,2)
        assert j['reviewer_identity'] and j['confirmation_quote']
        known[pair_key(card)]=card
    unique={}
    for arm,reps in runs.items():
        for rep,run in enumerate(reps,1):
            for q in run['questions']:
                for rank,r in enumerate(q['results'],1):
                    card={k:r[k] for k in ('chunk_id','document_id','passage','page_start','page_end','source','extraction_ok')}
                    card.update(question_number=q['number'],question=q['question'],relevance_criteria=q['relevance_criteria'],page_spans=chunks[r['chunk_id']]['page_spans'])
                    key=pair_key(card)
                    row=unique.setdefault(key,dict(card=card,appearances=[]))
                    row['appearances'].append(dict(configuration=arm,repetition=rep,rank=rank,
                        response_path=str((out/f'rep-{rep}-{arm}/results.json').relative_to(root)),
                        question_number=q['number'],chunk_id=r['chunk_id'],score=r['score'],rerank_score=r.get('rerank_score'),
                        candidate_fusion=r.get('candidate_fusion')))
    review=root/'benchmarks/reviews'/f'hybrid-v1-{out.name}';review.mkdir(exist_ok=False)
    mapping=[];cards=[]
    for key,row in unique.items():
        old=known.get(key)
        rid=old['review_id'] if old else f"H1-Q{row['card']['question_number']:02d}-{key[:12]}"
        mapping.append(dict(pair_sha256=key,review_id=rid,judgment_status='reused' if old else 'new_unjudged',
            prior_packet=str((old_review/'packet.json').relative_to(root)) if old else None,
            prior_judgments=str((old_review/'human-judgments.json').relative_to(root)) if old else None,
            prior_mapping=str((old_review/'mapping-private.json').relative_to(root)) if old else None,
            appearances=row['appearances']))
        if not old:
            cards.append(dict(review_id=rid,**row['card'],passage_sha256=sha(row['card']['passage'].encode()),
                accepted_supporting_evidence=question_lookup[row['card']['question_number']]['known_supporting_sources'],
                judgment='ambiguous/unjudged',rationale='',reviewer_identity='',reviewed_at='',contradiction_flag=None))
    random.Random(20261109).shuffle(cards)
    # No configuration/ranks/component scores in reviewer-facing content.
    packet=dict(instructions='Review exact displayed passages using unchanged criteria; accepted evidence is not exhaustive. Do not consult the separate mapping/report before grading. Prior review was assisted and configuration-masked, not independent unaided adjudication. All new cards are unjudged; source assertions are not established facts.',
        dataset_sha256=sha((root/'benchmarks/faa_questions_fresh_v2.json').read_bytes()),
        judgment_choices=['full support','partial support','unsupported','ambiguous/unjudged'],
        accepted_supporting_evidence=sources,passages=cards)
    save(review/'packet.json',packet);save(review/'mapping-private.json',mapping)
    save(review/'reuse-links.json',dict(prior_review_method=old_judgments['review_method'],
        input_sha256={str((old_review/n).relative_to(root)):sha((old_review/n).read_bytes()) for n in ('packet.json','mapping-private.json','human-judgments.json','judged-results.json')},
        reused=[{k:v for k,v in m.items() if k!='appearances'} for m in mapping if m['judgment_status']=='reused']))
    lines=['# Masked passage review — new cards only','','Judge **full support / partial support / unsupported / ambiguous/unjudged**. Grade only the displayed passage against the frozen question and criteria. Record rationale, identity, timestamp and contradiction flag. Do not consult the report or private mapping before review. Local PDF routes require the local API base URL. No assistant grades are supplied.','']
    for c in cards:
        lines += [f"## {c['review_id']}",'',c['question'],'',c['relevance_criteria'],'','Accepted supporting evidence (not exhaustive):','']
        for s in sources:
            if s['question']==c['question_number']:
                lines += [f"{s['filename']}; PDF page {s['page']}; SHA-256 `{s['sha256']}`; [PDF]({s['asset_url']}).",'','```text','\n\n'.join(s['evidence']),'```','']
        lines += [f"Source: {c['source']['original_filename']}; PDF pages {c['page_start']}–{c['page_end']}; [PDF]({c['source']['asset_url']}).",'',
            f"Original PDF SHA-256: `{c['source']['sha256']}`. Chunk: `{c['chunk_id']}`.",'',
            f"Page character spans (end exclusive): `{json.dumps(c['page_spans'])}`.",'','```text',c['passage'],'```','',
            'Judgment: ☐ full support ☐ partial support ☐ unsupported ☐ ambiguous/unjudged','',
            'Rationale: ____________________','', 'Reviewer identity: ____________________  Timestamp: ____________________','',
            'Contradiction flag: ____________________','']
    (review/'packet.md').write_text('\n'.join(lines))
    coverage=[]
    for q in dataset['questions']:
        row=dict(number=q['number'])
        for arm in runs:
            apps=[m for m in mapping for a in m['appearances'] if a['configuration']==arm and a['repetition']==1 and a['question_number']==q['number']]
            row[arm]=dict(judged=sum(m['judgment_status']=='reused' for m in apps),total=len(apps))
        row['new_unique_pairs']=sum(c['question_number']==q['number'] for c in cards)
        coverage.append(row)
    comparison=dict(groups={},questions=[],ranking_variability={},review_path=str(review.relative_to(root)),
        review=dict(new_pairs=len(cards),reused_pairs=sum(m['judgment_status']=='reused' for m in mapping),
            total_unique_pairs=len(mapping),coverage=coverage),source_hash_duplicates=duplicates,
        prior_review_method=old_judgments['review_method'],final_relevance_metrics='pending human-confirmed new judgments; not calculated')
    for arm,reps in runs.items():
        comparison['ranking_variability'][arm]=[dict(number=q['number'],
            distinct_rankings=len({tuple(r['chunk_id'] for r in run['questions'][i]['results']) for run in reps}),
            distinct_candidate_pools=len({tuple(r['chunk_id'] for r in run['questions'][i]['reranking']['candidates']) for run in reps}))
            for i,q in enumerate(dataset['questions'])]
    for i,q in enumerate(dataset['questions']):
        row=dict(number=q['number'],question=q['question'],accepted_source=q['known_supporting_sources'],arms={})
        pools={}
        for arm in runs:
            record=runs[arm][0]['questions'][i]
            calls=traces[arm][i]['trace']['reranker_inputs']
            pool=calls[0]['candidates'];pools[arm]=pool
            ranks=label_ranks(q['known_supporting_sources'],pool)
            row['arms'][arm]=dict(first_known_rank=record['first_known_rank'],candidate_sources=ranks,
                candidate_evidence=evidence(q,pool),returned_evidence=evidence(q,record['results']),
                candidate_count=len(pool),formulation_counts=[len(x['pool']) for x in traces[arm][i]['trace']['retrievals']],
                query_formulations=record['query_policy']['formulations'],
                returned_sources=[r['source']['original_filename'] for r in record['results']],
                diagnosis='returned' if record['first_known_rank'] else ('reranker_demoted' if any(s['rank'] for s in ranks) else 'candidate_absent'))
        a,b=({r['document_id']:r for r in pools[arm]} for arm in ('control','experimental'))
        row['candidate_additions']=[r for did,r in b.items() if did not in a]
        row['candidate_removals']=[r for did,r in a.items() if did not in b]
        row['changed_parents']=[dict(document_id=did,control=a[did]['chunk_id'],experimental=b[did]['chunk_id']) for did in a.keys()&b.keys() if a[did]['chunk_id']!=b[did]['chunk_id']]
        comparison['questions'].append(row)
    for name,numbers in dict(ordinary=range(1,11),harder=range(11,21),all=range(1,21)).items():
        group={}
        for arm,reps in runs.items():
            records=[q for q in reps[0]['questions'] if q['number'] in numbers]
            rows=[q['arms'][arm] for q in comparison['questions'] if q['number'] in numbers]
            group[arm]=dict(**metrics(records,5),candidate_known_source_hits=sum(any(s['rank'] for s in r['candidate_sources']) for r in rows),
                candidate_mean_source_coverage=sum(sum(bool(s['rank']) for s in r['candidate_sources'])/len(r['candidate_sources']) for r in rows)/len(rows),
                candidate_complete_evidence_questions=sum(any(s['complete'] for s in r['candidate_evidence']) for r in rows),
                returned_complete_evidence_questions=sum(any(s['complete'] for s in r['returned_evidence']) for r in rows),
                warm_latency_ms=latency([q['elapsed_ms'] for run in reps for q in run['questions'] if q['number'] in numbers]),
                reused_judged_slots=sum(c[arm]['judged'] for c in coverage if c['number'] in numbers),total_slots=5*len(records))
        comparison['groups'][name]=group
    comparison['diagnostic_gate']=dict(candidate_evidence_improved=comparison['groups']['all']['experimental']['candidate_complete_evidence_questions']>comparison['groups']['all']['control']['candidate_complete_evidence_questions'],
        no_subgroup_decline=all(g['experimental']['candidate_complete_evidence_questions']>=g['control']['candidate_complete_evidence_questions'] for g in comparison['groups'].values()),
        no_top_five_known_loss=all(not q['arms']['control']['first_known_rank'] or q['arms']['experimental']['first_known_rank'] for q in comparison['questions']))
    save(out/'comparison.json',comparison)
    handoff=dict(dataset=str((root/'benchmarks/faa_questions_fresh_v2.json').relative_to(root)),run=str(out.relative_to(root)),
        packet=str((review/'packet.json').relative_to(root)),mapping=str((review/'mapping-private.json').relative_to(root)),
        new_judgments_required=len(cards),reused_pairs=comparison['review']['reused_pairs'],
        join='mapping entries carry response_path, configuration, repetition, question_number, rank, chunk_id, exact pair digest and old/new review ID. Validate all identities/content/provenance and checksums before joining grades.',
        common_reviewed_pool='For each unchanged question, exact-pair deduplicated union of all 164 original review cards plus these new top-five cards. Retain separate archival assets. Neither entire candidate pools nor corpus-wide relevance are judged.',
        later_scoring='Only after user-confirmed new judgments: common-pool nDCG gains 0/1/3; full-support Precision@5 grade 2 only. Keep unjudged separate, use same eligible queries for both arms. Report all-zero ideals undefined and partial-only pools separately. Do not infer corpus completeness.',
        old_pool_zero_ideal_questions=[4,11],old_partial_only_questions=[5,13,18,19,20],
        source_duplicates=duplicates,unresolved_integrity_issues=[],production_change=False,
        required_next_step='Human-confirm every new card, preserving reviewer/rationale/timestamp/contradiction and assisted-review provenance; then perform second session final scoring. No adoption conclusion in this session.')
    save(review/'handoff.json',handoff)
    print(json.dumps(comparison['groups'],indent=2),flush=True)
    print('NEW HUMAN REVIEW CARDS',len(cards),'REUSED',comparison['review']['reused_pairs'],flush=True)
