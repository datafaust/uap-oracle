"""Local-only resumable recovery/review of the approved Blue Book null-OCR set.

Default is reconciliation/review only. --execute permits sequential local Ollama
inference. Never retries a started request, including an ambiguous interruption.
"""
import argparse
import base64
from collections import Counter
import csv
import fcntl
import json
import os
from pathlib import Path
import re
import time

from PIL import Image, __version__ as pillow_version

import evaluate_qwen_vision_ocr as experiment

# Visual scan triage only, not transcription verification.
SCAN_NOTES = {
    '302581597': 'Handwritten form answers; faint scan; inspect numbers and selected checkbox marks.',
    '302581599': 'Handwritten checklist/narrative; faint scan; inspect selected columns and cursive answers.',
    '302581600': 'Diagram-heavy page with sparse handwritten labels; labels only, no geometry interpretation.',
    '302581601': 'Handwritten form answers and small sketch; faint scan; inspect field associations.',
    '302581602': 'Sparse handwritten form and heavy redaction; inspect redacted boundaries; no hidden text inference.',
}


def atomic_json(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.replace(path)


def warnings(text, response):
    """Review routing only; no text alteration, accuracy score or approval."""
    flags = []
    if not text.strip():
        flags.append('empty')
    if text.strip() == '[NO READABLE TEXT]':
        flags.append('model_reports_no_readable_text')
    elif len(text.strip()) < 100:
        flags.append('short_under_100_characters')
    if len(text) > 12000:
        flags.append('long_over_12000_characters')
    if response.get('done') is not True or response.get('done_reason') != 'stop':
        flags.append('incomplete_or_token_cap')
    if response.get('message', {}).get('role') != 'assistant' or '```' in text:
        flags.append('malformed_response')
    tokens = re.findall(r'\w+|\[illegible\]|\[redacted\]', text.lower())
    grams = Counter(tuple(tokens[i:i+6]) for i in range(len(tokens)-5))
    lines = Counter(line.strip().lower() for line in text.splitlines() if line.strip())
    if (grams and max(grams.values()) >= 8) or (lines and max(lines.values()) >= 12):
        flags.append('excessive_repetition')
    if '[illegible]' in text.lower() or '[unclear' in text.lower():
        flags.append('model_marked_uncertainty')
    return flags


def validate_saved(row, folder, data):
    result = json.loads((folder / f"{row['object_id']}.json").read_bytes())
    for field in ('case_naid', 'object_id', 'case_page_number'):
        assert result[field] == row[field], field
    assert result['input_sha256'] == row['image_sha256']
    text = result['response']['message']['content']
    assert isinstance(text, str) and result['success'] and result['response']['done'] is True
    txt = folder / f"{row['object_id']}.txt"
    # A completed saved raw response is sufficient to recover the derived TXT
    # after interruption; no inference is repeated.
    if not txt.exists():
        with txt.open('x') as stream:
            stream.write(text)
    assert txt.read_bytes() == text.encode()
    display = Path(result['submitted_path'])
    assert experiment.sha(display) == result['submitted_sha256']
    with Image.open(data / row['image_path']) as original, Image.open(display) as submitted:
        assert original.size == submitted.size
        assert original.convert('RGB').tobytes() == submitted.convert('RGB').tobytes()
    return result


def reconcile(data, inventory, previous, output):
    all_rows = list(csv.DictReader(inventory.open()))
    assert len(all_rows) == 381 and len({r['case_naid'] for r in all_rows}) == 50
    assert len({r['object_id'] for r in all_rows}) == 381
    rows = [r for r in all_rows if r['ocr_status'] == 'null_text']
    assert len(rows) == 87
    catalog = {str(c['naId']): c for c in json.loads(
        (data / 'raw/nara/597821/catalog-export-597821-repaired.json').read_bytes())}
    old_selection = json.loads((previous / 'selection.json').read_bytes())
    assert len(old_selection) == 10
    old_run = json.loads((previous / 'run.json').read_bytes())
    assert old_run['inventory_sha256'] == experiment.sha(inventory)
    assert old_run['prompt'] == experiment.PROMPT and old_run['options'] == experiment.OPTIONS
    assert old_run['think'] is False and old_run['stream'] is False
    old_ids = {r['object_id'] for r in old_selection}
    for row in rows:
        case = catalog[row['case_naid']]
        obj = case['digitalObjects'][int(row['case_page_number'])-1]
        assert case['title'] == row['title']
        assert str(obj['objectId']) == row['object_id']
        assert obj['objectFilename'] == row['original_filename']
        assert obj['objectUrl'] == row['original_url']
        raw_path = data / row['ocr_response']
        assert experiment.sha(raw_path) == row['ocr_sha256']
        raw = json.loads(raw_path.read_bytes())
        assert str(raw['naId']) == row['case_naid'] and len(raw['digitalObjects']) == 1
        assert str(raw['digitalObjects'][0]['objectId']) == row['object_id']
        assert raw['digitalObjects'][0]['extractedText'] is None
        row['recovery_state'] = 'blocked_missing_local_image'
        if (data / row['image_path']).is_file():
            row['source_bytes_verified'] = experiment.validate_row(row, data)
            with Image.open(data / row['image_path']) as image:
                image.load()
                assert image.format in ('JPEG', 'JPEG2000')
            row['recovery_state'] = ('eligible' if row['source_bytes_verified']
                                     else 'blocked_unverified_source')
        if row['object_id'] in old_ids:
            assert row['recovery_state'] != 'blocked_missing_local_image'
            validate_saved(row, previous, data)
            row['recovery_state'] = 'previous_saved'
        elif (output / f"{row['object_id']}.json").exists():
            result = json.loads((output / f"{row['object_id']}.json").read_bytes())
            if result.get('success'):
                validate_saved(row, output, data)
                row['recovery_state'] = 'recovered_saved'
            else:
                row['recovery_state'] = 'failed_no_automatic_retry'
        elif (output / f"{row['object_id']}.started.json").exists():
            row['recovery_state'] = 'ambiguous_interruption_no_automatic_retry'
    assert sum(r['recovery_state'] == 'previous_saved' for r in rows) == 10
    return rows, old_run


def infer(row, data, output):
    obj = row['object_id']
    result = {k: row[k] for k in ('case_naid', 'object_id', 'case_page_number')}
    result.update(input_sha256=row['image_sha256'], status='unverified_experimental',
                  source_mapping=row, run_sha256=experiment.sha(output / 'run.json'))
    started = time.perf_counter()
    try:
        source = data / row['image_path']
        with Image.open(source) as image:
            result.update(original_dimensions=list(image.size), original_format=image.format)
            if image.format == 'JPEG2000':
                source = output / f'{obj}-input.png'
                image.convert('RGB').save(source)
                with Image.open(source) as converted:
                    assert converted.size == image.size
                    assert converted.tobytes() == image.convert('RGB').tobytes()
                result['conversion'] = 'Pillow JPEG2000 decode -> RGB PNG; no resize/enhancement'
        result.update(submitted_path=str(source), submitted_sha256=experiment.sha(source))
        # Durable exclusive marker BEFORE request: resume never resubmits an
        # ambiguous timed-out or interrupted request. Operator inspection required.
        experiment.save(output / f'{obj}.started.json', result)
        response = experiment.local_api('chat', {
            'model': experiment.MODEL, 'messages': [{'role': 'user', 'content': experiment.PROMPT,
            'images': [base64.b64encode(source.read_bytes()).decode()]}],
            'stream': False, 'think': False, 'options': experiment.OPTIONS})
        result['response'] = response
        content = response.get('message', {}).get('content')
        result['success'] = response.get('done') is True and isinstance(content, str) and bool(content)
    except Exception as exc:
        result.update(success=False, error=f'{type(exc).__name__}: {exc}')
    result['wall_seconds'] = time.perf_counter()-started
    experiment.save(output / f'{obj}.json', result)
    if isinstance(result.get('response', {}).get('message', {}).get('content'), str):
        with (output / f'{obj}.txt').open('x') as stream:
            stream.write(result['response']['message']['content'])
    print(obj, result['success'], round(result['wall_seconds'], 2), flush=True)


def review(rows, previous, output, data, saved_folders=None, review_notes=None):
    target = output / 'human-review'
    target.mkdir(exist_ok=True)
    entries = []
    # Carry forward existing visual-review observations without re-verifying OCR.
    old_notes = {r['object_id']: r['known_ocr_issues'] for r in csv.DictReader(
        (previous.parent / 'human-review/review-manifest.csv').open())}
    for row in rows:
        if row['recovery_state'] not in ('previous_saved', 'recovered_saved'):
            continue
        folder = (saved_folders or {}).get(row['object_id'],
            previous if row['recovery_state'] == 'previous_saved' else output)
        result = validate_saved(row, folder, data)
        obj = row['object_id']
        text = result['response']['message']['content']
        flags = warnings(text, result['response'])
        note = old_notes.get(obj, SCAN_NOTES.get(obj, 'Manual scan review required.'))
        if obj in SCAN_NOTES:
            flags.extend(['handwriting_manual_review', 'scan_quality_manual_review'])
            if obj == '302581600':
                flags.append('diagram_labels_only')
        triage = (review_notes or {}).get(obj, {})
        flags.extend(triage.get('flags', []))
        if triage.get('note'):
            note += '\nVisual triage (not OCR approval): ' + triage['note']
        def href(path):
            return Path(os.path.relpath(path, target)).as_posix()
        entry = dict(row, case_title=row['title'], page_number=int(row['case_page_number']),
            image_format=Path(row['original_filename']).suffix[1:].upper(),
            original_nara_image_url=row['original_url'],
            provenance_status='verified_source_bytes' if row['source_bytes_verified'] else 'remote_bytes_unverified_control',
            known_ocr_issues='; '.join(flags) + '\n' + note,
            quality_warnings='; '.join(flags), review_decision='', reviewer='', review_notes='',
            decision_options='Accept / Needs correction / Unusable',
            page_kind=triage.get('page_kind', 'unreviewed'),
            transcript_sha256=experiment.sha(folder / f'{obj}.txt'),
            response_sha256=experiment.sha(folder / f'{obj}.json'),
            display_sha256=result['submitted_sha256'], wall_seconds=result['wall_seconds'],
            transcript=text, image_href=href(data / row['image_path']),
            transcript_href=href(folder / f'{obj}.txt'), display_href=href(result['submitted_path']),
            response_href=href(folder / f'{obj}.json'),
            proof_href=href(data / row['image_proof_path']) if row['image_proof_path'] else '')
        entries.append(entry)
    entries.sort(key=lambda r: (-('excessive_repetition' in r['quality_warnings']),
                               -bool(r['quality_warnings']), r['object_id']))
    atomic_json(target / 'review-manifest.json', entries)
    csv_rows = [{k: v for k, v in r.items() if k != 'transcript'} for r in entries]
    # Never overwrite an operator's decisions. Regenerations use a fresh candidate
    # manifest; decisions.csv is an operator-owned copy, not a pipeline input.
    with (target / 'review-manifest.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(csv_rows[0]))
        writer.writeheader()
        writer.writerows(csv_rows)
    payload = json.dumps(entries).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    template = Path(__file__).with_name('qwen_vision_review.html').read_text()
    (target / 'index.html').write_text(template.replace('__PAYLOAD__', payload).replace('__COUNT__', str(len(entries))))
    (target / 'README.txt').write_text('Open index.html directly in a local browser. No server required.\n'
        'Copy review-manifest.csv to decisions.csv BEFORE entering Accept / Needs correction / Unusable, reviewer and review_notes.\n'
        'Regeneration overwrites review-manifest.csv; decisions.csv is never touched. Viewer does not save notes.\n'
        'Catalog page ordinals are not printed page labels. All candidates require human review.\n')
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=Path('data'))
    parser.add_argument('--inventory', type=Path, default=Path('docs/bluebook-sampling/bluebook-50-progress.csv'))
    parser.add_argument('--previous', type=Path, default=Path('data/experiments/vision-ocr/evaluation-20261124/live'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    data, output, previous = args.data.resolve(), args.output.resolve(), args.previous.resolve()
    assert output.is_relative_to(data / 'experiments') and not output.is_relative_to(previous.parent)
    output.mkdir(parents=True, exist_ok=True)
    with (output / '.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows, old_run = reconcile(data, args.inventory, previous, output)
        atomic_json(output / 'reconciliation.json', rows)
        print(dict(Counter(r['recovery_state'] for r in rows)), flush=True)
        protected = experiment.snapshot(data, output)
        protected.update({str(p): {'sha256': experiment.sha(p)} for folder in
            (previous.parent, Path('docs/bluebook-sampling'), Path('config'))
            for p in folder.rglob('*') if p.is_file() and 'chrome-profile' not in p.parts})
        def check_protected():
            assert experiment.snapshot(data, output) == {k:v for k,v in protected.items() if 'size' in v}
            assert all(experiment.sha(Path(k)) == v['sha256'] for k,v in protected.items() if 'size' not in v)
        atomic_json(output / 'protected-files.json', protected)
        try:
            eligible = [r for r in rows if r['recovery_state'] == 'eligible']
            if args.execute and eligible:
                model = next(m for m in experiment.local_api('tags')['models'] if m['name'] == experiment.MODEL)
                assert model['digest'] == old_run['model']['digest'], 'Model revision changed'
                config = dict(model=model, prompt=experiment.PROMPT, options=experiment.OPTIONS,
                    think=False, stream=False, pillow=pillow_version,
                    version=experiment.local_api('version'), inventory_sha256=experiment.sha(args.inventory),
                    previous_run_sha256=experiment.sha(previous / 'run.json'), script_sha256=experiment.sha(__file__))
                if (output / 'run.json').exists():
                    assert json.loads((output / 'run.json').read_bytes()) == config
                else:
                    experiment.save(output / 'run.json', config)
                for row in eligible:
                    infer(row, data, output)
            rows, _ = reconcile(data, args.inventory, previous, output)
            atomic_json(output / 'reconciliation.json', rows)
            entries = review(rows, previous, output, data)
            atomic_json(output / 'summary.json', dict(states=dict(Counter(r['recovery_state'] for r in rows)),
                pages_awaiting_human_review=len(entries),
                per_page=[{k:r[k] for k in ('object_id','wall_seconds','quality_warnings')} for r in entries],
                warnings=dict(Counter(f for r in entries for f in r['quality_warnings'].split('; ') if f)),
                total_saved_inference_seconds=sum(r['wall_seconds'] for r in entries)))
        finally:
            check_protected()
            atomic_json(output / 'preservation.json', {'protected_files': len(protected), 'changed': []})


if __name__ == '__main__':
    main()
