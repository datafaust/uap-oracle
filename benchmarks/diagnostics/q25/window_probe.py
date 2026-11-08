"""Q25 contiguous-window diagnostic; no index, source, or query mutations."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pgvector.psycopg import register_vector
from tokenizers import Tokenizer

from uap_oracle.db import connect
from uap_oracle.embeddings import embed, model, model_version
from uap_oracle.sentences import sentence_spans
from uap_oracle.text_views import retrieve_spacing, source_spans, spacing_view

AUDIT = Path('benchmarks/results/q25-representation-audit/20261108T140726185202Z/results.json')
TARGET = '237UAP00636.pdf'


def ranked_documents(records):
    docs = {}
    for r in sorted(records, key=lambda x: (-x['score'], x['kind'], x['chunk_id'],
                                           x.get('chunk_char_start', 0))):
        docs.setdefault(r['filename'], r)
    return sorted(docs.values(), key=lambda x: (-x['score'], x['filename']))


def summary(ranked):
    rank, target = next((i, r) for i, r in enumerate(ranked, 1) if r['filename'] == TARGET)
    return {'target_rank': rank, 'target': target, 'top10_cutoff': ranked[9]['score'],
            'document_count': len(ranked)}


def main():
    helpers = runpy.run_path('benchmarks/diagnostics/q2/expanded_representation_probe.py')
    before = helpers['state']()
    prior = json.loads(AUDIT.read_text())
    assert before == prior['state_after'], 'Corpus or protected settings differ from step 1'
    assert model_version() == prior['version']
    unit = helpers['unit']
    query = unit(next(model().query_embed(prior['question'])))
    baseline = prior['rankings']['combined']
    tokenizer = model().model.tokenizer
    untruncated = Tokenizer.from_str(tokenizer.to_str())
    untruncated.no_truncation()
    untruncated.no_padding()
    windows = []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(conn)
        actual = retrieve_spacing(conn, query, model_version(), 'nara-493468575',
                                  'narrative-sentences', 176)
        assert [r['chunk_id'] for r in actual] == [r['chunk_id'] for r in baseline]
        assert max(abs(a['score'] - b['score']) for a, b in zip(actual, baseline)) < 1e-6
        chunks = conn.execute('SELECT c.chunk_id,c.document_id,c.text,c.metadata,d.original_filename '
                              'FROM chunks c JOIN documents d USING(document_id) '
                              'WHERE d.collection_id=%s ORDER BY c.chunk_id',
                              ('nara-493468575',)).fetchall()
        assert len(chunks) == 176
        for cid, did, text, metadata, filename in chunks:
            pages = dict(conn.execute('SELECT page_number,text FROM pages '
                                      'WHERE document_id=%s', (did,)).fetchall())
            assert '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']]
                             for s in metadata['page_spans']) == text
            derived, mapping, edits = spacing_view(text)
            sentences = list(sentence_spans(derived))
            for width in (2, 3):
                for i in range(len(sentences) - width + 1):
                    a, b = sentences[i][0], sentences[i + width - 1][1]
                    positions = [p for p in mapping[a:b] if p is not None]
                    lo, hi = min(positions), max(positions) + 1
                    spans = source_spans(metadata['page_spans'], len(text), lo, hi)
                    source_text = text[lo:hi]
                    assert '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']]
                                     for s in spans) == source_text
                    encoding = untruncated.encode(derived[a:b])
                    runtime = tokenizer.encode(derived[a:b])
                    assert [t for t, m in zip(runtime.ids, runtime.attention_mask) if m] == encoding.ids
                    windows.append({'chunk_id': cid, 'filename': filename,
                                    'kind': f'window-{width}', 'sentence_start': i + 1,
                                    'sentence_end': i + width, 'chunk_char_start': lo,
                                    'chunk_char_end': hi, 'page_spans': spans,
                                    'text': source_text, 'embedding_text': derived[a:b],
                                    'spacing_derived': bool(edits), 'token_count': len(encoding.ids)})
    # Bounded batches keep temporary representations in memory only.
    for start in range(0, len(windows), 64):
        batch = windows[start:start + 64]
        vectors = embed([r['embedding_text'] for r in batch])
        for record, vector in zip(batch, vectors, strict=True):
            record['score'] = float(np.dot(query, unit(vector)))
    competitors = [r for r in baseline if r['filename'] != TARGET]
    target_windows = [dict(r) for r in windows if r['filename'] == TARGET]
    for r in target_windows:
        r['hypothetical_rank_against_fixed_175_competitors'] = 1 + sum(
            c['score'] > r['score'] or (c['score'] == r['score'] and c['filename'] < TARGET)
            for c in competitors)
    conditions = {'baseline': baseline}
    # Windows supplement existing parent/sentence representations uniformly.
    for width in (2, 3):
        conditions[f'add_{width}_sentence_windows'] = ranked_documents(
            baseline + [r for r in windows if r['kind'] == f'window-{width}'])
    conditions['add_2_and_3_sentence_windows'] = ranked_documents(baseline + windows)
    summaries = {name: summary(ranked) for name, ranked in conditions.items()}
    after = helpers['state']()
    assert before == after
    result = {'diagnostic_only': True, 'question': prior['question'],
              'model': prior['model'], 'version': prior['version'], 'dimension': len(query),
              'audit_artifact': str(AUDIT), 'audit_sha256': helpers['digest'](AUDIT.read_bytes()),
              'policy': 'All contiguous exact-width windows within each parent; no cross-chunk windows; '
                        'retain parent/sentence representations; max score per document; active spacing overlay',
              'target_only_ranks_are_hypothetical': True, 'target_windows': target_windows,
              'summary': summaries, 'rankings': conditions, 'all_windows': windows,
              'window_counts': {str(w): sum(r['kind'] == f'window-{w}' for r in windows) for w in (2, 3)},
              'max_window_tokens': max(r['token_count'] for r in windows),
              'controls': {'full_baseline_order_and_scores_reproduced': True,
                           'protected_state_matches_step1': True,
                           'all_window_source_page_spans_verified': True,
                           'all_window_token_ids_untruncated': True},
              'protected_state_unchanged': True, 'state_before': before, 'state_after': after}
    out = Path('benchmarks/results/q25-window-probe') / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print('Saved', out, 'windows', result['window_counts'], 'max tokens', result['max_window_tokens'])
    for r in target_windows:
        print('TARGET', r['kind'], r['sentence_start'], r['sentence_end'],
              round(r['score'], 6), 'fixed-competitor rank',
              r['hypothetical_rank_against_fixed_175_competitors'], repr(r['text']))
    for name, s in summaries.items():
        print('CONDITION', name, 'rank', s['target_rank'], 'score', s['target']['score'],
              'cutoff', s['top10_cutoff'], 'winner', s['target']['kind'])
        print('TOP3', [(r['filename'], round(r['score'], 6), r['kind']) for r in conditions[name][:3]])
    print('Protected state unchanged')


if __name__ == '__main__':
    main()
