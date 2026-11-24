# Blue Book approved-sample OCR completion — 2026-11-24

Acquired **154/154 outstanding NARA OCR responses** in the existing approved **50-case / 381-object** sample. Added **83 unverified OCR pages** to the existing Blue Book database on **127.0.0.1:5434/uap_bluebook_pilot**. Final totals: **274 pages, 333 parent vectors, 4,542 sentence vectors**. All **191** pre-existing pages and every prior database row/vector/asset remain unchanged. No eligible acquired text remains unindexed.

Across **381/381 selected objects**, **294 contain OCR text**, **87 have confirmed null responses**, **20 text pages remain unindexed on review hold**, and **0 OCR responses remain unacquired**. A null response records the observed absence of NARA OCR text; it does not establish permanent remote unavailability. Missing local scans for null objects are separate from missing OCR responses.

## Running application and authorization

Started on clean `main` at `5b4dd7930684c1f0edf106709977c5a330384a01`, matching fetched `origin/main`. Read `overview.md`, `AGENTS.md`, `PLANS.md`, [local services](local-services.md), the [previous expansion](bluebook-next10c-expansion-20261124.md), actual adapters, manifests, ignored receipts and audit helpers before processing. Commit `5b4dd79` changes documentation and audit tooling, not backend/frontend runtime code. Both application units were already active; no API restart or frontend rebuild was needed. Indexed records are read from SQL per request.

Live FAA-only, Blue Book-only and combined requests passed through the production frontend/API. Single-library Search returned five correctly routed passages each; Ask returned five FAA, five Blue Book and ten combined evidence items, with all returned citation IDs resolving to supplied evidence. Browser live search rendered source identities, **Unverified OCR**, local PDF links and NARA source URLs. Citation expansion was checked using the exact saved real Blue Book response, replayed in the browser to avoid another generation request. This is functional verification, not answer-support evaluation. Local PDFs through the frontend proxy returned HTTP 200 and valid PDF bytes.

Only remaining approved sample cases received new NARA requests. No branch/PR, migration, FAA write, destructive database/Docker operation, Qwen OCR, transcription correction, embedding/retrieval/model change or scoring-threshold change. Docker, database services, Ollama and application services continued running without restarts or configuration changes. FAA was fingerprinted through an explicitly read-only port-5433 connection and compared after the work: all nine table counts and complete-row fingerprints match (576 pages / 578 parent / 2,248 sentence vectors).

## Batches and acquisition

| Case NAID | Exact object NAID range (inclusive) | Objects | Eligible/indexed | Review-held | Null OCR |
| --- | --- | ---: | ---: | ---: | ---: |
| 28993025 | 28993026–28993033 | 8 | 7 | 1 | 0 |
| 28934119 | 28934120–28934128 | 9 | 9 | 0 | 0 |
| 28938375 | 28938376–28938384 | 9 | 9 | 0 | 0 |
| 28992969 | 28992970–28992978 | 9 | 9 | 0 | 0 |
| 28964795 | 28964796–28964805 | 10 | 10 | 0 | 0 |
| 28995906 | 28995907–28995918 | 12 | 11 | 1 | 0 |
| 28995042 | 28995043–28995056 | 14 | 12 | 2 | 0 |
| 302559509 | 302559510–302559511 | 2 | 0 | 0 | 2 |
| 302581593 | 302581594–302581602 | 9 | 0 | 0 | 9 |
| 28983568 | 28983569–28983586 | 18 | 16 | 2 | 0 |
| 302546614 | 302546615–302546632 | 18 | 0 | 0 | 18 |
| 302573581 | 302573582–302573617 | 36 | 0 | 0 | 36 |

Batch 1 covered ten cases / 100 objects: **89 nonempty texts, six new review holds, 11 nulls, 83 eligible pages**. Reused 71 local JPGs with catalog-URL byte proofs and acquired 29 missing images (18 JPGs and 11 JP2s), plus ten metadata responses and 100 OCR responses. **210 logical requests / 210 attempts / zero retries**, all HTTP 200. The two JP2 cases were entirely null; their acquired images were decoded and preserved, but no JP2 page entered ingestion.

Batch 2 was the final remainder: two cases / 54 objects. Used existing `--ocr-only` acquisition first: **54 logical requests / 54 attempts / zero retries**, all HTTP 200, all confirmed null. No text was eligible for scoring/ingestion, so no metadata or images were required or fetched for these two cases. No empty ingestion or repeat-ingestion run was created. Database fingerprints remained identical to the post-batch-1 baseline. See the [batch 1 inventory](bluebook-sampling/bluebook-remaining10-20261124.csv) and [batch 2 inventory](bluebook-sampling/bluebook-remaining2-20261124.csv) for exact IDs, raw/normalized paths, hashes, reasons and disposition.

