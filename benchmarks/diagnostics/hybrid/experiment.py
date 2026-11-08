"""Frozen dense/BM25/RRF development experiment; read-only application state."""
import json
import math
import re
import runpy
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np
from pgvector.psycopg import register_vector
from tokenizers import Tokenizer

from uap_oracle.api import _score
from uap_oracle.db import connect
from uap_oracle.embeddings import embed, model, model_version
from uap_oracle.evaluate import label_ranks, metrics, validate_dataset
from uap_oracle.glossary import prepare_query
from uap_oracle.query_hints import apply_hint
from uap_oracle.query_policy import formulations, fuse_reranked, union_candidates
from uap_oracle.rerank import rerank_model, reranker_identity
from uap_oracle.sentences import sentence_spans
from uap_oracle.text_views import retrieve_spacing, spacing_view

BASE = Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
AUDIT = Path('benchmarks/results/q25-representation-audit/20261108T140726185202Z/results.json')
CASES = Path('benchmarks/results/expanded-reranker-comparison/20261108T030713681857Z/results.json')
DESIGN = Path('benchmarks/hybrid-176-design-20261108.md')
METHODS = ('dense', 'bm25', 'hybrid')


def tokens(text):
    return re.findall(r'[a-z0-9]+', text.lower())


def bm25(query, docs):
    counts = [Counter(tokens(r.get('derived_search_text', r['passage']))) for r in docs]
    n = len(docs)
    lengths = [sum(c.values()) for c in counts]
    avg = sum(lengths) / n
    terms = sorted(set(tokens(query)))
    dfs = {w: sum(w in c for c in counts) for w in terms}
    idfs = {w: math.log(1 + (n - dfs[w] + .5) / (dfs[w] + .5)) for w in terms}
    records = []
    for r, count, length in zip(docs, counts, lengths, strict=True):
        contributions = {w: idfs[w] * count[w] * 2.5 / (count[w] + 1.5 * (.25 + .75 * length / avg))
                         for w in terms if count[w]}
        score = sum(contributions.values())
        if score > 0:
            records.append({**r, 'score': score, 'bm25_score': score,
                            'match': {'representation': 'narrative', 'text': r['passage']},
                            'bm25_term_contributions': contributions})
    records.sort(key=lambda r: (-r['score'], r['source']['original_filename'], r['document_id']))
    return records, {'terms': terms, 'document_frequency': dfs, 'idf': idfs,
                     'average_document_length': avg, 'document_count': n}


def rrf(lists, limit=None):
    docs = {}
    for branch, ranked in enumerate(lists):
        for rank, r in enumerate(ranked, 1):
            doc = docs.setdefault(r['document_id'], {**r, 'score': 0.,
                                                     'branch_ranks': {}, 'branch_scores': {}})
            doc['score'] += 1 / (60 + rank)
            doc['branch_ranks'][str(branch)] = rank
            doc['branch_scores'][str(branch)] = r['score']
    ordered = sorted(docs.values(), key=lambda r: (-r['score'], r['source']['original_filename'], r['document_id']))
    return ordered if limit is None else ordered[:limit]


def record(q, results, pool):
    ranks = label_ranks(q['known_supporting_sources'], results)
    return {'number': q['number'], 'question': q['question'], 'status': 'ok', 'results': results,
            'known_source_ranks': ranks, 'first_known_rank': min((s['rank'] for s in ranks if s['rank']), default=None),
            'candidate_known_source_ranks': label_ranks(q['known_supporting_sources'], pool),
            'candidate_count': len(pool)}


