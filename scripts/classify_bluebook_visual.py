"""Sequential, file-only visual classification; never OCR or ingestion.

Only --execute contacts the existing loopback Ollama. Fresh output directories
and durable per-request markers prevent overwrites and ambiguous retries.
"""
import argparse
import base64
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time

from PIL import Image
import evaluate_qwen_vision_ocr as experiment
from build_qwen_review_set import sha, write_csv
from qwen_review_viewer import render

STRUCTURE = ('Text document', 'Form/questionnaire', 'Card/index card', 'Table/rubric', 'Blank/unreadable')
CONTENT = ('Photograph/image', 'Diagram/sketch')
PROMPT = '''Classify the visible content and document structure of this archival scan.
Return only a JSON object with these keys:
"structure_labels": array containing any applicable labels from ["Text document", "Form/questionnaire", "Card/index card", "Table/rubric", "Blank/unreadable"],
"visual_content_labels": array containing any applicable labels from ["Photograph/image", "Diagram/sketch"],
"confidence": "high", "medium", or "low",
"uncertainties": array of brief strings (empty if none),
"observations": array of brief supporting visible observations.
Assign multiple labels when appropriate. Separate the page's structure from its
visual enclosures: a form containing a sketch is Form/questionnaire plus
Diagram/sketch. Text document means a substantive prose/text document; do not add
it merely for printed form fields or a diagram's labels. Table/rubric means a
substantive row/column grid, including a response rubric when present.
Photograph/image means depicted photographic or pictorial content within the
page, NOT the fact that the whole page is a digital scan. Diagrams, drawings,
charts and sketches use Diagram/sketch rather than Photograph/image unless both
are visibly present. Blank/unreadable is for a blank or substantially unreadable
page, not simply a page without prose. Use empty arrays where appropriate.
Record ambiguity explicitly, especially photograph versus drawing, card versus
form, and faint or cropped regions. Do not transcribe, correct text, identify
what a depicted UFO actually is, infer hidden content, or treat reports as facts.
Base the classification only on this image. No introduction or Markdown fences.'''


def validate_classification(value):
    if not isinstance(value, dict) or set(value) != {'structure_labels', 'visual_content_labels', 'confidence', 'uncertainties', 'observations'}:
        raise ValueError('Classification keys mismatch')
    for field, allowed in [('structure_labels', STRUCTURE), ('visual_content_labels', CONTENT)]:
        labels = value[field]
        if not isinstance(labels, list) or any(not isinstance(v, str) or v not in allowed for v in labels) or len(labels) != len(set(labels)):
            raise ValueError('Invalid labels: ' + field)
    if value['confidence'] not in ('high', 'medium', 'low'):
        raise ValueError('Invalid confidence')
    for field in ('uncertainties', 'observations'):
        if not isinstance(value[field], list) or any(not isinstance(v, str) or not v.strip() for v in value[field]):
            raise ValueError('Invalid ' + field)
    if not value['observations'] or not (value['structure_labels'] or value['visual_content_labels']):
        raise ValueError('Missing observations or labels')
    return value


def checked(root, path, digest):
    target = (root / path).resolve()
    if not target.is_relative_to(root.resolve()) or sha(target) != digest:
        raise ValueError('Input path/hash mismatch: ' + path)
    return target


def prepare(root, manifest):
    inventory = json.loads(manifest.read_bytes())
    rows = inventory['pages']
    if len(rows) != 20 or len({r['object_id'] for r in rows}) != 20 or [r['experiment_order'] for r in rows] != list(range(1, 21)):
        raise ValueError('Expected ordered 20 unique pages')
    catalog = {str(c['naId']): c for c in json.loads((root / 'data/raw/nara/597821/catalog-export-597821-repaired.json').read_bytes())}
    protected = {manifest.resolve(): sha(manifest)}
    prepared = []
    for row in rows:
        source = checked(root, row['source_image_path'], row['source_image_sha256'])
        proof_path = checked(root, row['source_proof_path'], row['source_proof_sha256'])
        proof = json.loads(proof_path.read_bytes())
        obj = catalog[row['case_naid']]['digitalObjects'][row['catalog_page_number'] - 1]
        identity = dict(case_naid=row['case_naid'], object_id=row['object_id'], original_filename=row['original_filename'], original_url=row['original_nara_source_url'])
        if (proof['method'] != 'catalog_url_bytes_sha256' or proof['image']['sha256'] != row['source_image_sha256'] or
            any(str(proof['identity'][k]) != str(v) for k, v in identity.items()) or
            str(obj['objectId']) != row['object_id'] or obj['objectFilename'] != row['original_filename'] or obj['objectUrl'] != row['original_nara_source_url']):
            raise ValueError('Source proof/catalog mismatch')
        display = source
        if row['qwen_transcription']:
            q = row['qwen_transcription']
            display = checked(root, q['display_path'], q['display_sha256'])
            for field in ('transcript', 'response'):
                p = checked(root, q[field + '_path'], q[field + '_sha256'])
                protected[p] = sha(p)
        ocr = row['nara_ocr']
        p = checked(root, ocr['response_path'], ocr['response_sha256'])
        protected[p] = sha(p)
        with Image.open(source) as original, Image.open(display) as shown:
            original.load(); shown.load()
            if original.size != shown.size or original.convert('RGB').tobytes() != shown.convert('RGB').tobytes():
                raise ValueError('Display pixels mismatch')
            dimensions = list(original.size)
        for p in (source, display, proof_path):
            protected[p] = sha(p)
        prepared.append((row, display, dimensions))
    return prepared, protected


