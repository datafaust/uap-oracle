"""Two frozen Q36 MiniLM calls: saved ten, then ten plus unchanged source."""
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pymupdf

from uap_oracle.db import connect
from uap_oracle.rerank import rerank_model, rerank_results, reranker_identity
from uap_oracle.token_budget import untruncated

ROOT = Path(__file__).resolve().parents[3]
AUDIT = ROOT / 'benchmarks/results/q36-initial-audit/20261109T001920883395Z/results.json'
DESIGN = ROOT / 'benchmarks/q36-forced-pool-design-20261108.md'
TARGET = '237UAP00030.pdf'


def main():
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    sha = helpers['sha']
    audit = json.loads(AUDIT.read_text())
    base_path = Path(audit['baseline'])
    base = json.loads(base_path.read_text())
    assert sha(base_path.read_bytes()) == audit['frozen_files'][str(base_path)]
    q = next(q for q in base['questions'] if q['number'] == 36)
    assert q['question'] == audit['question']
    before = helpers['protected_state']()
    assert before['tables'] == audit['state_after']['tables'], 'Corpus differs from initial audit'
    paths = [AUDIT, base_path, DESIGN, Path(__file__).resolve(),
             ROOT / 'benchmarks/faa_questions_v7.json']
    frozen = {str(p): sha(p.read_bytes()) for p in paths}
    identity = reranker_identity('minilm-v1')
    for key in ('model', 'revision', 'runtime', 'provider', 'threads', 'max_pair_tokens'):
        assert identity[key] == q['reranking'][key]
    pool = sorted(q['reranking']['candidates'], key=lambda c: c['retrieval_rank'])
    assert len(pool) == len({c['document_id'] for c in pool}) == 10
    target = audit['target_actual_first_stage_result']
    assert target['source']['original_filename'] == TARGET
    assert target['document_id'] not in {c['document_id'] for c in pool}
    assert audit['summaries']['combined']['rank'] == 253
    candidates, source_checks = [], []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for saved in pool + [target]:
            text, metadata, did = conn.execute('SELECT text,metadata,document_id FROM chunks WHERE chunk_id=%s',
                                               (saved['chunk_id'],)).fetchone()
            if 'passage' in saved:
                assert saved['passage'] == text
            pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (did,)))
            assert text == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in metadata['page_spans'])
            uri, digest = conn.execute("SELECT storage_uri,sha256 FROM assets WHERE document_id=%s AND asset_type='original_pdf'", (did,)).fetchone()
            assert digest == sha(Path(uri).read_bytes()) == saved['source']['sha256']
            with pymupdf.open(uri) as pdf:
                for page in {s['page_number'] for s in metadata['page_spans']}:
                    assert pages[page] == pdf[page-1].get_text(sort=True)
            # Drop historical scores/ranks from model inputs; only passages are scored.
            item = {k: v for k, v in saved.items() if k not in ('rerank_score', 'retrieval_rank', 'rank')}
            item.update(passage=text, match={'representation': 'narrative', 'text': text})
            candidates.append(item)
            source_checks.append(dict(chunk_id=saved['chunk_id'], source=saved['source'],
                                      page_spans=metadata['page_spans'], native_text_verified=True))
    citation_checks = helpers['verify_citations']({'questions': [{**q, 'reranking': {'candidates': candidates}}]})
    out = ROOT / 'benchmarks/results/q36-forced-pool' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    (out / 'frozen-inputs.json').write_text(json.dumps(dict(question=q['question'], model=identity,
        frozen_files=frozen, design=DESIGN.read_text(), control=candidates[:10], forced=candidates,
        target_actual_first_stage_rank=253, target_artificial_insertion_slot=11), indent=2)+'\n')
    print('FROZEN', out, flush=True)
    encoder = rerank_model().model
    tokenizer = untruncated(encoder.tokenizer)
    original = encoder.tokenize
    captures = []
    condition = None

    def capture(pairs, **kwargs):
        encodings = original(pairs, **kwargs)
        for (query, passage), encoding in zip(pairs, encodings, strict=True):
            ids = [i for i, mask in zip(encoding.ids, encoding.attention_mask, strict=True) if mask]
            assert ids == tokenizer.encode(query, passage).ids and not encoding.overflowing
            assert len(ids) <= identity['max_pair_tokens']
            captures.append(dict(condition=condition, query=query, passage_sha256=sha(passage.encode()),
                                 tokens=len(ids), active_token_ids=ids, matches_untruncated=True))
        return encodings

    with patch.object(encoder, 'tokenize', capture):
        condition = 'control_ten'
        control, control_metadata = rerank_results(q['question'], candidates[:10], 10)
        expected = sorted(pool, key=lambda c: (-c['rerank_score'], c['retrieval_rank']))
        assert [c['chunk_id'] for c in control] == [c['chunk_id'] for c in expected]
        control_delta = max(abs(a['rerank_score']-b['rerank_score']) for a,b in zip(control, expected, strict=True))
        assert control_delta < 1e-4
        assert [c['chunk_id'] for c in control[:5]] == [c['chunk_id'] for c in q['results']]
        condition = 'forced_eleven'
        forced, forced_metadata = rerank_results(q['question'], candidates, 11)
    shared = {c['chunk_id']: c['rerank_score'] for c in forced}
    shared_deltas = {c['chunk_id']: abs(c['rerank_score']-shared[c['chunk_id']]) for c in control}
    assert max(shared_deltas.values()) < 1e-4
    rank, result = next((i,c) for i,c in enumerate(forced,1) if c['source']['original_filename'] == TARGET)
    margin = result['rerank_score']-control[4]['rerank_score']
    after = helpers['protected_state']()
    assert before == after
    assert frozen == {str(p): sha(p.read_bytes()) for p in paths}
    assert len(captures) == 21
    report = dict(question=q['question'], diagnostic_only=True, frozen_files=frozen, model=identity,
        target_actual_first_stage_rank=253, target_artificial_insertion_slot=11,
        control=dict(ranking=control, metadata=control_metadata, max_saved_score_delta=control_delta),
        forced=dict(ranking=forced, metadata=forced_metadata, target_rank=rank,
            target_score=result['rerank_score'], target_in_final_five=rank<=5,
            margin_over_fifth_original_competitor=margin),
        shared_score_differences=shared_deltas, max_shared_score_difference=max(shared_deltas.values()),
        source_checks=source_checks, citation_checks=citation_checks, runtime_pairs=captures,
        protected_state_unchanged=True, state_before=before, state_after=after,
        scope='Two fixed-pool reranker calls only; manual source insertion, not retrieval recovery. No embedding/retrieval, source/index/label/default changes or broad benchmark.')
    (out / 'results.json').write_text(json.dumps(report, indent=2)+'\n')
    print('SAVED', out, flush=True)
    print('CONTROL MAX DELTA', control_delta, 'SHARED MAX DELTA', max(shared_deltas.values()), flush=True)
    print('TARGET RANK', rank, 'SCORE', result['rerank_score'], 'MARGIN', margin, flush=True)
    print('FORCED ORDER', [(c['source']['original_filename'], c['rerank_score']) for c in forced], flush=True)
    print('PAIRS', len(captures), 'MAX TOKENS', max(c['tokens'] for c in captures), flush=True)


if __name__ == '__main__':
    main()