Total: **264 logical requests / 264 attempts**, zero retries. The existing client enforced approximately one second between request starts (observed minimum 0.999998026 seconds, within measurement precision). The observer limited URLs to exact pending operations and capped each URL at three attempts. Existing checkpointing, retry policy, immutable raw publication and hash-bound receipt validation were reused. Known nulls were not refetched. Two offline repeats per batch scheduled zero requests.

## Extraction, scoring and preservation

Raw `extractedText` matches saved source text exactly. Original and metadata-enriched normalized outputs remain separate. Existing default diagnostic scoring was applied only to new nonempty text; prior saved scores were reused without rescoring. OCR status remains **unverified**. Null OCR was not scored. New review holds: 28993032 (`broken_words`); 28995909 (`broken_words`); 28995055 (`short_text`); 28995056 (`short_text`); 28983571 (`short_text`); 28983584 (`broken_words`). All old review holds remain excluded.

The acquisition observer flagged one local run-helper edit after its initial snapshot: `remaining10-preflight-20261124/prepare.py`. Acquisition was paused and the exact before/after hashes and one-line diff were reviewed and recorded before resuming. The correction handles newly null cases without claiming historical hold evidence. **All 3539 other pre-existing files were unchanged**, including raw sources, manifests, scores and assets. The original observer's final preservation assertion still records that helper-only difference; the subsequent offline validation explicitly checks the reviewed helper hash and requires every other file to match. This exception applies only to local orchestration code, not source evidence or an ingestion requirement.

After repeat ingestion, its preservation audit separately stopped on a one-line edit to the final OCR-only acquisition helper: its request budget needed to use 54 OCR operations rather than 110 full-case operations. That exact diff and before/after hashes were reviewed; all 4,187 other protected files matched. A separately saved reviewed audit rerun checked the new helper hash, all other files and all SQL row multisets successfully before any more NARA requests. Original failed audit evidence was retained. These two reviewed differences concern local run helpers only. Batch 2 preservation passed without exceptions (4306 files).

## Preflight, ingestion and repeat

Before writes, validated explicit Blue Book host/port/database/user, all nine table fingerprints, historical manifest identity sets, asset hashes, page text/status/source URLs, all new raw/normalized/score hashes, catalog order, metadata/object identities, image proofs/decodes, version/dimension agreement, contract reconstruction and non-overlap of case/object/document IDs, filenames, image hashes and text hashes. All historical review/null exclusions remain absent from SQL.

Scope preflight: **83 eligible / 17 excluded / zero blocked / zero already indexed**. The executable contract contains **83 eligible / six review-held skips** across the eight text-bearing JPG cases. Eleven null pages in the two JP2-only cases are separately preserved in `prior-case-exclusions.csv` and the complete batch evidence; they are not omitted silently or represented as ingested pages. Prepared `index.json` SHA-256: `6a742453c643120036e0aa9b62ca13d3bc975b3b4cb0e488f933a7ad1bb77232`.

Used the unchanged existing CLI from `/tmp/uap-oracle-bluebook-remaining10`, with both database settings explicitly pointing to port 5434, offline model flags, the existing model cache/asset directory and separate input/output trees. Cached BGE identity: `BAAI/bge-small-en-v1.5`, `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`, **384 dimensions**, matching stored parent/sentence versions. Exact environment and arguments remain in the local `remaining10-ingestion-20261124/index.sh`.

| Database measure | Before | After ingestion | After identical repeat / final |
| --- | ---: | ---: | ---: |
| collections | 1 | 1 | 1 |
| documents | 191 | 274 | 274 |
| pages | 191 | 274 | 274 |
| assets | 191 | 274 | 274 |
| chunks | 236 | 333 | 333 |
| chunk_embeddings | 236 | 333 | 333 |
| sentence_embeddings | 3279 | 4542 | 4542 |
| processing_runs | 10 | 11 | 12 |
| processing_events | 0 | 0 | 0 |

First ingestion (`96b0a79e-8b91-458b-97a3-a0e1dee314b3`) processed 83 with zero failures; repeat (`88b1119e-49a3-4c04-9f1e-7cd4af1e1f25`) processed zero and skipped all 83, with zero failures and **zero duplicate pages/vectors**. Its only addition was one expected processing-run audit record. Sorted full-row hash multisets prove every prior row (including text, metadata, timestamps, assets and vectors) remains present after ingestion and repeat. All non-run tables are identical between first ingestion and repeat. Ingestion preserved all 4188 protected files. Batch 2 made no database writes.

