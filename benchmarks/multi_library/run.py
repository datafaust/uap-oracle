"""Sequential, observer-only POST /api/ask benchmark; raw output must stay ignored."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
from time import perf_counter
from unittest.mock import patch
from urllib.request import urlopen

from fastapi.testclient import TestClient
from uap_oracle import api, evaluate
from uap_oracle.answering import model_evidence_view, serialize_model_evidence
from uap_oracle.ask_schemas import Evidence
from uap_oracle.db import connect_library, LIBRARY_COLLECTIONS
from uap_oracle.generation import get_answer_provider


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def identity(row):
    return row['source']['collection_id'], row['chunk_id']


def source_hits(dataset, question, rows):
    # Use the existing evaluator's filename + PDF-page matcher, per library.
    return {key: evaluate.label_ranks([dataset['sources'][key]], [r for r in rows
            if r['source']['collection_id'] == dataset['sources'][key]['collection_id']])[0]['rank']
            for key in question['expected_sources']}


def snapshot():
    result = {}
    for cid in LIBRARY_COLLECTIONS:
        with patch.object(evaluate, 'connect', lambda: connect_library(cid)):
            result[cid] = evaluate.corpus_snapshot(cid)
    return result


class ObservedProvider:
    def __init__(self, delegate, record):
        self.delegate, self.record = delegate, record

    def generate(self, messages, schema):
        self.record['provider_messages'] = messages
        self.record['provider_calls'] += 1
        started = perf_counter()
        try:
            raw = self.delegate.generate(messages, schema)
            self.record['raw_model_output'] = raw
            return raw
        finally:
            self.record['provider_ms'] = (perf_counter() - started) * 1000


def run(dataset_path, output):
    # Protect both databases, including observer/snapshot connections.
    os.environ['PGOPTIONS'] = os.environ.get('PGOPTIONS', '') + ' -c default_transaction_read_only=on'
    # Prevent accidentally committing full responses, prompts, or scans.
    subprocess.run(['git', 'check-ignore', '-q', str(output / 'run.json')], check=True)
    output.mkdir(parents=True, exist_ok=False)
    dataset = json.loads(dataset_path.read_text())
    assert len(dataset['questions']) == 15
    assert all(q['collection_ids'] == list(LIBRARY_COLLECTIONS) for q in dataset['questions'])
    for source in dataset['sources'].values():
        if 'jpg_path' in source:
            assert evaluate.digest(Path(source['jpg_path']).read_bytes()) == source['jpg_sha256']
    delegate = get_answer_provider()
    with urlopen(delegate.base_url + '/api/tags', timeout=10) as response:
        installed = json.load(response)['models']
    model = next(m for m in installed if m['name'] == delegate.model)
    root = Path(__file__).resolve().parents[2]
    run = {'started_at': datetime.now(timezone.utc).isoformat(),
           'git_revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
           'dataset_sha256': evaluate.digest(dataset_path.read_bytes()),
           'implementation_sha256': {name: evaluate.digest((root / 'src/uap_oracle' / name).read_bytes())
                                     for name in ['api.py', 'answering.py', 'retrieval.py', 'generation.py']},
           'provider': {'model': delegate.model, 'digest': model['digest'],
                        'timeout': delegate.timeout, 'max_output_tokens': delegate.max_output_tokens,
                        'temperature': 0, 'num_ctx': 16384, 'think': False},
           'execution': 'Isolated TestClient process; actual HTTP route, real BGE/DB/Qwen; no warm-up or retries.',
           'corpus_before': snapshot(), 'questions': []}
    actual_search = api.search
    with TestClient(api.app) as client:
        try:
            for question in dataset['questions']:
                record = {'number': question['number'], 'searches': [], 'provider_calls': 0}

                def observed_search(*args, **kwargs):
                    started = perf_counter()
                    result = actual_search(*args, **kwargs)
                    record['searches'].append({'collection_id': kwargs['collection_id'],
                        'elapsed_ms': (perf_counter() - started) * 1000, 'response': result})
                    return result

                api.app.dependency_overrides[get_answer_provider] = lambda: ObservedProvider(delegate, record)
                started = perf_counter()
                with patch.object(api, 'search', observed_search):
                    response = client.post('/api/ask', json={key: question[key]
                                           for key in ('question', 'collection_ids')})
                record['total_ms'] = (perf_counter() - started) * 1000
                record['http_status'] = response.status_code
                record['response'] = response.json()
                rows = [r for s in record['searches'] for r in s['response']['results']]
                selected = record['response'].get('evidence', [])
                selected_ids = {identity(r) for r in selected}
                record['candidates'] = [{'collection_id': identity(r)[0], 'chunk_id': r['chunk_id'],
                    'selected': identity(r) in selected_ids,
                    'reason': 'selected' if identity(r) in selected_ids else '10 KB whole-item allocation',
                    'individual_evidence_bytes': len(serialize_model_evidence([Evidence(evidence_id='E-' + hashlib.sha256(
                        json.dumps(list(identity(r)), separators=(',', ':')).encode()).hexdigest(),
                        **{k: r[k] for k in Evidence.model_fields if k != 'evidence_id' and k in r}
                    )],).encode())} for r in rows]
                record['retrieved_source_ranks'] = source_hits(dataset, question, rows)
                record['selected_source_positions'] = source_hits(dataset, question, selected)
                record['api_evidence_bytes'] = len(json.dumps(selected, ensure_ascii=False).encode())
                full = [Evidence.model_validate(item) for item in selected]
                record['evidence_bytes'] = len(serialize_model_evidence(full).encode('utf-8'))
                if record['provider_calls']:
                    sent = json.loads(record['provider_messages'][1]['content'])['evidence']
                    assert sent == [model_evidence_view(item) for item in full]
                    assert len(json.dumps(sent, ensure_ascii=False).encode('utf-8')) == record['evidence_bytes']
                assert record['evidence_bytes'] <= 10000
                assert record['provider_calls'] <= 1
                run['questions'].append(record)
                dump(output / 'run.json', run)  # Preserve completed requests even after a later error.
                print(f"Q{question['number']}: {response.status_code} {record['response'].get('status')} "
                      f"{record['total_ms']/1000:.2f}s; ranks={record['retrieved_source_ranks']} "
                      f"selected={record['selected_source_positions']}", flush=True)
            # Verify recoverability/hash/page spans outside measured answer latency.
            checks = {}
            for record in run['questions']:
                for search in record['searches']:
                    for row in search['response']['results']:
                        url = row['source']['asset_url']
                        if url not in checks:
                            asset = client.get(url)
                            import pymupdf
                            assert asset.status_code == 200
                            assert evaluate.digest(asset.content) == row['source']['sha256']
                            pdf = pymupdf.open(stream=asset.content, filetype='pdf')
                            checks[url] = {'sha256': row['source']['sha256'], 'page_count': len(pdf)}
                            pdf.close()
                        assert checks[url]['sha256'] == row['source']['sha256']
                        assert 1 <= row['page_start'] <= row['page_end'] <= checks[url]['page_count']
            run['asset_checks'] = checks
        finally:
            api.app.dependency_overrides.clear()
            run['corpus_after'] = snapshot()
            run['corpus_unchanged'] = run['corpus_after'] == run['corpus_before']
            run['finished_at'] = datetime.now(timezone.utc).isoformat()
            dump(output / 'run.json', run)
    assert run['corpus_unchanged']
    assert len(run['questions']) == 15


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--questions', type=Path, default=Path('benchmarks/multi_library/questions.json'))
    parser.add_argument('--output', type=Path, required=True, help='New directory under data/ or benchmarks/results/')
    args = parser.parse_args()
    run(args.questions, args.output)
