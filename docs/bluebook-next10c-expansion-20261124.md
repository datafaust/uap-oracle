# Blue Book next ten C — acquisition and controlled ingestion, 2026-11-24

Completed **62 new pages** from the next ten actionable incomplete cases. Blue Book on **127.0.0.1:5434/uap_bluebook_pilot** now contains **191 pages, 236 parent vectors and 3,279 sentence vectors**. All 129 prior pages and all existing database rows/vectors/assets remain unchanged. OCR remains **unverified**. The approved 50-case / 381-object sample is unchanged.

Started on clean `main` at `c852a5b6b49f78008eb47f5cd57433cd9bc14c76`, equal to fetched `origin/main`. No branch, PR, deployment, FAA database connection, migration, service restart, Docker/Ollama operation, Qwen OCR, transcription correction, rescoring, or retrieval/embedding/threshold change. The user authorized these ten cases and database writes conditional on successful preflight.

## Inventory and selection gate

Read `overview.md`, `AGENTS.md`, `PLANS.md`, the latest acquisition/preflight/ingestion reports and implementation. Reconciled the approved manifests against the repaired catalog, metadata sidecars, exact-request API receipts, original image hashes/decodes/proofs, saved scores and live SQL. Before: **129 pages / 159 parent / 2,221 sentence vectors**, **20 fully indexed / six partial / 24 unindexed cases**, **138 nonempty OCR / 22 null OCR / 221 unacquired responses**, and **nine unindexed review holds**. Images: 141 verified, 139 awaiting provenance checks, 101 missing. Metadata API responses covered 27 cases; all 50 had catalog records.

The historical auditor expected 63 pages; updated it to validate all four existing ingestion manifests and hash-bound saved scores, accept explicit expected counts/additional manifests, and defer cases whose remaining pages are all held or null. New cases prioritize reusable local JPGs and smaller actionable cases. No held-only case was selected merely to consume a batch slot. The final auditor also required a fix to normalize CLI-supplied relative index paths before reporting their hashes; reran the full audit successfully after that reporting-only error. The first refresh correctly failed its preservation gate when preparation helpers were added during the audit; reran successfully with the evidence directory stable, before any live requests.

| Case NAID | Exact object NAID range (inclusive) | Objects | Estimated requests | Eligible/inserted | Review-held | Null OCR |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 28930019 | 28930020–28930025 | 6 | 13 | 5 | 1 | 0 |
| 28935874 | 28935875–28935880 | 6 | 13 | 6 | 0 | 0 |
| 28954855 | 28954856–28954861 | 6 | 13 | 6 | 0 | 0 |
| 28987735 | 28987736–28987741 | 6 | 13 | 5 | 1 | 0 |
| 28933484 | 28933485–28933491 | 7 | 15 | 7 | 0 | 0 |
| 28956631 | 28956632–28956638 | 7 | 15 | 6 | 1 | 0 |
| 28966741 | 28966742–28966748 | 7 | 15 | 7 | 0 | 0 |
| 28978411 | 28978412–28978418 | 7 | 15 | 7 | 0 | 0 |
| 28987982 | 28987983–28987989 | 7 | 15 | 7 | 0 | 0 |
| 28986678 | 28986679–28986686 | 8 | 17 | 6 | 2 | 0 |

All 67 objects had local JPGs. Estimated **144 logical requests / at most 432 attempts**: ten metadata, 67 image proof GETs, 67 OCR. No images needed downloading to new destinations. The [page-level batch inventory](bluebook-sampling/bluebook-next10c-20261124.csv) preserves exact objects, URLs, receipt/evidence paths, hashes, scoring reasons and disposition. Case-page ordinals are catalog positions, distinct from derived PDF page 1 and printed page labels.

## Acquisition, extraction and scoring

Used the existing resumable `bluebook_acquire` CLI with `--verify-existing --execute`, limited by an exact pending-URL allowlist for these ten cases. Measured **144 logical requests / 144 HTTP attempts / 0 retries**. Minimum request-start interval **1.000026 seconds**. All responses returned HTTP 200. All 67 API image URLs differ from their catalog URLs, with both retained separately. Full image decoding, hash-bound catalog URL proofs, metadata identity/order checks and API receipts passed; no unexpected identity/integrity failure. Existing raw evidence was retained unchanged. Two complete offline dry runs schedule zero requests.