def response_classification(response):
    if response.get('done') is not True or response.get('done_reason') != 'stop':
        raise ValueError('Incomplete response; inspect raw response')
    return validate_classification(json.loads(response['message']['content']))


def review_html(entries, output):
    # Reuse the exact navigation, zoom, explicit-save, storage and CSV machinery.
    # Only vocabulary and the artifact hash binding change for this separate set.
    html = render([], output)
    replacements = {
        'Qwen OCR': 'Qwen visual classification',
        'saved transcriptions paired with original scans': 'saved classifications paired with original scans',
        'All OCR remains unverified.': 'All classifications remain unverified.',
        'Review order starts with the repetition failure, difficult forms and handwriting.': 'Order matches the fixed 20-page metadata-audit inventory.',
        'Exact saved TXT': 'Structured classification JSON',
        'Qwen transcription': 'Qwen classification',
        'Saved Qwen transcription': 'Saved Qwen classification',
        'Scan triage: ': 'Classification status: ',
        'Mapping verified: source-byte proof, catalog order, original image hash, submitted pixels and exact response-to-TXT match.': 'Mapping verified against saved evidence: source proof, catalog order, original hash and submitted/display pixel equality.',
        'JP2 display uses the existing full-resolution PNG submitted in the experiment; decoded RGB equality to the original JP2 was verified. The transcript panel contains the exact saved text, including repetitions.': 'JP2 display reuses an existing full-resolution PNG; decoded RGB equality to the original JP2 was verified. The classification panel contains derived model output. Accept means the labels match the visible scan; Needs correction means labels or observations need revision; Unusable means no reliable classification. Record corrected structure and visual labels in review notes.',
        'Check names, dates, numbers, negations, handwriting, checkbox marks, omissions and invented readings against the scan. Known issues above are previous agent judgments, not ground truth.': 'Check all structure and visual-content labels against the scan. Record missing or incorrect labels and uncertainty in notes. Model confidence is not calibrated accuracy.',
        'Original files are never edited; record corrections in notes. Accept does not authorize database ingestion.': 'Original files are never edited; record corrected labels in notes. Accept does not authorize routing or ingestion.',
        'original-image/transcript hashes': 'original-image/classification hashes',
        'keep the original transcript': 'keep the original classification',
        'transcript_sha256': 'classification_sha256',
        'qwen-ocr-review:v1:': 'qwen-visual-classification-review:v1:',
    }
    for old, new in replacements.items():
        html = html.replace(old, new)
    encoded = json.dumps(entries).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    html = html.replace('<script id="page-data" type="application/json">[]</script>', '<script id="page-data" type="application/json">' + encoded + '</script>')
    return html.replace('0 pages', f'{len(entries)} pages').replace('>0 saved', f'>{len(entries)} saved')


