"""Frozen embedding-only role/negation screen; synthetic text has no citations."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import numpy as np
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import embed, embed_queries, model, model_version
from uap_oracle.text_views import retrieve_spacing
from uap_oracle.token_budget import embedding_tokenizer

ROOT = Path(__file__).resolve().parents[3]
AUDIT = ROOT / 'benchmarks/results/q5-representation-audit/20261108T232520639917Z/results.json'
CASES = Path(__file__).with_name('semantic_role_cases.json')


def cosine(a, b):
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def main():
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    before = helpers['protected_state']()
    frozen = [Path(__file__).resolve(), CASES, AUDIT, ROOT / 'benchmarks/q5-semantic-role-design-20261108.md',
              ROOT / 'benchmarks/faa_questions_v7.json']
    hashes = {str(p): helpers['sha'](p.read_bytes()) for p in frozen}
    audit, cases = json.loads(AUDIT.read_text()), json.loads(CASES.read_text())
    baseline = json.loads(Path(audit['baseline']).read_text())
    question = next(q for q in baseline['questions'] if q['number'] == 5)
    assert model_version() == baseline['embedding']['version']
    assert question['query_preparation']['embedding_text'] == question['question']
    synthetic = [{'synthetic_id': f"synthetic:q5:{family['id']}:{kind}", 'family': family['id'],
                  'classification': kind, 'text': family[kind], 'is_synthetic': True,
                  'source_citation': None} for family in cases['families'] for kind in ('positive', 'observer_only', 'negated')]
    anchors = [audit['summaries']['narrative']['selected_representation'],
               audit['summaries']['sentence']['selected_representation']] + [audit['rankings']['combined'][i] for i in range(4)]
    assert len(anchors) == 6
    captured = []; tokenizer = embedding_tokenizer(); runtime = model().model
    original_tokenize = runtime.tokenize
    def capture(texts, **kwargs):
        actual = original_tokenize(texts, **kwargs)
        for text, encoding, full in zip(texts, actual, tokenizer.encode_batch(texts), strict=True):
            active = [i for i, mask in zip(encoding.ids, encoding.attention_mask, strict=True) if mask]
            assert active == full.ids
            captured.append({'input_sha256': helpers['sha'](text.encode()), 'tokens': len(active),
                             'active_token_ids': active, 'matches_untruncated': True})
        return actual
    with patch.object(runtime, 'tokenize', capture):
        query = embed_queries([question['question']])[0]
        with connect() as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'); register_vector(conn)
            full = retrieve_spacing(conn, query, model_version(), baseline['collection_id'], 'narrative-sentences', 575)
        assert [r['source']['original_filename'] for r in full] == [r['filename'] for r in audit['rankings']['combined']]
        assert max(abs(a['score']-b['score']) for a,b in zip(full,audit['rankings']['combined'],strict=True)) < 1e-6
        assert [r['chunk_id'] for r in full[:10]] == [r['chunk_id'] for r in question['reranking']['candidates']]
        assert max(abs(a['score']-b['score']) for a,b in zip(full[:10],question['reranking']['candidates'],strict=True)) < 1e-6
        vectors = embed([a['text'] for a in anchors] + [s['text'] for s in synthetic])
    source_controls = []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for anchor, vector in zip(anchors, vectors[:6], strict=True):
            text, metadata, did, uri, digest = conn.execute('SELECT c.text,c.metadata,c.document_id,a.storage_uri,a.sha256 '
                "FROM chunks c JOIN assets a USING(document_id) WHERE c.chunk_id=%s AND a.asset_type='original_pdf'",
                (anchor['chunk_id'],)).fetchone()
            assert anchor['text'] in text
            pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (did,)))
            assert text == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in metadata['page_spans'])
            assert helpers['sha'](Path(uri).read_bytes()) == digest
            score = cosine(query, vector)
            assert abs(score-anchor['score']) < 1e-5
            source_controls.append({**anchor, 'reembedded_score': score, 'absolute_score_difference': abs(score-anchor['score'])})
    for item, vector in zip(synthetic, vectors[6:], strict=True):
        item['cosine'] = cosine(query, vector)
        item['hypothetical_insertion_rank_among_575_real_documents'] = 1 + sum(r['score'] >= item['cosine'] for r in full)
        item['rank_caveat'] = 'Single synthetic insertion after tied real documents; not actual corpus retrieval or benchmark credit.'
    comparisons = []
    for family in cases['families']:
        members = {s['classification']: s for s in synthetic if s['family'] == family['id']}
        positive, observer, negated = [members[k]['cosine'] for k in ('positive', 'observer_only', 'negated')]
        comparisons.append({'family': family['id'], 'positive': positive, 'observer_only': observer, 'negated': negated,
            'positive_minus_observer': positive-observer, 'positive_minus_negated': positive-negated,
            'positive_beats_observer': positive > observer, 'positive_beats_negated': positive > negated})
    after = helpers['protected_state'](); assert before == after
    assert hashes == {str(p): helpers['sha'](p.read_bytes()) for p in frozen}
    out = ROOT / 'benchmarks/results/q5-semantic-role' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    report = {'question': question['question'], 'embedding': baseline['embedding'], 'frozen_files': hashes,
        'source_controls': source_controls, 'synthetic_cases': synthetic, 'comparisons': comparisons,
        'screen_passed': all(c['positive_beats_observer'] and c['positive_beats_negated'] for c in comparisons),
        'positive_beats_observer_count': sum(c['positive_beats_observer'] for c in comparisons),
        'positive_beats_negated_count': sum(c['positive_beats_negated'] for c in comparisons),
        'runtime_tokenization': captured, 'max_input_tokens': max(c['tokens'] for c in captured),
        'all_575_first_stage_ranks_reproduced': True, 'saved_top_ten_reproduced': True,
        'protected_state_unchanged': True, 'state_before': before, 'state_after': after,
        'execution': 'one unchanged query; existing spacing overlays and 18 controlled passage embeddings; no reranking, rewriting, index/label/source/default/database changes or partial-credit work'}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print('SAVED',out)
    print(json.dumps({k:report[k] for k in ['comparisons','screen_passed','positive_beats_observer_count','positive_beats_negated_count','max_input_tokens']},indent=2))
    print('SYNTHETIC RANKS',[(s['synthetic_id'],s['hypothetical_insertion_rank_among_575_real_documents']) for s in synthetic])


if __name__ == '__main__': main()
