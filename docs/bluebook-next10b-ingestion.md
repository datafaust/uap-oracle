# Controlled Blue Book ingestion — 36 pages, 2026-11-24

**Completed:** exactly 36 approved NARA OCR pages indexed into the Blue Book
PostgreSQL database on port **5434**. Final totals: **129 pages, 159 parent
vectors and 2,221 sentence vectors**. All 93 existing pages and their records,
assets and vectors were preserved. Repeat ingestion skipped all 36 with zero
inserts or failures. Work stayed on `main`; no application changes were needed.

## Safety and inputs

Read `overview.md`, agent guidance, the
[preflight report](bluebook-next10b-ingestion-preflight.md), indexer, ingestion,
embedding, database-routing, retrieval and asset-serving code. Started from
clean `main` at `4438db2`. Connected explicitly to
`127.0.0.1:5434/uap_bluebook_pilot`, user `uap`; read-only audit connections
verified database identity and `transaction_read_only=on`. Both application
connection settings targeted that same database for execution and API checks.
No connection to FAA on port 5433 was used.

Before writing, all nine table fingerprints and counts matched the saved
preflight baseline. The four prepared artifact hashes matched preflight,
including `index.json` SHA-256
`9a1c2b6e65a97c01e65549564ae4a18320bf5c9fd0b4d1b711400051f4453739`.
Existing contract validation rebuilt and checked the hash-bound acquisition,
normalized OCR, saved quality, source-image proofs and page mappings offline.
Fresh preflight returned **36 eligible, five skipped, zero blocked and zero
already indexed** for the executable eight-case contract. Case/object identities,
stable document IDs, original-image hashes and exact text hashes were unique
within the 36 and did not overlap the existing 93.

The other five holds remain in the prior contract. Across the full 48-object
acquisition, all **nine review holds and one null-OCR page** were excluded;
the two previously indexed objects remained protected. Explicit post-run SQL
confirmed all ten held identities absent. The final document identity set is
exactly the prior 93 plus the approved 36.

The existing cached `BAAI/bge-small-en-v1.5` model loaded offline and produced
384-dimensional query vectors. Its version matched both stored representations:
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.

## Execution and measured counts

Ran the documented command from a separate staging directory, keeping original
inputs separate from generated PDFs:

```bash
mkdir -p /tmp/uap-oracle-bluebook-next10b
cd /tmp/uap-oracle-bluebook-next10b
PYTHONPATH=/home/fausto/apps/uap-oracle/src PYTHONDONTWRITEBYTECODE=1 \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
UAP_MODEL_CACHE=/home/fausto/apps/uap-oracle/data/cache/fastembed \
UAP_ASSET_DIR=/home/fausto/apps/uap-oracle/data/assets \
DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
/home/fausto/apps/uap-oracle/.venv/bin/python -m uap_oracle.cli \
  index-bluebook-ocr \
  --index /home/fausto/apps/uap-oracle/data/derived/bluebook-next10b-20261124/index.json \
  --raw-root /home/fausto/apps/uap-oracle/data \
  --output data/derived/pdfs
```

First run `82e4636a-ffee-42f9-83ed-db93c47e4b8f`: **36 processed, zero skipped,
zero failed**. Identical repeat `325254f1-e205-46ce-979e-cf50574cb96d`:
**zero processed, 36 skipped, zero failed**.

| Measure | Before | After ingestion | After repeat |
| --- | ---: | ---: | ---: |
| Collections | 1 | 1 | 1 |
| Documents / pages / assets | 93 / 93 / 93 | 129 / 129 / 129 | 129 / 129 / 129 |
| Parent chunks / vectors | 118 / 118 | 159 / 159 | 159 / 159 |
| Sentence vectors | 1,728 | 2,221 | 2,221 |
| Processing runs / events | 6 / 0 | 7 / 0 | 8 / 0 |

