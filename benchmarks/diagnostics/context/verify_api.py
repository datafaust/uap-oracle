"""Read-only production context verification: frozen replay and actual endpoint calls."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from fastapi.testclient import TestClient

import uap_oracle.api as api
from uap_oracle.context import add_adjacent_context

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / 'benchmarks/results/token-safe-575-reference/20261108T191834108334Z/v4-label-score.json'
PROTOTYPE = ROOT / 'benchmarks/results/neighbor-context/20261108T192656098464Z/expanded-results.json'


def stable(value):
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k != 'elapsed_ms'}
    if isinstance(value, list):
        return [stable(v) for v in value]
    return value


def without_context(result):
    return {k: v for k, v in result.items() if k != 'context'}


def main():
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    before = helpers['protected_state']()
    source = json.loads(BASE.read_text()); prototype = json.loads(PROTOTYPE.read_text())
    # Replay all frozen predictions through the production SQL loader and policy.
    replay, added = [], 0
    for old, expected in zip(source['questions'], prototype['questions'], strict=True):
        expanded = add_adjacent_context(old['results'])
        assert [without_context(r) for r in expanded] == old['results']
        normalized = json.loads(json.dumps(expanded))
        for result in normalized:
            for neighbor in result['context']['passages']:
                assert neighbor.pop('extraction_ok') is True
        assert normalized == expected['results']
        added += sum(len(r['context']['passages']) for r in expanded)
        replay.append({'number': old['number'], 'results': expanded})
    assert added == 1

    client = TestClient(api.app)
    definitions = [
        ('q38-reference', 38, dict(retrieval='narrative-sentences', reranker='minilm-v1',
             query_policy='follow-flights-v1', text_view='reviewed-spacing-v1', query_hint='aviation-v1')),
        ('q38-default', 38, {}),
        ('q2-fusion', 2, dict(retrieval='narrative-sentences', reranker='minilm-v1',
             query_policy='follow-flights-v1', text_view='reviewed-spacing-v1', query_hint='aviation-v1')),
        ('q46-multipage', 46, dict(retrieval='narrative-sentences', reranker='minilm-v1',
             query_policy='follow-flights-v1', text_view='reviewed-spacing-v1', query_hint='aviation-v1'))]
    cases = []; context_times = []; assets = {}
    for name, number, settings in definitions:
        question = next(q for q in source['questions'] if q['number'] == number)
        params = dict(q=question['question'], collection_id='nara-493468575', limit=5, **settings)
        calls = {'embedding': [], 'reranking': []}
        original_embed, original_rerank = api.embed_queries, api.rerank_results
        def embed(texts):
            calls['embedding'].append(list(texts))
            return original_embed(texts)
        def rerank(query, candidates, limit):
            calls['reranking'].append({'query': query, 'passages': [c['passage'] for c in candidates]})
            return original_rerank(query, candidates, limit)
        def expand(results):
            start = perf_counter()
            output = add_adjacent_context(results)
            context_times.append((perf_counter() - start) * 1000)
            return output
        with patch.object(api, 'embed_queries', embed), patch.object(api, 'rerank_results', rerank), \
             patch.object(api, 'add_adjacent_context', expand):
            base = client.get('/api/search', params=params)
            assert base.status_code == 200, base.text
            old_calls = json.loads(json.dumps(calls))
            calls['embedding'].clear(); calls['reranking'].clear()
            context = client.get('/api/search', params={**params, 'context': 'adjacent'})
            assert context.status_code == 200, context.text
            assert calls == old_calls, 'viewing context changed actual model inputs'
        plain, expanded = base.json(), context.json()
        assert all('context' not in r for r in plain['results'])
        stripped = {**expanded, 'results': [without_context(r) for r in expanded['results']]}
        assert stable(stripped) == stable(plain), 'ranking or response fields changed'
        if number == 38:
            result = next(r for r in expanded['results'] if r['source']['original_filename'] == '237UAP00010.pdf')
            passages = [result['passage']] + [n['passage'] for n in result['context']['passages']]
            assert all(any(quote in p for p in passages) for s in question['known_supporting_sources'] for quote in s['evidence'])
        if number == 46:
            first = expanded['results'][0]
            assert first['source']['original_filename'] == '237UAP00115.pdf'
            assert (first['page_start'], first['page_end']) == (1, 2)
            assert not first['context']['passages']
        for r in expanded['results']:
            for excerpt in [r] + r['context']['passages']:
                url = excerpt['source']['asset_url']
                if url not in assets:
                    pdf = client.get(url)
                    assert pdf.status_code == 200
                    assert helpers['sha'](pdf.content) == excerpt['source']['sha256']
                    assets[url] = excerpt['source']['sha256']
        size = lambda results: len(json.dumps(results, separators=(',', ':'), ensure_ascii=False).encode())
        cases.append({'name': name, 'number': number, 'settings': settings, 'baseline': plain, 'expanded': expanded,
            'identical_model_inputs': True, 'identical_primary_response': True,
            'primary_results_json_bytes': size(plain['results']), 'expanded_results_json_bytes': size(expanded['results'])})
    assert client.get('/api/search', params={'q': 'lights', 'context': 'invalid'}).status_code == 422
    after = helpers['protected_state']()
    assert before == after
    now = datetime.now(timezone.utc)
    out = ROOT / 'benchmarks/results/context-api-verification' / now.strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    report = {'verified_at': now.isoformat(), 'source_results': str(BASE), 'source_sha256': helpers['sha'](BASE.read_bytes()),
        'production_replay_matches_prototype': True, 'replayed_questions': 50, 'replayed_results': 250, 'added_chunks': added,
        'cases': cases, 'served_asset_hashes': assets, 'context_fetch_ms': context_times,
        'timing_scope': 'one context SQL/payload pass per live case; excludes model/search/serialization; observational only',
        'protected_state_unchanged': True, 'state_before': before, 'state_after': after}
    (out / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print('SAVED', out)
    print(json.dumps({'replayed_results': 250, 'prototype_matches': True, 'live_endpoint_cases': len(cases),
        'context_fetch_ms': context_times, 'unique_asset_routes': len(assets), 'protected_state_unchanged': True,
        'payload_bytes': [{k: c[k] for k in ('name', 'primary_results_json_bytes', 'expanded_results_json_bytes')} for c in cases]}, indent=2))


if __name__ == '__main__':
    main()
