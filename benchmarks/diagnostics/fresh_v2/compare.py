"""Frozen twenty-query comparison. No writes to the collection or model selection.

Run from repository root: HF_HUB_OFFLINE=1 uv run python benchmarks/diagnostics/fresh_v2/compare.py
Raw responses are flushed after each query; failed/partial runs are never reused.
"""
import inspect
import json
import math
import os
import platform
import random
import runpy
import subprocess
import traceback
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter

os.environ['HF_HUB_OFFLINE'] = '1'
from uap_oracle.api import search
from uap_oracle.db import connect
from uap_oracle.embeddings import model, model_version
from uap_oracle.evaluate import corpus_snapshot, digest, label_ranks, metrics, validate_dataset
from uap_oracle.rerank import rerank_model, reranker_identity
from uap_oracle.settings import MODEL_CACHE, MODEL_DIM, MODEL_NAME
from uap_oracle.token_audit import audit_tokens
import pymupdf

ROOT = Path(__file__).resolve().parents[3]
INPUT = ROOT / 'benchmarks/faa_questions_fresh_v2.json'
EXPECTED = 'c20e54402c2f8d8795d03cbf152afa482c53e15cd966830bbba036be4c6dbb4a'
REFERENCE = dict(glossary='aviation-v1', retrieval='narrative-sentences', reranker='minilm-v1',
                 candidate_limit=10, query_policy='follow-flights-v1',
                 text_view='reviewed-spacing-v1', query_hint='aviation-v1')
BASELINE = dict(glossary='aviation-v1', retrieval='narrative', reranker='off', candidate_limit=10,
                query_policy='off', text_view='original', query_hint='off')


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def latency(values):
    ordered = sorted(values)
    return dict(n=len(values), p50=median(ordered), p95=ordered[math.ceil(.95 * len(ordered)) - 1],
                mean=sum(ordered) / len(ordered), p95_method='nearest rank ceil(.95*n)')


def evidence_checks(q):
    checks = []
    for source in q['known_supporting_sources']:
        matching = [r for r in q['results'] if r['source']['original_filename'] == source['filename']
                    and r['page_start'] <= source['page'] <= r['page_end']]
        checks.append(dict(filename=source['filename'], page=source['page'], source_hit=bool(matching),
                           complete=any(all(e in r['passage'] for e in source['evidence']) for r in matching)))
    return checks


def group_summary(records):
    m = metrics(records, 5)
    m['latency_ms'] = latency([q['elapsed_ms'] for q in records])
    m['questions_with_complete_accepted_evidence'] = sum(any(c['complete'] for c in evidence_checks(q)) for q in records)
    m['accepted_source_records_complete'] = sum(c['complete'] for q in records for c in evidence_checks(q))
    m['accepted_source_records_matched'] = sum(c['source_hit'] for q in records for c in evidence_checks(q))
    candidates = [q.get('candidate_known_source_ranks', []) for q in records]
    m['candidate_pool'] = None if not any(candidates) else dict(
        known_source_hit_rate=sum(any(s['rank'] for s in c) for c in candidates) / len(records),
        mean_known_source_coverage=sum(sum(bool(s['rank']) for s in c) / len(c) if c else 0 for c in candidates) / len(records))
    return m


