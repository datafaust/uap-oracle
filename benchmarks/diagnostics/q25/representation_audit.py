"""Read-only Q25 parent/sentence audit against unchanged query and source text."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.settings import MODEL_NAME
from uap_oracle.text_views import derived_representations, retrieve_spacing, spacing_view

BASELINE = Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
TARGET = '237UAP00636.pdf'


def main():
    helpers = runpy.run_path('benchmarks/diagnostics/q2/expanded_representation_probe.py')
    before = helpers['state']()
    unit = helpers['unit']
    saved = json.loads(BASELINE.read_text())
    question = next(q for q in saved['questions'] if q['number'] == 25)
    assert question['query_preparation']['embedding_text'] == question['question']
    assert not question['query_policy']['matched']
    version = model_version()
    assert version == saved['embedding']['version']
    query = unit(next(model().query_embed(question['question'])))
    chunks, reps, target_sentences, verified_assets = {}, [], [], []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        for cid, text, metadata, filename, vector in conn.execute(
            'SELECT c.chunk_id,c.text,c.metadata,d.original_filename,e.embedding '
            'FROM chunks c JOIN documents d USING(document_id) '
            'JOIN chunk_embeddings e USING(chunk_id) WHERE d.collection_id=%s '
            'AND e.embedding_model=%s AND e.embedding_version=%s',
            (saved['collection_id'], MODEL_NAME, version)):
            chunks[cid] = {'text': text, 'metadata': metadata, 'filename': filename}
            if spacing_view(text)[2]:
                _, pairs = derived_representations(
                    cid, text, json.dumps(metadata['page_spans'], sort_keys=True),
                    True, MODEL_NAME, version)
                for record, vec in pairs:
                    reps.append({'chunk_id': cid, 'filename': filename,
                                 'kind': record['representation'],
                                 'text': record['embedding_text'], 'vector': unit(vec)})
            else:
                reps.append({'chunk_id': cid, 'filename': filename, 'kind': 'narrative',
                             'text': text, 'vector': unit(vector)})
        for cid, sid, text, start, end, spans, vector in conn.execute(
            'SELECT s.chunk_id,s.sentence_id,s.text,s.chunk_char_start,s.chunk_char_end,'
            's.page_spans,s.embedding FROM sentence_embeddings s '
            'JOIN chunks c USING(chunk_id) JOIN documents d ON d.document_id=c.document_id '
            'WHERE d.collection_id=%s AND s.embedding_model=%s AND s.embedding_version=%s',
            (saved['collection_id'], MODEL_NAME, version)):
            assert text == chunks[cid]['text'][start:end]
            record = {'chunk_id': cid, 'filename': chunks[cid]['filename'], 'kind': 'sentence',
                      'sentence_id': sid, 'text': text, 'chunk_char_start': start,
                      'chunk_char_end': end, 'page_spans': spans, 'vector': unit(vector)}
            if record['filename'] == TARGET:
                assert not spacing_view(chunks[cid]['text'])[2]
                for span in spans:
                    page = conn.execute('SELECT p.text FROM pages p JOIN chunks c '
                                        'ON p.document_id=c.document_id '
                                        'WHERE c.chunk_id=%s AND p.page_number=%s',
                                        (cid, span['page_number'])).fetchone()[0]
                    assert page[span['char_start']:span['char_end']] in text
                target_sentences.append(record)
            if not spacing_view(chunks[cid]['text'])[2]:
                reps.append(record)
        actual = retrieve_spacing(conn, query, version, saved['collection_id'],
                                  'narrative-sentences', 176)
        for cid, chunk in chunks.items():
            if chunk['filename'] != TARGET:
                continue
            pages = dict(conn.execute('SELECT page_number,text FROM pages '
                                      'WHERE document_id=(SELECT document_id FROM chunks '
                                      'WHERE chunk_id=%s)', (cid,)).fetchall())
            assert '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']]
                             for s in chunk['metadata']['page_spans']) == chunk['text']
            for uri, sha in conn.execute('SELECT a.storage_uri,a.sha256 FROM assets a '
                                         'JOIN chunks c USING(document_id) '
                                         "WHERE c.chunk_id=%s AND a.asset_type='original_pdf'", (cid,)):
                assert helpers['digest'](Path(uri).read_bytes()) == sha
                verified_assets.append({'storage_uri': uri, 'sha256': sha})
    assert verified_assets
    rankings, summary = {}, {}
    for mode in ('narrative', 'sentence', 'combined'):
        docs = {}
        for rep in reps:
            if mode != 'combined' and rep['kind'] != mode:
                continue
            item = {k: v for k, v in rep.items() if k != 'vector'}
            item['score'] = float(np.dot(query, rep['vector']))
            if item['filename'] not in docs or item['score'] > docs[item['filename']]['score']:
                docs[item['filename']] = item
        ranked = sorted(docs.values(), key=lambda x: (-x['score'], x['filename']))
        assert len(ranked) == 176
        rankings[mode] = ranked
        rank, target = next((i, r) for i, r in enumerate(ranked, 1) if r['filename'] == TARGET)
        summary[mode] = {'target_rank': rank, 'target': target,
                         'top10_cutoff': ranked[9]['score']}
    combined = rankings['combined']
    assert [r['filename'] for r in combined] == [r['source']['original_filename'] for r in actual]
    assert max(abs(a['score'] - b['score']) for a, b in zip(combined, actual)) < 1e-6
    candidates = question['reranking']['candidates']
    assert [r['chunk_id'] for r in combined[:10]] == [r['chunk_id'] for r in candidates]
    assert max(abs(a['score'] - b['score']) for a, b in zip(combined[:10], candidates)) < 1e-6
    sentences = []
    for rep in sorted(target_sentences, key=lambda r: r['chunk_char_start']):
        item = {k: v for k, v in rep.items() if k != 'vector'}
        item['score'] = float(np.dot(query, rep['vector']))
        sentences.append(item)
    after = helpers['state']()
    assert before == after, 'Protected state changed'
    result = {'diagnostic_only': True, 'question': question['question'],
              'baseline': str(BASELINE), 'baseline_sha256': helpers['digest'](BASELINE.read_bytes()),
              'model': MODEL_NAME, 'version': version, 'dimension': len(query),
              'document_count': len(combined), 'summary': summary,
              'target_sentences': sentences, 'rankings': rankings,
              'verified_original_assets': verified_assets,
              'controls': {'all_176_combined_ranks_match_runtime': True,
                           'top10_ids_and_scores_match_saved_benchmark': True,
                           'source_sentence_offsets_and_page_spans_verified': True},
              'protected_state_unchanged': True, 'state_before': before, 'state_after': after}
    out = Path('benchmarks/results/q25-representation-audit') / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print('Saved', out)
    for mode, row in summary.items():
        print(mode, 'rank', row['target_rank'], 'score', row['target']['score'],
              'cutoff', row['top10_cutoff'])
    for s in sentences:
        print('SENTENCE', s['chunk_char_start'], s['chunk_char_end'], s['score'], repr(s['text']))
    for mode, ranked in rankings.items():
        print('TOP3', mode, [(r['filename'], r['kind'], r['score'], r['text']) for r in ranked[:3]])
    print('Protected state unchanged')


if __name__ == '__main__':
    main()
