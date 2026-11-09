"""Read-only replay of saved rankings with bounded, separately cited context."""
import copy
import json
import runpy
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from uap_oracle.api import app
from uap_oracle.db import connect
from uap_oracle.evaluate import metrics

from neighbor_context import MAX_ADDED_CHARS, MAX_NEIGHBORS, PROFILE, attach_context, quote_covered

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'benchmarks/results/token-safe-575-reference/20261108T191834108334Z/v4-label-score.json'


def main():
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    sha, protected_state = helpers['sha'], helpers['protected_state']
    baseline = json.loads(SOURCE.read_text())
    prior = json.loads((SOURCE.parent / 'comparison.json').read_text())
    before = protected_state()
    assert before['tables'] == prior['state_after']['tables'], 'index changed since baseline 013'
    assert baseline['dataset_sha256'] == sha((ROOT / 'benchmarks/faa_questions_v4.json').read_bytes())
    frozen_paths = [SOURCE, Path(__file__).resolve(), Path(__file__).with_name('neighbor_context.py'),
                    ROOT / 'benchmarks/neighbor-context-design-20261108.md']
    frozen_hashes = {str(p): sha(p.read_bytes()) for p in frozen_paths}
    by_doc, by_id, pages, sources = defaultdict(list), {}, {}, {}
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        rows = conn.execute('SELECT c.chunk_id,c.document_id,c.chunk_index,c.text,c.page_start,c.page_end,'
            'c.chunking_version,c.metadata FROM chunks c JOIN documents d USING(document_id) '
            "WHERE d.collection_id='nara-493468575' ORDER BY c.document_id,c.chunk_index").fetchall()
        for row in rows:
            chunk = dict(zip(('chunk_id', 'document_id', 'chunk_index', 'text', 'page_start', 'page_end', 'chunking_version', 'metadata'), row))
            by_doc[chunk['document_id']].append(chunk); by_id[chunk['chunk_id']] = chunk
        for did, number, text in conn.execute('SELECT p.document_id,p.page_number,p.text FROM pages p '
            "JOIN documents d USING(document_id) WHERE d.collection_id='nara-493468575'"):
            pages[did, number] = text
        for row in conn.execute('SELECT d.document_id,d.original_filename,a.asset_id,a.sha256,a.storage_uri,'
            'co.catalog_url,d.source_url FROM documents d JOIN collections co USING(collection_id) '
            "JOIN assets a ON a.document_id=d.document_id AND a.asset_type='original_pdf' WHERE d.collection_id='nara-493468575'"):
            sources[row[0]] = row[1:]

    expanded = copy.deepcopy(baseline)
    added_results, added_chunks, added_chars, baseline_chars = 0, 0, 0, 0
    maxima = {'added_chunks_per_result': 0, 'added_characters_per_result': 0, 'source_characters_per_result': 0,
              'source_characters_per_query': 0, 'added_characters_per_query': 0}
    source_checks, question_checks, changed = [], [], []
    for q in expanded['questions']:
        original = next(x for x in baseline['questions'] if x['number'] == q['number'])
        q['results'] = [attach_context(r, by_doc[r['document_id']]) for r in original['results']]
        query_chars, query_extra = 0, 0
        for old, result in zip(original['results'], q['results'], strict=True):
            assert {k: v for k, v in result.items() if k != 'context'} == old
            context = result['context']; amount = context['added_characters']
            baseline_chars += len(result['passage']); added_chars += amount
            added_chunks += len(context['passages']); added_results += bool(context['passages'])
            query_chars += len(result['passage']) + amount; query_extra += amount
            maxima['added_chunks_per_result'] = max(maxima['added_chunks_per_result'], len(context['passages']))
            maxima['added_characters_per_result'] = max(maxima['added_characters_per_result'], amount)
            maxima['source_characters_per_result'] = max(maxima['source_characters_per_result'], len(result['passage']) + amount)
            assert amount <= MAX_ADDED_CHARS and len(context['passages']) <= MAX_NEIGHBORS
            if context['passages']:
                changed.append({'question': q['number'], 'rank': result['rank'], 'filename': result['source']['original_filename'],
                                'primary_chunk_id': result['chunk_id'], 'context': context})
        maxima['source_characters_per_query'] = max(maxima['source_characters_per_query'], query_chars)
        maxima['added_characters_per_query'] = max(maxima['added_characters_per_query'], query_extra)
        # Check each accepted source's literal quotations within exposed page intervals.
        per_file = defaultdict(list)
        for source in q['known_supporting_sources']:
            matches = [r for r in q['results'] if r['source']['original_filename'] == source['filename']]
            if not matches:
                continue
            result = matches[0]; did = result['document_id']
            primary_spans = by_id[result['chunk_id']]['metadata']['page_spans']
            all_spans = primary_spans + [s for c in result['context']['passages'] for s in c['page_spans']]
            text = pages[did, source['page']]
            def covered(spans):
                intervals = [s for s in spans if s['page_number'] == source['page']]
                return all(quote_covered(text, intervals, quote) for quote in source['evidence'])
            check = {'question': q['number'], 'filename': source['filename'], 'page': source['page'],
                     'primary_only': covered(primary_spans), 'with_context': covered(all_spans)}
            assert not check['primary_only'] or check['with_context']
            source_checks.append(check); per_file[source['filename']].append(check)
        def complete_file(items, field):
            filename = items[0]['filename']
            required = [s for s in q['known_supporting_sources'] if s['filename'] == filename]
            return len(items) == len(required) and all(item[field] for item in items)
        question_checks.append({'question': q['number'],
            'primary_only': any(complete_file(v, 'primary_only') for v in per_file.values()),
            'with_context': any(complete_file(v, 'with_context') for v in per_file.values())})
    assert metrics(expanded['questions'], 5) == baseline['metrics']
    assert next(c for c in question_checks if c['question'] == 38) == {'question': 38, 'primary_only': False, 'with_context': True}
    assert next(c for c in question_checks if c['question'] == 46)['with_context']

    # Verify primary and added excerpts against page text and real original assets.
    client = TestClient(app); verified_assets = {}; verified_primary = verified_context = 0
    def verify(item, is_context=False):
        chunk = by_id[item['chunk_id']]; did = chunk['document_id']
        assert did == item['document_id'] and item['passage'] == chunk['text']
        assert (item['page_start'], item['page_end']) == (chunk['page_start'], chunk['page_end'])
        spans = chunk['metadata']['page_spans']
        assert item['passage'] == '\n'.join(pages[did, s['page_number']][s['char_start']:s['char_end']] for s in spans)
        if is_context:
            assert item['page_spans'] == spans and not item['ranked'] and 'score' not in item
        filename, aid, digest, uri, collection_url, document_url = sources[did]
        assert (item['source']['original_filename'], item['source']['asset_url'], item['source']['sha256'],
                item['source']['collection_url'], item['source']['document_url']) == (
                    filename, f'/api/assets/{aid}', digest, collection_url, document_url)
        if aid not in verified_assets:
            response = client.get(f'/api/assets/{aid}')
            assert response.status_code == 200 and sha(response.content) == digest == sha(Path(uri).read_bytes())
            verified_assets[aid] = digest
    for q in expanded['questions']:
        for result in q['results']:
            verify(result); verified_primary += 1
            for context in result['context']['passages']:
                assert context['document_id'] == result['document_id']
                verify(context, True); verified_context += 1
    # Structural probe only: apply the same policy at every position in long 00153.
    long_id = next(did for did, source in sources.items() if source[0] == '237UAP00153.pdf')
    long_probes = []
    for chunk in by_doc[long_id]:
        filename, aid, digest, uri, collection_url, document_url = sources[long_id]
        anchor = {'chunk_id': chunk['chunk_id'], 'document_id': long_id, 'passage': chunk['text'],
            'page_start': chunk['page_start'], 'page_end': chunk['page_end'],
            'source': {'original_filename': filename, 'asset_url': f'/api/assets/{aid}', 'sha256': digest,
                       'collection_url': collection_url, 'document_url': document_url}}
        result = attach_context(anchor, by_doc[long_id])
        for context in result['context']['passages']: verify(context, True)
        long_probes.append(result)
    assert [len(r['context']['passages']) for r in long_probes] == [1, 2, 1]
    after = protected_state()
    assert before == after
    assert frozen_hashes == {str(p): sha(p.read_bytes()) for p in frozen_paths}
    expanded['presentation_experiment'] = {'profile': PROFILE, 'operation': 'offline_postprocess_saved_rankings',
        'source_results': str(SOURCE), 'source_results_sha256': sha(SOURCE.read_bytes()), 'new_inference': False}
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = ROOT / 'benchmarks/results/neighbor-context' / stamp
    output.mkdir(parents=True)
    (output / 'expanded-results.json').write_text(json.dumps(expanded, indent=2, ensure_ascii=False) + '\n')
    report = {'profile': PROFILE, 'source_results': str(SOURCE), 'frozen_files': frozen_hashes,
        'scope': '50 saved questions; no new retrieval/inference; structural long-report probes scored separately',
        'primary_results': verified_primary, 'results_with_context': added_results, 'added_chunks': added_chunks,
        'baseline_source_characters': baseline_chars, 'added_source_characters': added_chars, 'maxima': maxima,
        'source_page_evidence_checks': {'count': len(source_checks), 'primary_only': sum(c['primary_only'] for c in source_checks),
                                      'with_context': sum(c['with_context'] for c in source_checks), 'details': source_checks},
        'questions_with_fully_quote_covered_supporting_filename': {'count': len(question_checks),
            'primary_only': sum(c['primary_only'] for c in question_checks), 'with_context': sum(c['with_context'] for c in question_checks),
            'details': question_checks},
        'known_source_metrics_unchanged': baseline['metrics'], 'changed_results': changed,
        'verified_context_citations': verified_context, 'served_original_assets': len(verified_assets),
        'long_report_structural_probes': long_probes, 'no_ranking_or_model_input_changes': True,
        'protected_state_unchanged': True, 'state_before': before, 'state_after': after}
    (output / 'comparison.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print('SAVED', output)
    print(json.dumps({k: v for k, v in report.items() if k not in (
        'state_before', 'state_after', 'source_page_evidence_checks', 'questions_with_fully_quote_covered_supporting_filename',
        'changed_results', 'long_report_structural_probes', 'frozen_files')}, indent=2))
    print('Source/page quote coverage', report['source_page_evidence_checks']['primary_only'], '->', report['source_page_evidence_checks']['with_context'])
    print('Question complete-filename quote coverage', report['questions_with_fully_quote_covered_supporting_filename']['primary_only'], '->', report['questions_with_fully_quote_covered_supporting_filename']['with_context'])


if __name__ == '__main__':
    main()