def audit_sources(dataset):
    validate_dataset(dataset)
    checked = []
    with connect() as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        for q in dataset['questions']:
            for s in q['known_supporting_sources']:
                rows = conn.execute("SELECT d.document_id,d.sha256,d.page_count,a.asset_id,a.sha256,a.storage_uri,p.text,p.extraction_method,p.extraction_status "
                    "FROM documents d JOIN assets a USING(document_id) JOIN pages p USING(document_id) "
                    "WHERE d.collection_id=%s AND d.original_filename=%s AND p.page_number=%s AND a.asset_type='original_pdf'",
                    (dataset['collection_id'], s['filename'], s['page'])).fetchall()
                assert len(rows) == 1
                did, dhash, count, aid, ahash, uri, text, method, status = rows[0]
                original = ROOT / 'data/raw/nara/493468575/pdfs' / s['filename']
                actual = digest(Path(uri).read_bytes())
                assert actual == dhash == ahash == s['sha256'] == digest(original.read_bytes())
                with pymupdf.open(uri) as pdf:
                    assert len(pdf) == count and pdf[s['page']-1].get_text(sort=True) == text
                assert method == 'native_pdf' and status == 'ok'
                assert all(e in text for e in s['evidence'])
                spans = s.get('evidence_spans', [])
                if spans:
                    assert len(spans) == len(s['evidence'])
                    for span, quote in zip(spans, s['evidence'], strict=True):
                        assert span['page_number'] == s['page']
                        assert text[span['char_start']:span['char_end']] == quote
                chunks = conn.execute('SELECT chunk_id,text,page_start,page_end FROM chunks WHERE document_id=%s', (did,)).fetchall()
                checked.append(dict(question=q['number'], filename=s['filename'], page=s['page'], sha256=actual,
                    document_id=did, asset_url=f'/api/assets/{aid}', evidence=s['evidence'], evidence_spans=spans,
                    chunk_evidence_coverage=[dict(chunk_id=c[0], evidence_present=[e in c[1] for e in s['evidence']]) for c in chunks]))
    return checked


def review_packet(dataset, runs, sources, folder):
    """Deduplicate exact query/chunk/passage appearances across arms and repetitions."""
    mapping, cards = [], []
    with connect() as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        spans = dict(conn.execute("SELECT chunk_id,metadata->'page_spans' FROM chunks"))
    rng = random.Random(20261109)
    for q in dataset['questions']:
        unique = {}
        for arm, repetitions in runs.items():
            for rep, run in enumerate(repetitions, 1):
                record = next(r for r in run['questions'] if r['number'] == q['number'])
                for rank, result in enumerate(record['results'], 1):
                    key = (result['chunk_id'], result['passage'])
                    entry = unique.setdefault(key, dict(result=result, appearances=[]))
                    entry['appearances'].append(dict(configuration=arm, repetition=rep, rank=rank,
                        score=result['score'], rerank_score=result.get('rerank_score')))
        entries = list(unique.values())
        rng.shuffle(entries)
        for i, entry in enumerate(entries, 1):
            r = entry['result']
            rid = f"Q{q['number']:02d}-P{i:02d}"
            cards.append(dict(review_id=rid, question_number=q['number'], question=q['question'],
                relevance_criteria=q['relevance_criteria'], chunk_id=r['chunk_id'], document_id=r['document_id'],
                passage=r['passage'], page_start=r['page_start'], page_end=r['page_end'],
                page_spans=spans[r['chunk_id']], source=r['source'], extraction_ok=r['extraction_ok'],
                judgment='ambiguous/unjudged', rationale='', reviewer_identity='', reviewed_at='', contradiction_flag=None))
            mapping.append(dict(review_id=rid, appearances=entry['appearances']))
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / 'packet.json', dict(instructions='Judge the displayed passage against the question and criteria. Accepted source labels do not grade retrieved passages. Unlisted sources remain unjudged. Do not consult the separate mapping before grading.',
        judgment_choices=['full support', 'partial support', 'unsupported', 'ambiguous/unjudged'],
        accepted_supporting_evidence=sources, passages=cards))
    save(folder / 'mapping-private.json', mapping)
    lines = ['# Blinded FAA passage review', '',
        'Judge only displayed passage support: **full support / partial support / unsupported / ambiguous/unjudged**. '
        'Record rationale, reviewer identity and date. Flag contradictions separately. '
        'Accepted evidence provides a source anchor, not a grade for any card; unlisted sources may also support the query. '
        'Source assertions are not verified findings. Card order is shuffled; exact duplicates within each question appear once. '
        'Do not consult `mapping-private.json` or the benchmark report before grading.', '',
        'All cards initially remain ambiguous/unjudged; no assistant grades are entered. Asset routes use the local API base URL.', '']
    for q in dataset['questions']:
        lines += [f"## Q{q['number']}: {q['question']}", '', q['relevance_criteria'], '', 'Accepted supporting evidence (not exhaustive):', '']
        for s in sources:
            if s['question'] == q['number']:
                lines += [f"{s['filename']} PDF page {s['page']}; SHA-256 `{s['sha256']}`; [original PDF]({s['asset_url']}).", '',
                          '```text', '\n\n'.join(s['evidence']), '```', '']
        for c in cards:
            if c['question_number'] != q['number']:
                continue
            lines += [f"### {c['review_id']}", '',
                f"{c['source']['original_filename']}; PDF pages {c['page_start']}–{c['page_end']}; [original PDF]({c['source']['asset_url']}).", '',
                f"SHA-256: `{c['source']['sha256']}`. Chunk: `{c['chunk_id']}`.", '',
                f"Original page character spans (end exclusive): `{json.dumps(c['page_spans'])}`.", '',
                '```text', c['passage'], '```', '',
                'Judgment: ☐ full support ☐ partial support ☐ unsupported ☐ ambiguous/unjudged', '',
                'Rationale: ____________________', '', 'Contradiction flag: ______', '',
                'Reviewer identity: ____________________  Date: __________', '']
    (folder / 'packet.md').write_text('\n'.join(lines))
    return dict(unique_query_passages=len(cards), human_judged=0, judgment_coverage=0,
                ranked_appearances=sum(len(m['appearances']) for m in mapping))


