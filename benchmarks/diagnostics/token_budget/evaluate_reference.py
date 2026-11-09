"""One frozen reference run on the token-safe index, scored with v3 and v4."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from uap_oracle.api import app
from uap_oracle.db import connect
from uap_oracle.embeddings import model
from uap_oracle.evaluate import evaluate, label_ranks, metrics, summary
from uap_oracle.rerank import rerank_model
from uap_oracle.token_audit import audit_tokens
from uap_oracle.token_budget import embedding_tokenizer, rerank_tokenizer

ROOT = Path(__file__).resolve().parents[3]
OLD_V3 = ROOT / 'benchmarks/results/expanded-575-v3/20261108T181732492920Z/results.json'
OLD_V4 = ROOT / 'benchmarks/results/expanded-575-v4-label-rescore/20261108T191316319418Z/results.json'
V3 = ROOT / 'benchmarks/faa_questions_v3.json'
V4 = ROOT / 'benchmarks/faa_questions_v4.json'
SETTINGS = dict(limit=5, glossary='aviation-v1', retrieval='narrative-sentences', reranker='minilm-v1',
                candidate_limit=10, query_policy='follow-flights-v1', text_view='reviewed-spacing-v1', query_hint='aviation-v1')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def protected_state():
    tables = {}
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for table in ('collections', 'documents', 'pages', 'chunks', 'chunk_embeddings',
                      'sentence_embeddings', 'assets', 'processing_runs', 'processing_events'):
            rows = conn.execute(f'SELECT row_to_json(t)::text FROM {table} t').fetchall()
            tables[table] = sha('\n'.join(sorted(r[0] for r in rows)).encode())
        paths = {Path(r[0]) for r in conn.execute("SELECT storage_uri FROM assets WHERE asset_type='original_pdf'")}
    paths |= set((ROOT / 'data/raw/nara/493468575/pdfs').glob('*.pdf'))
    for pattern in ('src/**/*.py', 'migrations/*.sql', 'config/*.yaml'):
        paths |= set(ROOT.glob(pattern))
    paths |= {V3, V4, OLD_V3, OLD_V4, Path(__file__).resolve(), ROOT / 'pyproject.toml', ROOT / 'uv.lock',
              ROOT / 'data/raw/nara/493468575/catalog-export-493468575.json'}
    return {'tables': tables, 'files': {str(p): sha(p.read_bytes()) for p in sorted(paths)}}


def score_labels(run, dataset):
    scored = copy.deepcopy(run)
    labels = {q['number']: q for q in dataset['questions']}
    for q in scored['questions']:
        assert q['question'] == labels[q['number']]['question']
        q['known_supporting_sources'] = copy.deepcopy(labels[q['number']]['known_supporting_sources'])
        q['known_source_ranks'] = label_ranks(q['known_supporting_sources'], q['results'])
        q['first_known_rank'] = min((s['rank'] for s in q['known_source_ranks'] if s['rank']), default=None)
        q['candidate_known_source_ranks'] = label_ranks(q['known_supporting_sources'], q['reranking'].get('candidates', []))
    scored['dataset'] = dataset
    scored['dataset_sha256'] = sha(V4.read_bytes())
    scored['metrics'] = metrics(scored['questions'], 5)
    scored['candidate_pool_metrics'] = pool_metrics(scored['questions'])
    scored['label_rescore'] = {'operation': 'same_predictions_scored_with_v4', 'new_searches': False,
                              'note': 'Timing and execution metadata describe the single v3 inference run.'}
    return scored


def pool_metrics(records):
    return {'question_count': len(records), 'known_source_hit_rate': sum(
        any(s['rank'] is not None for s in q['candidate_known_source_ranks']) for q in records) / len(records)}


def grouped(old, new, definitions):
    result = {}
    for group in definitions:
        numbers = set(group['question_numbers'])
        previous = [q for q in old['questions'] if q['number'] in numbers]
        current = [q for q in new['questions'] if q['number'] in numbers]
        by_num = {q['number']: q for q in previous}
        result[group['group_id']] = {'previous_metrics': metrics(previous, 5), 'metrics': metrics(current, 5),
            'previous_candidates': pool_metrics(previous), 'candidates': pool_metrics(current),
            'gains': [q['number'] for q in current if q['first_known_rank'] and not by_num[q['number']]['first_known_rank']],
            'losses': [q['number'] for q in current if not q['first_known_rank'] and by_num[q['number']]['first_known_rank']],
            'remaining_misses': [q['number'] for q in current if not q['first_known_rank']],
            'changed_result_lists': [q['number'] for q in current if
                [(r['source']['original_filename'], r['passage']) for r in q['results']] !=
                [(r['source']['original_filename'], r['passage']) for r in by_num[q['number']]['results']]]}
    return result


def verify_citations(run):
    client = TestClient(app)
    cache, assets, references = {}, {}, 0
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for q in run['questions']:
            for item in q['results'] + q['reranking'].get('candidates', []):
                cid = item['chunk_id']
                if cid not in cache:
                    row = conn.execute('SELECT c.text,c.metadata,c.document_id,c.page_start,c.page_end,d.original_filename,'
                        'a.asset_id,a.sha256,a.storage_uri,co.catalog_url,d.source_url FROM chunks c '
                        'JOIN documents d USING(document_id) JOIN collections co USING(collection_id) '
                        "JOIN assets a ON a.document_id=d.document_id AND a.asset_type='original_pdf' WHERE c.chunk_id=%s", (cid,)).fetchone()
                    assert row
                    text, metadata, did, start, end, filename, aid, digest, uri, collection_url, document_url = row
                    pages = dict(conn.execute('SELECT page_number,text FROM pages WHERE document_id=%s', (did,)))
                    assert text == '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in metadata['page_spans'])
                    assert start == min(s['page_number'] for s in metadata['page_spans'])
                    assert end == max(s['page_number'] for s in metadata['page_spans'])
                    assert sha(Path(uri).read_bytes()) == digest
                    if aid not in assets:
                        response = client.get(f'/api/assets/{aid}')
                        assert response.status_code == 200 and sha(response.content) == digest
                        assets[aid] = digest
                    cache[cid] = (row, pages)
                row, pages = cache[cid]
                text, metadata, did, start, end, filename, aid, digest, uri, collection_url, document_url = row
                assert (item['document_id'], item['page_start'], item['page_end'], item['source']['original_filename'],
                        item['source']['asset_url'], item['source']['sha256'], item['source']['collection_url'], item['source']['document_url']) == (
                            did, start, end, filename, f'/api/assets/{aid}', digest, collection_url, document_url)
                if 'passage' in item:
                    assert item['passage'] == text
                    match = item['match']
                    if match.get('chunk_char_start') is not None:
                        assert text[match['chunk_char_start']:match['chunk_char_end']] == match['text']
                        assert '\n'.join(pages[s['page_number']][s['char_start']:s['char_end']] for s in match['page_spans']) == match['text']
                references += 1
    evidence = []
    for q in run['questions']:
        for source in q['known_supporting_sources']:
            matching = [r for r in q['results'] if r['source']['original_filename'] == source['filename']
                        and r['page_start'] <= source['page'] <= r['page_end']]
            if matching:
                evidence.append({'question': q['number'], 'filename': source['filename'], 'page': source['page'],
                    'quotes_present_in_returned_passage': any(all(e in r['passage'] for e in source['evidence']) for r in matching)})
    return {'returned_passages': sum(len(q['results']) for q in run['questions']), 'returned_and_candidate_references': references,
            'unique_chunks': len(cache), 'served_asset_hashes': assets, 'label_evidence_checks': evidence}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'benchmarks/results/token-safe-575-reference')
    args = parser.parse_args()
    old_v3, old_v4 = json.loads(OLD_V3.read_text()), json.loads(OLD_V4.read_text())
    dataset = json.loads(V4.read_text())
    before = protected_state()
    tokens = audit_tokens('nara-493468575')
    assert tokens['ok'], tokens['issues']
    captured = {'embedding_inputs': 0, 'rerank_pairs': 0, 'max_embedding_tokens': 0, 'max_pair_tokens': 0}

    def capture(original, tokenizer, kind, maximum):
        def tokenize(inputs, **kwargs):
            actual = original(inputs, **kwargs)
            for runtime, full in zip(actual, tokenizer.encode_batch(inputs), strict=True):
                active = [i for i, mask in zip(runtime.ids, runtime.attention_mask, strict=True) if mask]
                assert active == full.ids, 'actual inference input was truncated or changed'
                captured[kind] += 1
                captured[maximum] = max(captured[maximum], len(active))
            return actual
        return tokenize

    embedder, reranker = model().model, rerank_model().model
    with patch.object(embedder, 'tokenize', capture(embedder.tokenize, embedding_tokenizer(), 'embedding_inputs', 'max_embedding_tokens')), \
         patch.object(reranker, 'tokenize', capture(reranker.tokenize, rerank_tokenizer(), 'rerank_pairs', 'max_pair_tokens')):
        out, errors = evaluate(V3, output_dir=args.output_dir, **SETTINGS)
    run = json.loads((out / 'results.json').read_text())
    assert run['dataset_sha256'] == old_v3['dataset_sha256']
    assert run['embedding'] == old_v3['embedding']
    assert run['corpus']['fingerprint'] == old_v3['corpus']['fingerprint']
    assert run['corpus']['document_count'] == 575 and run['corpus']['chunk_count'] == 578
    for key in ('query_policy', 'text_view', 'query_hint', 'query_preparation'):
        assert run[key] == old_v3[key]
    for key, value in old_v3['retrieval'].items():
        if key != 'sentence_version':
            assert run['retrieval'][key] == value
    for key, value in old_v3['reranking'].items():
        if key != 'initialization_ms':
            assert run['reranking'][key] == value
    for name in ('glossary.py', 'query_policy.py', 'text_views.py', 'retrieval.py', 'query_hints.py'):
        assert run['implementation_sha256'][name] == old_v3['implementation_sha256'][name]
    updated = score_labels(run, dataset)
    fields = {'known_supporting_sources', 'known_source_ranks', 'first_known_rank', 'candidate_known_source_ranks'}
    assert [{k: v for k, v in q.items() if k not in fields} for q in run['questions']] == [
        {k: v for k, v in q.items() if k not in fields} for q in updated['questions']]
    definitions = dataset['evaluation_groups'] + [{'group_id': 'all_50', 'question_numbers': list(range(1, 51))}]
    citations = verify_citations(updated)
    after = protected_state()
    assert before == after
    (out / 'v4-label-score.json').write_text(json.dumps(updated, indent=2, ensure_ascii=False) + '\n')
    (out / 'v4-summary.md').write_text(summary(updated))
    comparison = {'old_v3': str(OLD_V3), 'old_v4': str(OLD_V4), 'settings': SETTINGS,
        'v3': grouped(old_v3, run, definitions), 'v4': grouped(old_v4, updated, definitions),
        'search_errors': errors, 'actual_inference_tokenization': captured, 'corpus_token_audit': tokens,
        'citations': citations, 'protected_state_unchanged': True, 'state_before': before, 'state_after': after,
        'execution': 'one reference inference run; both label versions score identical saved rankings'}
    (out / 'comparison.json').write_text(json.dumps(comparison, indent=2) + '\n')
    print('SAVED', out, flush=True)
    print(json.dumps({k: comparison[k] for k in ('v3', 'v4', 'search_errors', 'actual_inference_tokenization', 'protected_state_unchanged')}, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
