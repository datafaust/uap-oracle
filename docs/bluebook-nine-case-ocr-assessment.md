# Nine-case Blue Book OCR assessment — 2026-11-23

**45/82 pages have nonempty, source-provenance-validated NARA OCR: 44
`likely_usable`, one `needs_review`, zero `likely_failure`. All 45 satisfy the
existing pilot's file-level ingestion preconditions and all belong to its
existing input. There are zero newly eligible pages outside that pilot.**
The other **37 pages have no acquired OCR response**, so their remote OCR
availability is unknown. No PostgreSQL ingestion or database audit was performed.

## Scope and actual acquisition status

Interpreted “nine cases” as the recommended first ten in the
[acquisition plan](bluebook-acquisition-20261123.md), excluding canary **302537019**.
The local evidence does **not** substantiate nine newly completed acquisitions.
The only acquisition batch checkpoint under the established data root is for the
excluded canary. The five earlier pilots have valid cached source proofs and API
receipts; the other four cases remain incomplete. No subset checkpoint or
failure receipt for these nine was found. A fresh **offline** plan records
**95 completed / 78 pending operations**, zero failed/unavailable operations.
Pending means not acquired/verified, not a failed request or unavailable OCR.

Inspected the approved case/object CSVs against the saved repaired catalog, local
images, acquisition receipts/checkpoints, API response/receipt pairs, pilot
manifests/source proofs, and saved 45-page normalized index. Used branch
`feat/bluebook-50-case-sampling` at `c7f47f8` in
`/tmp/uap-oracle-bluebook-50`; source code and selection were unchanged.
All data paths below are relative to `/home/fausto/apps/uap-oracle/`.

| Case NAID | Expected objects / format | Images present | Images with source proof | API metadata | OCR responses / nonempty text | Usable / review / failure | Technically eligible |
| --- | --- | ---: | ---: | --- | ---: | --- | ---: |
| 28929106 | 5 JPG | 5 | 5 | Validated | 5 / 5 | 5 / 0 / 0 | 5 |
| 28930727 | 14 JPG | 14 | 14 | Validated | 14 / 14 | 13 / 1 / 0 | 14 |
| 28938318 | 2 JPG | 2 | 2 | Validated | 2 / 2 | 2 / 0 / 0 | 2 |
| 28974949 | 14 JPG | 14 | 14 | Validated | 14 / 14 | 14 / 0 / 0 | 14 |
| 29000814 | 10 JPG | 10 | 10 | Validated | 10 / 10 | 10 / 0 / 0 | 10 |
| 28938894 | 1 JPG | 0 | 0 | Not acquired | 0 / 0 | 0 / 0 / 0 | 0 |
| 302531385 | 18 JP2 | 0 | 0 | Not acquired | 0 / 0 | 0 / 0 / 0 | 0 |
| 28941920 | 4 JPG | 4 | 0 | Not acquired | 0 / 0 | 0 / 0 / 0 | 0 |
| 28989289 | 14 JPG | 14 | 0 | Not acquired | 0 / 0 | 0 / 0 / 0 | 0 |

Totals: **82 objects (64 JPG, 18 JP2)**; **63 images present**, of which **45**
have validated source proofs and **18** still require remote URL/hash proof.
**19 images** are absent (one JPG and 18 JP2). **Five** case metadata responses
and **45** object OCR responses are saved and validated; **four** metadata and
**37** OCR responses remain unacquired. No failed/corrupt acquired objects were
found. No live requests were made to fill these gaps.

## Extraction and scoring

Used **the existing CLI handler `nara_api.run()` and its existing functions**,
with sockets/urllib transport disabled. For each of the 45 saved OCR responses,
ran the equivalents of:

```bash
uap nara extract --data-root /home/fausto/apps/uap-oracle/data \
  --input OCR_RESPONSE --records CASE_METADATA_RESPONSE
uap nara score --data-root /home/fausto/apps/uap-oracle/data \
  --input NORMALIZED_EXTRACTION_OUTPUT
```

