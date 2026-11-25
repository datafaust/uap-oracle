"""Offline source recovery overlay; never changes the frozen OCR inventory or runs inference.

Build into a fresh directory, then use --check to recompute every binding from originals.
The readiness CSV covers all approved objects; database/review state is not reassessed.
"""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path

from uap_oracle import bluebook_acquire as acquisition, nara_api as api
import evaluate_qwen_vision_ocr as experiment
import recover_qwen_vision_ocr as recovery

CASES = ('302531385', '302546614', '302573581')
RANGES = ((302531386, 302531403), (302546615, 302546632), (302573582, 302573617))


def recovered_ids():
    return {str(i) for first, last in RANGES for i in range(first, last + 1)}


def merge_row(frozen, approved, image, metadata, data):
    """Only acquisition fields can change; archival identity and OCR remain frozen."""
    for field in ('case_naid', 'object_id', 'original_filename', 'original_url'):
        if frozen[field] != approved[field]:
            raise ValueError('frozen/approved identity conflict: ' + field)
    if frozen['case_page_number'] != approved['case_page_candidate']:
        raise ValueError('frozen/approved ordinal conflict')
    if image['state'] != 'completed' or not metadata:
        raise ValueError('source dependencies incomplete')
    row = dict(frozen)
    row.update(image_status='verified', image_path=str(Path(image['path']).relative_to(data)),
               image_sha256=image['sha256'], image_proof_path=str(Path(image['receipt']).relative_to(data)),
               image_proof_sha256=api.sha_file(Path(image['receipt'])), metadata_status='api_available',
               metadata_response=str(metadata.relative_to(data)), metadata_sha256=api.sha_file(metadata))
    return row


