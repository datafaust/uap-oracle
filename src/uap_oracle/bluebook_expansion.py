"""Offline, hash-bound acquisition-to-index bridge; no network, models or database."""
import argparse
import json
from pathlib import Path

from . import bluebook_acquire as acquisition
from . import nara_api as api
from .bluebook_index import checked_json, normalized_digest, preflight_index
from .bluebook_pilot import sha_file

VERSION = 'bluebook-expansion-v1'


def identities(index):
    return {(str(c['case_naid']), str(p['object_id'])) for c in index['cases'] for p in c['pages']}


def saved_quality(target, root, enriched):
    """Validate a previously saved score; never invoke scoring or infer a label."""
    path = acquisition.safe_path(root, target['extraction_path'])
    if checked_json(path, target['extraction_sha256']) != enriched:
        raise ValueError('saved enriched extraction conflict')
    if enriched['status'] == 'missing_text':
        if target['quality'] != 'unavailable' or target.get('score_path') or target.get('score_sha256'):
            raise ValueError('null OCR must remain unavailable and unscored')
        return 'unavailable'
    score = checked_json(acquisition.safe_path(root, target['score_path']), target['score_sha256'])
    if (score.get('diagnostic_only') is not True or score.get('source') != api.provenance(path)
            or len(score.get('results', [])) != 1):
        raise ValueError('saved score provenance conflict')
    quality = score['results'][0]
    record = enriched['records'][0]
    if (any(quality.get(k) != record[k] for k in ('case_naid', 'object_id', 'text_source'))
            or quality.get('classification') != target['quality']
            or quality.get('thresholds') != api.DEFAULT_THRESHOLDS):
        raise ValueError('saved score identity/classification/threshold conflict')
    return quality['classification']


