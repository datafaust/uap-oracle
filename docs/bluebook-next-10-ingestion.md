# Controlled Blue Book ingestion — 30 pages

Executed 2026-11-24 on `feat/bluebook-50-progress-audit`, following the
[approved preflight](bluebook-next-10-ingestion-preflight.md).
**Exactly 30 new pages indexed and retrievable; all 63 existing pages preserved.**
Unchanged-input repeat: **0 processed, 30 skipped, 0 failed**. No application code
changes were needed.

## Safety gates and counts

Read-only SQL connected explicitly to `127.0.0.1:5434/uap_bluebook_pilot`, user
`uap`, with `transaction_read_only=on`. Docker inspection confirmed existing
`uap-bluebook-pilot-db` maps host port 5434 to internal PostgreSQL port 5432;
SQL reported server address `172.17.0.2/32`. The sole collection was
`nara-597821-ocr-pilot`; no FAA collection was present. Both database environment
variables were pinned to this Blue Book database. No port-5433 connection was made.

Rebuilt the hash-bound expansion contract and protected pilot mapping offline.
All 30 selected identities were new; there were no duplicate case/object IDs,
stable document IDs, filenames, source-image hashes or exact OCR-text hashes,
within the batch or against the 63-page baseline. Five explicit holds remained
excluded. The prepared index still hashes to
`a92242a3fb9609f1e32044c5c41ca2b3b65708cecbf8feb732b068a232783305`;
selected and held CSV hashes match the preflight. Cached BGE loaded offline and
produced 384-dimensional vectors matching the existing model/revision:
`BAAI/bge-small-en-v1.5`,
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
Pre-write reconstruction predicted 32 parent and 393 sentence vectors; actual
counts matched exactly.

| Record | Before | After ingestion | After repeat |
| --- | ---: | ---: | ---: |
| Collections | 1 | 1 | 1 |
| Documents / pages / derived PDF assets | 63 / 63 / 63 | 93 / 93 / 93 | 93 / 93 / 93 |
| Chunks / parent vectors | 86 / 86 | 118 / 118 | 118 / 118 |
| Sentence vectors | 1,335 | 1,728 | 1,728 |
| Processing runs | 4 | 5 | 6 |
| Failure events | 0 | 0 | 0 |

Initial run `d7a81a8c-8b17-41b8-a81f-77f62fcc0a52`: **30 processed, 0 skipped,
0 failed**. Repeat `c6d6b237-a314-4072-8237-7d9267a5b4ed`: **0 processed,
30 skipped, 0 failed**. Both completed; no failed object IDs or vector repairs.

## Retrieval, citations and mappings

Exercised existing standard `/api/search` in process through FastAPI TestClient,
Blue Book collection selector, limit 50, with the first 300 characters of each
page's whitespace-collapsed saved OCR as query. All 30 expected pages were
returned: 29 at rank 1, object 28990391 at rank 3. All are within the first five
of these limit-50 responses; a separate limit-five run was not performed.
These are source-excerpt smoke checks, not natural-language retrieval accuracy
or human-reviewed relevance metrics. No running service was restarted or tested.

Every hit resolved to a real database chunk, document, PDF page **1**, and local
asset GET returning HTTP 200 with matching SHA-256. Source-page metadata matched
case/object/catalog ordinals and original catalog JPG URLs, with API image URLs
preserved separately. Each one-page derived PDF contains the exact original JPG
bytes. Case ordinals retain gaps caused by holds; they are distinct from PDF page 1.

| Case NAID | Object ID | Case ordinal | Parent vectors | Sentence vectors | Smoke rank |
| --- | --- | ---: | ---: | ---: | ---: |
| 28938022 | 28938024 | 2 | 1 | 1 | 1 |
| 28956536 | 28956537 | 1 | 1 | 20 | 1 |
| 28956536 | 28956538 | 2 | 2 | 12 | 1 |
| 28956536 | 28956539 | 3 | 1 | 4 | 1 |
| 28957037 | 28957038 | 1 | 1 | 17 | 1 |
| 28957037 | 28957039 | 2 | 1 | 19 | 1 |
| 28957037 | 28957040 | 3 | 1 | 41 | 1 |
| 28958774 | 28958775 | 1 | 1 | 17 | 1 |
| 28958774 | 28958776 | 2 | 1 | 9 | 1 |
| 28958774 | 28958777 | 3 | 2 | 10 | 1 |
| 28958774 | 28958778 | 4 | 1 | 4 | 1 |
| 28963873 | 28963874 | 1 | 1 | 15 | 1 |
| 28963873 | 28963875 | 2 | 1 | 2 | 1 |
| 28963873 | 28963876 | 3 | 1 | 4 | 1 |
| 28963873 | 28963877 | 4 | 1 | 3 | 1 |
| 28969693 | 28969694 | 1 | 1 | 17 | 1 |
| 28974395 | 28974396 | 1 | 1 | 15 | 1 |
| 28974395 | 28974397 | 2 | 1 | 10 | 1 |
| 28974395 | 28974398 | 3 | 1 | 22 | 1 |
| 28974395 | 28974399 | 4 | 1 | 17 | 1 |
| 28987854 | 28987855 | 1 | 1 | 20 | 1 |
| 28987854 | 28987856 | 2 | 1 | 19 | 1 |
| 28987854 | 28987857 | 3 | 1 | 9 | 1 |
| 28990390 | 28990391 | 1 | 1 | 23 | 3 |
| 28990390 | 28990392 | 2 | 1 | 4 | 1 |
| 28990390 | 28990393 | 3 | 1 | 5 | 1 |
| 28997751 | 28997752 | 1 | 1 | 18 | 1 |
| 28997751 | 28997753 | 2 | 1 | 14 | 1 |
| 28997751 | 28997754 | 3 | 1 | 13 | 1 |
| 28997751 | 28997755 | 4 | 1 | 9 | 1 |

