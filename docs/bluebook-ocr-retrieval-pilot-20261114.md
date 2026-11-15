# Blue Book NARA OCR retrieval pilot — 2026-11-14

Indexed the explicit **45 unverified NARA API OCR pages across five cases** using
existing token-safe chunking, BGE embeddings, PostgreSQL/pgvector, ingestion run
records, search and safe PDF access. No source acquisition, OCR, generation,
ranking changes, new models or migrations were needed.

## Reproduce locally

Run from the repository root with the existing editable installation and local
inputs. The index and its referenced acquisitions/manifests/JPGs are ignored
local data, **not distributed in Git**. Restore them at their recorded paths;
`--raw-root` selects the original JPG root. Existing absolute acquisition paths
must resolve. This command does not discover or fetch missing inputs.

```bash
# Dedicated database; leave the normal port-5433 database untouched.
docker run -d --name uap-bluebook-pilot-db \
  -e POSTGRES_DB=uap_bluebook_pilot -e POSTGRES_USER=uap \
  -e POSTGRES_PASSWORD=uap_local -p 127.0.0.1:5434:5432 pgvector/pgvector:pg16
# On subsequent sessions: docker start uap-bluebook-pilot-db
export DATABASE_URL=postgresql://uap:uap_local@localhost:5434/uap_bluebook_pilot
export PILOT_INDEX=data/derived/nara-api/02fe3c70895bd4488f62d5e7fea68dad87df4c59ca9e7096f9e971a2022d7683.json
.venv/bin/uap migrate
.venv/bin/uap index-bluebook-ocr --index "$PILOT_INDEX"
.venv/bin/uap index-bluebook-ocr --index "$PILOT_INDEX"  # unchanged: skipped 45
.venv/bin/uap search 'Which report mentions a hand burn?' \
  --collection nara-597821-ocr-pilot --limit 5
.venv/bin/uap evaluate --questions benchmarks/bluebook_ocr_pilot.json \
  --limit 5 --output-dir data/evaluations/bluebook-ocr-pilot
.venv/bin/uap audit-tokens --collection nara-597821-ocr-pilot
.venv/bin/uvicorn uap_oracle.api:app --host 127.0.0.1 --port 8001
```

HTTP equivalent: `GET /api/search?q=hand%20burn&collection_id=nara-597821-ocr-pilot`.
Open returned `source.asset_url` to inspect the corresponding derived PDF.
The database persists in the named container; do not remove it if retaining the
pilot. PDFs are under ignored `data/derived/bluebook-index-pilot/` and copied to
`data/assets/nara-597821-ocr-pilot/`. Embedding/tokenizer caches are reused.

For a changed transcription, supply a **new immutable normalized output and
updated index** with its new extraction/text hashes and acquisition references:
`uap index-bluebook-ocr --index NEW_INDEX`. It validates the text against the raw
acquisition; silently editing an old normalized artifact is rejected. No source
or reference transcription is rewritten by indexing.

## Implementation decision and provenance

One **pilot document per NARA object/page**, with a deterministic one-page PDF
assembled from the original JPG, accommodates existing maximum-score-per-document
search grouping without changing ranking. This is a retrieval pilot grouping,
not a claim that archival cases contain independent reports. Stable document IDs
use collection/case/object identity. Long pages retain multiple chunks.

PDF page ranges are 1–1 in the derived page PDF. `source_pages[].case_page_number`
preserves the original case-PDF position, while `pdf_page_number` refers to the
served single-page PDF. Case NAID, object ID, original JPG path/filename/hash,
verified manifest URL, normalized artifact/text hashes, raw acquisition metadata
and hashes are stored in page/document/asset metadata and returned in
`source_pages`. The newer API JPG URL is separate from the earlier verified JPG
URL; its bytes have not been newly downloaded or verified. `document_url` remains
null; the series catalog URL is never presented as a direct PDF URL.

