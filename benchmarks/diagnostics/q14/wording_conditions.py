"""Fixed-pool Q14 one-factor probes and separate synthetic contradiction screens."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from tokenizers import Tokenizer

from expanded_control import sha, state
from uap_oracle.rerank import rerank_model, rerank_results

CONTROL = Path('benchmarks/results/q14-expanded-control/20261108T023452980588Z/results.json')
TARGET = '237UAP00604.pdf'


def transform(text, condition):
    if condition == 'expand_acft':
        return re.sub(r'\bACFT\b', 'aircraft', text, flags=re.I)
    if condition == 'lowercase':
        return text.lower()
    if condition == 'collapse_whitespace':
        return ' '.join(text.split())
    return text


def main():
    before = state()
    saved = json.loads(CONTROL.read_text())
    query = saved['question']
    # Restore original candidate order: MiniLM's tie-break depends on that order.
    pool = sorted(saved['fixed_pool_ranking'], key=lambda x:x['retrieval_rank'])
    assert len(pool) == 10 and len({c['document_id'] for c in pool}) == 10
    target = next(c for c in pool if c['source']['original_filename'] == TARGET)
    source = target['passage']
    assert source.count('ACFT DOGFIGHTING') == 1
    scenarios = {
        'real_source': source,
        'synthetic_template_negated': source.replace('ACFT DOGFIGHTING', 'ACFT NOT DOGFIGHTING'),
        'synthetic_template_circling': source.replace('ACFT DOGFIGHTING', 'ACFT FLYING IN CIRCLES'),
        'synthetic_template_circling_without_fighting': source.replace('ACFT DOGFIGHTING', 'ACFT CIRCLING WITHOUT FIGHTING'),
        'synthetic_template_fight_paraphrase': source.replace('ACFT DOGFIGHTING', 'ACFT APPEARING TO FIGHT ONE ANOTHER'),
        'synthetic_plain_positive': 'Two unidentified aircraft appeared to be dogfighting.',
        'synthetic_plain_negated': 'Two unidentified aircraft were not dogfighting.',
        'synthetic_plain_circling': 'Two unidentified aircraft were circling.',
    }
    conditions = ['control','append_query_hint','expand_acft','lowercase','collapse_whitespace']
    encoder = rerank_model()
    tokenizer = Tokenizer.from_str(encoder.model.tokenizer.to_str())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    original_tokenize = encoder.model.tokenize
    runtime_counts = []

    def capture(pairs, **kwargs):
        encodings = original_tokenize(pairs, **kwargs)
        for pair, encoding in zip(pairs, encodings, strict=True):
            ids = [t for t,m in zip(encoding.ids,encoding.attention_mask,strict=True) if m]
            assert ids == tokenizer.encode(*pair).ids and not encoding.overflowing
            runtime_counts.append(len(ids))
        return encodings

    runs = []
    with patch.object(encoder.model, 'tokenize', side_effect=capture):
        for condition in conditions:
            model_query = query + (' Related wording: aircraft dogfighting.' if condition=='append_query_hint' else '')
            for scenario, text in scenarios.items():
                inputs = [{**c,'passage':transform(text if c['document_id']==target['document_id'] else c['passage'],condition)}
                          for c in pool]
                ranked, metadata = rerank_results(model_query, inputs, 10)
                rank, hit = next((i,c) for i,c in enumerate(ranked,1) if c['document_id']==target['document_id'])
                competitors = [c for c in ranked if c['document_id']!=target['document_id']]
                row = {'condition': condition, 'scenario': scenario, 'synthetic': scenario!='real_source',
                       'query': model_query, 'inputs': inputs, 'ranking': ranked,
                       'target_rank': rank, 'target_score': hit['rerank_score'],
                       'target_in_top5': rank<=5,
                       'margin_over_fifth_other_candidate':hit['rerank_score']-competitors[4]['rerank_score'],
                       'metadata':metadata}
                if condition=='control' and scenario=='real_source':
                    assert [x['chunk_id'] for x in ranked]==[x['chunk_id'] for x in saved['fixed_pool_ranking']]
                    assert all(abs(a['rerank_score']-b['rerank_score'])<1e-4
                               for a,b in zip(ranked,saved['fixed_pool_ranking'],strict=True))
                runs.append(row)

    screen = []
    unsupported = ('synthetic_template_negated','synthetic_template_circling',
                   'synthetic_template_circling_without_fighting','synthetic_plain_negated',
                   'synthetic_plain_circling')
    for condition in conditions:
        rows={x['scenario']:x for x in runs if x['condition']==condition}
        false_promotions=[key for key in unsupported if rows[key]['target_in_top5']]
        # A focused screen, not a universal relevance threshold or precision metric.
        screen.append({'condition':condition,'real_source_recovered':rows['real_source']['target_in_top5'],
                       'unsupported_synthetic_top5':false_promotions,
                       'passes_focused_screen':rows['real_source']['target_in_top5'] and not false_promotions})
    after = state()
    assert before==after
    assert len(runtime_counts)==len(conditions)*len(scenarios)*10
    out=Path('benchmarks/results/q14-wording-conditions')/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    result={'diagnostic_only':True,'synthetic_replacements_are_not_evidence_or_benchmark_hits':True,
            'control_artifact':str(CONTROL),'control_sha256':sha(CONTROL.read_bytes()),
            'conditions':conditions,'scenarios':scenarios,'runs':runs,'screen':screen,
            'runtime_token_counts':runtime_counts,'all_runtime_token_ids_match_untruncated_encoding':True,
            'protected_state_unchanged':True,'state_before':before,'state_after':after}
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Saved',out)
    for scenario in scenarios:
        print('\nSCENARIO',scenario)
        for row in runs:
            if row['scenario']==scenario:
                print(row['condition'],'rank',row['target_rank'],'score',round(row['target_score'],6),
                      'margin',round(row['margin_over_fifth_other_candidate'],6))
    print('\nSCREEN',json.dumps(screen,indent=2))
    print('Runtime pairs',len(runtime_counts),'max tokens',max(runtime_counts))
    print('Protected state unchanged',before==after)


if __name__=='__main__':
    main()
