"""Offline selection audit only: no requests, OCR, ingestion or database access."""
import argparse
import collections
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import re


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def year(record):
    return int(re.findall(r"\b(19[4-6]\d)\b", record['title'])[-1])


def write_csv(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, required=True)
    parser.add_argument('--atlas', type=Path, required=True)
    parser.add_argument('--original-catalog', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    if args.output.resolve().is_relative_to(args.data_root.resolve()):
        parser.error('output must be outside the existing data tree')
    root = args.data_root
    raw = root / 'raw/nara/597821'
    catalog = raw / 'catalog-export-597821-repaired.json'
    records = load(catalog)
    by_id = {str(r['naId']): r for r in records}
    assert len(records) == len(by_id), 'ambiguous catalog identities'
    source_csv = repo / 'scripts/bluebook_sample_50.csv'
    original = list(csv.DictReader(source_csv.open()))
    assert len(original) == len({r['naid'] for r in original}) == 50
    spec = importlib.util.spec_from_file_location('original_sampler', repo / 'scripts/download_bluebook_sample.py')
    sampler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sampler)  # main/download functions are never called.
    # Neutralize the historical folder exclusion for metadata eligibility only.
    sampler.OUTPUT = args.output / 'unused-historical-samples'
    assert not sampler.OUTPUT.exists()
    for row in original:
        record = by_id[row['naid']]
        assert sampler.valid_case(record)
        assert (row['title'], int(row['image_count']), int(row['decade'])) == (
            record['title'], len(record['digitalObjects']), sampler.get_decade(record['title']))
    rng = random.Random(sampler.SEED)
    reconstructed = []
    for decade, quota in sampler.QUOTAS.items():
        candidates = sorted((r for r in records if sampler.valid_case(r)
                             and sampler.get_decade(r['title']) == decade), key=lambda r: r['naId'])
        reconstructed.extend(str(r['naId']) for r in rng.sample(candidates, quota))
    # Reconstruct the historical draw with only the earlier Delaware folder excluded.
    rng = random.Random(sampler.SEED)
    historical = []
    for decade, quota in sampler.QUOTAS.items():
        candidates = sorted((r for r in records if sampler.valid_case(r) and r['naId'] != 28929106
                             and sampler.get_decade(r['title']) == decade), key=lambda r: r['naId'])
        historical.extend(str(r['naId']) for r in rng.sample(candidates, quota))
    assert historical == [r['naid'] for r in original]
    try:
        json.loads(args.original_catalog.read_text())
    except json.JSONDecodeError as error:
        text = args.original_catalog.read_text()
        assert json.loads(text[:error.pos] + ',' + text[error.pos:]) == records
        repair = {'character_offset': error.pos, 'operation': 'insert one comma; parsed structures match repaired catalog'}
    else:
        raise ValueError('expected original export with missing comma')
    atlas = {r['nara_id']: r for r in csv.DictReader(args.atlas.open())}
    pilot_config = repo / 'config/bluebook-pilot.json'
    pilots = {r['case_naid']: r['reason'] for r in load(pilot_config)['cases']}
    selected = [r['naid'] for r in original]
    reasons = {c: 'Retained original seed-42 candidate' for c in selected}
    replacements = []

    def add(case, reason):
        decade = year(by_id[case]) // 10 * 10
        counts = collections.Counter(year(by_id[c]) for c in selected)
        # Preserve pilots, sole-year coverage, and existing non-US/uncertain locations.
        removable = [c for c in selected if c not in pilots and year(by_id[c]) // 10 * 10 == decade
                     and counts[year(by_id[c])] > 1 and atlas.get(c, {}).get('country_code') == 'US']
        victim = min(removable, key=lambda c: (-counts[year(by_id[c])], len(by_id[c]['digitalObjects']), -int(c)))
        selected[selected.index(victim)] = case
        reasons[case] = reason
        replacements.append({'removed': victim, 'added': case, 'reason': reason})

    for case in sorted(pilots, key=int):
        if case not in selected:
            add(case, 'Reuse fifth pilot; existing source mappings, OCR and reported indexing')
    # Explicit strata; lowest eligible numeric NAID is the stable tie break.
    for y, low, high, marker, international in [
        (1951, 1, 1, False, False), (1959, 16, 40, False, True),
        (1964, 16, 40, False, False), (1965, 2, 15, True, False),
        (1966, 16, 40, False, False), (1967, 2, 15, False, False),
        (1968, 16, 40, False, False), (1969, 2, 15, False, False),
    ]:
        candidates = []
        for c, r in by_id.items():
            if not re.findall(r'\b(19[4-6]\d)\b', r['title']):
                continue
            flagged = bool(re.search(r'\[(BLANK|ILLEGIBLE)\]', r['title'], re.I))
            objects = r.get('digitalObjects', [])
            safe = objects and all(re.fullmatch(r'https://catalog\.archives\.gov/[^\s]+\.(?:jpg|jp2)', o.get('objectUrl', ''), re.I)
                                   and o.get('objectId') and o.get('objectFilename') for o in objects)
            if (year(r) == y and low <= len(objects) <= high and flagged == marker and safe
                    and (not international or atlas.get(c, {}).get('country_code') not in (None, '', 'US'))):
                candidates.append(c)
        assert candidates, f'no local candidate for {y}'
        c = min(candidates, key=int)
        add(c, f'Cover missing year {y}; {low}-{high} image stratum'
            + ('; partial title label retained, scan quality unknown' if marker else '')
            + ('; non-US location from third-party Atlas' if international else ''))
    assert len(selected) == len(set(selected)) == 50 and set(pilots) <= set(selected)
    assert {year(by_id[c]) for c in selected} == set(range(1947, 1970))
    inputs = [Path(__file__), catalog, source_csv, repo / 'scripts/download_bluebook_sample.py', pilot_config, args.atlas, args.original_catalog]
    coverage_path = root / 'evaluations/bluebook-ocr-pilot/coverage.json'
    coverage = load(coverage_path)
    inputs.append(coverage_path)
    indexed_files = {d['filename'] for d in coverage['documents']}
    cases, pages = [], []
    page_map_path = root / 'derived/bluebook-pilot/pilot-page-map.csv'
    page_map = {(r['case_id'], r['object_id']): int(r['page_num']) for r in csv.DictReader(page_map_path.open())}
    inputs.append(page_map_path)
    for c in sorted(selected, key=lambda c: (year(by_id[c]), int(c))):
        r = by_id[c]
        objects = r['digitalObjects']
        assert len({str(o['objectId']) for o in objects}) == len(objects)
        folder = raw / 'samples' / c
        metadata = folder / 'metadata.json'
        if metadata.exists():
            assert load(metadata) == r
            inputs.append(metadata)
        manifest_path = root / 'derived/bluebook-pilot' / c / 'manifest.json'
        manifest = load(manifest_path) if manifest_path.exists() else None
        if manifest:
            inputs.append(manifest_path)
        jpg_count = api_count = local_ocr_count = mapping_count = indexed_count = 0
        for n, obj in enumerate(objects, 1):
            oid = str(obj['objectId'])
            jpg = folder / f'page-{n:03d}.jpg'
            exists = jpg.is_file() and not jpg.is_symlink() and jpg.stat().st_size > 0
            jpg_hash = sha(jpg) if exists else ''
            mapped = False
            if manifest:
                p = manifest['identity']['case']['pages'][n-1]
                proof = next(v for v in manifest['source_verification'] if str(v['identity']['objectId']) == oid)
                assert p['sha256'] == jpg_hash == proof['remote_sha256']
                assert p['nara_object'] == obj and proof['identity']['objectUrl'] == obj['objectUrl']
                assert page_map[(c, oid)] == n
                mapped = True
            ocr_paths = []
            for sidecar in sorted((root / 'raw/nara/api/extracted-text').glob(f'{c}-{oid}-*.acquisition.json')):
                acq = load(sidecar)
                artifact = sidecar.with_name(sidecar.name.replace('.acquisition.json', '.json'))
                assert sha(artifact) == acq['content_sha256']
                payload = load(artifact)
                if acq['mode'] == 'live' and str(payload['naId']) == c:
                    matches = [o for o in payload['digitalObjects'] if str(o['objectId']) == oid and o.get('extractedText', '').strip()]
                    if matches:
                        ocr_paths.append(str(artifact.relative_to(root)))
                        inputs.extend([sidecar, artifact])
            local_ocr = root / 'derived/bluebook-pilot' / c / f'page-{n:03d}.txt'
            if local_ocr.is_file():
                assert manifest and sha(local_ocr) == manifest['output_hashes'][local_ocr.name]
            indexed = f'{c}/{oid}.derived.pdf' in indexed_files
            jpg_count += exists
            api_count += bool(ocr_paths)
            local_ocr_count += local_ocr.is_file()
            mapping_count += mapped
            indexed_count += indexed
            pages.append(dict(case_naid=c, case_page_candidate=n, object_id=oid,
                              original_filename=obj['objectFilename'], original_url=obj['objectUrl'],
                              local_jpg=str(jpg.relative_to(root)) if exists else '', jpg_sha256=jpg_hash,
                              mapping_status='existing_url_hash_proof_checked' if mapped else 'ordinal_candidate_unverified',
                              existing_api_ocr_artifacts=';'.join(ocr_paths)))
        metadata_artifacts = []
        for sidecar in sorted((root / 'raw/nara/api/records').glob(f'{c}-case-*.acquisition.json')):
            acq = load(sidecar)
            if acq['mode'] == 'live' and acq['parameters'] == {'naId_is': c}:
                artifact = sidecar.with_name(sidecar.name.replace('.acquisition.json', '.json'))
                assert sha(artifact) == acq['content_sha256']
                hits = load(artifact)['body']['hits']['hits']
                assert len(hits) == 1 and str(hits[0]['_source']['record']['naId']) == c
                metadata_artifacts.append(str(artifact.relative_to(root)))
                inputs.extend([sidecar, artifact])
        geo = atlas.get(c, {})
        cases.append(dict(case_naid=c, title=r['title'], year=year(r), decade=year(r)//10*10,
                          location_from_title=re.sub(r',?\s*(?:[A-Za-z]+\s+)?19\d\d.*$', '', r['title']),
                          atlas_country=geo.get('country_code', ''), atlas_admin1=geo.get('admin1', ''),
                          location_provenance='Title-derived text; country/admin1 are third-party Encounter Atlas, unverified',
                          digital_object_count=len(objects), source_formats=';'.join(sorted({Path(o['objectFilename']).suffix.lower() for o in objects})), existing_jpg_count=jpg_count,
                          missing_source_image_count=len(objects)-jpg_count, existing_api_ocr_pages=api_count,
                          existing_local_ocr_pages=local_ocr_count, verified_mapping_pages=mapping_count,
                          ingestion_status=f'reported_indexed_pilot_{indexed_count}_pages_snapshot_only' if indexed_count else 'no_local_ingestion_evidence_db_not_audited',
                          coverage_class='existing_pilot' if c in pilots else ('downloaded_no_ingestion_evidence' if jpg_count else 'new_acquisition'),
                          existing_exact_api_metadata=';'.join(metadata_artifacts),
                          metadata_status='local_metadata_matches_catalog' if metadata.exists() else 'repaired_catalog_only',
                          scan_quality_evidence=pilots.get(c, 'Unknown; no image review in this exercise'),
                          selection_rationale=reasons[c],
                          acquisition_requirements=f'{len(objects)-jpg_count} source images; {len(objects)-api_count} object OCR responses; '
                          + ('reuse pilot proofs and OCR; no reingestion proposed' if c in pilots else 'API case metadata; validate object/page mapping before indexing; retain JP2 bytes where listed'),
                          object_references=';'.join(str(o['objectId']) for o in objects)))
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / 'bluebook-proposed-50.csv', cases)
    write_csv(args.output / 'bluebook-proposed-pages.csv', pages)
    def distribution(ids):
        return dict(years=dict(sorted(collections.Counter(year(by_id[c]) for c in ids).items())),
                    decades=dict(sorted(collections.Counter(year(by_id[c])//10*10 for c in ids).items())),
                    pages=sum(len(by_id[c]['digitalObjects']) for c in ids),
                    size_bins=dict(collections.Counter('1' if len(by_id[c]['digitalObjects']) == 1 else
                                  '2-5' if len(by_id[c]['digitalObjects']) <= 5 else
                                  '6-15' if len(by_id[c]['digitalObjects']) <= 15 else '16+' for c in ids)),
                    countries=dict(sorted(collections.Counter(atlas.get(c, {}).get('country_code', 'unknown') for c in ids).items())))
    summary = dict(catalog_records=len(records), catalog_completeness='local full export available; remote completeness unverified',
                   catalog_repair=repair, original_excluding_only_28929106_draw_matches=historical == [r['naid'] for r in original],
                   original_empty_folder_draw_matches=reconstructed == [r['naid'] for r in original],
                   original=distribution([r['naid'] for r in original]), proposed=distribution(selected), replacements=replacements,
                   totals={k: sum(c[k] for c in cases) for k in ['digital_object_count','existing_jpg_count','missing_source_image_count','existing_api_ocr_pages','existing_local_ocr_pages','verified_mapping_pages']},
                   coverage_classes=dict(collections.Counter(c['coverage_class'] for c in cases)),
                   inputs_sha256={str(p.resolve()): sha(p) for p in sorted(set(inputs))})
    (args.output / 'bluebook-sampling-audit.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({k:v for k,v in summary.items() if k != 'inputs_sha256'}, indent=2))


if __name__ == '__main__':
    main()
