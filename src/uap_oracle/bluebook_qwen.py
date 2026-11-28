"""Offline, hash-bound Qwen candidate adapter for the existing Blue Book indexer.

Never acquires sources, runs OCR or corrects text. Human review and transcription
verification are separate: every indexed page remains unverified.
"""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlparse

from PIL import Image
import pymupdf

from . import bluebook_acquire as acquisition
from . import nara_api as api
from .bluebook_pilot import sha_file
from .ingest import PreparedPdfInput
from .source import stable_id

VERSION = 'bluebook-qwen-v1'
COLLECTION = 'nara-597821-ocr-pilot'
TABLES = ('collections', 'documents', 'pages', 'assets', 'chunks', 'chunk_embeddings',
          'sentence_embeddings', 'processing_runs', 'processing_events')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def binding(path):
    return dict(path=str(path.resolve()), sha256=sha_file(path))


def checked_path(base, relative, data, digest):
    path = (base / unquote(relative)).resolve()
    require(path.is_relative_to(data.resolve()) and path.is_file(), 'unsafe/missing source path')
    require(sha_file(path) == digest, f'source hash mismatch: {path}')
    return path


def read_reviews(path, entries, set_manifest):
    selected = json.loads(set_manifest.read_bytes())
    by_id = {r['object_id']: r for r in entries}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        require(len(reader.fieldnames) == len(set(reader.fieldnames)), 'duplicate review CSV headers')
        rows = list(reader)
    require(len(rows) == len(selected) and len({r['object_id'] for r in rows}) == len(rows), 'review count/duplicate conflict')
    require({r['object_id'] for r in rows} == {r['object_id'] for r in selected}, 'review set identities conflict')
    set_id = hashlib.sha256(set_manifest.parent.resolve().as_uri().encode()).hexdigest()
    for row in rows:
        require(row['object_id'] in by_id, 'review outside candidate set')
        for source in (by_id[row['object_id']], next(r for r in selected if r['object_id'] == row['object_id'])):
            for field in ('case_naid', 'object_id', 'image_sha256', 'transcript_sha256'):
                require(row[field] == source[field], f'review binding mismatch: {field}')
            require(str(row['page_number']) == str(source['page_number']), 'review page ordinal mismatch')
        require(not row.get('review_set_id') or row['review_set_id'] == set_id, 'review set ID mismatch')
        require(row['review_decision'] in ('', 'Accept', 'Needs correction', 'Unusable'), 'invalid review decision')
    return {r['object_id']: dict(status='human_accepted' if r['review_decision'] == 'Accept' else
        'not_individually_reviewed' if not r['review_decision'] else 'human_review_hold',
        decision=r['review_decision'], notes=r.get('review_notes', ''), reviewer=r.get('reviewer', ''),
        evidence=binding(path), review_set_id=r.get('review_set_id', '')) for r in rows}


def unusable_reasons(text, response, review):
    reasons = []
    if not isinstance(text, str) or not text.strip():
        return ['empty_transcription']
    if text.strip() == '[NO READABLE TEXT]':
        reasons.append('model_reports_no_readable_text')
    if response.get('message', {}).get('role') != 'assistant' or '```' in text:
        reasons.append('malformed_transcription')
    if response.get('done') is not True or response.get('done_reason') != 'stop':
        reasons.append('incomplete_or_token_cap')
    # Same diagnostic thresholds as the saved recovery harness. Do not clean or
    # trim repetitions; even the repeated-checkbox warning remains on hold.
    tokens = re.findall(r'\w+|\[illegible\]|\[redacted\]', text.lower())
    grams = Counter(tuple(tokens[i:i+6]) for i in range(len(tokens)-5))
    lines = Counter(line.strip().lower() for line in text.splitlines() if line.strip())
    if (grams and max(grams.values()) >= 8) or (lines and max(lines.values()) >= 12):
        reasons.append('excessive_repetition')
    if review['decision'] in ('Needs correction', 'Unusable'):
        reasons.append('explicit_human_review_hold')
    return reasons