`cached_api()` validated live HTTP-200 receipts, exact endpoint/parameters,
case/object identity, raw path and content hash before extraction. `metadata_check()`
validated case object order/filenames and retained API/catalog URL differences;
source proof checks continue to bind the approved catalog URL, independently of
API URLs. Existing pilot metadata URL differences were not treated as proof of
source-byte equivalence at the newer API URL.

The extractor joined exact case/object identities, preserved OCR strings
byte-for-byte as UTF-8 content, and retained `nara_extracted_ocr` / `unverified`.
All **45 normalized records matched their existing pilot index extraction/text
hashes and raw acquisitions exactly**; immutable existing normalized files under
`data/derived/nara-api/<hash>.json` were reused. The current score handler saved
**45 new** content-addressed quality artifacts under
`data/derived/nara-api/quality/<hash>.json`; their classifications/counts/reasons/
thresholds match the saved pilot quality results. The current handler adds
`diagnostic_only: true` to the quality envelope, accounting for new artifact hashes.
Existing scores and index were retained.

No threshold changes: `min_characters=80`, `symbol_ratio=0.20`,
`suspicious_count=3`, `broken_words=3`, `repeated_artifacts=3`.
Scores are diagnostics, not measured transcription accuracy. No human reference,
new visual transcription review, Qwen, correction or OCR inference was used.
No empty or absent OCR was scored; none of the 45 saved responses has null text.

### Aggregate dispositions

| Disposition | Pages | Ingestion interpretation |
| --- | ---: | --- |
| Nonempty text, `likely_usable`, provenance validated | 44 | Pass existing file-level pilot requirements; accuracy remains unverified |
| Nonempty text, `needs_review`, provenance validated | 1 | Also passes technical requirements; review flagged line-break hyphenations |
| Nonempty text, `likely_failure` | 0 | Would assess separately from heuristic label; no automatic exclusion policy added |
| Acquired OCR missing/null/failed extraction | 0 | No such response among these nine |
| OCR not acquired; availability unknown | 37 | Blocked until a valid response is supplied; not an unavailable-OCR finding |
| Acquired OCR with provenance/validation failure | 0 | None detected |

Across those categories, **18 of the 37 unacquired-OCR pages additionally lack
image source proof**, and **19 additionally lack the image itself**; these are
overlapping acquisition blockers, not another 37 pages. No acquired nonempty
OCR was blocked by provenance. Total nonempty text is **46,915 characters**
(including preserved leading/trailing whitespace).

## Page-level results

“Page” is the **candidate catalog-array ordinal**. For the five pilots it also
matches the separately saved, verified local case-PDF mapping. It is not a new
assertion about viewer/narrative/printed page order. “Eligible” means existing
**file-level** requirements pass, not human-verified accuracy or permission to
write the database. All “Yes” rows already occur in the existing pilot input.

Legend: **P** = image decodes, manifest hash and cached URL/hash proof pass;
**U** = image decodes/hash matches, but URL/hash proof pending;
**M** = image absent. **OK** = validated OCR/metadata extraction, status `ok`,
text verification `unverified`; **N/A** = OCR not acquired, extraction not run.
Characters count the entire preserved string; `—` means unknown, not zero.
**A** = OCR + metadata + image acquisition pending;
**B** = OCR + metadata acquisition + existing-image source proof pending.