def package(root, output, prepared):
    review = output / 'human-review'
    review.mkdir()  # Never overwrite decisions.
    entries, classifications, latencies = [], [], []
    href = lambda p: Path(os.path.relpath(p, review)).as_posix()
    for row, display, dimensions in prepared:
        result_path = output / (row['object_id'] + '.json')
        result = json.loads(result_path.read_bytes())
        value = validate_classification(result['classification'])
        artifact = output / (row['object_id'] + '.classification.json')
        experiment.save(artifact, value)
        classifications.append(value); latencies.append(result['latency_seconds'])
        entries.append(dict(row, classification_status='unverified', page_number=row['catalog_page_number'], image_format=display.suffix[1:].upper(),
            image_sha256=row['source_image_sha256'], classification_sha256=sha(artifact),
            transcript=artifact.read_text(), transcript_href=href(artifact),
            image_href=href(root / row['source_image_path']), display_href=href(display),
            response_href=href(result_path), proof_href=href(root / row['source_proof_path']),
            original_nara_image_url=row['original_nara_source_url'], provenance_status='verified_saved_source_proof',
            page_kind='unverified model output', known_ocr_issues='Unverified visual labels. Review structure and visual content separately.',
            review_decision='', reviewer='', review_notes='', decision_options='Accept / Needs correction / Unusable'))
    experiment.save(review / 'review-manifest.json', entries)
    write_csv(review / 'review-manifest.csv', [{k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in r.items()} for r in entries])
    write_csv(review / 'decisions.csv', [{k:r[k] for k in ('case_naid', 'object_id', 'page_number', 'image_sha256', 'classification_sha256', 'decision_options', 'review_decision', 'reviewer', 'review_notes')} for r in entries])
    (review / 'index.html').write_text(review_html(entries, review))
    (review / 'README.txt').write_text('Open index.html locally. All classifications start Unreviewed. Save explicitly; export CSV regularly.\nAccept = labels/observations match scan; Needs correction = record corrected labels in notes; Unusable = unreliable classification.\nCSV binds case/object, original image and classification hashes. Never import OCR judgments here.\nRequires original files at their relative paths. No server required. NARA links contact NARA only if clicked.\nCatalog page = 1-based digital-object ordinal, not printed page. No routing or ingestion authorized.\n')
    summary = dict(pages=len(entries), label_counts=dict(Counter(label for c in classifications for label in c['structure_labels'] + c['visual_content_labels'])),
        confidence_counts=dict(Counter(c['confidence'] for c in classifications)),
        uncertain_objects=[r['object_id'] for r, c in zip(entries, classifications) if c['uncertainties'] or c['confidence'] != 'high'],
        mixed_structure_visual_objects=[r['object_id'] for r, c in zip(entries, classifications) if c['structure_labels'] and c['visual_content_labels']],
        latency_seconds=dict(total=sum(latencies), minimum=min(latencies), maximum=max(latencies), mean=sum(latencies)/len(latencies)), human_reviewed=0)
    experiment.save(output / 'summary.json', summary)
    return summary


def run(root, manifest, output, execute=False):
    root, manifest, output = root.resolve(), manifest.resolve(), output.resolve()
    if not output.is_relative_to(root / 'data/experiments'):
        raise ValueError('Output must be under ignored data/experiments')
    if output.exists():
        raise ValueError('Output exists; use a fresh directory, never retry ambiguous requests')
    prepared, protected = prepare(root, manifest)
    if not execute:
        return dict(validated_pages=len(prepared), inference=False)
    model = next(m for m in experiment.local_api('tags')['models'] if m['name'] == experiment.MODEL)
    reference = json.loads((root / 'data/experiments/vision-ocr/recovered-72-20261124/run.json').read_bytes())
    if model['digest'] != reference['model']['digest'] or experiment.OPTIONS != reference['options']:
        raise ValueError('Existing model/settings mismatch')
    output.mkdir(parents=True)
    with (output / 'runner.executed.py').open('x') as stream:
        stream.write(Path(__file__).read_text())
    experiment.save(output / 'protected-before.json', {str(p):v for p,v in protected.items()})
    experiment.save(output / 'run.json', dict(model=model, options=experiment.OPTIONS, think=False, stream=False,
        prompt=PROMPT, prompt_sha256=__import__('hashlib').sha256(PROMPT.encode()).hexdigest(),
        manifest_path=str(manifest), manifest_sha256=sha(manifest), started_at=datetime.now(timezone.utc).isoformat(),
        runner_sha256=sha(Path(__file__)), ollama_version=experiment.local_api('version'), status='unverified_experiment'))
    for row, display, dimensions in prepared:
        marker = output / (row['object_id'] + '.started.json')
        experiment.save(marker, dict(object_id=row['object_id'], run_sha256=sha(output / 'run.json')))
        started = time.perf_counter()
        response = experiment.local_api('chat', dict(model=experiment.MODEL, messages=[dict(role='user', content=PROMPT,
            images=[base64.b64encode(display.read_bytes()).decode()])], stream=False, think=False, options=experiment.OPTIONS))
        latency = time.perf_counter() - started
        raw_path = output / (row['object_id'] + '.raw.json')
        experiment.save(raw_path, response)  # Preserve malformed output before parsing.
        value = response_classification(response)
        experiment.save(output / (row['object_id'] + '.json'), dict(source=row, classification=value,
            submitted_path=str(display), submitted_sha256=sha(display), dimensions=dimensions,
            run_sha256=sha(output / 'run.json'), raw_response_sha256=sha(raw_path), latency_seconds=latency,
            status='unverified', response=response))
        print(row['experiment_order'], row['object_id'], round(latency, 2), value, flush=True)
    summary = package(root, output, prepared)
    if any(sha(p) != digest for p, digest in protected.items()):
        raise RuntimeError('Protected input changed')
    experiment.save(output / 'verification.json', dict(protected_inputs_unchanged=True, protected_files=len(protected),
        completed_at=datetime.now(timezone.utc).isoformat(), pages=20))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(Path(__file__).resolve().parents[1], args.manifest, args.output, args.execute), indent=2))