def validate_candidate(row, approved, data, folder, inventory_hash, reference_run):
    for key in ('case_naid', 'object_id', 'original_filename', 'original_url'):
        require(row[key] == approved[key], f'approved identity mismatch: {key}')
    require(row['original_nara_image_url'] == approved['original_url'] and
            str(row['case_page_number']) == approved['case_page_candidate'], 'approved URL/page mismatch')
    paths = {key: checked_path(folder, row[key], data, row[hash_key]) for key, hash_key in
        [('image_href','image_sha256'), ('transcript_href','transcript_sha256'),
         ('display_href','display_sha256'), ('response_href','response_sha256')]}
    raw = json.loads(paths['response_href'].read_bytes())
    for key in ('case_naid', 'object_id', 'case_page_number'):
        require(str(raw[key]) == str(row[key]), f'Qwen identity mismatch: {key}')
    require(raw['input_sha256'] == row['image_sha256'] and raw['submitted_sha256'] == row['display_sha256'], 'Qwen input hash mismatch')
    require(Path(raw['submitted_path']).resolve() == paths['display_href'], 'Qwen input path mismatch')
    text = paths['transcript_href'].read_bytes().decode('utf-8')
    require(raw.get('success') is True and text == raw['response']['message']['content'] == row['transcript'], 'Qwen raw/TXT/manifest conflict')
    run_path = paths['response_href'].parent / 'run.json'
    run = json.loads(run_path.read_bytes())
    require(run['inventory_sha256'] == inventory_hash, 'Qwen frozen inventory mismatch')
    for key in ('prompt', 'options', 'think', 'stream'):
        require(run[key] == reference_run[key], f'Qwen settings conflict: {key}')
    require(run['model']['digest'] == reference_run['model']['digest'] and
            raw['response']['model'] == run['model']['name'], 'Qwen model revision conflict')
    if 'run_sha256' in raw:
        require(raw['run_sha256'] == sha_file(run_path), 'Qwen run hash mismatch')
    else:
        selection = json.loads((run_path.parent / 'selection.json').read_bytes())
        selected = next((r for r in selection if r['object_id'] == row['object_id']), None)
        require(selected and selected['image_sha256'] == row['image_sha256'], 'original experiment selection conflict')
    if 'source_mapping' in raw:
        for key in ('case_naid','object_id','case_page_number','image_sha256','ocr_sha256'):
            require(raw['source_mapping'][key] == row[key], f'Qwen saved mapping conflict: {key}')
    with Image.open(paths['image_href']) as original, Image.open(paths['display_href']) as display:
        require(original.size == display.size and original.convert('RGB').tobytes() == display.convert('RGB').tobytes(), 'original/submitted pixels conflict')
        dimensions = original.size
    return paths, raw, run_path, run, text, dimensions


