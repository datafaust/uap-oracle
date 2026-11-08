"""Three fixed Q25 query conditions against unchanged parent/sentence vectors."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.sentences import SENTENCE_VERSION
from uap_oracle.settings import MODEL_NAME
from uap_oracle.text_views import derived_representations, retrieve_spacing, spacing_view

AUDIT = Path('benchmarks/results/q25-representation-audit/20261108T140726185202Z/results.json')
TARGET = '237UAP00636.pdf'
# Fixed before scoring; no extra paraphrases or query selection after inspection.
QUERIES = {
    'shape_only': 'Are there reports of a small cylindrical object?',
    'position_only': 'Are there reports of an object passing very close beneath an aircraft’s wing?',
    'combined': 'Are there reports of a small cylindrical object passing very close beneath an aircraft’s wing?',
}


def main():
    helpers = runpy.run_path('benchmarks/diagnostics/q2/expanded_representation_probe.py')
    before = helpers['state']()
    prior = json.loads(AUDIT.read_text())
    assert before == prior['state_after']
    assert QUERIES['combined'] == prior['question']
    version, unit = model_version(), helpers['unit']
    assert version == prior['version']
    chunks, reps, verified_assets = {}, [], []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        for cid, did, text, metadata, filename, vector in conn.execute(
            'SELECT c.chunk_id,c.document_id,c.text,c.metadata,d.original_filename,e.embedding '
            'FROM chunks c JOIN documents d USING(document_id) JOIN chunk_embeddings e USING(chunk_id) '
            'WHERE d.collection_id=%s AND e.embedding_model=%s AND e.embedding_version=%s',
            ('nara-493468575', MODEL_NAME, version)):
            chunks[cid] = {'text': text, 'filename': filename}
            pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (did,)))
            assert '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']]
                             for s in metadata['page_spans']) == text
            if spacing_view(text)[2]:
                _, pairs = derived_representations(cid, text, json.dumps(metadata['page_spans'], sort_keys=True),
                                                   True, MODEL_NAME, version)
                for record, vec in pairs:
                    reps.append({'chunk_id': cid, 'filename': filename,
                                 'kind': record['representation'], 'text': record['text'],
                                 'embedding_text': record['embedding_text'], 'page_spans': record['page_spans'],
                                 'vector': unit(vec)})
            else:
                reps.append({'chunk_id': cid, 'filename': filename, 'kind': 'narrative',
                             'text': text, 'page_spans': metadata['page_spans'], 'vector': unit(vector)})
            if filename == TARGET:
                for uri, sha in conn.execute("SELECT storage_uri,sha256 FROM assets WHERE document_id=%s "
                                             "AND asset_type='original_pdf'", (did,)):
                    assert helpers['digest'](Path(uri).read_bytes()) == sha
                    verified_assets.append({'storage_uri': uri, 'sha256': sha})
        assert len(chunks) == 176 and verified_assets
        for cid, sid, text, start, end, spans, vector in conn.execute(
            'SELECT s.chunk_id,s.sentence_id,s.text,s.chunk_char_start,s.chunk_char_end,s.page_spans,s.embedding '
            'FROM sentence_embeddings s JOIN chunks c USING(chunk_id) JOIN documents d ON d.document_id=c.document_id '
            'WHERE d.collection_id=%s AND s.embedding_model=%s AND s.embedding_version=%s '
            'AND s.representation_version=%s', ('nara-493468575', MODEL_NAME, version, SENTENCE_VERSION)):
            assert chunks[cid]['text'][start:end] == text
            if not spacing_view(chunks[cid]['text'])[2]:
                reps.append({'chunk_id': cid, 'filename': chunks[cid]['filename'], 'kind': 'sentence',
                             'sentence_id': sid, 'text': text, 'chunk_char_start': start,
                             'chunk_char_end': end, 'page_spans': spans, 'vector': unit(vector)})
        results = {}
        for condition, query in QUERIES.items():
            vector = unit(next(model().query_embed(query)))
            scored = [{**{k: v for k, v in r.items() if k != 'vector'},
                       'score': float(np.dot(vector, r['vector']))} for r in reps]
            rankings, summaries = {}, {}
            for mode in ('narrative', 'sentence', 'combined'):
                docs = {}
                for r in sorted(scored, key=lambda x: (-x['score'], x['kind'], x['chunk_id'],
                                                       x.get('sentence_id', ''))):
                    if mode == 'combined' or r['kind'] == mode:
                        docs.setdefault(r['filename'], r)
                ranked = sorted(docs.values(), key=lambda x: (-x['score'], x['filename']))
                assert len(ranked) == 176
                rank, target = next((i, r) for i, r in enumerate(ranked, 1) if r['filename'] == TARGET)
                rankings[mode] = ranked
                summaries[mode] = {'target_rank': rank, 'target': target, 'top10_cutoff': ranked[9]['score']}
            actual = retrieve_spacing(conn, vector, version, 'nara-493468575', 'narrative-sentences', 176)
            assert [r['chunk_id'] for r in rankings['combined']] == [r['chunk_id'] for r in actual]
            assert max(abs(a['score'] - b['score']) for a, b in zip(rankings['combined'], actual)) < 1e-6
            if condition == 'combined':
                for mode in rankings:
                    assert [r['chunk_id'] for r in rankings[mode]] == [r['chunk_id'] for r in prior['rankings'][mode]]
                    assert max(abs(a['score'] - b['score']) for a, b in
                               zip(rankings[mode], prior['rankings'][mode])) < 1e-6
            results[condition] = {'query': query, 'summary': summaries, 'rankings': rankings,
                                  'target_representations': sorted(
                                      [r for r in scored if r['filename'] == TARGET],
                                      key=lambda r: (r['kind'], r.get('chunk_char_start', 0))),
                                  'runtime_combined_results': actual}
    after = helpers['state']()
    assert before == after
    result = {'diagnostic_only': True, 'component_queries_are_not_original_question_hits': True,
              'queries_fixed_before_scoring': QUERIES, 'model': MODEL_NAME, 'version': version,
              'dimension': len(vector), 'document_count': 176, 'results': results,
              'audit_artifact': str(AUDIT), 'audit_sha256': helpers['digest'](AUDIT.read_bytes()),
              'verified_assets': verified_assets,
              'controls': {'protected_state_matches_step1': True, 'original_query_all_three_modes_reproduced': True,
                           'all_query_combined_ranks_match_runtime': True, 'source_parent_page_spans_verified': True},
              'protected_state_unchanged': True, 'state_before': before, 'state_after': after}
    out = Path('benchmarks/results/q25-query-components') / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print('Saved', out)
    for name, r in results.items():
        print('\nQUERY', name, repr(r['query']))
        for mode, s in r['summary'].items():
            print(mode, 'rank', s['target_rank'], 'cosine', s['target']['score'], 'cutoff', s['top10_cutoff'],
                  'winner', repr(s['target']['text']))
        print('TARGET REPS', [(r['kind'], r.get('chunk_char_start'), r['score']) for r in r['target_representations']])
        print('TOP3', [(x['filename'], x['score'], x['kind'], x['text']) for x in r['rankings']['combined'][:3]])
    print('Protected state unchanged')


if __name__ == '__main__':
    main()