| Case NAID | Page | Object ID | Format | Image/proof | OCR/extract | Quality | Characters | Eligible | Review/blocker |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |
| 28929106 | 1 | 28929107 | JPG | P | OK | likely_usable | 641 | Yes | — |
| 28929106 | 2 | 28929108 | JPG | P | OK | likely_usable | 694 | Yes | — |
| 28929106 | 3 | 28929109 | JPG | P | OK | likely_usable | 711 | Yes | — |
| 28929106 | 4 | 28929110 | JPG | P | OK | likely_usable | 718 | Yes | — |
| 28929106 | 5 | 28929111 | JPG | P | OK | likely_usable | 1545 | Yes | — |
| 28930727 | 1 | 28930728 | JPG | P | OK | likely_usable | 443 | Yes | — |
| 28930727 | 2 | 28930729 | JPG | P | OK | likely_usable | 415 | Yes | — |
| 28930727 | 3 | 28930730 | JPG | P | OK | likely_usable | 1638 | Yes | — |
| 28930727 | 4 | 28930731 | JPG | P | OK | likely_usable | 1067 | Yes | — |
| 28930727 | 5 | 28930732 | JPG | P | OK | likely_usable | 550 | Yes | — |
| 28930727 | 6 | 28930733 | JPG | P | OK | likely_usable | 192 | Yes | — |
| 28930727 | 7 | 28930734 | JPG | P | OK | likely_usable | 1595 | Yes | — |
| 28930727 | 8 | 28930735 | JPG | P | OK | likely_usable | 1255 | Yes | — |
| 28930727 | 9 | 28930736 | JPG | P | OK | likely_usable | 545 | Yes | — |
| 28930727 | 10 | 28930737 | JPG | P | OK | likely_usable | 1114 | Yes | — |
| 28930727 | 11 | 28930738 | JPG | P | OK | needs_review | 2965 | Yes | 5 broken-word line breaks; review |
| 28930727 | 12 | 28930739 | JPG | P | OK | likely_usable | 1355 | Yes | — |
| 28930727 | 13 | 28930740 | JPG | P | OK | likely_usable | 181 | Yes | — |
| 28930727 | 14 | 28930741 | JPG | P | OK | likely_usable | 1556 | Yes | — |
| 28938318 | 1 | 28938319 | JPG | P | OK | likely_usable | 597 | Yes | — |
| 28938318 | 2 | 28938320 | JPG | P | OK | likely_usable | 606 | Yes | — |
| 28974949 | 1 | 28974950 | JPG | P | OK | likely_usable | 1056 | Yes | — |
| 28974949 | 2 | 28974951 | JPG | P | OK | likely_usable | 499 | Yes | — |
| 28974949 | 3 | 28974952 | JPG | P | OK | likely_usable | 1309 | Yes | — |
| 28974949 | 4 | 28974953 | JPG | P | OK | likely_usable | 766 | Yes | — |
| 28974949 | 5 | 28974954 | JPG | P | OK | likely_usable | 374 | Yes | — |
| 28974949 | 6 | 28974955 | JPG | P | OK | likely_usable | 879 | Yes | — |
| 28974949 | 7 | 28974956 | JPG | P | OK | likely_usable | 1660 | Yes | — |
| 28974949 | 8 | 28974957 | JPG | P | OK | likely_usable | 1631 | Yes | — |
| 28974949 | 9 | 28974958 | JPG | P | OK | likely_usable | 733 | Yes | — |
| 28974949 | 10 | 28974959 | JPG | P | OK | likely_usable | 1308 | Yes | — |
| 28974949 | 11 | 28974960 | JPG | P | OK | likely_usable | 1623 | Yes | — |
| 28974949 | 12 | 28974961 | JPG | P | OK | likely_usable | 626 | Yes | — |
| 28974949 | 13 | 28974962 | JPG | P | OK | likely_usable | 1141 | Yes | — |
| 28974949 | 14 | 28974963 | JPG | P | OK | likely_usable | 970 | Yes | — |
| 29000814 | 1 | 29000815 | JPG | P | OK | likely_usable | 986 | Yes | — |
| 29000814 | 2 | 29000816 | JPG | P | OK | likely_usable | 1540 | Yes | — |
| 29000814 | 3 | 29000817 | JPG | P | OK | likely_usable | 1490 | Yes | — |
| 29000814 | 4 | 29000818 | JPG | P | OK | likely_usable | 956 | Yes | — |
| 29000814 | 5 | 29000819 | JPG | P | OK | likely_usable | 1210 | Yes | — |
| 29000814 | 6 | 29000820 | JPG | P | OK | likely_usable | 1701 | Yes | — |
| 29000814 | 7 | 29000821 | JPG | P | OK | likely_usable | 542 | Yes | — |
| 29000814 | 8 | 29000822 | JPG | P | OK | likely_usable | 1172 | Yes | — |
| 29000814 | 9 | 29000823 | JPG | P | OK | likely_usable | 805 | Yes | — |
| 29000814 | 10 | 29000824 | JPG | P | OK | likely_usable | 1555 | Yes | — |
| 28938894 | 1 | 28938895 | JPG | M | N/A | Not scored | — | No | A |
| 302531385 | 1 | 302531386 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 2 | 302531387 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 3 | 302531388 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 4 | 302531389 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 5 | 302531390 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 6 | 302531391 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 7 | 302531392 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 8 | 302531393 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 9 | 302531394 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 10 | 302531395 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 11 | 302531396 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 12 | 302531397 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 13 | 302531398 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 14 | 302531399 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 15 | 302531400 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 16 | 302531401 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 17 | 302531402 | JP2 | M | N/A | Not scored | — | No | A |
| 302531385 | 18 | 302531403 | JP2 | M | N/A | Not scored | — | No | A |
| 28941920 | 1 | 28941921 | JPG | U | N/A | Not scored | — | No | B |
| 28941920 | 2 | 28941922 | JPG | U | N/A | Not scored | — | No | B |
| 28941920 | 3 | 28941923 | JPG | U | N/A | Not scored | — | No | B |
| 28941920 | 4 | 28941924 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 1 | 28989290 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 2 | 28989291 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 3 | 28989292 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 4 | 28989293 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 5 | 28989294 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 6 | 28989295 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 7 | 28989296 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 8 | 28989297 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 9 | 28989298 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 10 | 28989299 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 11 | 28989300 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 12 | 28989301 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 13 | 28989302 | JPG | U | N/A | Not scored | — | No | B |
| 28989289 | 14 | 28989303 | JPG | U | N/A | Not scored | — | No | B |

