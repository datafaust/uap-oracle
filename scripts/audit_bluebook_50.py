"""Read-only evidence/SQL audit; --write publishes only the requested inventory CSV.

Run from repository root with PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1.
No acquisition, scoring, inference, indexing or migrations are invoked.
"""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import socket

import psycopg
from psycopg.rows import dict_row
from uap_oracle import bluebook_acquire as acquisition
from uap_oracle import nara_api as api

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
CSV = ROOT / 'docs/bluebook-sampling/bluebook-50-progress.csv'
TABLES = ('collections', 'documents', 'pages', 'assets', 'chunks',
          'chunk_embeddings', 'sentence_embeddings', 'processing_runs', 'processing_events')


def sha(path):
    return api.sha_file(path)


def fingerprint(additional_indices=()):
    """Detect evidence changes, including byte content, file additions and mtimes."""
    paths = [p for folder in ('raw/nara/597821', 'raw/nara/api', 'derived/bluebook-pilot',
                             'derived/nara-api', 'derived/bluebook-expansion-20261124',
                             'derived/bluebook-next30-20261124', 'derived/bluebook-next10b-20261124',
                             'derived/bluebook-next10c-20261124',
                             'acquisition/bluebook-50', 'assets')
             for p in (DATA / folder).rglob('*') if p.is_file()]
    paths.extend(p for index in additional_indices for p in index.parent.rglob('*') if p.is_file())
    return {str(p.relative_to(DATA)): (sha(p), p.stat().st_size, p.stat().st_mtime_ns)
            for p in sorted(set(paths))}


def database_fingerprint(conn):
    return {t: conn.execute(f'SELECT md5(coalesce(string_agg(row_hash, \'\' ORDER BY row_hash), \'\')) h '
                           f'FROM (SELECT md5(to_jsonb(t)::text) row_hash FROM {t} t) s').fetchone()['h']
            for t in TABLES}


def forbidden(*args, **kwargs):
    raise AssertionError('network forbidden during evidence audit')