`verification_status: "unverified"` is explicit in every returned source page.
Pages have `extraction_status: "unverified"`, so `extraction_ok` is false. No
heuristic quality label promotes OCR to verified evidence. Source text remains
exact. Reports' statements and interpretations remain attributed assertions.

The small `PreparedPdfInput` adapter seam bypasses PDF text extraction while
reusing transactional `ingest`, chunking, embedding, sentence indexing and asset
storage. Its extraction identity includes adapter version and transcription /
provenance hashes; changed content replaces dependent pages/chunks/vectors under
the same document ID. Unchanged imports repair missing vectors or skip intact
records. The dedicated collection has no unique series NAID reservation, allowing
a future canonical Blue Book collection alongside it. Its metadata preserves
series NAID 597821. FAA behavior and all search defaults remain unchanged.

## Actual validation

First import: **45 processed, 0 failed**. Repeat: **0 processed, 45 skipped,
0 failed**. Audit: **45 documents/pages, 58 chunks/parent vectors, 966 sentence
vectors**, all 384 dimensions, using
`BAAI/bge-small-en-v1.5`, revision
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.

| Case NAID | Indexed pages | Expected query page/object | Rank in top five |
| --- | ---: | --- | ---: |
| 28929106 | 5 | 28929107: Delaware, mayonnaise jar shaped object | 1 |
| 28930727 | 14 | 28930728: Fairbanks, silvery oscillating object | 1 |
| 28938318 | 2 | 28938319: Ernest Harmon AFB, flash and hand burn | 1 |
| 28974949 | 14 | 28974950: Oregon City, three lights and portholes | 2 |
| 29000814 | 10 | 29000815: Evanston, advertising lights and Hynek | 1 |

Existing `uap evaluate` ran the five frozen queries in
[`benchmarks/bluebook_ocr_pilot.json`](../benchmarks/bluebook_ocr_pilot.json):
known-page hit rate @5 **5/5**, @1 **4/5**, MRR@5 **0.9**, zero search errors.
These are agent-selected, OCR-checked smoke queries, not human-attested labels,
held-out accuracy, OCR accuracy or exhaustive recall. OCR remains unverified.
The reused evaluator's generated summary retains its historical “FAA” heading;
the saved JSON records the actual pilot collection and corpus.

A SQL audit compared all 45 exact texts, case/object/page mappings, normalized /
acquisition / JPG hashes, PDF hashes and chunk-page integrity against local
inputs. HTTP `TestClient` retrieval with limit 50 returned all 45 unique source
pages; all carried unverified status and all asset GETs returned matching PDF
bytes. The ordinary top-five CLI query also completed successfully. This checks
the actual FastAPI routes in process, not a deployed service or browser viewer.

Local evidence remains under `data/evaluations/bluebook-ocr-pilot/`: the dated
`20261114T180128126244Z/results.json`, coverage snapshot, token audit and CLI
search response. Raw API responses, reference transcriptions, images and existing
pilot artifacts were read only; manifest/acquisition/JPG hashes were checked.

Tests:

```bash
.venv/bin/pytest -q tests
UAP_TEST_DB=1 .venv/bin/pytest -q \
  tests/test_bluebook_index.py tests/test_database_integration.py
```

Application suite: **372 passed, 6 skipped**. Database-enabled focused suite:
**12 passed**. Token audit: **ok**, no issues; maximum parent/sentence embedding
input 383 tokens. One existing Starlette/httpx deprecation warning remains.

The focused suite covers hash/identity/proof/status/text rejection, exact text,
original JPG bytes in derived PDFs, source case-page position, unchanged import,
changed transcription identity, replacement without duplicates, missing-vector
repair, HTTP provenance/PDF recovery and existing PDF import regressions.
Repository-root `pytest -q` encounters an existing duplicate `test_evaluate`
module name in diagnostics; use the application test directory above.

The follow-up [15-question ranking benchmark](bluebook-retrieval-ranking-20261115.md)
uses labels grounded in original JPGs and reports page/case metrics separately.
