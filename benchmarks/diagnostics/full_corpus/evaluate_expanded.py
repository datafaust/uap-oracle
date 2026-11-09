"""Frozen v3 reference on the expanded corpus, retaining actual search errors."""
import argparse
import json
import runpy
from pathlib import Path
from statistics import median

from pgvector.psycopg import register_vector
from tokenizers import Tokenizer

from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.evaluate import evaluate, metrics
from uap_oracle.glossary import prepare_query
from uap_oracle.query_hints import apply_hint
from uap_oracle.query_policy import formulations, union_candidates
from uap_oracle.rerank import rerank_model
from uap_oracle.text_views import retrieve_spacing

REFERENCE = Path('benchmarks/results/baseline-v3-176/20261108T172814408623Z/results.json')
DATASET = Path('benchmarks/faa_questions_v3.json')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inventory-dir', type=Path, required=True)
    args = parser.parse_args()
    folder = args.inventory_dir
    ingestion = json.loads((folder / 'full-audit.json').read_text())
    reference = json.loads(REFERENCE.read_text())
    helpers = runpy.run_path('benchmarks/diagnostics/q2/expanded_representation_probe.py')
    before = helpers['state']()
    raw_hash = helpers['digest'](DATASET.read_bytes())
    assert raw_hash == reference['dataset_sha256']
    assert model_version() == reference['embedding']['version']
    assert all(helpers['digest']((Path('src/uap_oracle') / name).read_bytes()) == digest
               for name, digest in reference['implementation_sha256'].items())
    settings = dict(limit=5, glossary='aviation-v1', retrieval='narrative-sentences', reranker='minilm-v1',
                    candidate_limit=10, query_policy='follow-flights-v1', text_view='reviewed-spacing-v1', query_hint='aviation-v1')
    out, errors = evaluate(DATASET, output_dir=Path('benchmarks/results/expanded-575-v3'), **settings)
    run = json.loads((out / 'results.json').read_text())
    assert run['corpus_unchanged'] and run['corpus']['document_count'] == ingestion['counts']['documents']
    assert raw_hash == helpers['digest'](DATASET.read_bytes())
    for key in ('implementation_sha256', 'embedding', 'retrieval', 'query_policy', 'text_view', 'query_hint', 'query_preparation'):
        assert run[key] == reference[key]
    assert {k: v for k, v in run['reranking'].items() if k != 'initialization_ms'} == {
        k: v for k, v in reference['reranking'].items() if k != 'initialization_ms'}
    current_docs = {d['filename']: d for d in run['corpus']['documents']}
    assert all(current_docs[d['filename']] == d for d in reference['corpus']['documents'])
    groups = {}
    definitions = run['dataset']['evaluation_groups'] + [{'group_id': 'all_50', 'question_numbers': list(range(1, 51))}]
    for group in definitions:
        records = [q for q in run['questions'] if q['number'] in group['question_numbers']]
        old = [q for q in reference['questions'] if q['number'] in group['question_numbers']]
        groups[group['group_id']] = {'metrics': metrics(records, 5), 'previous_metrics': metrics(old, 5),
            'hits': {str(k): sum(any(s['rank'] is not None and s['rank'] <= k for s in q['known_source_ranks']) for q in records) for k in (1, 3, 5)},
            'candidate_hits_observed': sum(any(s['rank'] is not None for s in q.get('candidate_known_source_ranks', [])) for q in records),
            'errors': [{'number': q['number'], 'error': q['error']} for q in records if q['status'] != 'ok'],
            'successful_search_misses': [q['number'] for q in records if q['status'] == 'ok' and q['first_known_rank'] is None],
            'gains': [q['number'] for q, p in zip(records, old, strict=True) if q['first_known_rank'] is not None and p['first_known_rank'] is None],
            'lost_hits': [q['number'] for q, p in zip(records, old, strict=True) if q['first_known_rank'] is None and p['first_known_rank'] is not None],
            'median_query_ms': median(q['elapsed_ms'] for q in records)}
    tokenizer = Tokenizer.from_str(rerank_model().model.tokenizer.to_str())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    rejected, verified = [], []
    with connect() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(c)
        cache = {}
        for q in run['questions']:
            if q['status'] != 'ok':
                forms = formulations(q['question'], 'follow-flights-v1')
                pools = []
                for query in forms:
                    prepared = apply_hint(query, prepare_query(query, 'aviation-v1'), 'aviation-v1')
                    vector = next(model().query_embed(prepared['embedding_text']))
                    pools.append(retrieve_spacing(c, vector, model_version(), run['collection_id'], 'narrative-sentences', 10))
                pool = union_candidates(pools)
                oversized = []
                for query in forms:
                    for r in pool:
                        text = r.get('derived_search_text', r['passage'])
                        count = len(tokenizer.encode(query, text).ids)
                        if count > 512:
                            oversized.append({'query': query, 'chunk_id': r['chunk_id'], 'filename': r['source']['original_filename'],
                                              'pair_tokens': count, 'passage_sha256': helpers['digest'](text.encode())})
                rejected.append({'number': q['number'], 'error': q['error'], 'oversized_inputs': oversized,
                                 'reconstructed_candidate_pool': pool})
                continue
            for r in q['results']:
                cid = r['chunk_id']
                if cid not in cache:
                    text, metadata, did, start, end, filename, asset, sha, uri = c.execute(
                        'SELECT c.text,c.metadata,c.document_id,c.page_start,c.page_end,d.original_filename,a.asset_id,a.sha256,a.storage_uri '
                        'FROM chunks c JOIN documents d USING(document_id) JOIN assets a USING(document_id) '
                        "WHERE c.chunk_id=%s AND a.asset_type='original_pdf'", (cid,)).fetchone()
                    pages = dict(c.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (did,)))
                    assert text == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in metadata['page_spans'])
                    assert sha == helpers['digest'](Path(uri).read_bytes())
                    cache[cid] = (text, did, start, end, filename, asset, sha)
                text, did, start, end, filename, asset, sha = cache[cid]
                assert (r['passage'], r['document_id'], r['page_start'], r['page_end'], r['source']['original_filename'],
                        r['source']['asset_url'], r['source']['sha256']) == (text, did, start, end, filename, f'/api/assets/{asset}', sha)
                verified.append({'number': q['number'], 'chunk_id': cid})
    after = helpers['state']()
    assert before == after
    result = {'reference': str(REFERENCE), 'reference_sha256': helpers['digest'](REFERENCE.read_bytes()),
              'inventory_dir': str(folder), 'groups': groups, 'errors_recorded': errors,
              'rejected_input_diagnostics': rejected, 'all_original_document_snapshots_unchanged': True,
              'query_dataset_and_reference_settings_unchanged': True, 'verified_returned_passages': len(verified),
              'verified_unique_chunks': len(cache), 'protected_state_unchanged_during_evaluation': True,
              'state_before': before, 'state_after': after}
    (out / 'comparison.json').write_text(json.dumps(result, indent=2) + '\n')
    (folder / 'evaluation-path.json').write_text(json.dumps({'output_dir': str(out)}) + '\n')
    print('SAVED', out)
    print(json.dumps(groups, indent=2))
    print('ERROR INPUTS', [(r['number'], [(x['filename'], x['pair_tokens']) for x in r['oversized_inputs']]) for r in rejected])
    print('Returned passages verified', len(verified), 'Protected state unchanged during evaluation')


if __name__ == '__main__':
    main()