## Retrieval, citations and source fidelity

For all **83/83 newly inserted pages**, unchanged standard retrieval found the page within top 50; **83/83** were within top five (worst rank 3). These probes use the first 400 characters of each page's longest chunk: they test discoverability, not relevance or generalization. Each passage resolves to a real chunk, page 1–1, document and asset. `nara_api_ocr`, `unverified`, false `extraction_ok`, case/object/catalog ordinal and document/page/asset metadata agree. Direct PDF/document URLs remain null; the NARA collection URL remains separate.

All 83 returned assets passed HTTP 200, PDF hash, single-page count and exact embedded original-JPG SHA-256 checks. Derived PDFs remain explicitly labeled local derivatives. Catalog-URL proofs preserve the original source URLs; differing API URLs remain separate, with no equivalence claim. Two original scans (objects 28993026 and 28983569) were visually compared with stored OCR: narrative columns interleave, labels/spelling are corrupted, and handwritten additions are incomplete. No correction or verification attestation was added. Three representative viewing PDFs were also rendered; the first render was visually compared with its original scan and extracted text. Observations and live post-ingestion checks are retained in the local audit evidence. OCR remains unverified even where diagnostics label it likely usable.

## Final coverage and remaining work

| Measure | Before / 381 objects | Final / 381 objects |
| --- | ---: | ---: |
| Indexed pages | 191 | 274 (71.92%) |
| Unindexed pages | 190 | 107 (28.08%) |
| Acquired OCR containing text | 205 | 294 (77.17%) |
| Confirmed null/unavailable OCR | 22 | 87 (22.83%) |
| Review-held unindexed text | 14 | 20 (5.25%) |
| Unacquired OCR responses | 154 | 0 |

Diagnostic quality distribution is over **294 nonempty scored OCR texts**: **267 likely_usable (90.82%)**, **27 needs_review (9.18%)**, **0 likely_failure**. Across all **381 objects**, these are 70.08%, 7.09%, 0%, and **87 unscored nulls (22.83%)**. The scorer returns diagnostic classifications and counters, not a calibrated scalar confidence. Seven historically indexed `needs_review` pages remain unchanged; the other 20 are the unindexed review holds. Counts do not imply human transcription verification.

Reconciliation: **381 = 274 indexed + 20 review-held text + 87 null OCR + 0 unacquired**; **294 nonempty texts = 274 indexed + 20 held**. Cases: **30 fully indexed / 14 partial / six unindexed** (50 cases). Images: **308 verified / one available without proof / 72 missing** (381 objects). API metadata: **47/50 cases**; all 50 retain catalog metadata.

No remaining acquisition or ingestion blocker affects an otherwise eligible text page. The remaining work is source review of 20 held texts and a separately scoped text strategy for 87 null objects. All 20 review-held texts have complete acquisition provenance. Among the 87 null objects, 72 lack local images and API metadata (three cases); object 28989299 has a local JPG awaiting source proof. All 85 selected JP2 objects have null OCR. JP2 ingestion/fidelity support remains a future requirement if a separately authorized text strategy produces eligible JP2 text. Neither missing images nor saved null responses are counted as unacquired OCR. No further automatic batches are recommended by the refreshed [381-object inventory](bluebook-sampling/bluebook-50-progress.csv).

## Verification and reproduction

Focused offline suites: **151 passed, one opt-in DB test skipped**, with sockets disabled, offline model flags and bytecode/pytest cache disabled. The existing Starlette/httpx deprecation warning remains. Suites cover acquisition, expansion, index, NARA API and library routing. Actual database/API ingestion, repeat and citation checks ran separately. The inventory auditor's new path protection and actionable-case filtering were exercised by the real final full-sample audits. `git diff --check` passed.

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/audit_bluebook_50.py \
  --expected-counts 274 333 4542 \
  --additional-index data/derived/bluebook-next10c-20261124/index.json \
  --additional-index data/derived/bluebook-remaining10-20261124/index.json
```

This read-only command reconstructs and compares the committed CSV; add `--write` only to regenerate it. Raw sources, receipts, request logs, immutable inputs, full SQL/file snapshots, ingestion/repeat outputs and rendered/browser images remain Git-ignored under `data/`. Local evidence roots: `data/acquisition/bluebook-50/audits/remaining10-20261124/`, sibling `remaining10-preflight-20261124/`, `remaining10-ingestion-20261124/`, `remaining2-20261124/`, `final-deployment-20261124/`, and `final-live-after-20261124/`. Contract: `data/derived/bluebook-remaining10-20261124/`. These ignored inputs are required for reproduction; Git contains documentation and inventories, not bulk evidence.
