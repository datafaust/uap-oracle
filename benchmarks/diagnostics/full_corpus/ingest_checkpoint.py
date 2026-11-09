"""Inventory-bound staged import and integrity audit using existing ingestion."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from pgvector.psycopg import register_vector

from uap_oracle.db import connect
from uap_oracle.embeddings import model_version
from uap_oracle.ingest import ingest, import_one
from uap_oracle.sentences import SENTENCE_VERSION, representations
from uap_oracle.settings import MODEL_NAME, MODEL_DIM
from uap_oracle.source import inventory, load_source, load_collection

TABLES = ('collections', 'documents', 'pages', 'chunks', 'chunk_embeddings', 'sentence_embeddings', 'assets')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(original_ids=None):
    with connect() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        result = {}
        for table in TABLES:
            where, args = '', ()
            if original_ids is not None and table != 'collections':
                if table in ('chunk_embeddings', 'sentence_embeddings'):
                    where = ' WHERE t.chunk_id IN (SELECT chunk_id FROM chunks WHERE document_id=ANY(%s))'
                else:
                    where = ' WHERE t.document_id=ANY(%s)'
                args = (original_ids,)
            rows = c.execute(f'SELECT row_to_json(t)::text FROM {table} t' + where, args).fetchall()
            result[table] = sha('\n'.join(sorted(r[0] for r in rows)).encode())
        return result


def audit(manifest):
    inputs = {r['filename']: r for r in manifest['files']}
    version = model_version()
    counts, selections, methods, statuses = Counter(), Counter(), Counter(), Counter()
    verified, chunk_counts = [], {}
    with connect() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        register_vector(c)
        docs = c.execute('SELECT document_id,original_filename,sha256,page_count FROM documents '
                         'WHERE collection_id=%s ORDER BY original_filename', ('nara-493468575',)).fetchall()
        for did, filename, docsha, page_count in docs:
            source = inputs[filename]
            assert docsha == source['sha256'] and page_count == source['page_count']
            assert sha((Path(manifest['pdf_dir']) / filename).read_bytes()) == docsha
            assets = c.execute("SELECT storage_uri,sha256,size_bytes FROM assets WHERE document_id=%s AND asset_type='original_pdf'", (did,)).fetchall()
            assert len(assets) == 1
            uri, assetsha, size = assets[0]
            assert assetsha == docsha == sha(Path(uri).read_bytes()) and size == source['size_bytes']
            counts['assets'] += 1
            pages = c.execute('SELECT page_number,text,extraction_method,extraction_status FROM pages WHERE document_id=%s ORDER BY page_number', (did,)).fetchall()
            assert len(pages) == page_count
            page_text = {}
            for number, text, method, status in pages:
                expected = source['pages'][number - 1]
                assert method == 'native_pdf' and status == 'ok' and not expected['ocr_trigger']
                assert sha(text.encode()) == expected['native_text_sha256']
                page_text[number] = text
                methods[method] += 1
                statuses[status] += 1
            chunks = c.execute('SELECT chunk_id,text,metadata,page_start,page_end FROM chunks WHERE document_id=%s ORDER BY chunk_index', (did,)).fetchall()
            assert chunks
            chunk_counts[filename] = len(chunks)
            for cid, text, metadata, start, end in chunks:
                spans = metadata['page_spans']
                assert text == '\n'.join(page_text[s['page_number']][s['char_start']:s['char_end']] for s in spans)
                assert start == min(s['page_number'] for s in spans) and end == max(s['page_number'] for s in spans)
                selections.update(s['selection'] for s in spans)
                vectors = c.execute('SELECT embedding_model,embedding_version,vector_dims(embedding) FROM chunk_embeddings WHERE chunk_id=%s', (cid,)).fetchall()
                assert vectors == [(MODEL_NAME, version, MODEL_DIM)]
                expected_s = representations({'chunk_id': cid, 'text': text, 'metadata': metadata})
                actual_s = c.execute('SELECT sentence_id,text,chunk_char_start,chunk_char_end,page_spans,representation_version,embedding_model,embedding_version,vector_dims(embedding) '
                                     'FROM sentence_embeddings WHERE chunk_id=%s', (cid,)).fetchall()
                by_id = {r[0]: r for r in actual_s}
                assert set(by_id) == {s['sentence_id'] for s in expected_s}
                for s in expected_s:
                    a = by_id[s['sentence_id']]
                    assert a[1:5] == (s['text'], s['chunk_char_start'], s['chunk_char_end'], s['page_spans'])
                    assert a[5:] == (SENTENCE_VERSION, MODEL_NAME, version, MODEL_DIM)
                    assert text[a[2]:a[3]] == a[1]
                counts['sentence_embeddings'] += len(actual_s)
                counts['chunk_embeddings'] += 1
            counts['chunks'] += len(chunks)
            counts['pages'] += len(pages)
            verified.append(filename)
        counts['documents'] = len(docs)
    return {'counts': dict(counts), 'extraction_methods': dict(methods), 'extraction_statuses': dict(statuses),
            'span_selections': dict(selections), 'chunk_counts': chunk_counts, 'verified_files': verified,
            'embedding_model': MODEL_NAME, 'embedding_version': version, 'dimension': MODEL_DIM}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inventory-dir', type=Path, required=True)
    parser.add_argument('--stage', choices=('batch', 'full'), required=True)
    args = parser.parse_args()
    folder = args.inventory_dir
    manifest = json.loads((folder / 'inventory.json').read_text())
    assert all(not r.get('error') for r in manifest['files'])
    source = load_source(Path('config/sources.yaml'), 'nara-493468575')
    metadata = Path(manifest['metadata_path'])
    assert sha(metadata.read_bytes()) == manifest['metadata_sha256']
    collection = load_collection(metadata, source)
    files = inventory(Path(manifest['pdf_dir']))
    assert [(f.name, sha(f.read())) for f in files] == [(r['filename'], r['sha256']) for r in manifest['files']]
    anchor_path = folder / 'original-anchor.json'
    if not anchor_path.exists():
        with connect() as c:
            c.execute('SET TRANSACTION READ ONLY')
            original_ids = [r[0] for r in c.execute('SELECT document_id FROM documents WHERE collection_id=%s', (collection['collection_id'],))]
            backup = {name: [r[0] for r in c.execute(f'SELECT row_to_json(t)::text FROM {name} t')]
                      for name in (*TABLES, 'processing_runs', 'processing_events')}
        (folder / 'before-table-records.json').write_text(json.dumps(backup) + '\n')
        anchor = {'original_document_ids': original_ids, 'fingerprint': fingerprint(original_ids)}
        anchor_path.write_text(json.dumps(anchor, indent=2) + '\n')
    anchor = json.loads(anchor_path.read_text())
    assert fingerprint(anchor['original_document_ids']) == anchor['fingerprint']
    if args.stage == 'batch':
        selected = set(json.loads((folder / 'batch-manifest.json').read_text())['filenames'])
        files = [f for f in files if f.name in selected]
        assert len(files) == 75
    else:
        assert (folder / 'batch-audit.json').exists(), 'Verify batch before full ingestion'
    calls = 0

    def progress(c, col, item):
        nonlocal calls
        result = import_one(c, col, item)
        calls += 1
        if calls % 10 == 0 or calls == len(files):
            print('INGEST', args.stage, calls, '/', len(files), item.name, result, flush=True)
        return result

    with patch('uap_oracle.ingest.import_one', side_effect=progress):
        result = ingest(collection, files, source_description=manifest['pdf_dir'],
                        input_hashes={'metadata_sha256': manifest['metadata_sha256'],
                                      'inventory_sha256': sha((folder / 'inventory.json').read_bytes())})
    (folder / f'{args.stage}-ingest.json').write_text(json.dumps(result, indent=2) + '\n')
    assert result['failed'] == 0, result
    checked = audit(manifest)
    before_repeat = fingerprint()
    repeated = ingest(collection, files, source_description=manifest['pdf_dir'],
                      input_hashes={'metadata_sha256': manifest['metadata_sha256']})
    (folder / f'{args.stage}-repeat.json').write_text(json.dumps(repeated, indent=2) + '\n')
    assert repeated['processed'] == 0 and repeated['skipped'] == len(files) and repeated['failed'] == 0
    assert fingerprint() == before_repeat
    assert fingerprint(anchor['original_document_ids']) == anchor['fingerprint']
    checked.update({'ingestion': result, 'repeat': repeated, 'repeat_data_fingerprints_unchanged': True,
                    'original_176_data_fingerprints_unchanged': True})
    (folder / f'{args.stage}-audit.json').write_text(json.dumps(checked, indent=2) + '\n')
    print('CHECKPOINT', args.stage, json.dumps({k: v for k, v in checked.items() if k not in ('verified_files', 'chunk_counts')}), flush=True)


if __name__ == '__main__':
    main()