def main():
    helpers = runpy.run_path('benchmarks/diagnostics/q2/expanded_representation_probe.py')
    before = helpers['state']()
    assert before == json.loads(AUDIT.read_text())['state_after']
    saved = json.loads(BASE.read_text())
    dataset = json.loads(Path('benchmarks/faa_questions.json').read_text())
    validate_dataset(dataset)
    assert helpers['digest'](Path('benchmarks/faa_questions.json').read_bytes()) == saved['dataset_sha256']
    version = model_version()
    assert version == saved['embedding']['version']
    docs, verified = [], []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        vector = next(model().query_embed(dataset['questions'][0]['question']))
        full = retrieve_spacing(conn, vector, version, dataset['collection_id'], 'narrative-sentences', 176)
        assert len(full) == len({r['document_id'] for r in full}) == 176
        for r in full:
            text, metadata, uri, sha = conn.execute(
                'SELECT c.text,c.metadata,a.storage_uri,a.sha256 FROM chunks c JOIN assets a USING(document_id) '
                "WHERE c.chunk_id=%s AND a.asset_type='original_pdf'", (r['chunk_id'],)).fetchone()
            pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (r['document_id'],)))
            assert r['passage'] == text == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']]
                                                    for s in metadata['page_spans'])
            assert all(r['page_start'] <= s['page_number'] <= r['page_end'] for s in metadata['page_spans'])
            assert sha == r['source']['sha256'] == helpers['digest'](Path(uri).read_bytes())
            docs.append(r)
            verified.append({'chunk_id': r['chunk_id'], 'filename': r['source']['original_filename'], 'sha256': sha})
    docs.sort(key=lambda r: r['source']['original_filename'])
    dense_cache = {}

    def prepare(query):
        return apply_hint(query, prepare_query(query, 'aviation-v1'), 'aviation-v1')

    def branches(query, replacement=None):
        prep = prepare(query)
        if query not in dense_cache:
            vector = next(model().query_embed(prep['embedding_text']))
            with connect() as conn:
                conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                register_vector(conn)
                ranked = retrieve_spacing(conn, vector, version, dataset['collection_id'], 'narrative-sentences', 176)
            dense_cache[query] = (vector, ranked)
        vector, dense = dense_cache[query]
        active_docs = docs
        if replacement:
            removed, synthetic, vectors, spans = replacement
            similarities = [float(np.dot(helpers['unit'](vector), helpers['unit'](v))) for v in vectors]
            index = max(range(len(similarities)), key=lambda i: similarities[i])
            candidate = {**synthetic, 'score': similarities[index],
                         'match': {'representation': 'narrative' if index == 0 else 'sentence',
                                   'text': spans[index]}}
            dense = [r for r in dense if r['document_id'] != removed] + [candidate]
            dense.sort(key=lambda r: (-r['score'], r['source']['original_filename'], r['document_id']))
            active_docs = [r for r in docs if r['document_id'] != removed] + [synthetic]
            assert len(active_docs) == len(dense) == 176
        lexical, stats = bm25(prep['embedding_text'], active_docs)
        hybrid = rrf([dense[:50], lexical[:50]])
        return {'dense': dense, 'bm25': lexical, 'hybrid': hybrid}, prep, stats

    encoder = rerank_model()
    _score(dataset['questions'][0]['question'], full[:10], 5)  # unmeasured inference warmup
    tokenizer = Tokenizer.from_str(encoder.model.tokenizer.to_str())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    original_tokenize = encoder.model.tokenize
    captures = []

    def score(query, pool):
        captured = []

        def capture(pairs, **kwargs):
            encodings = original_tokenize(pairs, **kwargs)
            for (q, p), e in zip(pairs, encodings, strict=True):
                captured.append({'query': q, 'passage_sha256': helpers['digest'](p.encode()),
                                 'active_ids': [t for t, m in zip(e.ids, e.attention_mask, strict=True) if m],
                                 'overflow': len(e.overflowing), 'passage': p})
            return encodings

        with patch.object(encoder.model, 'tokenize', side_effect=capture):
            ranked, meta = _score(query, pool, len(pool))
        assert len(captured) == len(pool)
        for inp, r in zip(captured, pool, strict=True):
            expected = tokenizer.encode(query, r.get('derived_search_text', r['passage'])).ids
            assert inp['query'] == query and expected == inp.pop('active_ids') and inp['overflow'] == 0
            inp['tokens'] = len(expected)
        captures.extend(captured)
        return ranked, meta

    runs = {f'{method}_{stage}': [] for method in METHODS for stage in ('pre', 'post')}
    details, stage_times = [], {m: [] for m in METHODS}
    for q, baseline in zip(dataset['questions'], saved['questions'], strict=True):
        assert q['number'] == baseline['number']
        forms = formulations(q['question'], 'follow-flights-v1')
        by_method = {m: [] for m in METHODS}
        prepared, stats = [], []
        started = perf_counter()
        for query in forms:
            choices, prep, lexical_stats = branches(query)
            for m in METHODS:
                by_method[m].append(choices[m])
            prepared.append(prep)
            stats.append(lexical_stats)
        first_stage_ms = (perf_counter() - started) * 1000
        condition_details = {}
        for method, lists in by_method.items():
            pre = lists[0] if len(lists) == 1 else rrf(lists)
            pool = union_candidates([r[:10] for r in lists])
            ranks_and_meta = [score(query, pool) for query in forms]
            post = ranks_and_meta[0][0] if len(forms) == 1 else fuse_reranked([x[0] for x in ranks_and_meta], len(pool))
            pre_record, post_record = record(q, pre[:5], pool), record(q, post[:5], pool)
            runs[f'{method}_pre'].append(pre_record)
            runs[f'{method}_post'].append(post_record)
            stage_times[method].append(sum(meta['elapsed_ms'] for _, meta in ranks_and_meta))
            if method == 'dense':
                assert [r['chunk_id'] for r in post[:5]] == [r['chunk_id'] for r in baseline['results']]
                key = 'fusion_score' if len(forms) > 1 else 'rerank_score'
                assert max(abs(a[key] - b[key]) for a, b in zip(post[:5], baseline['results'])) < 1e-4
                assert prepared[0] == baseline['query_preparation']
            condition_details[method] = {'first_stage_rankings': lists, 'pre_formulation_fusion': pre,
                                         'candidate_pool': pool, 'reranked_pool': post,
                                         'reranking_passes': [m for _, m in ranks_and_meta]}
        details.append({'number': q['number'], 'formulations': forms, 'query_preparations': prepared,
                        'bm25_statistics': stats, 'all_branch_scoring_ms': first_stage_ms,
                        'conditions': condition_details})
        print('Completed benchmark Q', q['number'], flush=True)
    summaries = {}
    for name, records in runs.items():
        summaries[name] = {'metrics': metrics(records, 5),
                           'candidate_hit_count': sum(any(r['rank'] is not None for r in q['candidate_known_source_ranks']) for q in records),
                           'changes_vs_dense_post': [{'number': a['number'], 'before': a['first_known_rank'], 'after': b['first_known_rank']}
                                                     for a, b in zip(runs['dense_post'], records) if a['first_known_rank'] != b['first_known_rank']]}
    # Full-corpus challenge runs, never included in benchmark scores.
    challenge_data = json.loads(CASES.read_text())
    screen = []
    selected = [c for c in challenge_data['cases'] if c['synthetic'] or
                c['id'] in ('q21_original', 'q21_concise_forward', 'q21_literal_reverse', 'q21_concise_reverse')]
    for case in selected:
        replacement = None
        target = case['target_id']
        if case['synthetic']:
            if case['group'] == 'q20':
                item = next(r for r in case['pool'] if r['document_id'] == target or r['chunk_id'] == target)
                removed = next(r['document_id'] for r in docs if r['source']['original_filename'] == '237UAP00605.pdf')
            else:
                item = next(r for r in case['pool'] if r['document_id'] == target)
                removed = target
            target = 'synthetic-' + case['id']
            synthetic = {'chunk_id': target, 'document_id': target, 'passage': item['passage'],
                         'synthetic': True, 'page_start': None, 'page_end': None,
                         'source': {'system': 'SYNTHETIC', 'original_filename': target}}
            spans = [item['passage']] + [item['passage'][a:b] for a, b in sentence_spans(item['passage'])]
            replacement = (removed, synthetic, embed(spans), spans)
        choices, prep, _ = branches(case['query'], replacement)
        conditions = {}
        for method, ranked in choices.items():
            post, meta = score(case['query'], ranked[:10])
            conditions[method] = {'pre_target_rank': next((i for i, r in enumerate(ranked, 1) if r['document_id'] == target), None),
                                  'post_target_rank': next((i for i, r in enumerate(post, 1) if r['document_id'] == target), None),
                                  'first_stage_top10': ranked[:10], 'reranked_top10': post,
                                  'reranking_metadata': meta}
        positive = case['id'] in ('q14_synthetic_template_fight_paraphrase', 'q14_synthetic_plain_positive',
                                   'q21_original', 'q21_concise_forward')
        screen.append({'id': case['id'], 'synthetic': case['synthetic'], 'expected_target_support': positive,
                       'query': case['query'], 'query_preparation': prep, 'conditions': conditions})
        print('Completed screen', case['id'], flush=True)
    after = helpers['state']()
    assert before == after
    result = {'diagnostic_only': True, 'design': str(DESIGN), 'design_sha256': helpers['digest'](DESIGN.read_bytes()),
              'baseline': str(BASE), 'baseline_sha256': helpers['digest'](BASE.read_bytes()),
              'challenge_artifact': str(CASES), 'challenge_sha256': helpers['digest'](CASES.read_bytes()),
              'dataset_sha256': saved['dataset_sha256'], 'embedding_version': version,
              'reranker': reranker_identity('minilm-v1'), 'summaries': summaries, 'runs': runs,
              'details': details, 'relationship_screen': screen, 'verified_sources': verified,
              'runtime_token_checks': {'pair_count': len(captures), 'max_tokens': max(i['tokens'] for i in captures),
                                       'all_ids_equal_untruncated': True, 'inputs': captures},
              'reranking_stage_ms': stage_times,
              'timing_policy': 'Single warm sequential instrumented calls; stage timing only; not full API or comparable end-to-end timing',
              'protected_state_unchanged': True, 'state_before': before, 'state_after': after}
    out = Path('benchmarks/results/hybrid-176') / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print('SAVED', out, flush=True)
    print(json.dumps(summaries, indent=2))


if __name__ == '__main__':
    main()
