# Blue Book 18-page ingestion — 2026-11-24

Completed on `feat/bluebook-50-case-sampling` in `/tmp/uap-oracle-bluebook-50`.
All **18 approved pages** are indexed and retrievable; all **45 pilot pages**
are unchanged. [Preflight and approved scope](bluebook-expansion-preflight-20261124.md).

## Safety gates and actual counts

Before writes, read-only SQL verified `uap_bluebook_pilot`, user `uap`, through
explicit `127.0.0.1:5434`; PostgreSQL reported `transaction_read_only=on`, internal
address `172.17.0.2/32`, internal port 5432. Docker inspection independently
confirmed host port 5434 on the existing running `uap-bluebook-pilot-db` container.
The sole collection was `nara-597821-ocr-pilot`, matching the indexer's collection
metadata. No FAA collection was present. Both importer and Blue Book retrieval
connections were explicitly pinned to this database; no port-5433 connection or
FAA writes were made.

The prepared index matched SHA-256
`d7cb7e64413a154a46a70aec3153324ad5379c8dfe7aa22a610d9115474ebaae`.
Rebuilt offline validation passed for all 18 expansion pages and all 45 protected
pilot pages. Live pilot case/object IDs exactly matched the historical manifest;
new document IDs, case/object IDs and case/page ordinals had no overlap. Cached
model revision and actual embedding dimension matched existing vectors. A
pre-write chunk/sentence calculation predicted exactly 28/369 new vectors.

| Record | Before | Added | After repeat |
| --- | ---: | ---: | ---: |
| Collections | 1 | 0 | 1 |
| Documents | 45 | 18 | 63 |
| Pages | 45 | 18 | 63 |
| Assets | 45 | 18 | 63 |
| Chunks / parent vectors | 58 | 28 | 86 |
| Sentence vectors | 966 | 369 | 1,335 |
| Processing runs | 2 | 2 | 4 |
| Failure events | 0 | 0 | 0 |

Initial run `6182b440-632b-4ca4-b39e-e764bd89d7e2`: **18 processed, 0 skipped,
0 failed**. Repeat run `bf350685-40ca-4d0b-a833-81385a8d4ece`: **0 processed,
18 skipped, 0 failed**. Both completed. The null-text object **28989299** (case
28989289, ordinal 10) was excluded by the approved mapping, never submitted to
ingestion. No failed page/object IDs. The repeat skipped every inserted ID below.

## Inserted identities and retrieval smoke checks

Each row is one inserted document/page/asset. Its derived PDF page is **1**;
`case_page_number` preserves the catalog ordinal below. Parent counts equal vector
counts. Existing standard `/api/search` was exercised in process with FastAPI
TestClient, the Blue Book collection selector and limit 50, using the first 300
characters of whitespace-collapsed saved OCR as the query. Every expected page
ranked **1**, and every local asset GET returned HTTP 200 with the expected hash.
These are source-excerpt smoke checks, not human-reviewed retrieval metrics or
natural-language query accuracy. No deployed service was restarted or tested.

| Case NAID | Inserted object | Case ordinal | Chunks/vectors | Sentence vectors | Preserved quality |
| --- | --- | ---: | ---: | ---: | --- |
| 28938894 | 28938895 | 1 | 1 | 22 | likely_usable |
| 28941920 | 28941921 | 1 | 1 | 18 | likely_usable |
| 28941920 | 28941922 | 2 | 2 | 36 | likely_usable |
| 28941920 | 28941923 | 3 | 1 | 19 | likely_usable |
| 28941920 | 28941924 | 4 | 1 | 13 | likely_usable |
| 28989289 | 28989290 | 1 | 1 | 19 | likely_usable |
| 28989289 | 28989291 | 2 | 1 | 3 | likely_usable |
| 28989289 | 28989292 | 3 | 1 | 4 | likely_usable |
| 28989289 | 28989293 | 4 | 1 | 2 | likely_usable |
| 28989289 | 28989294 | 5 | 1 | 17 | needs_review |
| 28989289 | 28989295 | 6 | 5 | 85 | needs_review |
| 28989289 | 28989296 | 7 | 4 | 71 | needs_review |
| 28989289 | 28989297 | 8 | 2 | 29 | needs_review |
| 28989289 | 28989298 | 9 | 1 | 1 | needs_review |
| 28989289 | 28989300 | 11 | 1 | 20 | needs_review |
| 28989289 | 28989301 | 12 | 1 | 3 | likely_usable |
| 28989289 | 28989302 | 13 | 1 | 2 | likely_usable |
| 28989289 | 28989303 | 14 | 2 | 5 | likely_usable |

## Provenance, preservation and idempotency

