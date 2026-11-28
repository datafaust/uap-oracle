"""Shared offline viewer rendering; refresh writes index.html only."""
import argparse
import hashlib
import json
import os
from pathlib import Path


def render(entries, output, seed=None):
    template = Path(__file__).with_name('qwen_vision_review.html').read_text()
    if seed is not None:
        template = template.replace('Qwen OCR human-review index', output.name + ' · Qwen OCR human-review index')
        template = template.replace('Review order starts with the repetition failure, difficult forms and handwriting.',
                                    f'Seeded random diversity sample; seed {seed}. See selection.json for criteria.')
        template = template.replace('<a href="review-manifest.csv">',
                                    '<a href="decisions.csv">Original decision template</a>'
                                    '<a href="selection.json">Sampling summary</a><a href="review-manifest.csv">')
    # Stable across refreshes, independent of changing page hashes. Each decision
    # is checked against the current page binding, so stale local approvals fail.
    set_id = hashlib.sha256(output.resolve().as_uri().encode()).hexdigest()
    def encoded(value):
        return json.dumps(value).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return (template.replace('__PAYLOAD__', encoded(entries)).replace('__COUNT__', str(len(entries)))
            .replace('__SET_ID__', encoded(set_id))
            .replace('__REVIEW_SCRIPT__', Path(__file__).with_name('qwen_review_decisions.js').read_text()))


def read_entries(manifest):
    """Adapt the original Set 1 envelope in memory; never rewrite its manifest."""
    raw = json.loads(manifest.read_bytes())
    if isinstance(raw, list):
        return raw
    entries = []
    for original in raw['pages']:
        row = dict(original)
        for key, absolute in [('image_href', 'absolute_local_image_path'),
                              ('transcript_href', 'absolute_local_qwen_transcript_path'),
                              ('display_href', 'absolute_local_display_path'),
                              ('response_href', 'absolute_local_response_path'),
                              ('proof_href', 'absolute_local_source_proof_path')]:
            row[key] = Path(os.path.relpath(row[absolute], manifest.parent)).as_posix() if row.get(absolute) else ''
        row.update(case_page_number=str(row['page_number']), original_url=row['original_nara_image_url'],
                   image_proof_sha256=row.get('source_proof_sha256', ''),
                   source_bytes_verified=bool(row['proof_href']), page_kind=row.get('page_kind', 'unreviewed'),
                   transcript=Path(row['absolute_local_qwen_transcript_path']).read_bytes().decode('utf-8'),
                   decision_options='Accept / Needs correction / Unusable')
        entries.append(row)
    return entries


def refresh(output, catalog_path):
    from build_qwen_review_set import validate_page
    output = output.resolve()
    manifest = output / 'review-manifest.json'
    entries = read_entries(manifest)
    catalog = {str(c['naId']): c for c in json.loads(catalog_path.read_bytes())}
    for row in entries:
        validate_page(row, output, catalog)
    seed = entries[0].get('selection_seed')
    html = render(entries, output, seed)
    temporary = output / 'index.html.tmp'
    with temporary.open('x', encoding='utf-8') as stream:
        stream.write(html)
    temporary.replace(output / 'index.html')
    return len(entries)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', type=Path, required=True, help='Existing review directory; only index.html changes')
    parser.add_argument('--catalog', type=Path, required=True)
    args = parser.parse_args()
    print(f'Refreshed {refresh(args.refresh, args.catalog)} pages; manifests and decisions unchanged')
