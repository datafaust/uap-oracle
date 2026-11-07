"""Run assistant-reviewed real-source and separate synthetic sensor diagnostics."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from sensor_evidence import FIELDS, RULES, VERSION, assess, extract
from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.rerank import rerank_results


def sha(data):
    return hashlib.sha256(data).hexdigest()


def state():
    with connect() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables = {t: sha(json.dumps(c.execute(f'SELECT row_to_json(t)::text FROM {t} t ORDER BY row_to_json(t)::text').fetchall()).encode())
                  for t in ['collections', 'documents', 'pages', 'chunks', 'chunk_embeddings', 'sentence_embeddings', 'assets', 'processing_runs', 'processing_events']}
        assets = c.execute("SELECT storage_uri,sha256 FROM assets WHERE asset_type='original_pdf' ORDER BY asset_id").fetchall()
    files = [*Path('src').rglob('*.py'), *Path('migrations').glob('*.sql'), Path('benchmarks/faa_questions.json'),
             Path('README.md'), Path('docs/decisions.md'), Path('pyproject.toml'), Path('uv.lock')]
    asset_hashes = [{'path': p, 'expected': h, 'actual': sha(Path(p).read_bytes())} for p, h in assets]
    assert all(a['expected'] == a['actual'] for a in asset_hashes)
    return {'tables': tables, 'files': {str(p): sha(p.read_bytes()) for p in files}, 'assets': asset_hashes}


def expand(states):
    return {field: states.get(field, 'not_stated') for field in FIELDS}


def measure(rows):
    mismatches = [{'id': r['id'], 'expected': r['expected'], 'actual': r['extraction']['states']}
                  for r in rows if r['expected'] != r['extraction']['states']]
    return {'cases': len(rows), 'exact_state_matches': len(rows) - len(mismatches),
            'correct_fields': sum(r['expected'][f] == r['extraction']['states'][f] for r in rows for f in FIELDS),
            'field_count': len(rows) * len(FIELDS), 'mismatches': mismatches}


ROOT = Path('benchmarks/diagnostics/q21')
OUT = Path('benchmarks/results') / ('q21-sensor-evidence-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
labels_bytes = (ROOT / 'sensor_evidence_labels.json').read_bytes()
labels = json.loads(labels_bytes)
before = state()
with connect() as c:
    c.execute('SET TRANSACTION READ ONLY')
    rows = c.execute('SELECT d.original_filename,c.chunk_id,c.text,c.metadata,c.page_start,c.page_end,p.text,a.asset_id,a.storage_uri '
                     'FROM chunks c JOIN documents d USING(document_id) JOIN pages p USING(document_id) '
                     "JOIN assets a USING(document_id) WHERE d.collection_id='nara-493468575' AND p.page_number=1 AND a.asset_type='original_pdf' ORDER BY d.original_filename").fetchall()
corpus = {}
for fn, cid, text, metadata, start, end, page, aid, asset in rows:
    assert start == end == 1
    span = metadata['page_spans'][0]
    assert text == page[span['char_start']:span['char_end']]
    extraction = extract(text)
    for evidence in extraction['evidence'].values():
        for hit in evidence:
            a, b = hit['chunk_char_start'], hit['chunk_char_end']
            assert text[a:b] == hit['text']
            hit['page_number'] = 1
            hit['page_char_start'], hit['page_char_end'] = span['char_start'] + a, span['char_start'] + b
            assert page[hit['page_char_start']:hit['page_char_end']] == hit['text']
    corpus[fn] = {'id': fn, 'chunk_id': cid, 'text': text, 'extraction': extraction,
                  'page_start': start, 'page_end': end, 'asset_path': asset, 'asset_url': '/api/assets/' + aid}
assert len(corpus) == len(rows) == 57
real = [{**corpus[fn], 'expected': expand(gold)} for fn, gold in labels['real_reports'].items()]
fixtures = [{'id': f['id'], 'text': f['text'], 'expected': expand(f['expected']), 'extraction': extract(f['text']),
             'forward_outcome_override': f.get('forward_outcome')} for f in labels['fixtures']]

forward = next(q['question'] for q in json.loads(Path('benchmarks/faa_questions.json').read_text())['questions'] if q['number'] == 21)
settings = dict(collection_id='nara-493468575', glossary='aviation-v1', retrieval='narrative-sentences', reranker='minilm-v1',
                candidate_limit=10, query_policy='follow-flights-v1', text_view='reviewed-spacing-v1', query_hint='aviation-v1')
control = search(q=forward, limit=10, **settings)
pool = sorted(control['results'], key=lambda r: r['retrieval_rank'])
saved_path = Path('benchmarks/results/aviation-hints-live/20261106T214949914829Z/results.json')
saved = next(q for q in json.loads(saved_path.read_text())['questions'] if q['number'] == 21)
assert [r['chunk_id'] for r in pool] == [r['chunk_id'] for r in saved['reranking']['candidates']]
for r, old in zip(pool, saved['reranking']['candidates'], strict=True):
    assert abs(r['rerank_score'] - old['rerank_score']) < 1e-4
    assert r['passage'] == corpus[r['source']['original_filename']]['text']

intents = {
    'forward': {'query': forward, 'requirements': {'atc_observation': 'observed', 'tcas_observation': 'not_observed'}},
    'literal_reverse': {'query': 'Are there reports where the aircraft’s collision-avoidance system detected a UAP, but air traffic control radar did not?',
                        'requirements': {'atc_observation': 'not_observed', 'tcas_observation': 'observed'}},
    'both_positive': {'query': 'Are there reports where a UAP was observed on both ATC radar and TCAS?',
                      'requirements': {'atc_observation': 'observed', 'tcas_observation': 'observed'}},
    'both_negative': {'query': 'Are there reports where a UAP was not observed on ATC radar and was not observed on TCAS?',
                      'requirements': {'atc_observation': 'not_observed', 'tcas_observation': 'not_observed'}},
    'alert_reverse': {'query': 'Are there reports where aircraft received collision-avoidance alerts, but air traffic control radar did not detect the reported traffic?',
                      'requirements': {'atc_observation': 'not_observed', 'tcas_alert': 'reported'}},
}
comparisons = {}
for intent, spec in intents.items():
    ranked, metadata = rerank_results(spec['query'], pool, 10)
    assessments = [{
        'filename': r['source']['original_filename'], 'chunk_id': r['chunk_id'], 'page': 1,
        'baseline_rank': rank, 'rerank_score': r['rerank_score'],
        **assess(corpus[r['source']['original_filename']]['extraction'], spec['requirements'])
    } for rank, r in enumerate(ranked, 1)]
    # Support-only diagnostic: do not fill empty slots with unknown/contradictory reports.
    supported = [r for r in assessments if r['outcome'] == 'supports']
    comparisons[intent] = {'query': spec['query'], 'requirements': spec['requirements'], 'all_assessments': assessments,
                           'supported_results': supported, 'baseline_top5_outcomes': [r['outcome'] for r in assessments[:5]],
                           'scoring_metadata': metadata}

outcome_errors = []
for group, cases in [('real', real), ('fixture', fixtures)]:
    for row in cases:
        for intent, spec in intents.items():
            expected = assess({'states': row['expected']}, spec['requirements'])['outcome']
            if intent == 'forward' and row.get('forward_outcome_override'):
                expected = row['forward_outcome_override']
            actual = assess(row['extraction'], spec['requirements'])['outcome']
            if expected != actual:
                outcome_errors.append({'group': group, 'id': row['id'], 'intent': intent, 'expected': expected, 'actual': actual})
after = state()
assert before == after
result = {'labels_sha256': sha(labels_bytes), 'labels': labels, 'rule_version': VERSION, 'rules': RULES,
          'script_sha256': sha(Path(__file__).read_bytes()), 'rule_file_sha256': sha((ROOT / 'sensor_evidence.py').read_bytes()),
          'settings': settings, 'baseline': str(saved_path), 'baseline_reproduced': True,
          'real_metrics': measure(real), 'fixture_metrics': measure(fixtures), 'outcome_errors': outcome_errors,
          'real_reviews': real, 'fixtures': fixtures, 'full_corpus_extractions': corpus,
          'fixed_pool': pool, 'comparisons': comparisons, 'state_before': before, 'state_after': after,
          'protected_state_unchanged': True,
          'scope': 'Diagnostic structured requirements entered explicitly; no automatic query parsing; assistant-reviewed labels, not human-reviewed holdout; fixtures never counted as corpus sources.'}
(OUT / 'results.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
print(json.dumps({k: result[k] for k in ['real_metrics', 'fixture_metrics', 'outcome_errors']}, indent=2))
for intent, record in comparisons.items():
    print(intent, 'baseline top5', record['baseline_top5_outcomes'], 'supported', [r['filename'] for r in record['supported_results']])
print('SAVED', OUT)