def build_index(paths):
    data = paths['data_root'].resolve()
    entries = json.loads(paths['manifest'].read_bytes())
    frozen = acquisition.read_csv(paths['inventory'])
    require(len(frozen) == 381 and len({r['object_id'] for r in frozen}) == 381, 'approved inventory cardinality conflict')
    nulls = {r['object_id']: r for r in frozen if r['ocr_status'] == 'null_text'}
    require(len(entries) == len(nulls) == 87 and {r['object_id'] for r in entries} == set(nulls), 'candidate/null identity set conflict')
    cases = acquisition.read_csv(paths['cases'])
    approved, _ = acquisition.load_selection(paths['cases'], paths['objects'], data, [c['case_naid'] for c in cases])
    require(len(approved) == 381 and len(cases) == 50, 'approved manifest size conflict')
    by_id = {r['object_id']: r for r in approved}
    overlay = json.loads(paths['overlay'].read_bytes())
    committed = json.loads(paths['overlay_binding'].read_bytes())
    require(committed['overlay_sha256'] == sha_file(paths['overlay']) and
            committed['inputs_sha256']['inventory'] == sha_file(paths['inventory']), 'overlay binding conflict')
    for key, path in [('case_manifest', paths['cases']), ('object_manifest', paths['objects']),
                      ('catalog', data/'raw/nara/597821/catalog-export-597821-repaired.json')]:
        require(committed['inputs_sha256'][key] == sha_file(path), 'approved overlay input changed: '+key)
    overlay_rows = {r['object_id']: r for r in overlay['rows']}
    require(len(overlay['rows']) == len(overlay_rows) and set(overlay_rows) == set(nulls), 'overlay null set conflict')
    reviews = read_reviews(paths['decisions'], entries, paths['review_manifest'])
    require(len(reviews) == 15, 'expected 15 exported human decisions')
    reference_path = data / 'experiments/vision-ocr/evaluation-20261124/live/run.json'
    reference = json.loads(reference_path.read_bytes())
    require(sha_file(reference_path) == committed['inputs_sha256']['previous_run'], 'original run binding conflict')
    pages, held, metadata = [], [], {}
    for row in sorted(entries, key=lambda r:r['object_id']):
        obj, case = row['object_id'], row['case_naid']
        for key in ('case_naid','object_id','case_page_number','image_path','image_sha256','ocr_response','ocr_sha256','metadata_response','metadata_sha256'):
            require(row[key] == overlay_rows[obj][key], f'candidate/overlay conflict: {obj} {key}')
        require(row['ocr_sha256'] == nulls[obj]['ocr_sha256'], 'frozen null response conflict')
        if case not in metadata:
            metadata[case] = acquisition.cached_api(data, 'records', case)
            require(metadata[case] is not None, 'missing metadata acquisition')
            acquisition.metadata_check(metadata[case], [r for r in approved if r['case_naid'] == case])
        require(metadata[case] == data / row['metadata_response'] and sha_file(metadata[case]) == row['metadata_sha256'], 'metadata hash/path conflict')
        null_path = acquisition.cached_api(data, 'extracted-text', case, obj)
        require(null_path == data / row['ocr_response'] and sha_file(null_path) == row['ocr_sha256'], 'null response acquisition conflict')
        require(acquisition.ocr_state(null_path, metadata[case])['state'] == 'unavailable', 'NARA OCR is not null')
        candidate = validate_candidate(row, by_id[obj], data, paths['manifest'].parent, sha_file(paths['inventory']), reference)
        files, raw, run_path, run, text, dimensions = candidate
        if run_path.parent.name == 'recovery-20261124':
            require(sha_file(run_path) == committed['inputs_sha256']['saved_recovery_run'], 'saved recovery run binding conflict')
        state = acquisition.image_state(by_id[obj], data, data / 'acquisition/bluebook-50')
        review = reviews.get(obj, dict(status='not_individually_reviewed', decision='', notes=''))
        reasons = unusable_reasons(text, raw['response'], review)
        if state['state'] != 'completed':
            require(obj == '28989299' and not row['source_bytes_verified'] and not row['proof_href'], 'unexpected source proof failure')
            reasons.append('unverified_source_bytes')
        else:
            require(Path(state['path']) == files['image_href'] and state['sha256'] == row['image_sha256'], 'acquired source differs')
            proof = checked_path(paths['manifest'].parent, row['proof_href'], data, row['image_proof_sha256'])
            require(proof == Path(state['receipt']), 'source receipt path conflict')
        if 'overlay_sha256' in run:
            require(run['overlay_sha256'] == sha_file(paths['overlay']), 'inference overlay binding conflict')
        provenance = dict(case_naid=case, object_id=obj, case_page_number=int(row['case_page_number']),
            pdf_page_number=1, verification_status='unverified', transcription_status='unverified',
            extraction_method='qwen_vision', human_review_status=review['status'], human_review=review,
            sha256=row['image_sha256'], image_sha256=row['image_sha256'], text_sha256=row['transcript_sha256'],
            transcript_sha256=row['transcript_sha256'], local_path=str(files['image_href']),
            width=dimensions[0], height=dimensions[1], image_format=row['image_format'],
            nara_object=dict(objectId=obj,objectFilename=row['original_filename'],objectUrl=row['original_url']),
            mapping_status='verified_catalog_url_sha256' if state['state']=='completed' else 'unverified',
            api_jpg_url=row['original_url'], original_image_url=row['original_url'],
            acquisition_receipt=state.get('receipt'), acquisition_receipt_sha256=row.get('image_proof_sha256'),
            null_ocr_response=binding(null_path), null_ocr_receipt=binding(null_path.with_suffix('.acquisition.json')),
            metadata_response=binding(metadata[case]), metadata_receipt=binding(metadata[case].with_suffix('.acquisition.json')),
            qwen_model=run['model'], qwen_parameters={k:run[k] for k in ('prompt','options','think','stream')},
            qwen_run=binding(run_path), qwen_response=binding(files['response_href']),
            qwen_transcript=binding(files['transcript_href']), qwen_submitted_image=binding(files['display_href']),
            wall_seconds=raw['wall_seconds'], quality_warnings=row['quality_warnings'],
            review_observations=row['known_ocr_issues'], historical_ingestion_hold=nulls[obj].get('remaining_requirements',''))
        item = dict(provenance=provenance, text=text, title=row['case_title'])
        if reasons:
            held.append(dict(case_naid=case,object_id=obj,reasons=reasons,human_review=review,
                             image_sha256=row['image_sha256'],transcript_sha256=row['transcript_sha256']))
        else:
            pages.append(item)
    return dict(version=VERSION, inputs={k:binding(p) for k,p in paths.items() if k != 'data_root'},
                data_root=str(data), pages=pages, held=held,
                counts=dict(candidates=87, eligible=len(pages), excluded=len(held),
                            human_accepted=sum(p['provenance']['human_review_status']=='human_accepted' for p in pages),
                            not_individually_reviewed=sum(p['provenance']['human_review_status']=='not_individually_reviewed' for p in pages)))