The review page is **28930727 / 28930738**, local case-PDF page **11**:
2,965 preserved characters (2,964 after `strip()`), five broken-word patterns
against threshold three. It has nonempty source-bound text, valid original-image
proof and normalized/raw agreement. It remains technically ingestible with an
explicit review flag; no correction or accuracy conclusion was made.

## Indexer readiness and minimal future changes

Reviewed `bluebook_index.prepare()`, `prepare_page()`, `index_pilot()`,
`bluebook_pilot.derived_pdf()` and `ingest.import_one()`; **did not invoke indexing
or preparation against real data**. The 45 pilot pages pass the corresponding
read-only checks: complete case sets, unchanged manifest/hash, no source issues,
unique case/object mappings, original JPG hashes/proofs, local PDF page matches,
one successful normalized record, correct filename/source/status, intact raw
sources, exact rebuilt extraction and text hash. The existing full index remains
`data/derived/nara-api/02fe3c70895bd4488f62d5e7fea68dad87df4c59ca9e7096f9e971a2022d7683.json`.
Historical ingestion of these 45 is documented in the
[pilot report](bluebook-ocr-retrieval-pilot-20261114.md); present database contents
were not checked here.

Specific blockers and minimal changes for **future**, separately scoped work:

1. **Inputs first:** the additional four cases have no metadata/OCR acquisitions;
   19 images are absent and 18 need proof. Locate any newer acquisition bundle,
   or separately authorize acquisition. The frozen sample/catalog alone cannot
   supply OCR text or URL/hash proof. Zero new pages are ready to add now.
2. **Scope/count guard:** `prepare()` requires exactly **45 pages / five cases**,
   preventing a nine-case index. Replace that fixed check with explicit approved
   selection/count validation and complete case coverage, **before** creating
   derived outputs (the current final count guard runs after page preparation).
   Missing/unavailable OCR needs an explicit reviewed hold/partial-case policy;
   never fabricate empty records or silently drop pages.
