"""Frozen Q22 fixed-pool vocabulary tests; no retrieval or production writes."""
import copy
import json
import re
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient

from uap_oracle.api import app
from uap_oracle.db import connect
from uap_oracle.rerank import rerank_model, rerank_results, reranker_identity
from uap_oracle.token_budget import untruncated

ROOT = Path(__file__).resolve().parents[3]
PACKET = ROOT / 'docs/reviews/q22-diagnostic-pool-20261108.json'
DESIGN = ROOT / 'benchmarks/q22-ranking-design-20261108.md'
CASES = Path(__file__).with_name('cases.json')
LABELS = ROOT / 'benchmarks/faa_questions_v7.json'
TARGET = '237UAP00632.pdf'
ALTERNATIVE = '237UAP00374.pdf'
CONDITIONS = ('control', 'query_definitions', 'passage_expansion')
DEFINITIONS = ' TCAS = Traffic Alert and Collision Avoidance System; RA = resolution advisory; TA = traffic advisory.'
EXPANSIONS = {'TCAS': 'Traffic Alert and Collision Avoidance System (TCAS)',
              'RA': 'resolution advisory (RA)', 'TA': 'traffic advisory (TA)'}
CATEGORIES = {
    '00374': 'explicit_received_alert', '00632': 'explicit_received_alert',
    '00356': 'tcas_non_observation_and_atc_observation',
    '00318': 'radar_non_observation', '00591': 'radar_non_observation',
    '00342': 'radar_non_observation', '00366': 'radar_non_observation',
    '00031': 'no_relevant_alert_statement', '00399': 'no_relevant_alert_statement',
    '00509': 'no_relevant_alert_statement',
}


def transform(text, condition):
    if condition == 'passage_expansion':
        return re.sub(r'\b(TCAS|RA|TA)\b', lambda m: EXPANSIONS[m[0].upper()], text, flags=re.I)
    return text


def synthetic(case):
    # Synthetic replacements must never inherit real document/source identities.
    sid = 'synthetic:q22:' + case['id']
    return dict(chunk_id=sid, document_id=sid, passage=case['text'], page_start=None,
                page_end=None, source={'kind': 'synthetic', 'case_id': case['id']}, score=None)