def validate_index(index):
    require(index['version'] == VERSION, 'unknown Qwen contract')
    paths = {'data_root':Path(index['data_root'])}
    for key, value in index['inputs'].items():
        require(sha_file(Path(value['path'])) == value['sha256'], 'Qwen contract input changed: '+key)
        paths[key] = Path(value['path'])
    require(build_index(paths) == index, 'Qwen contract reconstruction conflict')
    return index['pages']


def page_pdf(provenance):
    """Pixel-faithful viewing derivative; original JP2 bytes remain outside SQL."""
    path = Path(provenance['local_path'])
    require(sha_file(path)==provenance['sha256'], 'source image changed before PDF preparation')
    with Image.open(path) as source:
        rgb = source.convert('RGB')
        pix = pymupdf.Pixmap(pymupdf.csRGB, rgb.width, rgb.height, rgb.tobytes(), False)
    with pymupdf.open() as pdf:
        pdf.set_metadata(dict(title=f"DERIVED Blue Book {provenance['case_naid']}/{provenance['object_id']}",
            subject='Locally assembled from original NARA page image; not a NARA original PDF',creator=VERSION))
        page=pdf.new_page(width=pix.width*72/150,height=pix.height*72/150)
        page.insert_image(page.rect,pixmap=pix)
        return pdf.tobytes(no_new_id=True,deflate=True)


def prepare_page(item, output):
    p=item['provenance']
    version=VERSION+':'+api.digest(json.dumps(p,sort_keys=True).encode())
    data=page_pdf(p)
    output.mkdir(parents=True,exist_ok=True)
    path=output/f"{p['case_naid']}-{p['object_id']}-{p['sha256']}.pdf"
    if path.exists():require(path.read_bytes()==data,'derived Qwen PDF changed')
    else:api.immutable_write(path,data)
    return PreparedPdfInput(name=f"{p['case_naid']}/{p['object_id']}.derived.pdf",size=len(data),path=path,
        pages=[dict(page_number=1,text=item['text'],extraction_method='qwen_vision',extraction_version=version,
                    extraction_status='unverified',quality_metadata=p)],
        title=item['title'],metadata=p,asset_metadata=dict(source_pages=[p],verification_status='unverified'),
        extraction_version=version)


