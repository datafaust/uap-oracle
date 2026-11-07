"""Fixed ten-report MiniLM query-preparation and sensor-reversal experiment.

Run from the repository root with uv run python. No application/index changes.
"""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.glossary import prepare_query
from uap_oracle.rerank import rerank_results, reranker_identity


def sha(data):
    return hashlib.sha256(data).hexdigest()


def state():
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables = {name: sha(json.dumps(conn.execute(
            f'SELECT row_to_json(t)::text FROM {name} t ORDER BY row_to_json(t)::text').fetchall()).encode())
            for name in ['collections', 'documents', 'pages', 'chunks', 'chunk_embeddings',
                         'sentence_embeddings', 'assets', 'processing_runs', 'processing_events']}
        assets = conn.execute("SELECT storage_uri,sha256 FROM assets WHERE asset_type='original_pdf' ORDER BY asset_id").fetchall()
    files = [*Path('src').rglob('*.py'), *Path('migrations').glob('*.sql'), Path('benchmarks/faa_questions.json'),
             Path('pyproject.toml'), Path('uv.lock'), Path('README.md'), Path('docs/decisions.md')]
    hashes = [{'path': p, 'expected': h, 'actual': sha(Path(p).read_bytes())} for p, h in assets]
    assert all(a['expected'] == a['actual'] for a in hashes)
    return {'tables': tables, 'files': {str(p): sha(p.read_bytes()) for p in files}, 'assets': hashes}