Reused existing extraction and default diagnostic scorer only for newly acquired text; reused saved scores when present. No old OCR was rescored. Raw `extractedText` exactly matches saved text, with original and metadata-enriched normalized outputs separate. Distribution: **62 likely_usable / 5 needs_review / 0 likely_failure / 0 unavailable**. Eligibility: **62 eligible, 5 review-held, 0 unavailable, zero provenance-blocked, 0 already indexed**. New holds: **28930024, 28987738, 28986685 and 28986686** (`short_text`), and **28956636** (`broken_words`). Null OCR was not scored or ingested. All pre-existing holds remain absent from SQL; new review holds remain excluded. Diagnostic scores are not human transcription verification.

Catalog and API image URLs remain separately preserved. The proof binds catalog URL bytes; equivalence with differing API image URLs was not tested. Direct document/PDF URLs remain null. Original scans stay unchanged; viewing PDFs are labeled local derivatives.

## Preflight and controlled ingestion

Before writes, checked explicit host/port/database/user, read-only SQL fingerprints of all nine tables, all historical indexed identity sets, existing asset hashes and saved source text, full new contract reconstruction, non-overlap of case/object/document IDs, filenames, image hashes and text hashes, and immutable input hashes. All existing review/null holds remain excluded. Preflight: **62 eligible / 5 skipped / zero blocked / zero already indexed**. An initial preflight stopped because a copied helper pointed to the previous batch staging directory; corrected it to the new, separate path and reran all checks successfully before writes. No validation failure was bypassed. Prepared manifest SHA-256: `f020626e23d96015ec6e253c3e6a4eb8db5b5967084cd7786d481fac693622a0`.

Loaded cached BGE offline: `BAAI/bge-small-en-v1.5`, `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`, 384 dimensions, matching both stored representations. Ran `uap index-bluebook-ocr` through the existing CLI from `/tmp/uap-oracle-bluebook-next10c`, with both database settings explicitly targeting port 5434, offline model flags, existing model cache/asset directory, the prepared index, and separate input/output trees. First run `abb42817-3227-4194-8b4d-f302ced9f3e1` processed 62 with zero skips/failures; repeat `07ceb7b9-7f98-42b7-84c3-019bfa326873` processed zero, skipped 62, and failed zero. First ingestion and identical repeat outputs are retained locally as `ingestion.json` and `idempotency.json`. The exact CLI environment and arguments are saved in the ingestion audit directory's `index.sh`; its command is:

```bash
cd /tmp/uap-oracle-bluebook-next10c
PYTHONPATH=/home/fausto/apps/uap-oracle/src PYTHONDONTWRITEBYTECODE=1 \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
UAP_MODEL_CACHE=/home/fausto/apps/uap-oracle/data/cache/fastembed \
UAP_ASSET_DIR=/home/fausto/apps/uap-oracle/data/assets \
DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
/home/fausto/apps/uap-oracle/.venv/bin/python -m uap_oracle.cli index-bluebook-ocr \
  --index /home/fausto/apps/uap-oracle/data/derived/bluebook-next10c-20261124/index.json \
  --raw-root /home/fausto/apps/uap-oracle/data --output data/derived/pdfs
```

| Database measure | Before | After insertion | After identical repeat |
| --- | ---: | ---: | ---: |
| collections | 1 | 1 | 1 |
| documents | 129 | 191 | 191 |
| pages | 129 | 191 | 191 |
| assets | 129 | 191 | 191 |
| chunks | 159 | 236 | 236 |
| chunk_embeddings | 159 | 236 | 236 |
| sentence_embeddings | 2221 | 3279 | 3279 |
| processing_runs | 8 | 9 | 10 |
| processing_events | 0 | 0 | 0 |

Repeat ingestion inserted zero pages/vectors and skipped all 62 inputs, with zero failures. Its only database addition was the expected processing-run audit record. Sorted full-row hash multisets confirm every prior row, including text, metadata, timestamps and stored vectors, remains present after both runs. All non-run tables are identical between first ingestion and repeat. Protected source/evidence files retain SHA-256, size and nanosecond mtime: 3443 files at the ingestion gate. Acquisition separately preserved 3012 pre-existing files.

## Retrieval, citation and source checks