def expected_vectors(item):
    from .chunk import make_chunks
    from .sentences import representations
    chunks=make_chunks([dict(page_number=1,text=item['text'])])
    return len(chunks),sum(len(representations(dict(c,chunk_id='preflight'))) for c in chunks)


def target_url():
    from . import settings
    url=settings.DATABASE_URL
    parsed=urlparse(url)
    require(parsed.hostname in ('127.0.0.1','localhost') and parsed.port==5434 and
            parsed.path=='/uap_bluebook_pilot', 'Qwen indexing requires Blue Book localhost:5434/uap_bluebook_pilot')
    require(settings.BLUEBOOK_DATABASE_URL==url, 'both database settings must explicitly target Blue Book')
    return url


def database_preflight(index, index_path):
    """Read-only duplicate/baseline gate; refuse replacement or vector repairs."""
    import psycopg
    from psycopg.rows import dict_row
    from .embeddings import model_version
    from .settings import MODEL_NAME, MODEL_DIM, CHUNKING_VERSION
    baseline_path=Path(index['inputs']['database_baseline']['path'])
    baseline=json.loads(baseline_path.read_bytes())
    require(set(baseline['counts'])==set(baseline['rows'])==set(TABLES), 'invalid database snapshot tables')
    require((baseline['counts']['pages'],baseline['counts']['chunk_embeddings'],baseline['counts']['sentence_embeddings']) == (274,333,4542), 'unexpected authorized baseline')
    version=model_version()
    with psycopg.connect(target_url(),options='-c default_transaction_read_only=on',row_factory=dict_row) as c:
        require(c.info.port==5434 and c.info.dbname=='uap_bluebook_pilot' and c.info.user==baseline['identity']['user'], 'database identity mismatch')
        for table, hashes in baseline['rows'].items():
            current=[r['h'] for r in c.execute(f'SELECT md5(to_jsonb(t)::text) h FROM {table} t ORDER BY h')]
            require(not Counter(hashes)-Counter(current), 'protected database rows changed: '+table)
        for table in ('chunk_embeddings','sentence_embeddings'):
            versions=c.execute(f'SELECT DISTINCT embedding_model,embedding_version,vector_dims(embedding) dim FROM {table}').fetchall()
            require(versions==[dict(embedding_model=MODEL_NAME,embedding_version=version,dim=MODEL_DIM)], 'embedding version/dimension mismatch')
        collection=c.execute('SELECT to_jsonb(c) value FROM collections c WHERE collection_id=%s',(COLLECTION,)).fetchone()['value']
        docs=c.execute('SELECT * FROM documents').fetchall()
        identities={(d['metadata']['case_naid'],d['metadata']['object_id']):d for d in docs}
        require(len(identities)==len(docs), 'duplicate database case/object identity')
        already=[]
        for item in index['pages']:
            p=item['provenance'];ident=stable_id(COLLECTION,f"{p['case_naid']}/{p['object_id']}.derived.pdf")
            same=[d for d in docs if d['document_id']==ident]
            existing=identities.get((p['case_naid'],p['object_id']))
            if not existing:
                require(not same,'stable document ID collision')
                continue
            expected_version=VERSION+':'+api.digest(json.dumps(p,sort_keys=True).encode())
            require(existing['document_id']==ident and existing['metadata']==p and
                    existing['extraction_version']==expected_version and existing['chunking_version']==CHUNKING_VERSION,
                    'existing record would be overwritten: '+p['object_id'])
            page=c.execute('SELECT * FROM pages WHERE document_id=%s',(ident,)).fetchone()
            require(page['extraction_method']=='qwen_vision' and page['extraction_status']=='unverified' and
                    page['text']==item['text'] and page['quality_metadata']==p,'existing Qwen page changed')
            asset=c.execute('SELECT * FROM assets WHERE document_id=%s',(ident,)).fetchone()
            require(asset['metadata']['source_pages']==[p] and sha_file(Path(asset['storage_uri']))==asset['sha256']==existing['sha256'],'existing Qwen asset changed')
            counts=c.execute('SELECT (SELECT count(*) FROM chunks WHERE document_id=%s) chunks, '
                '(SELECT count(*) FROM chunk_embeddings e JOIN chunks c USING(chunk_id) WHERE c.document_id=%s) parents, '
                '(SELECT count(*) FROM sentence_embeddings e JOIN chunks c USING(chunk_id) WHERE c.document_id=%s) sentences', (ident,ident,ident)).fetchone()
            parents,sentences=expected_vectors(item)
            require(counts==dict(chunks=parents,parents=parents,sentences=sentences),'unexpected incomplete Qwen vectors; no repair authorized')
            already.append(item)
        totals={t:c.execute(f'SELECT count(*) n FROM {t}').fetchone()['n'] for t in baseline['counts']}
        expected=dict(baseline['counts'])
        for key in ('documents','pages','assets'):expected[key]+=len(already)
        for item in already:
            parents,sentences=expected_vectors(item)
            expected['chunks']+=parents;expected['chunk_embeddings']+=parents;expected['sentence_embeddings']+=sentences
        for key in expected:
            if key!='processing_runs':require(totals[key]==expected[key],'unexpected database total: '+key)
        # Every new run must belong to this exact immutable contract.
        run_hashes=Counter(baseline['rows']['processing_runs'])
        for run in c.execute('SELECT *,md5(to_jsonb(r)::text) h FROM processing_runs r'):
            if run_hashes[run['h']]:run_hashes[run['h']]-=1;continue
            require(run['config'].get('index_sha256')==sha_file(index_path) and run['status']=='completed' and
                    run['failure_count']==0 and run['file_count']==len(index['pages']), 'unexpected database processing run')
        return dict(counts=totals,already_indexed=len(already),expected_inserts=len(index['pages'])-len(already)),collection


