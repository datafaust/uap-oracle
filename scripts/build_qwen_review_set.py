"""Package a seeded human-review sample from saved artifacts; strictly offline."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import random
from urllib.parse import unquote

from PIL import Image


CRITERIA = ('Exclude explicit prior object IDs; sort by object ID; group by saved '
            '(image_format, page_kind); randomly take one per group, then sample '
            'remaining slots uniformly without replacement; shuffle review order. '
            'No transcript, OCR warning, completion status or quality judgment is used. '
            'This diversity sample is not a population accuracy estimate.')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def select_pages(rows, excluded, count, seed):
    if len({r['object_id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate object IDs')
    eligible = sorted((r for r in rows if r['object_id'] not in excluded),
                      key=lambda r: r['object_id'])
    groups = defaultdict(list)
    for row in eligible:
        groups[(row['image_format'], row.get('page_kind', 'unreviewed'))].append(row)
    if not len(groups) <= count <= len(eligible):
        raise ValueError('Count must cover all format/type groups and fit eligible pool')
    rng = random.Random(seed)
    picked = [rng.choice(groups[key]) for key in sorted(groups)]
    ids = {r['object_id'] for r in picked}
    picked += rng.sample([r for r in eligible if r['object_id'] not in ids], count-len(picked))
    rng.shuffle(picked)
    return picked, eligible


def validate_page(row, source, catalog):
    """Read only: never reconstruct missing TXT or rewrite source evidence."""
    paths = {key: (source / unquote(row[key])).resolve() for key in
             ('image_href', 'transcript_href', 'display_href', 'response_href', 'proof_href')
             if row.get(key)}
    for key, hash_key in [('image_href', 'image_sha256'), ('transcript_href', 'transcript_sha256'),
                          ('display_href', 'display_sha256'), ('response_href', 'response_sha256'),
                          ('proof_href', 'image_proof_sha256')]:
        if key in paths and sha(paths[key]) != row[hash_key]:
            raise ValueError(f"Hash mismatch: {row['object_id']} {key}")
    result = json.loads(paths['response_href'].read_bytes())
    for field in ('case_naid', 'object_id', 'case_page_number'):
        if str(result[field]) != str(row[field]):
            raise ValueError(f'Identity mismatch: {field}')
    if result['input_sha256'] != row['image_sha256'] or result['submitted_sha256'] != row['display_sha256']:
        raise ValueError('Saved inference input mismatch')
    text = paths['transcript_href'].read_bytes()
    if text != result['response']['message']['content'].encode('utf-8') or text != row['transcript'].encode('utf-8'):
        raise ValueError('Transcript mismatch')
    obj = catalog[row['case_naid']]['digitalObjects'][int(row['case_page_number'])-1]
    if (str(obj['objectId']), obj['objectFilename'], obj['objectUrl']) != (
            row['object_id'], row['original_filename'], row['original_nara_image_url']):
        raise ValueError('Catalog mapping mismatch')
    if 'proof_href' in paths:
        proof = json.loads(paths['proof_href'].read_bytes())
        if proof['method'] != 'catalog_url_bytes_sha256' or proof['image']['sha256'] != row['image_sha256']:
            raise ValueError('Source proof mismatch')
        for field in ('case_naid', 'object_id', 'original_filename', 'original_url'):
            if str(proof['identity'][field]) != str(row[field]):
                raise ValueError(f'Source proof identity mismatch: {field}')
    elif row['source_bytes_verified']:
        raise ValueError('Missing source proof')
    with Image.open(paths['image_href']) as original, Image.open(paths['display_href']) as display:
        fmt = {'JPEG': 'JPG', 'JPEG2000': 'JP2'}[original.format]
        if fmt != row['image_format'] or original.size != display.size or original.convert('RGB').tobytes() != display.convert('RGB').tobytes():
            raise ValueError('Original/display pixels mismatch')
    return paths, result


def write_csv(path, rows):
    with path.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build(source_manifest, exclusions, catalog_path, output, count=15, seed=20261128):
    source_manifest, exclusions, catalog_path, output = [p.resolve() for p in
        (source_manifest, exclusions, catalog_path, output)]
    # A fresh destination prevents both source/Set 1 changes and decisions overwrite.
    if output.exists():
        raise ValueError('Output already exists; use a fresh directory to preserve decisions')
    rows = json.loads(source_manifest.read_bytes())
    prior = json.loads(exclusions.read_bytes())
    excluded = {r['object_id'] for r in prior}
    picked, eligible = select_pages(rows, excluded, count, seed)
    catalog = {str(c['naId']): c for c in json.loads(catalog_path.read_bytes())}
    entries = []
    protected = {p: sha(p) for p in (source_manifest, exclusions, catalog_path)}
    for order, row in enumerate(picked, 1):
        paths, result = validate_page(row, source_manifest.parent, catalog)
        protected.update({p: sha(p) for p in paths.values()})
        entry = dict(row, review_order=order, selection_seed=seed, selection_criteria=CRITERIA,
                     review_decision='', reviewer='', review_notes='',
                     saved_model=result['response']['model'],
                     saved_run_sha256=result.get('run_sha256', ''),
                     absolute_local_image_path=str(paths['image_href']),
                     absolute_local_qwen_transcript_path=str(paths['transcript_href']))
        for key, path in paths.items():
            entry[key] = Path(os.path.relpath(path, output)).as_posix()
        entries.append(entry)
    summary = dict(seed=seed, criteria=CRITERIA, source_manifest=str(source_manifest),
                   source_manifest_sha256=sha(source_manifest), exclusions=str(exclusions),
                   exclusions_sha256=sha(exclusions), catalog_sha256=sha(catalog_path),
                   population_count=len(rows), eligible_count=len(eligible),
                   excluded_object_ids=sorted(excluded),
                   eligible_formats=dict(Counter(r['image_format'] for r in eligible)),
                   selected_formats=dict(Counter(r['image_format'] for r in entries)),
                   selected_page_kinds=dict(Counter(r['page_kind'] for r in entries)),
                   pages=[{k:r[k] for k in ('case_naid', 'object_id', 'page_number', 'image_format', 'page_kind')} for r in entries])
    template_path = Path(__file__).with_name('qwen_vision_review.html')
    template = template_path.read_text()
    template = template.replace('Qwen OCR human-review index', output.name + ' · Qwen OCR human-review index')
    template = template.replace('Review order starts with the repetition failure, difficult forms and handwriting.',
                                f'Seeded random diversity sample; seed {seed}. See selection.json for criteria.')
    template = template.replace('Copy the CSV to decisions.csv and record', 'Record in the separate decisions.csv:')
    template = template.replace('<a href="review-manifest.csv">', '<a href="decisions.csv">Review decisions</a><a href="selection.json">Sampling summary</a><a href="review-manifest.csv">')
    payload = json.dumps(entries).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    output.mkdir(parents=True)
    (output / 'index.html').write_text(template.replace('__PAYLOAD__', payload).replace('__COUNT__', str(count)))
    (output / 'review-manifest.json').write_text(json.dumps(entries, indent=2)+'\n')
    csv_rows = [{k:v for k,v in r.items() if k != 'transcript'} for r in entries]
    write_csv(output / 'review-manifest.csv', csv_rows)
    write_csv(output / 'decisions.csv', [{k:r[k] for k in
              ('case_naid', 'object_id', 'page_number', 'image_sha256', 'transcript_sha256',
               'decision_options', 'review_decision', 'reviewer', 'review_notes')} for r in entries])
    (output / 'selection.json').write_text(json.dumps(summary, indent=2)+'\n')
    (output / 'README.txt').write_text(
        'Open index.html directly in a local browser; no server or network needed.\n'
        'Source files must remain at their relative locations; this is not a self-contained image archive.\n'
        'JP2 uses existing full-resolution PNGs verified pixel-for-pixel; JPG uses original bytes.\n'
        'Use selector, Previous/Next, Fit width, Actual pixels and +/- controls.\n'
        'Enter Accept / Needs correction / Unusable, reviewer and notes in decisions.csv.\n'
        'Accept: faithful usable transcription; Needs correction: errors/omissions require edits;\n'
        'Unusable: cannot support a reliable transcription. Leave pending decisions blank.\n'
        'The viewer never saves decisions. Preserve original transcripts; record corrections in notes.\n'
        'Catalog page numbers are 1-based saved object order, not printed page labels.\n'
        'All text remains unverified; prior scan triage/agent warnings are not ground truth.\n'
        'Source links contact NARA only when clicked. See selection.json for seed/IDs/criteria.\n'
        'Generation requires a fresh output directory and cannot overwrite this set or decisions.\n')
    if any(sha(p) != digest for p, digest in protected.items()):
        raise RuntimeError('Protected input changed')
    (output / 'verification.json').write_text(json.dumps(dict(
        pages=count, catalog_mappings_verified=count, exact_transcripts_verified=count,
        original_display_pixel_matches=count, protected_inputs_unchanged=True,
        protected_sha256={str(p):v for p,v in protected.items()}), indent=2)+'\n')
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--exclude', type=Path, required=True, help='Prior selection JSON list of object IDs')
    parser.add_argument('--catalog', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--count', type=int, default=15)
    parser.add_argument('--seed', type=int, default=20261128)
    args = parser.parse_args()
    print(json.dumps(build(args.manifest, args.exclude, args.catalog, args.output, args.count, args.seed), indent=2))


if __name__ == '__main__':
    main()