def main():
    raw = INPUT.read_bytes()
    assert digest(raw) == EXPECTED, 'Frozen dataset hash mismatch; inspect discrepancy before inference'
    dataset = json.loads(raw)
    assert [q['number'] for q in dataset['questions']] == list(range(1, 21))
    assert dataset['questions'][-1]['known_supporting_sources'][0]['filename'] == '237UAP00521.pdf'
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = ROOT / 'benchmarks/results/fresh-v2-defaults-vs-reference' / stamp
    out.mkdir(parents=True, exist_ok=False)
    print('ARTIFACTS', out, flush=True)
    helpers = runpy.run_path(str(ROOT / 'benchmarks/diagnostics/token_budget/evaluate_reference.py'))
    # Reuse the existing table/asset/raw-input fingerprint and extend to all
    # historical datasets, diagnostic code, model bytes and configuration inputs.
    def state():
        result = helpers['protected_state']()
        paths = set(ROOT.glob('benchmarks/**/*.py')) | set(ROOT.glob('benchmarks/*.json')) | set(ROOT.glob('benchmarks/proposals/*'))
        paths |= set(ROOT.glob('tests/*.py'))
        paths |= {p for p in MODEL_CACHE.rglob('*') if p.is_file() and '.locks' not in p.parts}
        paths |= set(ROOT.glob('config/*'))
        paths |= {ROOT / 'AGENTS.md', ROOT / 'overview.md'}
        result['additional_files'] = {str(p): digest(p.read_bytes()) for p in sorted(paths) if p.is_file()}
        return result
    try:
        before = state()
        save(out / 'state-before.json', before)
        sources = audit_sources(dataset)
        save(out / 'source-audit.json', sources)
        print('SOURCE AUDIT PASSED', len(sources), flush=True)
        defaults = {key: inspect.signature(search).parameters[key].default for key in REFERENCE}
        configs = dict(defaults=defaults, reference=REFERENCE)
        manifest = dict(started_at=datetime.now(timezone.utc).isoformat(), dataset_sha256=EXPECTED,
            configurations=configs, defaults_differ_from_baseline_014=defaults != BASELINE,
            signature={k: str(p.default) for k, p in inspect.signature(search).parameters.items()},
            shared=dict(limit=5, collection_id=dataset['collection_id'], context='off'),
            timing='Three untimed Q1 warmups per configuration; five timed full twenty-question repetitions. Odd repetitions defaults/reference; even reference/defaults. perf_counter around only search(), in process; JSON/scoring/audits outside timer. p95 nearest rank. No HTTP or load-test claim.',
            runtime=dict(python=platform.python_version(), platform=platform.platform(), cpu=Path('/proc/cpuinfo').read_text().split('model name')[1].split('\n')[0],
                packages={p: version(p) for p in ('fastembed','onnxruntime','tokenizers','fastapi','psycopg','pymupdf')},
                offline=True, reranker_batch_size=16, process_snapshot=subprocess.check_output(['ps','-eo','pid,comm,args'], text=True)),
            git_revision=subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip(),
            git_status=subprocess.check_output(['git','status','--short'], text=True),
            implementation_sha256=before['files'], extra_fingerprints=before['additional_files'])
        save(out / 'manifest.json', manifest)
        (out / 'dataset.json').write_bytes(raw)
        started = perf_counter()
        embedding = model()
        encoder = rerank_model()
        initialization_ms = (perf_counter() - started) * 1000
        corpus = corpus_snapshot(dataset['collection_id'])
        assert sum(e['count'] for e in corpus['embeddings'] if (e['model'],e['version'],e['dimension']) == (MODEL_NAME,model_version(),MODEL_DIM)) == corpus['chunk_count']
        manifest['corpus'] = corpus
        manifest['embedding'] = dict(model=MODEL_NAME, version=model_version(), dimension=MODEL_DIM)
        manifest['reranker'] = reranker_identity('minilm-v1')
        manifest['model_initialization_ms'] = initialization_ms
        manifest['runtime']['sessions'] = {}
        for name, instance in [('embedding', embedding), ('reranker', encoder)]:
            session = instance.model.model
            opts = session.get_session_options()
            manifest['runtime']['sessions'][name] = dict(providers=session.get_providers(), intra_op_threads=opts.intra_op_num_threads,
                inter_op_threads=opts.inter_op_num_threads, execution_mode=str(opts.execution_mode), model_dir=str(instance.model._model_dir))
        save(out / 'manifest.json', manifest)
        print('TOKEN AUDIT', flush=True)
        started = perf_counter()
        tokens = audit_tokens(dataset['collection_id'])
        tokens['audit_elapsed_ms'] = (perf_counter() - started) * 1000
        save(out / 'token-audit.json', tokens)
        assert tokens['ok'], tokens['issues']
        for arm, config in configs.items():
            warmups = []
            for i in range(3):
                started = perf_counter()
                response = search(q=dataset['questions'][0]['question'], limit=5, collection_id=dataset['collection_id'], context='off', **config)
                warmups.append(dict(warmup=i+1, elapsed_ms=(perf_counter()-started)*1000, response=response))
                save(out / f'warmups-{arm}.json', warmups)
            print('WARMUPS COMPLETE', arm, flush=True)
        runs = {arm: [] for arm in configs}
        for rep in range(1, 6):
            order = ['defaults','reference'] if rep % 2 else ['reference','defaults']
            for arm in order:
                print('TIMED', rep, arm, flush=True)
                run = dict(configuration=arm, repetition=rep, order=order, questions=[])
                path = out / f'rep-{rep}-{arm}'
                path.mkdir()
                with (path / 'responses.jsonl').open('x') as stream:
                    for q in dataset['questions']:
                        record = {**q, 'status':'ok', 'results':[], 'reranking':{}}
                        started = perf_counter()
                        try:
                            response = search(q=q['question'], limit=5, collection_id=dataset['collection_id'], context='off', **configs[arm])
                            elapsed = (perf_counter()-started)*1000
                            record.update(response)
                        except Exception as exc:
                            elapsed = (perf_counter()-started)*1000
                            record.update(status='error', error=f'{type(exc).__name__}: {exc}', traceback=traceback.format_exc())
                        record['elapsed_ms'] = elapsed
                        stream.write(json.dumps(record, ensure_ascii=False)+'\n')
                        stream.flush()
                        record['known_source_ranks'] = label_ranks(q['known_supporting_sources'], record['results'])
                        record['first_known_rank'] = min((s['rank'] for s in record['known_source_ranks'] if s['rank']), default=None)
                        if arm == 'reference':
                            record['candidate_known_source_ranks'] = label_ranks(q['known_supporting_sources'], record['reranking'].get('candidates', []))
                        run['questions'].append(record)
                run['metrics'] = group_summary(run['questions'])
                save(path / 'results.json', run)
                runs[arm].append(run)
        # All inference is complete before citation/asset/native-text verification.
        citations = {}
        for arm, repetitions in runs.items():
            for rep, run in enumerate(repetitions, 1):
                citations[f'{arm}-{rep}'] = helpers['verify_citations'](run)
        asset_ids = set().union(*(set(c['served_asset_hashes']) for c in citations.values()))
        fresh_pages = 0
        with connect() as conn:
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            for aid in sorted(asset_ids):
                uri, did, ahash, dhash = conn.execute('SELECT a.storage_uri,a.document_id,a.sha256,d.sha256 FROM assets a JOIN documents d USING(document_id) WHERE asset_id=%s', (aid,)).fetchone()
                assert ahash == dhash == digest(Path(uri).read_bytes())
                with pymupdf.open(uri) as pdf:
                    for number, text, method in conn.execute('SELECT page_number,text,extraction_method FROM pages WHERE document_id=%s', (did,)):
                        assert method == 'native_pdf' and pdf[number-1].get_text(sort=True) == text
                        fresh_pages += 1
        save(out / 'citations.json', dict(runs=citations, unique_assets=len(asset_ids), fresh_native_pages=fresh_pages))
        groups = dict(ordinary=list(range(1,11)), harder=list(range(11,21)), all=list(range(1,21)))
        comparison = dict(groups={}, questions=[], ranking_variability={}, input_sha256=EXPECTED)
        for group, numbers in groups.items():
            comparison['groups'][group] = {arm: group_summary([q for q in repetitions[0]['questions'] if q['number'] in numbers]) for arm, repetitions in runs.items()}
            for arm, repetitions in runs.items():
                comparison['groups'][group][arm]['warm_latency_ms'] = latency([q['elapsed_ms'] for r in repetitions for q in r['questions'] if q['number'] in numbers])
        for arm, repetitions in runs.items():
            variability = []
            for i, q in enumerate(dataset['questions']):
                lists = [[r['chunk_id'] for r in run['questions'][i]['results']] for run in repetitions]
                pools = [[r['chunk_id'] for r in run['questions'][i]['reranking'].get('candidates', [])] for run in repetitions]
                variability.append(dict(number=q['number'], distinct_rankings=len({tuple(x) for x in lists}), distinct_candidate_pools=len({tuple(x) for x in pools}),
                                        first_known_ranks=[run['questions'][i]['first_known_rank'] for run in repetitions]))
            comparison['ranking_variability'][arm] = variability
        for i, q in enumerate(dataset['questions']):
            a, b = (runs[arm][0]['questions'][i] for arm in ('defaults','reference'))
            pool = b.get('candidate_known_source_ranks', [])
            comparison['questions'].append(dict(number=q['number'], question=q['question'],
                defaults_rank=a['first_known_rank'], reference_rank=b['first_known_rank'],
                reference_candidate_sources=pool, defaults_evidence=evidence_checks(a), reference_evidence=evidence_checks(b),
                diagnosis='retained' if b['first_known_rank'] else ('demoted' if any(s['rank'] for s in pool) else 'candidate_absent'),
                defaults_sources=[r['source']['original_filename'] for r in a['results']], reference_sources=[r['source']['original_filename'] for r in b['results']]))
        review = ROOT / 'benchmarks/reviews' / f'fresh-v2-{stamp}'
        comparison['review'] = review_packet(dataset, runs, sources, review)
        comparison['review_path'] = str(review.relative_to(ROOT))
        after = state()
        save(out / 'state-after.json', after)
        comparison['protected_state_unchanged'] = before == after
        assert before == after, 'Protected state changed'
        assert digest(INPUT.read_bytes()) == EXPECTED
        comparison['corpus_unchanged'] = corpus_snapshot(dataset['collection_id']) == corpus
        assert comparison['corpus_unchanged']
        save(out / 'comparison.json', comparison)
        print('COMPLETE', out, flush=True)
        print(json.dumps(comparison['groups'], indent=2), flush=True)
    except BaseException:
        (out / 'failure.txt').write_text(traceback.format_exc())
        raise


if __name__ == '__main__':
    main()