def index_qwen(index_path, raw_root, output):
    from .ingest import ingest
    index=json.loads(index_path.read_bytes())
    target_url()  # Never allow the default FAA import connection.
    require(raw_root.resolve()==Path(index['data_root']), 'Qwen data root conflict')
    require(index_path.resolve().parent.is_relative_to(raw_root.resolve()/'derived') and
            output.resolve().is_relative_to(index_path.resolve().parent), 'Qwen PDF output must be in its dedicated derived tree')
    items=validate_index(index)
    gate,collection=database_preflight(index,index_path)
    files=[prepare_page(item,output) for item in items]
    # Recheck all baseline/duplicate gates after PDF preparation, before writes.
    second,_=database_preflight(index,index_path)
    require(second==gate,'database changed during Qwen preparation')
    return ingest(collection,files,source_description=str(index_path),preserve_collection=True,
        stop_on_failure=True,input_hashes=dict(index_sha256=sha_file(index_path),adapter_version=VERSION,
            transcription_status='unverified',extraction_method='qwen_vision'))


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, required=True)
    for key in ('manifest','inventory','cases','objects','overlay','overlay-binding',
                'decisions','review-manifest','database-baseline'):
        parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--output-index',type=Path,required=True)
    args=parser.parse_args()
    paths={key:Path(value).resolve() for key,value in vars(args).items() if key!='output_index'}
    require(args.output_index.resolve().is_relative_to(paths['data_root']/'derived'), 'prepared contract must be under data/derived')
    index=build_index(paths)
    api.immutable_write(args.output_index,api.encoded(index))
    print(json.dumps(dict(counts=index['counts'],held=index['held']),indent=2))


if __name__=='__main__':main()
