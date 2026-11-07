"""Read-only glossary ablation against the best saved optional configuration.

Run from the repository root: uv run python benchmarks/diagnostics/q21/glossary_comparison.py
The reduced glossary is an in-process diagnostic override, not an API profile.
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import uap_oracle.api as api
from uap_oracle.db import connect
from uap_oracle.evaluate import evaluate


def digest(data):
    return hashlib.sha256(data).hexdigest()


def state():
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables = {}
        for table in ['collections', 'documents', 'pages', 'chunks', 'chunk_embeddings',
                      'sentence_embeddings', 'assets', 'processing_runs', 'processing_events']:
            rows = conn.execute(f'SELECT row_to_json(t)::text FROM {table} t ORDER BY row_to_json(t)::text').fetchall()
            tables[table] = digest(json.dumps(rows).encode())
        assets = conn.execute("SELECT storage_uri,sha256 FROM assets WHERE asset_type='original_pdf' ORDER BY asset_id").fetchall()
    files = [*Path('src').rglob('*.py'), *Path('migrations').glob('*.sql'),
             Path('benchmarks/faa_questions.json'), Path('README.md'), Path('docs/decisions.md'),
             Path('pyproject.toml'), Path('uv.lock')]
    hashes = [{'path': p, 'expected': h, 'actual': digest(Path(p).read_bytes())} for p, h in assets]
    assert all(a['actual'] == a['expected'] for a in hashes)
    return {'tables': tables, 'files': {str(p): digest(p.read_bytes()) for p in files}, 'assets': hashes}


OUT = Path('benchmarks/results') / ('q21-glossary-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
DATASET = Path('benchmarks/faa_questions.json')
BASELINE = Path('benchmarks/results/aviation-hints-live/20261106T214949914829Z/results.json')
saved = json.loads(BASELINE.read_text())
question = next(q for q in saved['questions'] if q['number'] == 21)['question']
target = '237UAP00611.pdf'
settings = dict(collection_id=saved['collection_id'], retrieval='narrative-sentences',
                text_view='reviewed-spacing-v1', query_policy='follow-flights-v1',
                query_hint='aviation-v1', candidate_limit=10)
original_prepare = api.prepare_query
full = 'TCAS = Traffic Alert and Collision Avoidance System; RA = resolution advisory; TA = traffic advisory'
short = 'TCAS = Traffic Alert and Collision Avoidance System'
rule = {'replace': full, 'with': short,
        'scope': 'TCAS bundled definition only; explicit RA/TA matching and other glossary entries unchanged'}
rule_hash = digest(json.dumps(rule, sort_keys=True).encode())


def reduced_prepare(query, profile):
    prepared = original_prepare(query, profile)
    changed = full in prepared['embedding_text']
    return {**prepared, 'embedding_text': prepared['embedding_text'].replace(full, short),
            'diagnostic_glossary': {'condition': 'no-bundled-ra-ta', 'rule': rule,
                                   'rule_sha256': rule_hash, 'applied': changed}}


def ordered_candidates(record):
    return sorted(record['reranking']['candidates'], key=lambda r: (-r['rerank_score'], r['retrieval_rank']))


before = state()
runs = {}
probes = {}
paths = {}
try:
    for condition in ['current', 'off', 'no-bundled-ra-ta']:
        api.prepare_query = reduced_prepare if condition == 'no-bundled-ra-ta' else original_prepare
        glossary = 'off' if condition == 'off' else 'aviation-v1'
        folder, errors = evaluate(DATASET, 5, OUT / condition, glossary=glossary,
                                  reranker='minilm-v1', **{k: v for k, v in settings.items() if k != 'collection_id'})
        assert errors == 0
        path = folder / 'results.json'
        run = json.loads(path.read_text())
        # The evaluator records the base API profile. Explicitly mark this override
        # in both the persisted run and each preparation that actually used it.
        run['diagnostic_condition'] = {'name': condition, 'rule': rule if condition == 'no-bundled-ra-ta' else None,
                                       'script_sha256': digest(Path(__file__).read_bytes())}
        path.write_text(json.dumps(run, indent=2, ensure_ascii=False) + '\n')
        runs[condition] = run
        paths[condition] = str(path)
        first = api.search(q=question, limit=50, glossary=glossary, reranker='off',
                           **{**settings, 'query_policy': 'off'})
        rank = next(i for i, r in enumerate(first['results'], 1) if r['source']['original_filename'] == target)
        q21 = next(q for q in run['questions'] if q['number'] == 21)
        ordered = ordered_candidates(q21)
        final_rank = next((i for i, r in enumerate(ordered, 1) if r['source']['original_filename'] == target), None)
        probes[condition] = {'initial_rank': rank, 'cosine': first['results'][rank-1]['score'],
                             'candidate_pool_rank_after_reranking': final_rank,
                             'returned_rank': q21['first_known_rank'], 'first_stage': first,
                             'full_reranked_pool': ordered}
        print('Q21', condition, rank, final_rank, q21['first_known_rank'], flush=True)
finally:
    api.prepare_query = original_prepare

control = runs['current']
assert control['dataset_sha256'] == saved['dataset_sha256']
assert control['corpus'] == saved['corpus']
assert control['embedding'] == saved['embedding']
for new, old in zip(control['questions'], saved['questions'], strict=True):
    assert new['number'] == old['number']
    assert [r['chunk_id'] for r in new['results']] == [r['chunk_id'] for r in old['results']]
    for a, b in zip(new['reranking']['candidates'], old['reranking']['candidates'], strict=True):
        assert a['chunk_id'] == b['chunk_id']
        assert abs(a['score'] - b['score']) < 1e-6
        assert abs(a['rerank_score'] - b['rerank_score']) < 1e-4

# Shared candidates receive the same original question and parent text in every
# condition, so glossary changes must not directly change their MiniLM scores.
shared_score_diffs = {}
control_scores = {r['chunk_id']: r['rerank_score'] for r in probes['current']['full_reranked_pool']}
for name, probe in probes.items():
    diffs = [abs(r['rerank_score'] - control_scores[r['chunk_id']])
             for r in probe['full_reranked_pool'] if r['chunk_id'] in control_scores]
    shared_score_diffs[name] = max(diffs, default=0)
    assert shared_score_diffs[name] < 1e-4

with connect() as conn:
    conn.execute('SET TRANSACTION READ ONLY')
    chunks = {r[0]: r[1:] for r in conn.execute('SELECT chunk_id,text,page_start,page_end,document_id FROM chunks')}
    assets = {r[0]: r[1] for r in conn.execute("SELECT asset_id,document_id FROM assets WHERE asset_type='original_pdf'")}
    pages = {(d, n): text for d, n, text in conn.execute('SELECT document_id,page_number,text FROM pages')}
    spans = {cid: metadata['page_spans'] for cid, metadata in conn.execute('SELECT chunk_id,metadata FROM chunks')}
    for cid, (text, start, end, doc) in chunks.items():
        assert start == end == 1
        span = spans[cid][0]
        assert text == pages[(doc, 1)][span['char_start']:span['char_end']]
    count = 0
    for run in runs.values():
        for q in run['questions']:
            assert len({r['document_id'] for r in q['results']}) == 5
            for r in q['results']:
                assert chunks[r['chunk_id']] == (r['passage'], r['page_start'], r['page_end'], r['document_id'])
                assert assets[r['source']['asset_url'].rsplit('/', 1)[1]] == r['document_id']
                count += 1

comparisons = {}
for name, run in runs.items():
    changes = []
    changed_lists = []
    changed_inputs = []
    for a, b in zip(control['questions'], run['questions'], strict=True):
        if a['query_preparation']['embedding_text'] != b['query_preparation']['embedding_text']:
            changed_inputs.append(b['number'])
        if a['known_source_ranks'] != b['known_source_ranks']:
            changes.append({'question': b['number'], 'before': a['known_source_ranks'], 'after': b['known_source_ranks']})
        if [r['chunk_id'] for r in a['results']] != [r['chunk_id'] for r in b['results']]:
            changed_lists.append(b['number'])
    comparisons[name] = {'metrics': run['metrics'], 'candidate_pool_metrics': run['candidate_pool_metrics'],
                         'changed_inputs': changed_inputs, 'known_source_rank_changes': changes,
                         'changed_top5_lists': changed_lists}

after = state()
assert before == after
result = {'settings': settings, 'question': question, 'target': target, 'reduced_rule': rule,
          'baseline': str(BASELINE), 'baseline_reproduced': True, 'run_paths': paths,
          'probes': probes, 'comparisons': comparisons,
          'q21_shared_candidate_max_rerank_score_difference': shared_score_diffs,
          'citation_checks': count, 'state_before': before, 'state_after': after,
          'protected_state_unchanged': True}
(OUT / 'results.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
print(json.dumps(comparisons, indent=2), flush=True)
print('SAVED', OUT, flush=True)
