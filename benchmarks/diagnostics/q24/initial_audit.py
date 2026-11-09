"""Read-only Q24 source and competitor audit against actual 575-document scores."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pymupdf
from pgvector import Vector
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import embed_queries, model, model_version
from uap_oracle.sentences import SENTENCE_VERSION
from uap_oracle.settings import MODEL_NAME
from uap_oracle.text_views import derived_representations, retrieve_spacing, spacing_view
from uap_oracle.token_budget import embedding_tokenizer

ROOT = Path(__file__).resolve().parents[3]
BASELINE = ROOT / 'benchmarks/results/token-safe-575-reference/20261108T191834108334Z/v4-label-score.json'
TARGET = '237UAP00626.pdf'


def main():
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    before = helpers['protected_state']()
    frozen = [Path(__file__).resolve(), ROOT / 'benchmarks/q24-initial-audit-design-20261108.md', BASELINE,
              ROOT / 'benchmarks/faa_questions_v7.json']
    hashes = {str(p): helpers['sha'](p.read_bytes()) for p in frozen}
    run = json.loads(BASELINE.read_text()); q = next(q for q in run['questions'] if q['number'] == 24)
    assert q['query_preparation']['embedding_text'] == q['question'] and not q['query_policy']['matched']
    version = model_version(); assert version == run['embedding']['version']
    encoder = model().model
    original_tokenize = encoder.tokenize
    query_tokens = []
    full_tokenizer = embedding_tokenizer()
    def capture(inputs, **kwargs):
        encodings = original_tokenize(inputs, **kwargs)
        for text, encoded in zip(inputs, encodings, strict=True):
            active = [i for i, m in zip(encoded.ids, encoded.attention_mask, strict=True) if m]
            assert active == full_tokenizer.encode(text).ids and not encoded.overflowing
            query_tokens.append(dict(text=text, active_token_ids=active, tokens=len(active)))
        return encodings
    with patch.object(encoder, 'tokenize', capture):
        query = embed_queries([q['query_preparation']['embedding_text']])[0]
    assert len(query_tokens) == 1
    chunks, reps = {}, []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'); register_vector(conn)
        args = (Vector(query), run['collection_id'], MODEL_NAME, version)
        rows = conn.execute('SELECT c.chunk_id,c.document_id,d.original_filename,c.text,c.metadata,'
            '1-(e.embedding <=> %s) FROM chunks c JOIN documents d USING(document_id) '
            'JOIN chunk_embeddings e USING(chunk_id) WHERE d.collection_id=%s '
            'AND e.embedding_model=%s AND e.embedding_version=%s', args).fetchall()
        for cid, did, name, text, metadata, score in rows:
            chunks[cid] = dict(chunk_id=cid, document_id=did, filename=name, text=text, metadata=metadata)
            if spacing_view(text)[2]:
                _, pairs = derived_representations(cid, text, json.dumps(metadata['page_spans'], sort_keys=True), True, MODEL_NAME, version)
                for record, vector in pairs:
                    score = float(np.dot(query, vector) / (np.linalg.norm(query) * np.linalg.norm(vector)))
                    reps.append(dict(chunk_id=cid, document_id=did, filename=name, kind=record['representation'],
                                     text=record['embedding_text'], score=score, derived=True))
            else:
                reps.append(dict(chunk_id=cid, document_id=did, filename=name, kind='narrative', text=text, score=score, derived=False))
        for cid, sid, text, start, end, spans, score in conn.execute(
            'SELECT s.chunk_id,s.sentence_id,s.text,s.chunk_char_start,s.chunk_char_end,s.page_spans,'
            '1-(s.embedding <=> %s) FROM sentence_embeddings s JOIN chunks c USING(chunk_id) '
            'JOIN documents d ON d.document_id=c.document_id WHERE d.collection_id=%s '
            'AND s.embedding_model=%s AND s.embedding_version=%s AND s.representation_version=%s',
            args + (SENTENCE_VERSION,)):
            chunk = chunks[cid]
            assert text == chunk['text'][start:end]
            if not spacing_view(chunk['text'])[2]:
                reps.append(dict(chunk_id=cid, document_id=chunk['document_id'], filename=chunk['filename'], kind='sentence',
                    sentence_id=sid, text=text, chunk_char_start=start, chunk_char_end=end, page_spans=spans, score=score, derived=False))
        actual = retrieve_spacing(conn, query, version, run['collection_id'], 'narrative-sentences', 575)
        target_chunks = [c for c in chunks.values() if c['filename'] == TARGET]
        assert len(target_chunks) == 1
        target = target_chunks[0]
        pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (target['document_id'],)))
        assert target['text'] == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in target['metadata']['page_spans'])
        uri, digest = conn.execute("SELECT storage_uri,sha256 FROM assets WHERE document_id=%s AND asset_type='original_pdf'", (target['document_id'],)).fetchone()
        assert helpers['sha'](Path(uri).read_bytes()) == digest
        with pymupdf.open(uri) as pdf:
            native = pdf[0].get_text(sort=True)
            assert native == pages[1]
            source_pixmap = pdf[0].get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5))
    rankings, summaries = {}, {}
    for mode in ('narrative', 'sentence', 'combined'):
        eligible = sorted((r for r in reps if mode == 'combined' or r['kind'] == mode),
                          key=lambda r: (-r['score'], r['kind'], r['chunk_id'], r.get('sentence_id', '')))
        docs = {}
        for rep in eligible: docs.setdefault(rep['document_id'], rep)
        ranked = sorted(docs.values(), key=lambda r: (-r['score'], r['filename'], r['document_id']))
        assert len(ranked) == 575
        rankings[mode] = ranked
        rank, selected = next((i, item) for i, item in enumerate(ranked, 1) if item['filename'] == TARGET)
        summaries[mode] = {'rank': rank, 'selected_representation': selected, 'fifth_place_score': ranked[4]['score'], 'tenth_place_score': ranked[9]['score']}
    combined = rankings['combined']
    assert [r['filename'] for r in combined] == [r['source']['original_filename'] for r in actual]
    assert max(abs(a['score']-b['score']) for a,b in zip(combined,actual,strict=True)) < 1e-6
    assert [r['chunk_id'] for r in actual[:10]] == [r['chunk_id'] for r in q['reranking']['candidates']]
    assert max(abs(a['score']-b['score']) for a,b in zip(actual[:10],q['reranking']['candidates'],strict=True)) < 1e-6
    tokenizer = embedding_tokenizer(); runtime = model().model.tokenizer
    target_reps = []
    for rep in reps:
        if rep['filename'] != TARGET: continue
        full = tokenizer.encode(rep['text']); active = runtime.encode(rep['text'])
        assert [i for i,m in zip(active.ids,active.attention_mask,strict=True) if m] == full.ids
        target_reps.append({**rep, 'embedding_tokens': len(full.ids),
                            'unknown_tokens': full.ids.count(tokenizer.token_to_id('[UNK]'))})
    for rep in target_reps:
        if rep['kind'] == 'sentence':
            assert rep['text'] == target['text'][rep['chunk_char_start']:rep['chunk_char_end']]
            assert rep['text'] == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in rep['page_spans'])
    target_actual = next(r for r in actual if r['source']['original_filename'] == TARGET)
    citation_checks = helpers['verify_citations']({'questions': [{**q,
        'reranking': {'candidates': actual[:10] + [target_actual]}}]})
    after = helpers['protected_state']()
    assert before == after
    assert hashes == {str(p): helpers['sha'](p.read_bytes()) for p in frozen}
    out = ROOT / 'benchmarks/results/q24-initial-audit' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True); source_pixmap.save(out / 'original-page.png')
    report = {'question': q['question'], 'target': TARGET, 'baseline': str(BASELINE), 'frozen_files': hashes,
        'summaries': summaries, 'target_representations': target_reps, 'rankings': rankings,
        'saved_final_top5': q['results'], 'saved_reranking': q['reranking'],
        'target_chunk': target, 'target_asset_path': uri, 'target_asset_sha256': digest,
        'query_preparation': q['query_preparation'], 'query_tokens': query_tokens,
        'target_actual_first_stage_result': target_actual, 'citation_checks': citation_checks,
        'all_575_combined_ranks_reproduce_runtime': True, 'saved_top_ten_ids_scores_reproduced': True,
        'source_page_native_text_and_asset_hash_verified': True, 'no_target_token_truncation': True,
        'protected_state_unchanged': True, 'state_before': before, 'state_after': after,
        'execution': 'one unchanged first-stage query and existing spacing overlays; no reranking, partial-credit work or writes'}
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print('SAVED',out)
    print(json.dumps(summaries,indent=2))
    print('TARGET REPS',json.dumps(target_reps,indent=2))
    print('TOP SIX COMBINED',json.dumps(combined[:6],indent=2))


if __name__ == '__main__': main()