def build(root, data, inventory, previous, saved):
    frozen = acquisition.read_csv(inventory)
    assert len(frozen) == 381 and len({r['object_id'] for r in frozen}) == 381
    cases = acquisition.read_csv(root / 'docs/bluebook-sampling/bluebook-proposed-50.csv')
    assert len(cases) == 50
    approved, bindings = acquisition.load_selection(root / 'docs/bluebook-sampling/bluebook-proposed-50.csv',
        root / 'docs/bluebook-sampling/bluebook-proposed-pages.csv', data, [c['case_naid'] for c in cases])
    assert {r['object_id'] for r in approved} == {r['object_id'] for r in frozen}
    old_run = json.loads((previous / 'run.json').read_bytes())
    saved_run = json.loads((saved / 'run.json').read_bytes())
    assert old_run['inventory_sha256'] == saved_run['inventory_sha256'] == api.sha_file(inventory)
    bindings.update(inventory=api.sha_file(inventory), previous_run=api.sha_file(previous / 'run.json'),
                    saved_recovery_run=api.sha_file(saved / 'run.json'))
    by_id = {r['object_id']:r for r in approved}
    output = data / 'acquisition/bluebook-50'
    metadata, deltas = {}, {}
    for case in cases:
        case_id = case['case_naid']
        path = acquisition.cached_api(data, 'records', case_id)
        assert path is not None
        metadata[case_id] = path
        deltas[case_id] = acquisition.metadata_check(path, [r for r in approved if r['case_naid']==case_id])
    nulls = [r for r in frozen if r['ocr_status']=='null_text']
    assert len(nulls) == 87
    assert {r['object_id'] for r in nulls if r['case_naid'] in CASES} == recovered_ids()
    selections = json.loads((previous / 'selection.json').read_bytes())
    previous_ids = {r['object_id'] for r in selections}
    assert len(previous_ids) == 10
    overlay_rows, readiness = [], []
    for old in frozen:
        obj, case = old['object_id'], old['case_naid']
        approved_row = by_id[obj]
        for field in ('case_naid', 'object_id', 'original_filename', 'original_url'):
            assert old[field] == approved_row[field], 'frozen catalog identity conflict'
        assert old['case_page_number'] == approved_row['case_page_candidate']
        image = acquisition.image_state(approved_row, data, output)
        response = acquisition.cached_api(data, 'extracted-text', case, obj)
        assert response == data / old['ocr_response'] and api.sha_file(response) == old['ocr_sha256']
        row = merge_row(old, approved_row, image, metadata[case], data) if obj in recovered_ids() else dict(old)
        if obj in recovered_ids():
            assert old['image_status']=='missing' and old['metadata_status']=='catalog_only'
            row['api_catalog_url_difference'] = any(d['object_id']==obj for d in deltas[case])
        state = 'outside_null_ocr_experiment'
        if old['ocr_status']=='null_text':
            verified = experiment.validate_row(row, data)
            # Also validate the request-bound cached null response using the acquisition parser.
            assert acquisition.ocr_state(response, metadata[case])['state']=='unavailable'
            state = 'eligible_separate_authorization' if verified else 'blocked_unverified_source'
            folder = previous if obj in previous_ids else saved
            if (folder / f'{obj}.json').exists():
                assert (folder / f'{obj}.txt').is_file(), 'do not repair historical outputs'
                recovery.validate_saved(row, folder, data)
                state = 'previous_saved_review_hold' if folder==previous else 'recovered_saved_review_hold'
            else:
                assert not (folder / f'{obj}.started.json').exists(), 'ambiguous inference hold'
            overlay_rows.append(dict(row, recovery_readiness=state,
                ocr_receipt_sha256=api.sha_file(response.with_suffix('.acquisition.json')),
                metadata_receipt_sha256=api.sha_file(metadata[case].with_suffix('.acquisition.json'))))
        readiness.append(dict(case_naid=case, object_id=obj, case_page_number=old['case_page_number'],
            image_status='verified' if image['state']=='completed' else 'available_unverified',
            image_path=str(Path(image['path']).relative_to(data)), image_sha256=image.get('sha256',''),
            metadata_status='api_available', ocr_status=old['ocr_status'], recovery_readiness=state,
            recovered_this_run=str(obj in recovered_ids()).lower()))
    counts = dict(Counter(r['recovery_readiness'] for r in overlay_rows))
    assert counts == {'previous_saved_review_hold':10, 'recovered_saved_review_hold':5,
                      'eligible_separate_authorization':72}, counts
    overlay = dict(version='bluebook-source-recovery-overlay-v1', inputs_sha256=bindings,
        frozen_inventory=str(inventory.relative_to(root)), rows=overlay_rows,
        summary=dict(null_pages=87, newly_eligible=72, saved_review_holds=15,
                     image_states=dict(Counter(r['image_status'] for r in readiness))),
        scope='Acquisition provenance only; no OCR, review decisions, or database state changed')
    stream=io.StringIO(newline='')
    writer=csv.DictWriter(stream, fieldnames=list(readiness[0]), lineterminator='\n')
    writer.writeheader(); writer.writerows(readiness)
    return api.encoded(overlay), stream.getvalue().encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path.cwd())
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    root=args.root.resolve(); data=root/'data'; output=args.output.resolve()
    assert output.is_relative_to(data/'acquisition/bluebook-50/audits')
    # No network route, including local inference or SQL, is permitted.
    import socket
    def forbidden(*a,**k): raise AssertionError('network forbidden')
    socket.socket.connect=socket.create_connection=forbidden
    overlay,ready=build(root,data,root/'docs/bluebook-sampling/bluebook-50-progress.csv',
        data/'experiments/vision-ocr/evaluation-20261124/live', data/'experiments/vision-ocr/recovery-20261124')
    binding=api.encoded(dict(overlay_sha256=api.digest(overlay), readiness_sha256=api.digest(ready),
        **json.loads(overlay)['summary'], inputs_sha256=json.loads(overlay)['inputs_sha256']))
    for name,content in [('overlay.json',overlay),('source-readiness.csv',ready),('binding.json',binding)]:
        path=output/name
        if args.check: assert path.read_bytes()==content, 'overlay/artifact changed: '+name
        else: api.immutable_write(path,content)
    print(binding.decode())


if __name__=='__main__': main()
