# Blue Book Qwen OCR ingestion — 2026-11-28

This run uses the existing Blue Book database on **localhost port 5434,
`uap_bluebook_pilot`**, and the existing collection
`nara-597821-ocr-pilot`. Qwen text remains **unverified**, including text with an
explicit human Accept decision. No FAA connection/write, NARA request, new Qwen
inference, transcription correction, migration, service/container restart,
embedding-model change, retrieval tuning, answer generation or deployment is
part of this work.

## Preflight and exclusions

Read the project overview, agent guidance, acquisition/ingestion history,
[87-candidate recovery report](bluebook-qwen-vision-ocr-recovery-complete.md),
[review-set instructions](bluebook-qwen-review-sets.md), actual adapters and local
inputs. A read-only database connection confirmed the required starting counts:
**274 pages, 333 parent vectors, 4,542 sentence vectors**, all existing pages using
`nara_api_ocr`.

The complete offline preflight reconciled **87/87 candidates** to the approved
**50-case/381-object** manifests, frozen null-OCR inventory and validated recovery
overlay. Original case/object identities, catalog ordinals, filenames, URLs,
image bytes, acquisition receipts, metadata, request-bound null responses,
submitted-image pixels, exact TXT/raw-response/manifest text, saved run hashes,
model revision and parameters were checked. Cached NARA OCR is null for all 87;
no new request was made to determine present remote availability.

The actual exported `/home/fausto/Downloads/decisions.csv` contains **15 Accept
decisions**. All match their original Set 2 manifest, case/object/page IDs,
original-image/transcript hashes and review-set ID. The generated Set 2 decision
template remains blank and was not used as evidence of acceptance. Reviewer
names are optional; original notes and any legacy identity metadata are retained.
The other candidates are never inferred to be human-approved.

**82 pages pass the provenance/usability gate: 15 human-accepted and 67 not
individually reviewed.** The following five are excluded without changing their
source text or historical review holds:

| Case NAID | Object ID | Exclusion |
| --- | --- | --- |
| 28938022 | 28938026 | Original repetition failure and token cap |
| 28989289 | 28989299 | No readable text reported; original source-byte proof still absent |
| 302546614 | 302546618 | Repeated `[illegible]` until token cap |
| 302573581 | 302573590 | Repeated checkmarks; unreliable checkbox-column associations |
| 302573581 | 302573617 | Repeated `[redacted]` until token cap |

Repetition uses the existing diagnostic thresholds, with no rescoring/threshold
changes. The checklist warning differs from a token loop; it is conservatively
held rather than interpreted or corrected. Explicit Needs correction/Unusable
reviews, empty output, Markdown-fenced/wrong-role output and incomplete model
completions also fail the ingestion gate. Other uncertainty/handwriting warnings
are retained, not silently resolved. A usable-candidate decision is not a claim
that the transcription is accurate.

Duplicate checks found no overlap with existing document/case/object identities,
source-image hashes or transcript hashes. There are no duplicate new image
hashes. Objects **302546619 and 302546626** have identical saved Qwen text but
different verified original images and case-page ordinals. Both remain distinct,
unreviewed archival pages; neither is merged or treated as independent support
for an observation.

## Minimal indexer compatibility

`bluebook_qwen.py` validates an immutable `bluebook-qwen-v1` contract and supplies
`PreparedPdfInput` records to the existing `index-bluebook-ocr` ingestion path.
Existing NARA ingestion behavior is unchanged. A narrowly scoped
`preserve_collection` option avoids rewriting the existing collection record.
Before ingestion, strict connection checks reject port 5433/default FAA settings;
both database settings must explicitly target the existing Blue Book database.

The adapter preserves exact source text and records `extraction_method=qwen_vision`,
`extraction_status=unverified`, `transcription_status=unverified`, full saved Qwen
model metadata/digest, prompt/options, raw response/run/transcript/image hashes,
acquisition evidence, original NARA URLs, and distinct case/catalog/PDF ordinals.
`human_review_status` is `human_accepted` or `not_individually_reviewed`, with
explicit decision, notes and CSV provenance in `human_review`. Review status
never upgrades transcription verification status.

