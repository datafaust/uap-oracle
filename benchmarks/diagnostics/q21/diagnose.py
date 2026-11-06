"""Read-only adjacent-pair diagnosis. Run from the repository root with uv run python."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pgvector.psycopg import register_vector
from tokenizers import Tokenizer

from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.evaluate import corpus_snapshot, label_ranks, metrics, validate_dataset
from uap_oracle.extract import extract_pages
from uap_oracle.glossary import prepare_query
from uap_oracle.sentences import SENTENCE_VERSION, sentence_spans
from uap_oracle.settings import MODEL_NAME, MODEL_DIM

ROOT = Path.cwd()
OUT = ROOT / 'benchmarks/results' / ('q21-pairs-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
OUT.mkdir(parents=True)
raw_dataset = (ROOT / 'benchmarks/faa_questions.json').read_bytes()
dataset = json.loads(raw_dataset)
COL = dataset['collection_id']
questions = dataset['questions']
qi = next(i for i, q in enumerate(questions) if q['number'] == 21)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def state():
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        tables = {}
        for name in ['collections', 'documents', 'pages', 'chunks', 'chunk_embeddings',
                     'sentence_embeddings', 'assets', 'processing_runs', 'processing_events']:
            rows = conn.execute(f'SELECT row_to_json(t)::text FROM {name} t ORDER BY row_to_json(t)::text').fetchall()
            tables[name] = sha(json.dumps(rows).encode())
        assets = conn.execute("SELECT a.storage_uri,a.sha256 FROM assets a JOIN documents d USING(document_id) "
                              "WHERE d.collection_id=%s AND a.asset_type='original_pdf' ORDER BY a.asset_id", (COL,)).fetchall()
    paths = sorted((ROOT / 'src').rglob('*.py')) + sorted((ROOT / 'migrations').glob('*.sql'))
    paths += [ROOT / 'benchmarks/faa_questions.json']
    return {'tables': tables, 'protected_files': {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths},
            'assets': [{'path': p, 'expected_sha256': h, 'actual_sha256': sha(Path(p).read_bytes())} for p, h in assets]}


before = state()
validate_dataset(dataset)
snapshot = corpus_snapshot(COL)
version = model_version()
with connect() as conn:
    conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
    register_vector(conn)
    rows = conn.execute(
        'SELECT d.original_filename,d.document_id,c.chunk_id,c.text,c.metadata,c.page_start,c.page_end,'
        'e.embedding FROM documents d JOIN chunks c USING(document_id) JOIN chunk_embeddings e USING(chunk_id) '
        'WHERE d.collection_id=%s AND e.embedding_model=%s AND e.embedding_version=%s '
        'ORDER BY d.original_filename,c.chunk_index', (COL, MODEL_NAME, version)).fetchall()
    chunks = [dict(zip(['filename', 'document_id', 'chunk_id', 'text', 'metadata', 'page_start', 'page_end'], r[:-1])) for r in rows]
    narrative_raw = np.array([r[-1].to_numpy() for r in rows])
    sentences_raw = conn.execute(
        'SELECT s.chunk_id,s.sentence_id,s.text,s.chunk_char_start,s.chunk_char_end,s.page_spans,s.embedding '
        'FROM sentence_embeddings s JOIN chunks c USING(chunk_id) JOIN documents d USING(document_id) '
        'WHERE d.collection_id=%s AND s.embedding_model=%s AND s.embedding_version=%s '
        'AND s.representation_version=%s ORDER BY d.original_filename,c.chunk_index,s.sentence_index',
        (COL, MODEL_NAME, version, SENTENCE_VERSION)).fetchall()
    pages = {(d, n): text for d, n, text in conn.execute(
        'SELECT p.document_id,p.page_number,p.text FROM pages p JOIN documents d USING(document_id) '
        'WHERE d.collection_id=%s', (COL,))}
    target_asset = conn.execute(
        "SELECT a.storage_uri,a.sha256 FROM assets a JOIN documents d USING(document_id) "
        "WHERE d.collection_id=%s AND d.original_filename='237UAP00611.pdf' AND a.asset_type='original_pdf'", (COL,)).fetchone()
# This is a measured small-corpus experiment, not a general-purpose reindexer.
assert len({c['document_id'] for c in chunks}) == len(chunks) == snapshot['document_count']
assert all(c['page_start'] == c['page_end'] == 1 for c in chunks)
filenames = [c['filename'] for c in chunks]
chunk_index = {c['chunk_id']: i for i, c in enumerate(chunks)}
ti = filenames.index('237UAP00611.pdf')
target = chunks[ti]
m = model()
preparations = [prepare_query(q['question'], 'aviation-v1') for q in questions]


def normalize(a):
    return a / np.linalg.norm(a, axis=1, keepdims=True)


def embed(texts):
    return normalize(np.array(list(m.embed(texts))))


Q = normalize(np.array([next(m.query_embed(p['embedding_text'])) for p in preparations]))
narrative_scores = Q @ normalize(narrative_raw).T
sentence_vectors = np.array([r[-1].to_numpy() for r in sentences_raw])
sentence_items = [{'owner': chunk_index[r[0]], 'sentence_id': r[1], 'text': r[2],
                   'chunk_start': r[3], 'chunk_end': r[4], 'page_spans': r[5]} for r in sentences_raw]
sentence_scores = Q @ normalize(sentence_vectors).T


def document_max(scores, items):
    owners = np.array([x['owner'] for x in items])
    return np.stack([scores[:, owners == i].max(axis=1) if np.any(owners == i)
                     else np.full(len(questions), -np.inf) for i in range(len(chunks))], axis=1)


current_scores = np.maximum(narrative_scores, document_max(sentence_scores, sentence_items))


def order(scores):
    return sorted(range(len(chunks)), key=lambda i: (-float(scores[i]), filenames[i], chunks[i]['document_id']))


def target_result(scores):
    ranked = order(scores)
    return {'rank': ranked.index(ti) + 1, 'score': float(scores[ti]),
            'top5': [{'filename': filenames[i], 'score': float(scores[i])} for i in ranked[:5]]}


api = {mode: search(q=questions[qi]['question'], limit=50, collection_id=COL,
                    glossary='aviation-v1', retrieval=mode) for mode in ['narrative', 'narrative-sentences']}
checks = {'snapshot': snapshot, 'model': MODEL_NAME, 'dimension': MODEL_DIM, 'model_version': version,
          'sentence_version': SENTENCE_VERSION, 'query_preparation': preparations[qi]}
for mode, scores in [('narrative', narrative_scores), ('narrative-sentences', current_scores)]:
    checks[mode + '_api_top50_equal'] = ([r['source']['original_filename'] for r in api[mode]['results']]
                                         == [filenames[i] for i in order(scores[qi])[:50]])
    checks[mode + '_max_score_difference'] = max(abs(float(scores[qi, filenames.index(r['source']['original_filename'])]) - r['score']) for r in api[mode]['results'])
assert all(checks[mode + '_api_top50_equal'] for mode in api)
checks['fresh_target_narrative_max_difference'] = float(np.max(abs(np.array(list(m.embed([target['text']])))[0] - narrative_raw[ti])))
target_sentences = [i for i, x in enumerate(sentence_items) if x['owner'] == ti]
fresh_sentences = np.array(list(m.embed([sentence_items[i]['text'] for i in target_sentences])))
checks['fresh_target_sentences_max_difference'] = float(np.max(abs(fresh_sentences - sentence_vectors[target_sentences])))
checks['fresh_extraction_matches'] = extract_pages(Path(target_asset[0]).read_bytes())[0]['text'] == pages[(target['document_id'], 1)]
tok = Tokenizer.from_str(m.model.tokenizer.to_str())
tok.no_truncation()
checks['tokenizer_limit'] = m.model.tokenizer.truncation
checks['token_counts'] = {'prepared_query': len(tok.encode(preparations[qi]['embedding_text']).ids),
                          'target_narrative': len(tok.encode(target['text']).ids)}

# Adjacent pairs are exact slices, preserving the whitespace between sentences.
pairs = []
for owner, chunk in enumerate(chunks):
    spans = list(sentence_spans(chunk['text']))
    for (start, _), (_, end) in zip(spans, spans[1:]):
        base = chunk['metadata']['page_spans'][0]
        page_spans = [{'page_number': 1, 'char_start': base['char_start'] + start,
                       'char_end': base['char_start'] + end}]
        item = {'owner': owner, 'chunk_id': chunk['chunk_id'], 'filename': chunk['filename'],
                'chunk_start': start, 'chunk_end': end, 'page_spans': page_spans,
                'text': chunk['text'][start:end]}
        assert item['text'] == pages[(chunk['document_id'], 1)][page_spans[0]['char_start']:page_spans[0]['char_end']]
        pairs.append(item)
assert pairs
pair_vectors = embed([x['text'] for x in pairs])
pair_scores = Q @ pair_vectors.T
pair_doc_scores = document_max(pair_scores, pairs)
evidence_pair_index = next(i for i, x in enumerate(pairs) if x['owner'] == ti
                          and x['text'].startswith('UAP NOT OBSERVED ON TCAS.')
                          and 'HOWEVER, UAP WAS OBSERVED ON ATC FACILITY RADAR.' in x['text'])
evidence_pair = pairs[evidence_pair_index]
checks['token_counts']['evidence_pair'] = len(tok.encode(evidence_pair['text']).ids)
checks['token_counts']['longest_pair'] = max(len(tok.encode(x['text']).ids) for x in pairs)

probe_scores = current_scores[qi].copy()
probe_scores[ti] = max(float(probe_scores[ti]), float(pair_scores[qi, evidence_pair_index]))
probes = {'two_sentence_evidence': {**evidence_pair, **target_result(probe_scores),
                                   'pair_cosine': float(pair_scores[qi, evidence_pair_index])},
          'target_individual_sentences': [{**sentence_items[i], 'score': float(sentence_scores[qi, i])} for i in target_sentences]}
matrices = {'narrative': narrative_scores, 'narrative_sentences': current_scores}
# Run the general rule only if the isolated pair raises target score.
if probe_scores[ti] > current_scores[qi, ti]:
    matrices.update({'pairs_only': pair_doc_scores,
                     'narrative_pairs': np.maximum(narrative_scores, pair_doc_scores),
                     'narrative_sentences_pairs': np.maximum(current_scores, pair_doc_scores)})


def evaluate(scores):
    records = []
    for q, values in zip(questions, scores):
        result = [{'rank': rank, 'score': float(values[i]), 'passage': chunks[i]['text'],
                   'chunk_id': chunks[i]['chunk_id'], 'document_id': chunks[i]['document_id'],
                   'page_start': chunks[i]['page_start'], 'page_end': chunks[i]['page_end'],
                   'source': {'original_filename': filenames[i]}} for rank, i in enumerate(order(values)[:5], 1)]
        ranks = label_ranks(q['known_supporting_sources'], result)
        records.append({'number': q['number'], 'question': q['question'], 'status': 'ok',
                        'results': result, 'known_source_ranks': ranks,
                        'first_known_rank': min((r['rank'] for r in ranks if r['rank']), default=None)})
    return {'metrics': metrics(records, 5), 'questions': records, 'q21': target_result(scores[qi]),
            'candidate_known_source_hits': {str(k): sum(any(filenames[i] in {s['filename'] for s in q['known_supporting_sources']}
                                                        for i in order(v)[:k]) for q, v in zip(questions, scores)) for k in [10, 20]}}


runs = {name: evaluate(values) for name, values in matrices.items()}
for name, run in runs.items():
    run['changes_vs_current'] = [{'number': a['number'], 'before': a['first_known_rank'], 'after': b['first_known_rank']}
                                 for a, b in zip(runs['narrative_sentences']['questions'], run['questions'])
                                 if a['first_known_rank'] != b['first_known_rank']]
    if name not in ['narrative', 'narrative_sentences']:
        run['q21_target_pairs'] = [{**x, 'score': float(pair_scores[qi, j])} for j, x in enumerate(pairs) if x['owner'] == ti]
        run['winning_pairs_top5'] = []
        for i in order(matrices[name][qi])[:5]:
            js = [j for j, x in enumerate(pairs) if x['owner'] == i]
            if js:
                j = max(js, key=lambda j: float(pair_scores[qi, j]))
                run['winning_pairs_top5'].append({**pairs[j], 'pair_score': float(pair_scores[qi, j]),
                                                 'document_score': float(matrices[name][qi, i]),
                                                 'pair_wins': bool(abs(pair_scores[qi, j] - matrices[name][qi, i]) < 1e-6)})
for mode, folder in [('narrative', 'sentence-control'), ('narrative_sentences', 'sentence-enabled')]:
    saved = json.loads(sorted((ROOT / 'benchmarks/results' / folder).glob('*/results.json'))[-1].read_text())
    checks[mode + '_all26_match_saved'] = all([x['source']['original_filename'] for x in a['results']] ==
                                              [x['source']['original_filename'] for x in b['results']]
                                              for a, b in zip(runs[mode]['questions'], saved['questions']))
    assert checks[mode + '_all26_match_saved']
after = state()
checks['state_before'] = before
checks['state_after'] = after
checks['protected_state_unchanged'] = before == after
checks['benchmark_unchanged'] = raw_dataset == (ROOT / 'benchmarks/faa_questions.json').read_bytes()
assert checks['protected_state_unchanged'] and checks['benchmark_unchanged']
result = {'dataset_id': dataset['dataset_id'], 'dataset_sha256': sha(raw_dataset), 'checks': checks,
          'api_q21': api, 'probes': probes, 'runs': runs, 'pairs': pairs, 'chunks': chunks,
          'query_preparations': preparations, 'execution': 'exact cosine in memory; unique document maximum; glossary fixed aviation-v1',
          'script_sha256': sha(Path(__file__).read_bytes()),
          'git_status': subprocess.run(['git', 'status', '--short'], capture_output=True, text=True, check=True).stdout}
(OUT / 'results.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
print(json.dumps({'output': str(OUT), 'probes': probes, 'checks': {k:v for k,v in checks.items() if k not in ['snapshot','state_before','state_after']},
                  'runs': {k:{'metrics':v['metrics'],'q21':v['q21'],'changes':v['changes_vs_current']} for k,v in runs.items()}}, indent=2))