Used in-process FastAPI `TestClient` with the actual Blue Book database and offline cached model. Every inserted page was found with unchanged standard retrieval, probing the first 400 characters of its longest stored chunk: **62/62 within top 50, 62/62 within top five; worst rank 2**. These exact-text smoke probes establish discoverability, not human-reviewed relevance, accuracy or generalization.

For every new page, verified stored passage/chunk identity, exact OCR text, `nara_api_ocr`/`unverified`, false `extraction_ok`, page 1–1 citation, case/object/catalog ordinal, metadata agreement across document/page/asset, null direct PDF URL and correct collection URL. Every asset returned HTTP 200 with the recorded PDF hash. Every PDF has one page and embeds the original approved JPG bytes with the same SHA-256. Rendered three representative PDFs for visual source comparison. Spot comparison of source object 28930020 found that OCR reads the visibly printed 1947 date as 1917, loses form labels and corrupts the concluding annotation. This likely-usable diagnostic label does not certify transcription quality. No correction or verification attestation was added. No source report assertion is treated as an established finding.

## OCR coverage and remaining work

| Measure | New ten cases (67 objects) | Entire approved sample (381 objects) |
| --- | ---: | ---: |
| Indexed pages after batch | 62 | 191 |
| Acquired OCR with nonempty text | 67 | 205 |
| Confirmed null/unavailable OCR | 0 | 22 |
| Unacquired OCR responses | 0 | 154 |
| Unindexed pages held for review | 5 | 14 |
| likely_usable saved scores | 62 | 184 |
| needs_review saved scores | 5 | 21 |
| likely_failure saved scores | 0 | 0 |
| No text score (null + unacquired) | 0 | 176 |

Unavailable OCR: **0/67 = 0.00%** for this batch; **22/381 = 5.77%** for the sample. Review-held text: **5/67 = 7.46%** for this batch; **14/381 = 3.67%** for the sample. Seven historically indexed `needs_review` pages remain indexed unchanged; they are included in the score distribution, not counted as unindexed holds. Unavailable means a saved null response, not a failed request or permanent remote absence. Unacquired means availability remains unknown; held pages contain text awaiting review.

Final case status: **26 fully indexed / 10 partial / 14 unindexed**. Images: 208 verified, 72 awaiting source-proof checks, 101 missing. Metadata: 37/50 acquired API responses; 13/50 catalog-only cases. Remaining unindexed objects reconcile exactly as 190 = 154 unacquired OCR + 22 null OCR + 14 review-held text; no acquired eligible text remains unindexed. The refreshed [381-object inventory](bluebook-sampling/bluebook-50-progress.csv) lists all missing metadata/images/OCR/proofs and review holds. Remaining work is acquisition for the other authorized-sample cases under a new request authorization, source review of held text, and a separately authorized strategy for null OCR. Do not refetch known null responses simply to repeat acquisition. No further live requests are authorized by this batch.

## Verification and reproduction

Focused offline tests: **151 passed, one DB integration test skipped** (`UAP_TEST_DB=0`, sockets disabled, offline model flags, bytecode/cache disabled); one existing Starlette/httpx deprecation warning. Suites: Blue Book acquisition, expansion, index, NARA API and library routing. Real SQL/API checks ran separately against port 5434. `git diff --check` passed.

Read-only full-sample reconstruction and comparison with the committed CSV (add `--write` only to regenerate it):

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/audit_bluebook_50.py \
  --expected-counts 191 236 3279 \
  --additional-index data/derived/bluebook-next10c-20261124/index.json
```

Raw evidence, receipts, protected-file snapshots, request logs, extraction/score artifacts and local audit scripts stay Git-ignored under `data/`. Batch acquisition evidence: `data/acquisition/bluebook-50/audits/next10c-20261124/`; preflight: sibling `next10c-preflight-20261124/`; ingestion/repeat/retrieval/rendered images: sibling `next10c-ingestion-20261124/`; immutable contract: `data/derived/bluebook-next10c-20261124/`. Original assets stay under `data/raw/nara/597821/samples/`, raw API responses under `data/raw/nara/api/`, saved scores under `data/derived/nara-api/quality/`, served derivatives under `data/assets/`. These local evidence dependencies are required for reproduction and are not bulk data committed to Git.