Original JP2s remain unchanged outside PostgreSQL. Single-page viewing PDFs are
lossless RGB derivatives, with metadata explicitly saying they are not NARA
original PDFs. Every eligible PDF passed full decoded RGB equality against its
original JP2 before SQL writes. Catalog page numbers remain separate from derived
PDF page 1. The legacy `api_jpg_url` compatibility field retains the original JP2
URL; `image_format=JP2`, `original_image_url` and `nara_object.objectUrl` identify
the actual format/source without inventing a PDF URL.

The existing BGE-small-en-v1.5 model/version and **384 dimensions** were checked
against both stored vector tables. Chunking, sentence representations and ranking
settings are unchanged. Expected new vectors, calculated with the existing
pipeline before writes: **92 parents and 1,404 sentences**. Database preflight
also requires all baseline rows to remain present and rejects changed existing
records or incomplete vector sets; it does not repair or replace them.

## Execution and verification

First run (`511f3ca5-c22c-406d-ac52-23ee1649372d`): **82 inserted, zero skipped,
zero failed**, with five preflight exclusions outside the import file list.
Identical repeat (`4638f0de-aae8-44f1-be28-1b4f48e93b53`): **zero processed,
82 skipped, zero failed**. No page, vector, asset, source-text or review-state
changes occurred on repeat; only its expected processing-run audit row was added.

| Database measure | Before | After ingestion | After repeat |
| --- | ---: | ---: | ---: |
| Collections | 1 | 1 | 1 |
| Documents | 274 | 356 | 356 |
| Pages | 274 | 356 | 356 |
| Assets | 274 | 356 | 356 |
| Parent chunks | 333 | 425 | 425 |
| Parent vectors | 333 | 425 | 425 |
| Sentence vectors | 4,542 | 5,946 | 5,946 |
| Processing runs | 12 | 13 | 14 |
| Processing events/failures | 0 | 0 | 0 |

All **274 pre-existing NARA OCR pages** remain unchanged. Sorted full-row hash
multisets cover all nine tables, including full metadata, timestamps, asset
records and vector values. Every baseline row is preserved, all non-run tables
are identical between ingestion and repeat, and all **5,104 protected existing
files** retain their bytes, sizes and mtimes. Original experiments, review files,
NARA OCR, acquisition receipts, manifests and prior assets were not rewritten.

Final extraction/review breakdown:

| Source method | Pages | Human review | Transcription status |
| --- | ---: | --- | --- |
| `nara_api_ocr` | 274 | Existing metadata unchanged | Unverified |
| `qwen_vision` | 15 | `human_accepted` | Unverified |
| `qwen_vision` | 67 | `not_individually_reviewed` | Unverified |

All **82/82 newly indexed pages** passed retrieval/citation checks through the
already-running local FastAPI service on port 8000. Each source-excerpt smoke
probe found the expected document in the top 50: **74/82 within the top five,
worst rank 49**, from 82 search requests. Queries are actual contiguous excerpts
(up to 400 characters) selected for distinctiveness from stored chunks using
word rarity. This is a discoverability check, not a human-reviewed query benchmark,
retrieval accuracy estimate or evidence of generalization. Ranking settings were
not changed. Eight pages fell outside the default top five for these probes:

| Object ID | Rank |
| --- | ---: |
| 302546619 | 34 |
| 302546626 | 35 |
| 302573586 | 15 |
| 302573594 | 49 |
| 302573604 | 22 |
| 302573605 | 17 |
| 302573607 | 47 |
| 302581595 | 20 |

For every hit, passage/chunk/document identity, derived PDF page 1–1, original
case/object/catalog ordinal, `qwen_vision`, human-review status, unverified status
and false `extraction_ok` agree with SQL and the saved contract. API `source_pages`
exposes the complete provenance and review metadata. Document/PDF NARA URLs stay
null; collection and original-image URLs remain separate.

**82/82 local asset requests returned HTTP 200 PDF bytes** matching their database
hashes. Every served PDF contains one page with RGB pixels equal to its original
JP2. Original source-image paths/hashes and NARA image links match the approved
catalog and acquisition receipts; no remote source links were fetched. Three
representative PDF renders were saved and the first visually inspected against
the earlier source preview. All five exclusions remain absent from SQL.

Final approved-sample coverage is **356/381 indexed objects**, with **34 fully
indexed cases, 16 partial cases and zero entirely unindexed cases**. Remaining
objects reconcile as **20 held NARA OCR texts + five excluded Qwen candidates**.
All 87 cached NARA responses for the Qwen cohort remain null and preserved.