- Compared all new database texts and text hashes to the approved normalized OCR:
  exactly **29,727 characters**, unchanged. Document/page/asset provenance matched
  the rebuilt approved records, including complete normalized records, raw source
  acquisitions, receipt hashes, image identities and hashes, catalog and API image
  URLs, and page mappings. Quality remains **12 likely_usable / 6 needs_review**.
- Every document/page/asset source retains `unverified`; search returns
  `extraction_ok=false`. Direct document URLs remain null. Original catalog image
  URLs and separate API JPG URLs match the approved cached proofs; no new remote
  verification or URL-equivalence claim was made. Source citations retain the
  correct case NAID, object ID and original image URL. Each served one-page PDF
  contains the exact original JPG bytes and has a matching stored SHA-256.
- All 45 original documents/pages/assets, 58 chunks/parent vectors and 966 sentence
  vectors retained identical full row contents **and PostgreSQL xmin versions**
  after ingestion and repeat. Collection contents also remained identical.
  All 346 recursively referenced local evidence/manifest/input files retained
  identical SHA-256, size and nanosecond mtime.
- Exact new chunk text, page spans and metadata were reconstructed and compared;
  sentence identities/text/source spans matched. All chunk ranges are 1–1.
  No duplicate case/object or case/page ordinal identities; no held object present.
  All vectors use **384** dimensions, `BAAI/bge-small-en-v1.5`, revision
  `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
- The actual repeat skipped all 18 with no duplicate inserts or vector repairs;
  the full database/provenance/pilot/retrieval audit passed again afterward.
  Repeat ingestion still records its normal processing-run audit row.

Docker container ID remained
`d8a94fdab45320665088d5e04ee77ada3d2beca12bc7fac148d6a929b83175d6`, with the same
existing PostgreSQL volume
`60d916a053aecc0941d9979808cff527acbbfc945b4e4cd31ffa644c8266c325`.
Infrastructure inspection was read-only; no volume operations, service restarts,
migrations, database/collection recreation, deployment, additional NARA requests,
downloads, OCR, rescoring or changes to Qwen/ranking/evidence selection occurred.
The existing workflow upserts identical collection metadata as part of ingestion.

## Failure safeguard and focused tests

The shared importer normally continues after per-file failures. Added optional
`stop_on_failure=False`, enabled by the existing Blue Book indexer, so a failed
page rolls back its transaction, records the failure and partial run, and stops
before attempting another page. Already committed pages remain intact; no recovery
is attempted. Other importer callers retain their existing default behavior.
Tests exercise an earlier successful page, a failed page, stopping/continuing,
partial-run audit values and Blue Book's opt-in.

Executed with `UAP_TEST_DB=0`, offline model flags and bytecode/pytest cache writes
disabled:

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 \
TRANSFORMERS_OFFLINE=1 UAP_TEST_DB=0 \
/home/fausto/apps/uap-oracle/.venv/bin/pytest -q -p no:cacheprovider \
  tests/test_ingest_failure.py tests/test_bluebook_index.py \
  tests/test_bluebook_expansion.py tests/test_bluebook_acquire.py \
  tests/test_bluebook_pilot.py tests/test_nara_api.py
```

**138 passed, 1 skipped, 0 failures**. The skipped integration test creates/changes
fixture data and was deliberately not enabled against the existing database.
Live ingestion, repeat and read-only route/SQL audits above supply actual database
validation. One existing Starlette/httpx deprecation warning remains.
`git diff --check` passed.

## Executed ingestion command and local evidence

From the existing worktree, both runs used:

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 \
TRANSFORMERS_OFFLINE=1 \
UAP_MODEL_CACHE=/home/fausto/apps/uap-oracle/data/cache/fastembed \
UAP_ASSET_DIR=/home/fausto/apps/uap-oracle/data/assets \
DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
/home/fausto/apps/uap-oracle/.venv/bin/python -m uap_oracle.cli \
  index-bluebook-ocr \
  --index /home/fausto/apps/uap-oracle/data/derived/bluebook-expansion-20261124/index.json \
  --raw-root /home/fausto/apps/uap-oracle/data \
  --output data/derived/bluebook-expansion-pdfs
```

Generated PDFs remain in the worktree's ignored `data/derived/bluebook-expansion-pdfs`;
served assets remain under the original repository's ignored `data/assets`.
Audit scripts, before/after SQL snapshots, expected counts, evidence fingerprints,
run outputs and per-page smoke queries/results are retained locally under
`/home/fausto/apps/uap-oracle/data/evaluations/bluebook-expansion-ingestion-20261124/`.
Database contents, evidence and generated artifacts are excluded from Git.