## Provenance and preservation

- All 30 database page texts equal the saved normalized NARA OCR, totaling
  **26,287 characters**, with matching text hashes. Document, page and asset
  provenance matches the validated contract, including source receipts, normalized
  records, image identities/hashes and saved quality diagnostics/scores.
- All new pages remain `unverified`, with extraction method `nara_api_ocr` and
  `extraction_ok=false` in search. Saved `likely_usable` labels were preserved;
  no rescoring, transcription correction or human verification was inferred.
  Direct document URLs remain null; case/collection links were not substituted.
- The four `needs_review` objects **28938023, 28938025, 28969695, 28969696** and
  null-text object **28938026** remain absent. Historical null hold **28989299**
  also remains absent. All 93 case/object and case/ordinal pairs are unique.
- All 63 original documents/pages/assets, 86 chunks/parent vectors, 1,335 sentence
  vectors and four prior processing runs retained full row contents and PostgreSQL
  `xmin` row versions after both executions. Collection contents remained equal;
  the importer normally upserts the identical collection metadata.
- Reconstructed every new chunk's text, page spans and metadata and every sentence's
  identity/text/page spans. All parent ranges are 1–1. All embeddings retain the
  same dedicated model, revision and 384 dimensions.
- All **2,642** protected local source/evidence/input files retained SHA-256, size
  and nanosecond mtime. This includes prepared inputs, approved manifests,
  historical assets and the two existing untracked files under `scripts/`.
- Comparing all nine tables immediately before and after repeat found identical
  contents except the expected single completed processing-run audit record.
  Full provenance, preservation and all 30 retrieval checks passed again afterward.

## Execution and focused checks

Both executions used the documented command from the separate staging directory:

```bash
cd /tmp/uap-oracle-bluebook-next30
PYTHONPATH=/home/fausto/apps/uap-oracle/src PYTHONDONTWRITEBYTECODE=1 \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
UAP_MODEL_CACHE=/home/fausto/apps/uap-oracle/data/cache/fastembed \
UAP_ASSET_DIR=/home/fausto/apps/uap-oracle/data/assets \
DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
/home/fausto/apps/uap-oracle/.venv/bin/python -m uap_oracle.cli \
  index-bluebook-ocr \
  --index /home/fausto/apps/uap-oracle/data/derived/bluebook-next30-20261124/index.json \
  --raw-root /home/fausto/apps/uap-oracle/data --output data/derived/pdfs
```

Actual runs additionally prepended a local `guard/` to `PYTHONPATH`: a
`sitecustomize.py` observer rejected Python socket connections and any psycopg
target other than explicit Blue Book port 5434. It did not alter ingestion,
chunking, scoring, embeddings or retrieval. No NARA requests, downloads, OCR
inference, rescoring, migrations, FAA writes, destructive operations, service
restarts or deployment occurred. Qwen and evidence selection were untouched.
Docker container ID and volume name remained identical before/after:
`d8a94fdab45320665088d5e04ee77ada3d2beca12bc7fac148d6a929b83175d6`,
`60d916a053aecc0941d9979808cff527acbbfc945b4e4cd31ffa644c8266c325`.

Focused command (offline flags, `PYTHONDONTWRITEBYTECODE=1`, `UAP_TEST_DB=0`):

```bash
.venv/bin/pytest -q -p no:cacheprovider \
  tests/test_ingest_failure.py tests/test_bluebook_index.py \
  tests/test_bluebook_expansion.py tests/test_bluebook_acquire.py \
  tests/test_bluebook_pilot.py tests/test_nara_api.py
```

**149 passed, 1 skipped, 0 failures**. The skipped test writes database fixtures
and was intentionally disabled. One existing Starlette/httpx deprecation warning
remains. Ingestion and repeat stderr were empty. `git diff --check` passed.

Local audit scripts, row snapshots, file fingerprints, expected counts, run
outputs and all per-page smoke queries/results are retained in ignored
`data/evaluations/bluebook-next30-ingestion-20261124/`. Generated PDFs are under
`/tmp/uap-oracle-bluebook-next30/data/derived/pdfs`; durable served copies are under
`data/assets/nara-597821-ocr-pilot/`. Only documentation is committed.

## Remaining issues and review limits

Visual comparison of rendered source scans against saved OCR for objects
**28938024** and **28997755** confirmed the expected page images but also visible
OCR limitations: the former is a heavily degraded scan with sparse, garbled OCR;
the latter has reading-order errors despite a more legible typed source.
`likely_usable` is a saved diagnostic, not a transcription-quality attestation.
Their approved bytes, labels and status were preserved unchanged. No OCR accuracy
score or complete human review is claimed. The five holds remain unresolved,
and near-duplicate narratives/scans are not excluded by exact-hash checks.
No unexpected database or provenance discrepancies were found. Broader retrieval
quality, combined-library evaluation and live browser/service checks remain
outside this controlled ingestion.