| Case NAID | New pages | New parent vectors | New sentence vectors |
| --- | ---: | ---: | ---: |
| 28929257 | 6 | 7 | 99 |
| 28930261 | 5 | 6 | 73 |
| 28930378 | 4 | 6 | 61 |
| 28931893 | 3 | 3 | 39 |
| 28968597 | 5 | 5 | 64 |
| 28972175 | 3 | 4 | 44 |
| 28992917 | 5 | 5 | 46 |
| 28999208 | 5 | 5 | 67 |
| **Total** | **36** | **41** | **493** |

## Preservation, citations and retrieval

Saved sorted row-hash multisets for all nine tables before execution. Every
existing row hash remained present after ingestion and repeat, covering full
page text, metadata, timestamps, assets, chunks, stored vectors and historical
processing records. The repeat left all eight non-run tables identical to the
post-ingestion snapshot; its sole database addition was the expected processing
run. All **2,939 protected files** retained SHA-256, size and nanosecond mtime:
the preceding preflight's 2,935 files plus four prepared input artifacts.

For **each of the 36 new pages**, validated exact saved OCR text, unchanged
provenance/quality metadata across document, page and asset records, source
identities, text hashes, `nara_api_ocr` extraction and **`unverified`** status.
The complete approved 30,111 OCR characters remain source text. All new chunks
reference PDF page 1; separate catalog `case_page_number` ordinals preserve gaps
from held pages. Original JPGs and source OCR were not rewritten.

Used an in-process FastAPI `TestClient` against the actual Blue Book database
and existing cached model, without restarting a service. For each page, queried
the first 400 characters of its longest stored chunk through `GET /api/search`
with collection filtering and limit 50. **36/36 target pages returned at rank 1**
under unchanged standard retrieval defaults. These exact-text smoke probes
establish discoverability, not natural-language relevance or generalization.
Each returned chunk ID and passage matched SQL, page range was 1–1, and
`extraction_ok` remained false for unverified OCR.

For every result, checked case/object identity, catalog ordinal, complete source
mapping and collection URL. Direct document URLs remain null. All 36 asset
routes returned HTTP 200 and the recorded PDF SHA-256. Every PDF has exactly one
page, is labeled as a local derivative, and embeds the original approved JPG
bytes with identical SHA-256. Visually inspected three rendered viewing PDFs
(objects 28930262, 28931896 and 28929263); no new transcription verification is
claimed. Original catalog and API image URLs remain distinct in provenance.

## Focused tests and evidence

**151 passed, one database integration test skipped** with `UAP_TEST_DB=0`,
offline model flags, Python socket connections disabled, and pytest cache and
bytecode writes disabled. Suites: `test_bluebook_expansion.py`,
`test_bluebook_index.py`, `test_bluebook_acquire.py`, `test_nara_api.py`, and
`test_library_routing.py`. One existing Starlette/httpx deprecation warning
remains. Actual database/API checks above ran separately against port 5434;
Python networking was disabled during those audits after the SQL connection.

Git-ignored evidence is retained in
`data/acquisition/bluebook-50/audits/next10b-ingestion-20261124/`:
`audit.py`, `before.json`, `after.json`, `repeat.json`, `ingestion.json`,
`idempotency.json`, `retrieval.py`, `retrieval.json`, `retrieval-summary.txt`,
`case-counts.json`, `tests.txt`, stderr captures and three rendered PNGs.
Generated staging PDFs remain under
`/tmp/uap-oracle-bluebook-next10b/data/derived/pdfs`; served copies persist in
`data/assets/nara-597821-ocr-pilot/`. Bulk evidence and generated files are not
committed.

## Remaining issues and scope

No unexpected ingestion discrepancy or outstanding blocker was found. OCR
remains unverified; nine review holds and one null response remain excluded.
The acquisition report's OCR limitations and untested equivalence between API
and catalog image URLs still apply. Retrieval probes are source-text smoke
checks, not a human-reviewed relevance benchmark.

No NARA requests, OCR inference, rescoring, unrelated acquisition, FAA writes,
migrations, destructive database maintenance, service restarts, deployment or
Docker changes occurred. Qwen, retrieval and scoring settings are unchanged.