OUT = Path('benchmarks/results') / ('q21-reranker-preparation-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
before = state()
raw_dataset = Path('benchmarks/faa_questions.json').read_bytes()
forward = next(q['question'] for q in json.loads(raw_dataset)['questions'] if q['number'] == 21)
TARGET = '237UAP00611.pdf'
COUNTERPART = '237UAP00632.pdf'
BASELINE = Path('benchmarks/results/aviation-hints-live/20261106T214949914829Z/results.json')
saved = next(q for q in json.loads(BASELINE.read_text())['questions'] if q['number'] == 21)
settings = dict(collection_id='nara-493468575', glossary='aviation-v1', retrieval='narrative-sentences',
                reranker='minilm-v1', candidate_limit=10, query_policy='follow-flights-v1',
                text_view='reviewed-spacing-v1', query_hint='aviation-v1')
control = search(q=forward, limit=10, **settings)
assert not control['query_policy']['matched']
pool = sorted(control['results'], key=lambda r: r['retrieval_rank'])
assert len(pool) == len({r['document_id'] for r in pool}) == 10
for new, old in zip(pool, saved['reranking']['candidates'], strict=True):
    assert new['chunk_id'] == old['chunk_id']
    assert abs(new['score'] - old['score']) < 1e-6
    assert abs(new['rerank_score'] - old['rerank_score']) < 1e-4
pool_hash = sha(json.dumps([(r['chunk_id'], r['passage']) for r in pool]).encode())

queries = {
    'forward': forward,
    'literal_reverse': 'Are there reports where the aircraft’s collision-avoidance system detected a UAP, but air traffic control radar did not?',
    'alert_reverse': 'Are there reports where aircraft received collision-avoidance alerts, but air traffic control radar did not detect the reported traffic?',
}
concise = {
    'forward': 'UAP observed on ATC radar but not on TCAS.',
    'literal_reverse': 'UAP observed on TCAS but not on ATC radar.',
    'alert_reverse': 'TCAS RA received but no returns on ATC radar.',
}
bundled = '; RA = resolution advisory; TA = traffic advisory'


def prepare(query, intent, mode):
    if mode == 'original':
        return query
    if mode == 'append-current-glossary':
        return prepare_query(query, 'aviation-v1')['embedding_text']
    if mode == 'append-sensor-definitions':
        return prepare_query(query, 'aviation-v1')['embedding_text'].replace(bundled, '')
    if mode == 'inline-acronyms':
        value = re.sub(r'\bair traffic control\b', 'ATC', query, flags=re.I)
        return re.sub(r'\bcollision-avoidance\s+system\b|\bcollision-avoidance\b', 'TCAS', value, flags=re.I)
    if mode == 'concise-source-terminology':
        return concise[intent]
    raise ValueError(mode)


# Keep full parent chunks verbatim. Verify real citations and page offsets once
# before feeding exactly the same pool/order to every query-preparation condition.
with connect() as conn:
    conn.execute('SET TRANSACTION READ ONLY')
    sources = {}
    for item in pool:
        row = conn.execute('SELECT c.text,c.metadata,c.page_start,c.page_end,p.text,a.storage_uri,a.sha256 '
                           'FROM chunks c JOIN pages p USING(document_id) JOIN assets a USING(document_id) '
                           "WHERE c.chunk_id=%s AND p.page_number=1 AND a.asset_type='original_pdf'",
                           (item['chunk_id'],)).fetchone()
        text, metadata, start, end, page, path, expected_hash = row
        assert text == item['passage'] and start == end == 1
        assert 'derived_search_text' not in item  # spacing rules do not affect this pool
        span = metadata['page_spans'][0]
        assert text == page[span['char_start']:span['char_end']]
        assert sha(Path(path).read_bytes()) == expected_hash
        sources[item['source']['original_filename']] = {'chunk_id': item['chunk_id'], 'text': text,
            'page_start': start, 'page_end': end, 'page_spans': metadata['page_spans'], 'asset_path': path}
assert 'UAP NOT OBSERVED ON TCAS. HOWEVER, UAP WAS OBSERVED ON ATC FACILITY RADAR.' in sources[TARGET]['text']
assert 'NO PRIMARY OR SECONDARY RADAR RETURNS' in sources[COUNTERPART]['text']

modes = ['original', 'append-current-glossary', 'append-sensor-definitions',
         'inline-acronyms', 'concise-source-terminology']
results = []
for mode in modes:
    for intent, query in queries.items():
        prepared = prepare(query, intent, mode)
        ranked, metadata = rerank_results(prepared, pool, 10)
        assert sha(json.dumps([(r['chunk_id'], r['passage']) for r in pool]).encode()) == pool_hash
        scores = {r['source']['original_filename']: r['rerank_score'] for r in ranked}
        ranks = {r['source']['original_filename']: i for i, r in enumerate(ranked, 1)}
        row = {'mode': mode, 'intent': intent, 'original_query': query, 'reranker_query': prepared,
               'target_rank': ranks[TARGET], 'counterpart_rank': ranks[COUNTERPART],
               'target_score': scores[TARGET], 'counterpart_score': scores[COUNTERPART],
               'target_minus_counterpart': scores[TARGET] - scores[COUNTERPART],
               'ranking': ranked, 'reranking': metadata}
        results.append(row)
        print(json.dumps({k: v for k, v in row.items() if k not in ['ranking', 'reranking']}), flush=True)

original = next(r for r in results if r['mode'] == 'original' and r['intent'] == 'forward')
assert original['target_rank'] == 9
assert max(abs(a['rerank_score'] - b['rerank_score']) for a, b in zip(original['ranking'], control['results'], strict=True)) < 1e-4

# Predefined screens assess both recovery and contradiction discrimination.
# Literal reverse has no established positive label: 00632 reports alerts, not
# confirmed UAP detection on TCAS. Its pairwise preference is only a weak screen;
# demotion of explicitly contradictory 00611 is the essential requirement.
screens = {}
for mode in modes:
    rows = {r['intent']: r for r in results if r['mode'] == mode}
    checks = {'forward_target_rank1': rows['forward']['target_rank'] == 1,
              'literal_reverse_target_outside_top5': rows['literal_reverse']['target_rank'] > 5,
              'literal_reverse_counterpart_above_target': rows['literal_reverse']['counterpart_rank'] < rows['literal_reverse']['target_rank'],
              'alert_reverse_counterpart_rank1': rows['alert_reverse']['counterpart_rank'] == 1}
    screens[mode] = {**checks, 'passes_all': all(checks.values())}
after = state()
assert before == after
output = {'settings': settings, 'baseline': str(BASELINE), 'baseline_reproduced': True,
          'dataset_sha256': sha(raw_dataset), 'script_sha256': sha(Path(__file__).read_bytes()),
          'model': reranker_identity('minilm-v1'), 'fixed_pool': pool, 'pool_sha256': pool_hash,
          'sources': sources, 'queries': queries, 'concise_queries': concise, 'results': results,
          'screens': screens, 'state_before': before, 'state_after': after,
          'protected_state_unchanged': True,
          'scope': '15 diagnostic queries x same 10 parent chunks; no first-stage retrieval of probe queries; no new benchmark labels',
          'reverse_label_caveat': '00632 supports alerts without radar returns; no confirmed positive label for literal UAP detection on TCAS'}
(OUT / 'results.json').write_text(json.dumps(output, indent=2, ensure_ascii=False) + '\n')
print('SCREENS', json.dumps(screens), flush=True)
print('SAVED', OUT, flush=True)