def relative(path):
    return str(Path(path).resolve().relative_to(DATA)) if path else ''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='write inventory; otherwise compare existing CSV')
    parser.add_argument('--expected-counts', nargs=3, type=int, default=(129, 159, 2221), metavar=('PAGES','PARENTS','SENTENCES'))
    parser.add_argument('--additional-index', type=Path, action='append', default=[])
    args = parser.parse_args()
    args.additional_index = [p.resolve() for p in args.additional_index]
    expected_pages, expected_parents, expected_sentences = args.expected_counts
    before = fingerprint(args.additional_index)
    # Explicit target; no application settings or default FAA connection.
    conn = psycopg.connect('postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot',
                           options='-c default_transaction_read_only=on', row_factory=dict_row)
    with conn:
        identity = conn.execute("SELECT current_database() db, current_user usr, "
                                "current_setting('transaction_read_only') read_only").fetchone()
        assert identity == {'db': 'uap_bluebook_pilot', 'usr': 'uap', 'read_only': 'on'}
        db_before = database_fingerprint(conn)
        counts = {t: conn.execute(f'SELECT count(*) n FROM {t}').fetchone()['n'] for t in TABLES}
        assert counts['collections'] == 1 and counts['processing_events'] == 0, counts
        assert [counts[t] for t in TABLES[1:7]] == [expected_pages]*3+[expected_parents]*2+[expected_sentences], counts
        assert conn.info.port == 5434 and conn.info.host == '127.0.0.1'
        assert conn.execute('SELECT collection_id FROM collections').fetchone()['collection_id'] == 'nara-597821-ocr-pilot'
        docs = conn.execute('SELECT * FROM documents ORDER BY document_id').fetchall()
        pages = {p['document_id']: p for p in conn.execute('SELECT * FROM pages').fetchall()}
        assets = {p['document_id']: p for p in conn.execute('SELECT * FROM assets').fetchall()}
        vectors = {p['document_id']: p for p in conn.execute('''
            SELECT c.document_id, count(distinct c.chunk_id) chunks,
              count(distinct e.chunk_id) parents, count(s.sentence_id) sentences
            FROM chunks c LEFT JOIN chunk_embeddings e USING(chunk_id)
            LEFT JOIN sentence_embeddings s USING(chunk_id) GROUP BY c.document_id''').fetchall()}
        # All subsequent Python network connections are prohibited; libpq's existing
        # localhost connection is used solely for a final SELECT fingerprint.
        socket.socket.connect = forbidden
        socket.create_connection = forbidden
        cases_path = ROOT / 'docs/bluebook-sampling/bluebook-proposed-50.csv'
        objects_path = ROOT / 'docs/bluebook-sampling/bluebook-proposed-pages.csv'
        cases = acquisition.read_csv(cases_path)
        rows, hashes = acquisition.load_selection(cases_path, objects_path, DATA,
                                                  [c['case_naid'] for c in cases])
        plan = acquisition.plan(rows, hashes, DATA, DATA / 'acquisition/bluebook-50')
        assert not any(v['state'] == 'failed' for v in plan['operations'].values())
        summary = acquisition.summary(plan, verify_existing=True)
        # Read hash-bound historical classifications. Never call assess()/score.
        assessment_path = DATA / 'acquisition/bluebook-50/audits/ocr37-20261124T002657Z/combined-assessment.json'
        catalog = {str(c['naId']): c for c in json.loads((DATA / 'raw/nara/597821/catalog-export-597821-repaired.json').read_bytes())}
        # Read existing scores only; validate against the unchanged normalized source.
        qualities, scored_text = {}, {}
        for score_path in sorted((DATA / 'derived/nara-api/quality').glob('*.json')):
            assert score_path.stem == sha(score_path), 'saved score filename/hash conflict'
            score = json.loads(score_path.read_bytes())
            if not score.get('diagnostic_only') or len(score.get('results', [])) != 1:
                continue
            q = score['results'][0]
            if not q.get('object_id') or q.get('text_source') != 'nara_extracted_ocr':
                continue
            source_path = Path(score['source']['artifact_path'])
            if not source_path.is_absolute(): source_path = ROOT / source_path
            assert sha(source_path) == score['source']['content_sha256']
            record = json.loads(source_path.read_bytes())['records'][0]
            assert all(q[k] == record[k] for k in ('case_naid','object_id','text_source'))
            assert q['thresholds'] == api.DEFAULT_THRESHOLDS
            prior = qualities.get(q['object_id'])
            if prior: assert prior[0] == q['classification'], 'conflicting saved scores'
            if q['object_id'] in scored_text:
                assert scored_text[q['object_id']] == (q['case_naid'], record['text'])
            scored_text[q['object_id']] = (q['case_naid'], record['text'])
            qualities[q['object_id']] = (q['classification'], relative(score_path), sha(score_path))
        db = {(d['metadata']['case_naid'], d['metadata']['object_id']): d for d in docs}
        assert len(db) == len(docs)
        assert set(db) <= {(r['case_naid'], r['object_id']) for r in rows}
        # Check indexed identity sets against the preserved ingestion artifacts.
        pilot_path = DATA / 'derived/nara-api/02fe3c70895bd4488f62d5e7fea68dad87df4c59ca9e7096f9e971a2022d7683.json'
        expansion_path = DATA / 'derived/bluebook-expansion-20261124/index.json'
        index_paths = [pilot_path, expansion_path,
                       DATA / 'derived/bluebook-next30-20261124/index.json',
                       DATA / 'derived/bluebook-next10b-20261124/index.json', *args.additional_index]
        indices = [json.loads(p.read_bytes()) for p in index_paths]
        expected = [(c['case_naid'], str(p['object_id'])) for i in indices for c in i['cases'] for p in c['pages']]
        assert len(expected) == len(set(expected)) == expected_pages and set(expected) == set(db)
        holds = {(p['case_naid'], p['object_id']) for i in indices for p in i.get('held', [])}
        assert not holds & set(db), 'review/null hold unexpectedly indexed'
        result = []
        for case in cases:
            case_id = case['case_naid']
            group = [r for r in rows if r['case_naid'] == case_id]
            indexed = sum((case_id, r['object_id']) in db for r in group)
            case_status = 'fully_indexed' if indexed == len(group) else 'partially_indexed' if indexed else 'not_indexed'
            metadata = acquisition.cached_api(DATA, 'records', case_id)
            deltas = acquisition.metadata_check(metadata, group) if metadata else []
            sidecar = DATA / f'raw/nara/597821/samples/{case_id}/metadata.json'
            if sidecar.exists():
                assert json.loads(sidecar.read_bytes()) == catalog[case_id]
            assert catalog[case_id]['title'] == case['title']
            for row in group:
                obj = row['object_id']; key = f'{case_id}/{obj}'
                image = plan['operations'][key + '/image']
                ocr_path = acquisition.cached_api(DATA, 'extracted-text', case_id, obj)
                extracted = api.extract(ocr_path, metadata) if ocr_path else None
                text = extracted['records'][0]['text'] if extracted else None
                ocr_status = ('text_available' if isinstance(text, str) and text.strip() else
                              'null_text' if extracted and text is None else
                              'empty_text' if extracted else 'not_acquired')
                if obj in scored_text: assert scored_text[obj] == (case_id, text), 'saved score/source text conflict'
                quality, score_path, score_sha = qualities.get(obj, ('not_scored', '', ''))
                image_status = ('verified' if image['state'] == 'completed' else
                                'available_unverified' if image.get('reason') == 'source_verification' else 'missing')
                blockers = []
                doc = db.get((case_id, obj))
                if not doc:
                    if image_status != 'verified': blockers.append('acquire_image' if image_status == 'missing' else 'verify_image_provenance')
                    if not metadata: blockers.append('acquire_case_metadata')
                    if ocr_status != 'text_available': blockers.append('acquire_ocr' if ocr_status == 'not_acquired' else 'known_unavailable_ocr_needs_separate_text_strategy')
                    if ocr_status == 'text_available': blockers.append('held_for_source_review' if quality == 'needs_review' else 'prepare_validate_and_index')
                    if row['original_filename'].endswith('.jp2'): blockers.append('jp2_index_adapter_and_fidelity_validation')
                v = vectors[doc['document_id']] if doc else {}
                asset = assets[doc['document_id']] if doc else None
                if doc:
                    page = pages[doc['document_id']]
                    assert page['text'] == text and page['page_number'] == 1
                    assert doc['metadata']['case_page_number'] == int(row['case_page_candidate'])
                    assert doc['metadata']['sha256'] == image['sha256']
                    assert doc['source_url'] is None
                    assert v['chunks'] == v['parents'] > 0 and v['sentences'] > 0
                    assert sha(Path(asset['storage_uri'])) == asset['sha256']
                    assert page['extraction_status'] == 'unverified'
                receipt = Path(image['receipt']) if image.get('receipt') else None
                result.append(dict(case_naid=case_id, title=case['title'], year=case['year'],
                    expected_case_objects=len(group), case_indexed_pages=indexed, case_ingestion_status=case_status,
                    case_page_number=row['case_page_candidate'], object_id=obj, original_filename=row['original_filename'],
                    original_url=row['original_url'], image_status=image_status, image_path=relative(image['path']),
                    image_sha256=image.get('sha256', ''), image_proof_path=relative(receipt),
                    image_proof_sha256=sha(receipt) if receipt else '',
                    metadata_status='api_available' if metadata else 'catalog_only',
                    sample_metadata_path=relative(sidecar) if sidecar.exists() else '',
                    sample_metadata_sha256=sha(sidecar) if sidecar.exists() else '',
                    metadata_response=relative(metadata), metadata_sha256=sha(metadata) if metadata else '',
                    api_catalog_url_difference=any(d['object_id'] == obj for d in deltas),
                    ocr_status=ocr_status, ocr_response=relative(ocr_path), ocr_sha256=sha(ocr_path) if ocr_path else '',
                    ocr_text_sha256=api.digest(text.encode()) if text is not None else '',
                    ocr_characters=len(text) if text is not None else '', ocr_quality=quality,
                    score_path=score_path, score_sha256=score_sha,
                    text_verification='unverified' if extracted else 'not_acquired',
                    ingestion_status='indexed' if doc else 'not_indexed',
                    document_id=doc['document_id'] if doc else '', pdf_page_number=1 if doc else '',
                    asset_id=asset['asset_id'] if asset else '', parent_vectors=v.get('parents', 0),
                    sentence_vectors=v.get('sentences', 0), remaining_requirements=';'.join(blockers)))
        assert len(cases) == 50 and len(result) == len(rows)
        assert sum(r['ingestion_status'] == 'indexed' for r in result) == expected_pages
        assert sum(r['parent_vectors'] for r in result) == expected_parents
        assert sum(r['sentence_vectors'] for r in result) == expected_sentences
        # Reuse all saved OCR first, then already-downloaded JPG cases, then new images.
        # Review-held and known-unavailable pages have no acquisition/indexing
        # action in this workflow. Keep their blockers in the inventory without
        # recommending another full-case request batch for them.
        unindexed = [c for c in cases if any(
            r['case_naid'] == c['case_naid'] and r['ingestion_status'] != 'indexed'
            and (r['ocr_status'] == 'not_acquired'
                 or (r['ocr_status'] == 'text_available' and r['ocr_quality'] == 'likely_usable'))
            for r in result)]
        def priority(c):
            group = [r for r in result if r['case_naid'] == c['case_naid'] and r['ingestion_status'] != 'indexed']
            return (not any(r['ocr_status']=='not_acquired' or (r['ocr_status']=='text_available' and r['ocr_quality']=='likely_usable') for r in group), all(r['ocr_status'] in ('null_text', 'empty_text') for r in group),
                    sum(r['image_status'] == 'missing' for r in group) > 0,
                    len(group), c['case_naid'])
        unindexed.sort(key=priority)
        batches = []
        for offset in range(0, len(unindexed), 10):
            ids = [c['case_naid'] for c in unindexed[offset:offset+10]]
            group = [r for r in result if r['case_naid'] in ids]
            # Match the current full-case acquisition tool, including held objects.
            new = sum(r['image_status'] == 'missing' for r in group)
            verify = sum(r['image_status'] == 'available_unverified' for r in group)
            meta = len({r['case_naid'] for r in group if r['metadata_status'] == 'catalog_only'})
            ocr = sum(r['ocr_status'] == 'not_acquired' for r in group)
            batches.append(dict(batch=len(batches)+1, cases=ids, objects=len(group), acquire_images=new,
                                verify_images=verify, metadata_requests=meta, ocr_requests=ocr,
                                potential_new_text_pages=sum(r['ingestion_status'] != 'indexed' and r['ocr_status'] not in ('null_text','empty_text') for r in group),
                                review_held_pages=sum(r['ingestion_status'] != 'indexed' and r['ocr_quality']=='needs_review' for r in group),
                                confirmed_null=sum(r['ocr_status'] == 'null_text' for r in group),
                                logical_requests=new+verify+meta+ocr, maximum_attempts=3*(new+verify+meta+ocr)))
        batch_by_case = {case: b['batch'] for b in batches for case in b['cases']}
        for r in result: r['recommended_batch'] = batch_by_case.get(r['case_naid'], '')
        assert database_fingerprint(conn) == db_before
    assert fingerprint(args.additional_index) == before, 'evidence changed during audit'
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=list(result[0]), lineterminator='\n')
    writer.writeheader(); writer.writerows(result)
    content = buffer.getvalue()
    if args.write:
        CSV.write_text(content, encoding='utf-8')
    else:
        assert CSV.read_text(encoding='utf-8') == content, 'inventory differs from evidence/database'
    print(json.dumps(dict(database=identity, database_counts=counts, database_fingerprints=db_before,
        inputs_sha256=hashes, evidence_files_unchanged=len(before),
        historical_indices_sha256={str(p.relative_to(DATA)): sha(p) for p in index_paths},
        assessment_sha256=sha(assessment_path), acquisition=summary,
        case_status=dict(Counter(next(r['case_ingestion_status'] for r in result if r['case_naid']==c['case_naid']) for c in cases)),
        images=dict(Counter(r['image_status'] for r in result)), ocr=dict(Counter(r['ocr_status'] for r in result)),
        quality=dict(Counter(r['ocr_quality'] for r in result)),
        provenance_complete_unindexed_text=sum(r['ingestion_status']=='not_indexed' and r['ocr_status']=='text_available' and r['image_status']=='verified' and r['metadata_status']=='api_available' for r in result),
        unindexed_quality=dict(Counter(r['ocr_quality'] for r in result if r['ingestion_status']=='not_indexed')),
        unindexed_ocr=dict(Counter(r['ocr_status'] for r in result if r['ingestion_status']=='not_indexed')),
        immediately_ingestible_pages=sum(r['ingestion_status']=='not_indexed' and r['ocr_status']=='text_available' and r['image_status']=='verified' and r['metadata_status']=='api_available' and r['ocr_quality']=='likely_usable' for r in result),
        batches=batches, csv_sha256=api.digest(content.encode())), indent=2))


if __name__ == '__main__':
    main()