def build_expansion(data_root, inventory, case_manifest, object_manifest, pilot_index, held_inventory=None):
    """Retain full case coverage, admitting only hash-bound nonempty OCR pages."""
    root = data_root.resolve()
    inventory_rows = acquisition.read_csv(inventory)
    held_rows = acquisition.read_csv(held_inventory) if held_inventory else []
    selected = list(dict.fromkeys(r['case_naid'] for r in inventory_rows + held_rows))
    rows, hashes = acquisition.load_selection(case_manifest, object_manifest, root, selected)
    targets = {(r['case_naid'], r['object_id']): r for r in inventory_rows}
    if not targets or len(targets) != len(inventory_rows):
        raise ValueError('empty/duplicate expansion inventory')
    holds = {(r['case_naid'], r['object_id']): r for r in held_rows}
    if len(holds) != len(held_rows) or targets.keys() & holds.keys():
        raise ValueError('duplicate/overlapping held identities')
    protected = identities(json.loads(pilot_index.read_bytes()))
    if (targets.keys() | holds.keys()) & protected:
        raise ValueError('expansion overlaps protected pilot case/object identities')
    if not (targets.keys() | holds.keys()) <= {(r['case_naid'], r['object_id']) for r in rows}:
        raise ValueError('inventory object outside approved selection')
    inputs = {key: {'path': str(path.resolve()), 'sha256': sha_file(path)} for key, path in (
        ('inventory', inventory), ('case_manifest', case_manifest),
        ('object_manifest', object_manifest), ('pilot_index', pilot_index))}
    if held_inventory:
        inputs['held_inventory'] = {'path': str(held_inventory.resolve()), 'sha256': sha_file(held_inventory)}
    index = {'version': VERSION, 'contract': {'data_root': str(root), 'inputs': inputs,
                                             'selection_hashes': hashes}, 'cases': [], 'held': []}
    for case_id in selected:
        case_rows = [r for r in rows if r['case_naid'] == case_id]
        metadata = acquisition.cached_api(root, 'records', case_id)
        if metadata is None:
            raise ValueError(f'{case_id}: missing acquired metadata')
        acquisition.metadata_check(metadata, case_rows)
        manifest = {'identity': {'case': {'issues': [], 'pages': []}}, 'source_verification': []}
        case = {'case_naid': case_id, 'manifest': manifest, 'pages': []}
        index['cases'].append(case)
        for row in case_rows:
            obj = row['object_id']
            raw = acquisition.cached_api(root, 'extracted-text', case_id, obj)
            if raw is None:
                raise ValueError(f'{case_id}/{obj}: missing acquired OCR')
            original, enriched = api.extract(raw), api.extract(raw, metadata)
            held = holds.get((case_id, obj))
            target = targets.get((case_id, obj), held)
            if target is None:
                # Explicit scope-limited hold: retain the null response and full
                # catalog identity without requiring an image URL/bytes proof.
                if (held_inventory or obj != '28989299' or case_id != '28989289'
                        or original['status'] != 'missing_text'
                        or len(original['records']) != 1 or original['records'][0]['text'] is not None):
                    raise ValueError(f'{case_id}/{obj}: unapproved omission from case')
                index['held'].append({**row, 'case_page_number': int(row['case_page_candidate']),
                                      'reason': 'null_text', 'raw': api.provenance(raw),
                                      'metadata': api.provenance(metadata)})
                continue
            if (target['catalog_ordinal'] != row['case_page_candidate']
                    or target['original_filename'] != row['original_filename']
                    or target['catalog_url'] != row['original_url']
                    or target['verification_status'] != 'unverified' or target['provenance'] != 'complete'):
                raise ValueError(f'{case_id}/{obj}: inventory mapping/status conflict')
            for field, digest_field in (
                    ('metadata_response', 'metadata_sha256'), ('image_path', 'image_sha256'),
                    ('image_receipt', 'image_receipt_sha256'), ('ocr_response', 'ocr_sha256'),
                    ('original_normalized_path', 'original_normalized_sha256')):
                path = acquisition.safe_path(root, target[field])
                if sha_file(path) != target[digest_field]:
                    raise ValueError(f'{case_id}/{obj}: {field} hash conflict')
            for path, field in ((raw, 'ocr_receipt_sha256'), (metadata, 'metadata_receipt_sha256')):
                if sha_file(path.with_suffix('.acquisition.json')) != target[field]:
                    raise ValueError(f'{case_id}/{obj}: API receipt hash conflict')
            normalized_path = acquisition.safe_path(root, target['original_normalized_path'])
            if (checked_json(normalized_path, target['original_normalized_sha256']) != original
                    or acquisition.safe_path(root, target['ocr_response']) != raw
                    or acquisition.safe_path(root, target['metadata_response']) != metadata):
                raise ValueError(f'{case_id}/{obj}: source reconstruction conflict')
            state = acquisition.image_state(row, root, root / 'acquisition/bluebook-50')
            if (state['state'] != 'completed' or state['sha256'] != target['image_sha256']
                    or Path(state['path']) != acquisition.safe_path(root, target['image_path'])
                    or Path(state['receipt']) != acquisition.safe_path(root, target['image_receipt'])):
                raise ValueError(f'{case_id}/{obj}: incomplete image provenance')
            receipt = checked_json(state['receipt'], target['image_receipt_sha256'])
            text = enriched['records'][0]['text']
            if held_inventory:
                quality = saved_quality(target, root, enriched)
                if held:
                    expected_reason = {'needs_review': 'needs_review', 'unavailable': 'null_text'}.get(quality)
                    if not expected_reason or held.get('reason') != expected_reason:
                        raise ValueError(f'{case_id}/{obj}: invalid hold reason/classification')
                    if quality == 'unavailable' and (enriched['status'] != 'missing_text' or text is not None):
                        raise ValueError(f'{case_id}/{obj}: null hold requires null OCR')
                elif quality != 'likely_usable':
                    raise ValueError(f'{case_id}/{obj}: selected page is not saved likely_usable OCR')
            text_ok = (enriched['status'] == 'ok' and bool(text)
                       and len(text) == int(target['text_characters'])) or (held and text is None)
            if not text_ok or enriched['records'][0]['original_jpg_url'] != target['api_url']:
                raise ValueError(f'{case_id}/{obj}: OCR text/API URL conflict')
            if held:
                if text is not None and api.digest(text.encode()) != target['text_sha256']:
                    raise ValueError(f'{case_id}/{obj}: held text hash conflict')
                index['held'].append({**row, 'case_page_number': int(row['case_page_candidate']),
                                      'reason': held['reason'], 'quality': quality,
                                      'raw': api.provenance(raw), 'metadata': api.provenance(metadata),
                                      'evidence': target})
                continue
            source = {'case_naid': case_id, 'pdf_page_number': int(row['case_page_candidate']),
                      'local_path': target['image_path'], 'sha256': state['sha256'],
                      'width': receipt['image']['width'], 'height': receipt['image']['height'],
                      'nara_object': {'objectId': obj, 'objectFilename': row['original_filename'],
                                      'objectUrl': row['original_url']},
                      'mapping_status': 'verified_catalog_url_sha256',
                      'acquisition_receipt': state['receipt'],
                      'acquisition_receipt_sha256': target['image_receipt_sha256']}
            manifest['identity']['case']['pages'].append(source)
            manifest['source_verification'].append({
                'identity': {'case_naid': case_id, **source['nara_object'], 'sha256': state['sha256']},
                'method': receipt['method'], 'remote_sha256': receipt['image']['sha256']})
            case['pages'].append({
                'object_id': obj, 'local_pdf_page_number': source['pdf_page_number'],
                'original_jpg_sha256': state['sha256'], 'extraction_path': str(normalized_path),
                'extraction_sha256': target['original_normalized_sha256'],
                'normalized_record': enriched, 'normalized_sha256': normalized_digest(enriched),
                'raw': enriched['sources'][0], 'text_sha256': target['text_sha256'], 'quality': target['quality']})
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, default=Path('docs/bluebook-sampling/bluebook-18-provenance-20261124.csv'))
    parser.add_argument('--case-manifest', type=Path, default=Path('docs/bluebook-sampling/bluebook-proposed-50.csv'))
    parser.add_argument('--object-manifest', type=Path, default=Path('docs/bluebook-sampling/bluebook-proposed-pages.csv'))
    parser.add_argument('--pilot-index', type=Path, required=True)
    parser.add_argument('--held-inventory', type=Path,
                        help='explicit hash-bound needs_review/null exclusions; selected pages must have saved likely_usable scores')
    parser.add_argument('--output', type=Path, default=Path('data/derived/bluebook-expansion-pdfs'))
    parser.add_argument('--prepare-index', type=Path, help='Optionally save immutable mapping/normalized records; no PDFs or ingestion')
    args = parser.parse_args()
    try:
        index = build_expansion(args.data_root, args.inventory, args.case_manifest, args.object_manifest,
                                args.pilot_index, args.held_inventory)
        result = preflight_index(index, args.data_root, args.output)
        # Pilot paths are historical working-directory-relative paths. Run from
        # their original repository root to validate without rewriting evidence.
        pilot = json.loads(args.pilot_index.read_bytes())
        baseline = preflight_index(pilot, args.data_root / 'raw/nara/597821', args.output,
                                   already_indexed=identities(pilot))
        if args.prepare_index:
            if not args.prepare_index.resolve().is_relative_to(Path('data').resolve()):
                raise ValueError('prepared index must be under Git-ignored data/')
            api.immutable_write(args.prepare_index, api.encoded(index))
        result['pilot_counts'] = baseline['counts']
        result['pilot_objects'] = sorted([list(pair) for pair in identities(pilot)])
        result['already_indexed_basis'] = 'protected historical pilot index; no live database inspection'
        for key in ('eligible', 'already_indexed'):
            result[key] = [{k: row[k] for k in ('case_naid', 'object_id', 'case_page_number', 'pdf_page_number', 'verification_status')}
                           for row in result[key]]
    except (ValueError, OSError, KeyError, TypeError) as exc:
        result = {'counts': {'eligible': 0, 'skipped': 0, 'blocked': len(acquisition.read_csv(args.inventory)),
                             'already_indexed': 0}, 'reason': str(exc),
                  'blocked': [{'case_naid': row['case_naid'], 'object_id': row['object_id'],
                               'reason': 'batch blocked: ' + str(exc)}
                              for row in acquisition.read_csv(args.inventory)]}
    print(json.dumps(result, indent=2))
    if result['counts']['blocked']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
