"""Post-hoc policy audit using saved scores; no new inference or production change."""
import hashlib
import json
import re
from copy import deepcopy
from pathlib import Path
from statistics import median

from uap_oracle.evaluate import metrics

path=Path('benchmarks/results/multiquery-flights-20261106T201359231422Z/results.json')
run=json.loads(path.read_text())
follow=re.compile(r'\bfollow(?:s|ed|ing)?\b',re.I)
aircraft=re.compile(r'\baircraft\b',re.I)
records=[];expanded=[]
for baseline,broad in zip(run['runs']['single_query']['questions'],run['runs']['multiquery_rrf']['questions'],strict=True):
    active=bool(aircraft.search(baseline['question']) and follow.search(baseline['question']))
    if active:
        assert broad['detail']['expanded'];expanded.append(baseline['number'])
    records.append(deepcopy(broad if active else baseline))
latencies=sorted(q['elapsed_ms'] for q in records)
result={'policy':'follow-only-aircraft-flights-v1','post_hoc':True,
        'method':'select existing single-query or multiquery scored records using text-only follow gate; no fresh model run',
        'selection_uses_question_numbers_or_labels':False,
        'variant_rule':{'aircraft_pattern':aircraft.pattern,'intent_pattern':follow.pattern,'replacement':'flights'},
        'inference_parameters_changed':False,'rrf_k':run['fusion']['k'],'weights':run['fusion']['weights'],
        'expanded_questions':expanded,'questions':records,'metrics':metrics(records,5),
        'latency_ms':{'median':median(latencies),'mean':sum(latencies)/len(latencies),
                      'p95':latencies[min(len(latencies)-1,int(.95*len(latencies)))],'sum':sum(latencies),
                      'reused_measured_timings_not_independent_run':True},
        'changes_vs_single':[{'number':a['number'],'before':a['first_known_rank'],'after':b['first_known_rank']} for a,b in zip(run['runs']['single_query']['questions'],records) if a['first_known_rank']!=b['first_known_rank']],
        'source_rank_changes_vs_single':[{'number':a['number'],'before':a['known_source_ranks'],'after':b['known_source_ranks']} for a,b in zip(run['runs']['single_query']['questions'],records) if a['known_source_ranks']!=b['known_source_ranks']],
        'candidate_known_source_hits':sum(any(x['rank'] for x in q['candidate_known_source_ranks']) for q in records),
        'base_results_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
(path.parent/'follow_only_policy.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ['questions','source_rank_changes_vs_single']},indent=2))