Focused tests: **68 passed, two opt-in database tests skipped**. Coverage includes
anonymous/hash-bound review decisions, mismatched IDs/ordinals/text/model/pixels,
malformed/empty/repeated/capped output, explicit review holds, source fidelity,
deterministic JPG/JP2 viewing derivatives, wrong-database rejection, refusal to
replace existing NARA records, collection preservation, existing ingestion,
library routing and sentence behavior. Live ingestion, repeat and HTTP checks
ran separately against the explicitly authorized Blue Book database. The existing
Starlette/httpx deprecation warning remains.

The repeat verifier's first report-publication attempt hit an exclusive filename
collision with the already-saved execution `repeat.json`; it did not overwrite
that evidence. SQL/file assertions were rerun and published separately as
`repeat-verification.json`, successfully preserving the original execution record.
No database, provenance or file-content discrepancy occurred.

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv/bin/python -B -m pytest -q \
  tests/test_bluebook_qwen.py tests/test_bluebook_index.py \
  tests/test_bluebook_expansion.py tests/test_ingest_failure.py \
  tests/test_library_routing.py tests/test_sentences.py
```

## Local artifacts and reproduction

The prepared contract and viewing PDFs are Git-ignored under
`data/derived/bluebook-qwen-20261128/`. Source evidence and experimental/review
artifacts remain at their original locations. Detailed file/SQL snapshots,
preflight, execution and verification evidence are Git-ignored under
`data/audits/bluebook-qwen-ingestion-20261128/`. Keep all hash-bound inputs intact;
changing a review export or transcription causes continuation to stop. The original
export is also archived byte-for-byte as `human-decisions-export.csv` in the audit
directory. `preflight.json`, `database-before.json`, `files-before.json`,
`ingest.json`, `post.json`, `repeat.json`, `repeat-verification.json`,
`retrieval.json`, `retrieval-summary.json` and `coverage.json` retain the measured
results. Prepared index SHA-256:
`5fbd22489fedc6a5e2f39effd9a73f24c171b225b9e90ea38c68ddf1ca9b2d0e`.

The standalone contract builder is offline:
`python -m uap_oracle.bluebook_qwen --help` lists explicit input paths for the
approved manifests, overlay/binding, saved candidates, human review CSV/manifest
and read-only database baseline. It refuses to overwrite an existing prepared
contract. It neither derives PDFs nor writes SQL.

To safely repeat this exact saved cohort, use the existing indexer with the
private existing Blue Book connection, never the default FAA URL:

```bash
export BLUEBOOK_DATABASE_URL='postgresql://uap:<existing-password>@127.0.0.1:5434/uap_bluebook_pilot'
export DATABASE_URL="$BLUEBOOK_DATABASE_URL"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export UAP_MODEL_CACHE="$PWD/data/cache/fastembed" UAP_ASSET_DIR="$PWD/data/assets"
PYTHONPATH=src .venv/bin/python -B -m uap_oracle.cli index-bluebook-ocr \
  --index data/derived/bluebook-qwen-20261128/index.json \
  --raw-root data --output data/derived/bluebook-qwen-20261128/pdfs
```

This repeat deliberately refuses a different database, altered input evidence,
modified prior rows or changed/incomplete already-indexed Qwen records. It does
not authorize later corrections, approval updates or overwriting NARA OCR.

## Remaining limitations

The 67 unreviewed candidates can contain incorrect names, dates, numerals,
omitted marginal text and misleading checkbox associations despite passing
mechanical checks. Prior agent warnings remain visible in metadata and are not
human accuracy judgments. The 15 Accept decisions are hash-bound declarations,
not independently measured recognition accuracy. No CER/WER or retrieval-quality
improvement is claimed. Reported observations remain source assertions.

Five Qwen candidates remain unresolved above. The existing **20 held NARA OCR
texts** remain outside ingestion. Frozen inventories, saved review holds and
historical reports are not rewritten to disguise these exclusions. The original
NARA collection title still describes its historical API OCR pilot; Qwen source
method and review status are carried per page. The existing frontend labels
original-image links “NARA JPG” even for JP2 URLs; the API and stored provenance
retain the correct JP2 format. No frontend build/deployment was performed.
