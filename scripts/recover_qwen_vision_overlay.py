"""File-only recovery of the 72 validated overlay pages; local Ollama only.

Default: validate and rebuild review. --execute: at most --batch-size sequential
requests. Failed/ambiguous requests require operator investigation, never retry.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
import socket
import statistics

from PIL import __version__ as pillow_version
import bluebook_image_recovery_overlay as overlay
import evaluate_qwen_vision_ocr as experiment
import recover_qwen_vision_ocr as recovery


def local_connections_only():
    original = socket.socket.connect
    def connect(sock, address):
        if address != ('127.0.0.1', 11434):
            raise RuntimeError('Only local Ollama connections permitted')
        return original(sock, address)
    socket.socket.connect = connect


def checked_overlay(root, data, overlay_dir, previous, saved):
    encoded, ready = overlay.build(root, data,
        root / 'docs/bluebook-sampling/bluebook-50-progress.csv', previous, saved)
    assert (overlay_dir / 'overlay.json').read_bytes() == encoded, 'Overlay changed'
    assert (overlay_dir / 'source-readiness.csv').read_bytes() == ready
    binding = json.loads((overlay_dir / 'binding.json').read_bytes())
    assert binding['overlay_sha256'] == overlay.api.digest(encoded)
    assert binding['readiness_sha256'] == overlay.api.digest(ready)
    assert (root / 'docs/bluebook-sampling/bluebook-image-recovery-binding-20261124.json').read_bytes() == (overlay_dir / 'binding.json').read_bytes()
    rows = json.loads(encoded)['rows']
    assert {r['object_id'] for r in rows if r['recovery_readiness'] == 'eligible_separate_authorization'} == overlay.recovered_ids()
    return rows


def reconcile(rows, output, data):
    for row in rows:
        row['source_bytes_verified'] = experiment.validate_row(row, data)
        if row['object_id'] not in overlay.recovered_ids():
            row['recovery_state'] = ('previous_saved' if row['recovery_readiness'] == 'previous_saved_review_hold' else 'recovered_saved')
            continue
        assert row['source_bytes_verified']
        obj = row['object_id']
        if (output / f'{obj}.json').exists():
            result = json.loads((output / f'{obj}.json').read_bytes())
            if not result.get('success'):
                row['recovery_state'] = 'failed_no_automatic_retry'
            else:
                recovery.validate_saved(row, output, data)
                assert result['source_mapping']['object_id'] == obj
                assert result['source_mapping']['image_sha256'] == row['image_sha256']
                assert result['run_sha256'] == experiment.sha(output / 'run.json')
                for key in ('case_naid', 'object_id', 'case_page_number', 'image_sha256', 'ocr_sha256'):
                    assert result['source_mapping'][key] == row[key]
                assert result['response'].get('model') == experiment.MODEL
                assert result['response'].get('message', {}).get('role') == 'assistant'
                assert result['response'].get('done_reason') in ('stop', 'length')
                assert result['response']['message']['content'].strip()
                row['recovery_state'] = 'recovered_saved'
        elif (output / f'{obj}.started.json').exists():
            row['recovery_state'] = 'ambiguous_interruption_no_automatic_retry'
        else:
            row['recovery_state'] = 'eligible'
    return rows


def infer_batch(rows, data, output, batch_size):
    holds = [r for r in rows if r['recovery_state'] in
             ('failed_no_automatic_retry', 'ambiguous_interruption_no_automatic_retry')]
    assert not holds, 'Failed or ambiguous request: stop for operator investigation'
    selected = [r for r in rows if r['recovery_state'] == 'eligible'][:batch_size]
    for row in selected:
        recovery.infer(row, data, output)
        result = json.loads((output / f"{row['object_id']}.json").read_bytes())
        assert result['success'], 'Inference failed; stopping without retry'
        response = result['response']
        assert response.get('model') == experiment.MODEL, 'Unexpected response model'
        assert response.get('message', {}).get('role') == 'assistant', 'Unexpected role'
        assert response.get('done_reason') in ('stop', 'length'), 'Unexpected model completion'
        assert response['message']['content'].strip(), 'Empty model output'
    return len(selected)


def render(rows, data, output, previous, saved):
    folders = {r['object_id']: previous if r['recovery_readiness'] == 'previous_saved_review_hold' else saved
               for r in rows if r['object_id'] not in overlay.recovered_ids()}
    notes_path = output / 'visual-triage.json'
    notes = json.loads(notes_path.read_bytes()) if notes_path.exists() else {}
    entries = recovery.review(rows, previous, output, data, folders, notes)
    new = [r for r in entries if r['object_id'] in overlay.recovered_ids()]
    latencies = [r['wall_seconds'] for r in new]
    states = Counter(r['recovery_state'] for r in rows if r['object_id'] in overlay.recovered_ids())
    attempted = sum((output / f'{obj}.started.json').exists() or (output / f'{obj}.json').exists()
                    for obj in overlay.recovered_ids())
    summary = dict(attempted=attempted, completed=len(new),
        failed=states['failed_no_automatic_retry'], ambiguous=states['ambiguous_interruption_no_automatic_retry'],
        remaining=72-len(new), states=dict(states), pages_awaiting_human_review=len(entries),
        new_output_kinds=dict(Counter('model_reports_no_readable_text' if r['transcript'].strip() == '[NO READABLE TEXT]'
            else 'repetition_failure' if 'excessive_repetition' in r['quality_warnings'] else 'candidate_text' for r in new)),
        new_warnings=dict(Counter(f for r in new for f in r['quality_warnings'].split('; ') if f)),
        page_kinds=dict(Counter(r['page_kind'] for r in new)),
        total_wall_seconds=sum(latencies), median_wall_seconds=statistics.median(latencies) if latencies else None,
        all_candidates_wall_seconds=sum(r['wall_seconds'] for r in entries),
        per_page=[{k:r[k] for k in ('object_id','wall_seconds','quality_warnings','page_kind')} for r in new])
    recovery.atomic_json(output / 'summary.json', summary)
    recovery.atomic_json(output / 'reconciliation.json', rows)
    print(json.dumps({k:v for k,v in summary.items() if k != 'per_page'}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--overlay', type=Path, default=Path('data/acquisition/bluebook-50/audits/image-recovery-overlay-20261124'))
    parser.add_argument('--batch-size', type=int, default=10)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    assert 1 <= args.batch_size <= 10
    root = Path.cwd().resolve(); data = root / 'data'; output = args.output.resolve()
    previous = data / 'experiments/vision-ocr/evaluation-20261124/live'
    saved = data / 'experiments/vision-ocr/recovery-20261124'
    assert output.is_relative_to(data / 'experiments/vision-ocr')
    assert not any(output.is_relative_to(p) or p.is_relative_to(output) for p in (previous.parent, saved))
    output.mkdir(parents=True, exist_ok=True)
    local_connections_only()
    with (output / '.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        protected = experiment.snapshot(data, output)
        extra = {str(p): {'sha256':experiment.sha(p), 'mtime_ns':p.stat().st_mtime_ns}
            for folder in (previous.parent, saved, root / 'docs/bluebook-sampling', root / 'config')
            for p in folder.rglob('*') if p.is_file() and 'chrome-profile' not in p.parts}
        before = dict(source=protected, previous_and_manifests=extra)
        if not (output / 'protected-before.json').exists():
            experiment.save(output / 'protected-before.json', before)
        assert json.loads((output / 'protected-before.json').read_bytes()) == before
        try:
            rows = checked_overlay(root, data, args.overlay.resolve(), previous, saved)
            rows = reconcile(rows, output, data)
            old_run = json.loads((previous / 'run.json').read_bytes())
            config = dict(model=old_run['model'], prompt=experiment.PROMPT, options=experiment.OPTIONS,
                think=False, stream=False, pillow=pillow_version, inventory_sha256=experiment.sha(root / 'docs/bluebook-sampling/bluebook-50-progress.csv'),
                overlay_sha256=experiment.sha(args.overlay / 'overlay.json'), binding_sha256=experiment.sha(args.overlay / 'binding.json'),
                previous_run_sha256=experiment.sha(previous / 'run.json'), saved_run_sha256=experiment.sha(saved / 'run.json'),
                scripts_sha256={p:experiment.sha(root / 'scripts' / p) for p in
                    ('recover_qwen_vision_overlay.py','recover_qwen_vision_ocr.py','evaluate_qwen_vision_ocr.py','bluebook_image_recovery_overlay.py')})
            assert old_run['prompt'] == config['prompt'] and old_run['options'] == config['options']
            assert old_run['think'] is False and old_run['stream'] is False
            if (output / 'run.json').exists():
                assert json.loads((output / 'run.json').read_bytes()) == config, 'Run configuration changed'
            elif args.execute:
                experiment.save(output / 'run.json', config)
            if args.execute and any(r['recovery_state'] == 'eligible' for r in rows):
                model = next(m for m in experiment.local_api('tags')['models'] if m['name'] == experiment.MODEL)
                assert model['digest'] == old_run['model']['digest'], 'Model revision changed'
                assert 'vision' in experiment.local_api('show', {'model':experiment.MODEL})['capabilities']
                batch = output / f"batch-{len(list(output.glob('batch-*.json')))+1:03d}.json"
                experiment.save(batch, dict(started_utc=datetime.now(timezone.utc).isoformat(),
                    model=model, ollama_version=experiment.local_api('version'),
                    run_sha256=experiment.sha(output / 'run.json'),
                    object_ids=[r['object_id'] for r in rows if r['recovery_state'] == 'eligible'][:args.batch_size]))
                infer_batch(rows, data, output, args.batch_size)
        finally:
            try:
                if 'rows' in locals():
                    render(reconcile(rows, output, data), data, output, previous, saved)
            finally:
                assert experiment.snapshot(data, output) == protected, 'Protected source evidence changed'
                assert all(experiment.sha(Path(p)) == v['sha256'] and Path(p).stat().st_mtime_ns == v['mtime_ns'] for p,v in extra.items())
                recovery.atomic_json(output / 'preservation.json', dict(protected_files=len(protected)+len(extra), changed=[]))


if __name__ == '__main__':
    main()