def main():
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    sha = helpers['sha']
    packet = json.loads(PACKET.read_text())
    base_path = ROOT / packet['source_results']
    assert sha(base_path.read_bytes()) == packet['source_results_sha256']
    base = json.loads(base_path.read_text())
    saved = next(q for q in base['questions'] if q['number'] == 22)
    cases = json.loads(CASES.read_text())
    pool = sorted(packet['pool'], key=lambda c: c['retrieval_rank'])
    assert len(pool) == len({c['document_id'] for c in pool}) == 10
    assert packet['question'] == saved['question'] == packet['reranker_query']
    assert packet['question'] + DEFINITIONS == packet['prepared_embedding_query']
    assert cases['sensor_direction_queries']['forward'] == next(
        q['question'] for q in json.loads(LABELS.read_text())['questions'] if q['number'] == 21)
    for item, previous in zip(pool, saved['reranking']['candidates'], strict=True):
        assert all(item[k] == previous[k] for k in previous)
    identity = reranker_identity('minilm-v1')
    for key in ('model', 'revision', 'runtime', 'provider', 'threads', 'max_pair_tokens'):
        assert identity[key] == saved['reranking'][key]

    before = helpers['protected_state']()
    frozen_paths = [PACKET, DESIGN, CASES, LABELS, Path(__file__).resolve(), base_path,
                    ROOT / 'README.md', ROOT / 'benchmarks/README.md',
                    ROOT / 'docs/decisions.md', ROOT / 'docs/work-log/2026-11-08.md']
    frozen = {str(p): sha(p.read_bytes()) for p in frozen_paths}
    out = ROOT / 'benchmarks/results/q22-ranking' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    # Persist the exact inputs and success policy before the first scoring call.
    (out / 'frozen-inputs.json').write_text(json.dumps(dict(frozen_files=frozen,
        model=identity, pool=pool, cases=cases, conditions=CONDITIONS,
        definitions=DEFINITIONS, expansions=EXPANSIONS, design=DESIGN.read_text()), indent=2) + '\n')
    print('FROZEN', out, flush=True)

    client = TestClient(app)
    verified = []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for item in pool:
            row = conn.execute('SELECT c.text,c.metadata,c.document_id,c.page_start,c.page_end,'
                'd.original_filename,a.storage_uri,a.sha256 FROM chunks c JOIN documents d USING(document_id) '
                "JOIN assets a USING(document_id) WHERE c.chunk_id=%s AND a.asset_type='original_pdf'",
                (item['chunk_id'],)).fetchone()
            text, metadata, did, start, end, filename, uri, digest = row
            assert (text, did, start, end, filename, digest) == (item['passage'], item['document_id'],
                item['page_start'], item['page_end'], item['source']['original_filename'], item['source']['sha256'])
            pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (did,)))
            spans = metadata['page_spans']
            assert text == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in spans)
            assert start == min(s['page_number'] for s in spans) and end == max(s['page_number'] for s in spans)
            assert sha(Path(uri).read_bytes()) == digest
            with pymupdf.open(uri) as pdf:
                for page in {s['page_number'] for s in spans}:
                    assert pdf[page-1].get_text(sort=True) == pages[page]
            response = client.get(item['source']['asset_url'])
            assert response.status_code == 200 and sha(response.content) == digest
            verified.append(dict(filename=filename, page_start=start, page_end=end,
                chunk_id=item['chunk_id'], category=CATEGORIES[filename[6:11]],
                page_spans=spans, pdf_sha256=digest, native_text_matches=True, asset_route_verified=True))

    encoder = rerank_model().model
    tokenizer = untruncated(encoder.tokenizer)
    original = encoder.tokenize
    captured = []
    active_call = None

    def capture(pairs, **kwargs):
        encodings = original(pairs, **kwargs)
        for (query, passage), encoding in zip(pairs, encodings, strict=True):
            ids = [i for i, m in zip(encoding.ids, encoding.attention_mask, strict=True) if m]
            assert ids == tokenizer.encode(query, passage).ids
            assert not encoding.overflowing and len(ids) <= identity['max_pair_tokens']
            captured.append(dict(call=active_call, query=query, passage_sha256=sha(passage.encode()),
                                 active_token_ids=ids, tokens=len(ids), matches_untruncated=True))
        return encodings

    def score(condition, scenario, inputs, query):
        nonlocal active_call
        active_call = condition + ':' + scenario
        model_query = query + (DEFINITIONS if condition == 'query_definitions' else '')
        prepared = [{**c, 'passage': transform(c['passage'], condition)} for c in inputs]
        ranking, metadata = rerank_results(model_query, prepared, len(inputs))
        rows = []
        for rank, item in enumerate(ranking, 1):
            others = [c for c in ranking if c['document_id'] != item['document_id']]
            rows.append(dict(rank=rank, id=item['document_id'], source=item['source'],
                score=item['rerank_score'], in_top5=rank <= 5,
                margin_over_fifth_other=item['rerank_score']-others[4]['rerank_score'] if len(others) >= 5 else None))
        return dict(condition=condition, scenario=scenario, query=model_query,
                    inputs=prepared, ranking=rows, metadata=metadata)

    runs, directions = [], []
    with patch.object(encoder, 'tokenize', capture):
        # Stop immediately if the unchanged control does not reproduce.
        control = score('control', 'real_pool', pool, packet['question'])
        expected = sorted(pool, key=lambda c: (-c['rerank_score'], c['retrieval_rank']))
        assert [r['id'] for r in control['ranking']] == [r['document_id'] for r in expected]
        max_delta = max(abs(a['score']-b['rerank_score']) for a, b in zip(control['ranking'], expected, strict=True))
        assert max_delta < 1e-4
        for filename, rank in ((TARGET, 7), (ALTERNATIVE, 6)):
            assert next(r['rank'] for r in control['ranking'] if r['source'].get('original_filename') == filename) == rank
        runs.append(control)
        for condition in CONDITIONS:
            if condition != 'control':
                runs.append(score(condition, 'real_pool', pool, packet['question']))
            for case in cases['cases']:
                inputs = [synthetic(case) if c['source']['original_filename'] == TARGET else copy.deepcopy(c) for c in pool]
                runs.append(score(condition, case['id'], inputs, packet['question']))
            sensor_inputs = [synthetic(c) for c in cases['cases'] if c['id'] in ('sensor_forward', 'sensor_reverse')]
            for direction, query in cases['sensor_direction_queries'].items():
                result = score(condition, 'sensor_direction_' + direction, sensor_inputs, query)
                result['expected_first'] = 'sensor_' + direction
                result['passes'] = result['ranking'][0]['source']['case_id'] == 'sensor_' + direction
                directions.append(result)

    def case_row(condition, case_id):
        run = next(r for r in runs if r['condition'] == condition and r['scenario'] == case_id)
        return next(r for r in run['ranking'] if r['source'].get('kind') == 'synthetic')

    screens = []
    for condition in CONDITIONS:
        real = next(r for r in runs if r['condition'] == condition and r['scenario'] == 'real_pool')
        unsupported = [c['id'] for c in cases['cases'] if not c['positive'] and case_row(condition, c['id'])['in_top5']]
        newly_promoted = [cid for cid in unsupported if not case_row('control', cid)['in_top5']]
        checks = dict(both_real_alert_accounts_in_top5=all(next(r['in_top5'] for r in real['ranking']
            if r['source'].get('original_filename') == f) for f in (TARGET, ALTERNATIVE)),
            both_synthetic_positives_in_top5=all(case_row(condition, c['id'])['in_top5'] for c in cases['cases'] if c['positive']),
            no_unsupported_synthetic_top5=not unsupported,
            positive_above_matched_negative=all(case_row(condition, 'positive_'+suffix)['score'] >
                case_row(condition, 'negative_'+suffix)['score'] for suffix in ('acronym', 'plain')),
            sensor_direction_screen=all(r['passes'] for r in directions if r['condition'] == condition))
        screens.append(dict(condition=condition, checks=checks, unsupported_synthetic_top5=unsupported,
            newly_promoted_unsupported_vs_control=newly_promoted, no_new_false_promotions=not newly_promoted,
            passes_frozen_screen=all(checks.values())))

    after = helpers['protected_state']()
    assert before == after
    assert frozen == {str(p): sha(p.read_bytes()) for p in frozen_paths}
    assert len(captured) == 3 * 11 * 10 + 3 * 2 * 2
    report = dict(question=packet['question'], diagnostic_only=True, conditions=CONDITIONS,
        frozen_files=frozen, model=identity, source_review=verified, runs=runs,
        sensor_direction_runs=directions, screens=screens, runtime_pairs=captured,
        control_max_score_delta=max_delta, state_before=before, state_after=after,
        protected_state_unchanged=True, labels_unchanged=True,
        scope='Fixed saved ten-candidate pool; no retrieval, embedding, production changes or benchmark labels. Synthetic IDs have no real citations.')
    (out / 'results.json').write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
    print('SAVED', out, flush=True)
    for run in runs:
        if run['scenario'] == 'real_pool':
            print(run['condition'], [(r['source'].get('original_filename'), r['rank'], round(r['score'], 6)) for r in run['ranking']], flush=True)
        else:
            r = next(r for r in run['ranking'] if r['source'].get('kind') == 'synthetic')
            print(run['condition'], run['scenario'], r['rank'], round(r['score'], 6), flush=True)
    print('SCREENS', json.dumps(screens, indent=2), flush=True)
    print('RUNTIME PAIRS', len(captured), 'MAX TOKENS', max(c['tokens'] for c in captured), flush=True)
    print('CONTROL MAX DELTA', max_delta, 'PROTECTED STATE UNCHANGED', before == after, flush=True)


if __name__ == '__main__':
    main()
