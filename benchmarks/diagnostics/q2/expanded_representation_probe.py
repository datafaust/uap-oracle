"""Read-only Q2 representation/wording diagnostic; synthetic text is not evidence."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import embed, model, model_version
from uap_oracle.settings import MODEL_NAME
from uap_oracle.text_views import derived_representations, retrieve_spacing, spacing_view

COLLECTION = 'nara-493468575'
TARGET = '237UAP00003.pdf'
SAVED = Path('benchmarks/results/expanded-176/20261108T021258305023Z/results.json')
TABLES = ('collections', 'documents', 'pages', 'chunks', 'chunk_embeddings',
          'sentence_embeddings', 'assets', 'processing_runs', 'processing_events')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def state():
    with connect() as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        tables = {}
        for table in TABLES:
            rows = conn.execute(f'SELECT row_to_json(t)::text FROM {table} t').fetchall()
            tables[table] = digest('\n'.join(sorted(r[0] for r in rows)).encode())
        assets = {str(p): digest(p.read_bytes()) for p in
                  sorted(Path('data/assets').rglob('*.pdf'))}
    paths = list(Path('src').rglob('*.py')) + list(Path('migrations').glob('*.sql'))
    paths += [Path('benchmarks/faa_questions.json'), Path('pyproject.toml'), Path('uv.lock')]
    files = {str(p): digest(p.read_bytes()) for p in sorted(paths)}
    originals = {str(p): digest(p.read_bytes()) for p in
                 sorted(Path('data/raw/nara/493468575/pdfs').glob('*.pdf'))}
    return {'tables': tables, 'assets': assets, 'protected_files': files, 'originals': originals}


def unit(vector):
    if hasattr(vector, 'to_numpy'):
        vector = vector.to_numpy()
    vector = np.asarray(vector, dtype=np.float64)
    return vector / np.linalg.norm(vector)


def main():
    before = state()
    version = model_version()
    saved = json.loads(SAVED.read_text())
    question = next(q for q in saved['questions'] if q['number'] == 2)
    reps = []
    chunks = {}
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        for cid, text, metadata, filename, vector in conn.execute(
            'SELECT c.chunk_id,c.text,c.metadata,d.original_filename,e.embedding '
            'FROM chunks c JOIN documents d USING(document_id) '
            'JOIN chunk_embeddings e USING(chunk_id) WHERE d.collection_id=%s '
            'AND e.embedding_model=%s AND e.embedding_version=%s',
            (COLLECTION, MODEL_NAME, version)):
            chunks[cid] = {'text': text, 'metadata': metadata, 'filename': filename}
            derived, _, edits = spacing_view(text)
            if edits:
                _, pairs = derived_representations(cid, text, json.dumps(metadata['page_spans'], sort_keys=True),
                                                    True, MODEL_NAME, version)
                for record, vec in pairs:
                    reps.append({'chunk_id': cid, 'filename': filename, 'kind': record['representation'],
                                 'text': record['embedding_text'], 'vector': unit(vec), 'derived': True})
            else:
                reps.append({'chunk_id': cid, 'filename': filename, 'kind': 'narrative',
                             'text': text, 'vector': unit(vector), 'derived': False})
        for cid, text, vector in conn.execute(
            'SELECT s.chunk_id,s.text,s.embedding FROM sentence_embeddings s '
            'JOIN chunks c USING(chunk_id) JOIN documents d ON d.document_id=c.document_id '
            'WHERE d.collection_id=%s AND s.embedding_model=%s AND s.embedding_version=%s',
            (COLLECTION, MODEL_NAME, version)):
            if spacing_view(chunks[cid]['text'])[2]:
                continue
            reps.append({'chunk_id': cid, 'filename': chunks[cid]['filename'], 'kind': 'sentence',
                         'text': text, 'vector': unit(vector), 'derived': False})

        queries = [question['question'], 'return mentions of flights being followed.',
                   'aircraft being followed', 'reports of UFOs following aircraft',
                   'reports of lights following flights', 'reports of aircraft following UFOs',
                   'reports where objects were not following aircraft']
        scores = []
        controls = []
        for query in queries:
            qv = unit(next(model().query_embed(query)))
            ranked_modes = {}
            for mode in ('narrative', 'sentence', 'combined'):
                docs = {}
                for rep in reps:
                    if mode != 'combined' and rep['kind'] != mode:
                        continue
                    item = {k: v for k, v in rep.items() if k != 'vector'}
                    item['score'] = float(np.dot(qv, rep['vector']))
                    if item['filename'] not in docs or item['score'] > docs[item['filename']]['score']:
                        docs[item['filename']] = item
                ranked = sorted(docs.values(), key=lambda x: (-x['score'], x['filename']))
                ranked_modes[mode] = ranked
            scores.append({'query': query, 'rankings': ranked_modes})
            if query in queries[:2]:
                actual = retrieve_spacing(conn, qv, version, COLLECTION, 'narrative-sentences', 176)
                reconstructed = ranked_modes['combined']
                assert [x['filename'] for x in reconstructed] == [x['source']['original_filename'] for x in actual]
                assert max(abs(a['score']-b['score']) for a,b in zip(reconstructed, actual)) < 1e-6
                prior = next(p for p in question['query_policy']['retrievals'] if p['query'] == query)
                assert [x['filename'] for x in reconstructed[:10]] == [x['source']['original_filename'] for x in prior['candidates']]
                controls.append({'query': query, 'all_176_order_matches_actual_retrieval': True,
                                 'top10_matches_saved_benchmark': True})

    target_reps = [r for r in reps if r['filename'] == TARGET]
    sentence = next(r['text'] for r in target_reps if r['kind']=='sentence' and 'is following his flight' in r['text'])
    parent = next(r['text'] for r in target_reps if r['kind']=='narrative')
    synthetic = {
        'corrected_sentence_control': sentence,
        'PIC_to_pilot': sentence.replace('PIC observed', 'The pilot observed'),
        'flight_to_aircraft': sentence.replace('his flight', 'his aircraft'),
        'remove_not_moving_clause': sentence.replace('not moving but is following', 'following'),
        'replace_following_with_not_following': sentence.replace('is following', 'is not following'),
        'reverse_follower_relationship': 'The aircraft is following a bright white light.',
        'explicit_aircraft_subject': 'A bright white light is following the aircraft.',
        'corrected_parent_control': parent,
    }
    vectors = [unit(v) for v in embed(list(synthetic.values()))]
    variants = []
    for query_scores in scores[:2]:
        qv = unit(next(model().query_embed(query_scores['query'])))
        competitors = [x for x in query_scores['rankings']['combined'] if x['filename'] != TARGET]
        for (label, text), vec in zip(synthetic.items(), vectors, strict=True):
            score = float(np.dot(qv, vec))
            rank = 1 + sum((x['score'] > score) or (x['score'] == score and x['filename'] < TARGET) for x in competitors)
            variants.append({'query': query_scores['query'], 'variant': label, 'text': text,
                             'score': score, 'hypothetical_rank_against_fixed_175_competitors': rank})
    after = state()
    assert before == after, 'Protected state changed during diagnostic'
    result = {'diagnostic_only': True, 'synthetic_variants_are_not_source_evidence': True,
              'synthetic_ranks_are_not_retrieval_benchmark_results': True,
              'model': MODEL_NAME, 'version': version, 'dimension': len(vectors[0]),
              'baseline_artifact': str(SAVED), 'baseline_sha256': digest(SAVED.read_bytes()),
              'document_count': len(chunks), 'controls': controls,
              'queries': scores, 'source_variants': variants, 'protected_state_unchanged': True,
              'state_before': before, 'state_after': after}
    out = Path('benchmarks/results/q2-expanded-representation') / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print('Saved', out)
    for record in scores:
        print('\nQUERY', record['query'])
        for mode, ranked in record['rankings'].items():
            rank, target = next((i,x) for i,x in enumerate(ranked,1) if x['filename']==TARGET)
            print(mode, 'target rank', rank, 'score', round(target['score'],6), 'match', repr(target['text']))
        print('TOP3', [(x['filename'],round(x['score'],6),x['text']) for x in record['rankings']['combined'][:3]])
    print('\nSOURCE VARIANTS')
    for row in variants:
        print(row['query'], row['variant'], round(row['score'],6), row['hypothetical_rank_against_fixed_175_competitors'])
    print('Protected state unchanged:', before==after)


if __name__ == '__main__':
    main()
