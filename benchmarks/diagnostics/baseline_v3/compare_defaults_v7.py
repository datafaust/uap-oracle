"""Read-only v7 API-default/reference comparison; no retrieval tuning."""
import inspect
import json
import runpy
from datetime import datetime, timezone
from pathlib import Path

import pymupdf

from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.evaluate import evaluate, metrics
from uap_oracle.token_audit import audit_tokens

ROOT = Path(__file__).resolve().parents[3]
QUESTIONS = ROOT / 'benchmarks/faa_questions_v7.json'
REFERENCE = dict(glossary='aviation-v1', retrieval='narrative-sentences',
                 reranker='minilm-v1', candidate_limit=10,
                 query_policy='follow-flights-v1', text_view='reviewed-spacing-v1',
                 query_hint='aviation-v1')


def main():
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    dataset = json.loads(QUESTIONS.read_text())
    out = ROOT / 'benchmarks/results/defaults-vs-reference-v7' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True)
    frozen = {str(p): helpers['sha'](p.read_bytes()) for p in (QUESTIONS, Path(__file__).resolve())}
    defaults = {key: inspect.signature(search).parameters[key].default for key in REFERENCE}
    before = helpers['protected_state']()
    manifest = dict(dataset=str(QUESTIONS), frozen_files=frozen, defaults=defaults, reference=REFERENCE,
                    context='off', limit=5, order=['defaults', 'reference'],
                    timing='Three untimed warmups per arm; one sequential uninstrumented run per arm, in process; no load-test claim.',
                    scope='Known-label metrics and exact accepted-quote presence, not human-graded precision or answer accuracy.')
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('FROZEN', out, flush=True)
    audit = audit_tokens(dataset['collection_id'])
    (out / 'token-audit.json').write_text(json.dumps(audit, indent=2) + '\n')
    assert audit['ok'], audit['issues']
    for name, settings in [('defaults', defaults), ('reference', REFERENCE)]:
        print('WARMUP', name, flush=True)
        for _ in range(3):
            search(q=dataset['questions'][0]['question'], limit=5,
                   collection_id=dataset['collection_id'], context='off', **settings)
    runs, folders = {}, {}
    for name, settings in [('defaults', defaults), ('reference', REFERENCE)]:
        print('EVALUATE', name, flush=True)
        folder, errors = evaluate(QUESTIONS, limit=5, output_dir=out / name, **settings)
        folders[name] = str(folder.relative_to(ROOT))
        runs[name] = json.loads((folder / 'results.json').read_text())
        assert not errors, (name, errors)
    assert runs['defaults']['corpus'] == runs['reference']['corpus']
    assert runs['defaults']['dataset_sha256'] == runs['reference']['dataset_sha256']
    citations = {}
    for name, run in runs.items():
        print('VERIFY CITATIONS', name, flush=True)
        citations[name] = helpers['verify_citations'](run)
    # Independently compare stored page text to fresh native extraction of every
    # returned/candidate source PDF. No visual review or new relevance judgments.
    asset_ids = set().union(*(set(c['served_asset_hashes']) for c in citations.values()))
    pages_checked = 0
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for aid in sorted(asset_ids):
            uri, did = conn.execute('SELECT storage_uri,document_id FROM assets WHERE asset_id=%s', (aid,)).fetchone()
            with pymupdf.open(uri) as pdf:
                for number, text, method in conn.execute('SELECT page_number,text,extraction_method FROM pages WHERE document_id=%s', (did,)):
                    assert method == 'native_pdf', (aid, number, method)
                    assert pdf[number - 1].get_text(sort=True) == text, (aid, number)
                    pages_checked += 1
    by_arm = {name: {q['number']: q for q in run['questions']} for name, run in runs.items()}
    comparisons = []
    for q in dataset['questions']:
        a, b = (by_arm[name][q['number']] for name in ('defaults', 'reference'))
        comparisons.append(dict(number=q['number'], question=q['question'],
            defaults_rank=a['first_known_rank'], reference_rank=b['first_known_rank'],
            defaults_top=a['results'][0]['source']['original_filename'],
            reference_top=b['results'][0]['source']['original_filename'],
            defaults_sources=[r['source']['original_filename'] for r in a['results']],
            reference_sources=[r['source']['original_filename'] for r in b['results']]))
    grouped = {}
    for group in dataset['evaluation_groups']:
        numbers = group['question_numbers']
        grouped[group['group_id']] = {name: metrics([q for q in run['questions'] if q['number'] in numbers], 5)
                                      for name, run in runs.items()}
    after = helpers['protected_state']()
    assert before == after, 'Protected state changed'
    assert frozen == {p: helpers['sha'](Path(p).read_bytes()) for p in frozen}
    report = dict(manifest=manifest, runs=folders, metrics={name: run['metrics'] for name, run in runs.items()},
                  latency_ms={name: run['latency_ms'] for name, run in runs.items()},
                  candidate_pool_metrics=runs['reference']['candidate_pool_metrics'],
                  gains=[q['number'] for q in comparisons if q['reference_rank'] and not q['defaults_rank']],
                  losses=[q['number'] for q in comparisons if q['defaults_rank'] and not q['reference_rank']],
                  common_misses=[q['number'] for q in comparisons if not q['defaults_rank'] and not q['reference_rank']],
                  groups=grouped, questions=comparisons, citations=citations,
                  fresh_native_pdf_pages_checked=pages_checked, unique_assets_checked=len(asset_ids),
                  protected_state_unchanged=True, state_before=before, state_after=after)
    (out / 'comparison.json').write_text(json.dumps(report, indent=2) + '\n')
    print('SAVED', out, flush=True)
    print(json.dumps({key: report[key] for key in ('metrics', 'latency_ms', 'gains', 'losses', 'common_misses',
                                                  'unique_assets_checked', 'fresh_native_pdf_pages_checked')}, indent=2))


if __name__ == '__main__':
    main()