3. **Manifest/proof bridge:** existing index input requires hashed pilot-style
   case manifests, `source_verification`, `local_pdf_page_number`, original-image
   hashes and per-page normalized/raw/text hashes. Acquisition ledgers/receipts
   and normalized outputs alone are not that index. Add a minimal offline mapping
   bridge that consumes the existing receipts, retains candidate ordinals, defines
   derived PDF pages explicitly and records their provenance. Do not run the
   legacy pilot command to generate these: it assumes five cases and runs OCR.
4. **JPG/JP2 paths and fields:** existing pilot JPG normalized records are directly
   compatible. New JPG sources can be compatible after mapping/proof preparation,
   but acquired files live outside the indexer's default raw root. Keep originals
   in place and validate containment against explicit source roots. JP2 extraction
   already uses `original_image_*`; `prepare_page()` still requires
   `original_jpg_filename`, `original_jpg_sha256`, JPG-centric proof/schema and PDF
   metadata. Add format-neutral fields with pilot backward compatibility. Prove
   actual JP2-to-derived-PDF fidelity separately; this assessment has no acquired
   JP2 among the nine and performs no conversion. The excluded canary is not
   admitted implicitly.
5. **Preserve pilot identity:** keep collection `nara-597821-ocr-pilot`, existing
   `CASE/OBJECT.derived.pdf` document names, pilot source/extraction versions,
   manifests and artifacts unchanged. Create expansion inputs containing only
   newly eligible objects, with a disjointness check against the 45 pilot pairs;
   retain case completeness checks for each admitted new case. Existing ingest
   IDs use collection + filename; unchanged bytes/versions can skip, while changed
   provenance can cause replacement. Avoid version/schema churn for old entries.
   Also preserve collection metadata: `index_pilot()` currently passes fixed
   pilot metadata to an unconditional collection upsert. A future expansion must
   avoid resetting it. Use an explicitly verified Blue Book `DATABASE_URL` in
   any later ingestion rehearsal; this task neither connected nor wrote.

**Smallest next step:** reconcile where the purported newer nine-case acquisition
was saved. If the established data root is complete, obtain separate authorization
for the missing acquisitions/proofs, starting with the one-page JPG case
**28938894**. Then assess its saved response with these same tools and implement
only the manifest/count/source-format bridge needed for a small offline preflight.
Do not reingest the 45 existing pilot inputs to claim expansion.

## Artifacts, preservation and verification

The ignored audit directory is:
`data/derived/nara-api/assessments/nine-case-20261123T232921Z/`.
`assessment.json` records each original/raw/metadata/normalized/score path and
hash, image proof, ordinal, text length, classification, reasons and eligibility;
`acquisition-plan.json`, `before.json` and `after.json` preserve the input snapshot.
The local `assess-bluebook-nine.py` records the executed calls and assertions.
No raw OCR text or generated quality payloads are committed.

All **2,112 pre-existing evidence/sampling files** retained their SHA-256,
size and mtime, including canary history, pilot/quality outputs, original images,
raw API bytes/sidecars, reference text and assets. Only the 45 new immutable
quality artifacts and separate audit records were added. Approved case/object
CSV hashes remain:

- Cases: `091c847c875227ed94ebb2ed7654a3475076de082b73183ae7b23ca66dc50b75`
- Objects: `5aee391cb04af8da985ef8338bc5b7c23f14d4394ef6188fe0b7bad4350a7515`

Executed offline, with sockets disabled, `UAP_TEST_DB=0`, and Hugging Face /
Transformers offline:
`tests/test_nara_api.py tests/test_bluebook_acquire.py tests/test_bluebook_index.py`:
**103 passed, one database integration test skipped**. One existing Starlette/
httpx deprecation warning; no dependency changed. Unit index-adapter tests use
synthetic temporary inputs, not the real index/database. Assessment assertions
also verified exact preserved OCR strings, unchanged default thresholds,
normalized rebuild equality, agreement with the old pilot index and all protected
file hashes/mtimes. No transcription accuracy metric is claimed.

No NARA requests/downloads, Qwen/OCR inference, database writes, embeddings,
real-data indexing, service changes, retrieval/answering/configuration changes,
or acquisition-history modifications occurred.
