# Nine-case Blue Book OCR assessment

**Updated after authorized OCR-only acquisition on 2026-11-24 UTC
(2026-11-23 local). All 37 outstanding response statuses are resolved:**
**37 HTTP-200 responses acquired, 18 nonempty texts, 19 null texts, zero failed
or pending OCR requests.** New text totals **29,727 preserved characters**;
quality is **12 `likely_usable`, six `needs_review`, zero `likely_failure`**.

Across the full nine-case / 82-object set, there are now **63 nonempty OCR
records** (56 `likely_usable`, seven `needs_review`) and **19 null-text records**.
All are `unverified`. **Zero new pages outside the existing 45-page pilot satisfy
full ingestion requirements yet:** 18 new texts have valid API request/response
provenance but still lack API metadata enrichment and verified image mappings.
No ingestion, database connection, embeddings or reindexing occurred.

## Scope and reconciliation

Used `feat/bluebook-50-case-sampling` in `/tmp/uap-oracle-bluebook-50`, starting
at `4e4651e`. The nine cases are the recommended first ten minus canary
**302537019**. The initial assessment at `4e4651e` found **45 pilot responses
present and 37 unacquired**; it did not substantiate nine complete acquisitions.
Those historical findings/artifacts remain preserved.

Before live execution, revalidated the approved case/object CSVs against the
saved repaired catalog and compared the exact missing case/object pairs with
that initial assessment. There were **no discrepancies** and **no newly cached
responses to skip** among the 37. All 45 valid pilot responses were excluded
from traffic, as were both excluded-canary objects. Exact authorized pairs are
listed individually in the page table and the local `authorized-pairs.json`.

| Case NAID | Previously pending objects | Object IDs requested | New nonempty / null | New usable / review / failure | OCR coverage now |
| --- | ---: | --- | --- | --- | --- |
| 28938894 | 1 | 28938895 | 1 / 0 | 1 / 0 / 0 | Complete nonempty text, 1/1 |
| 28941920 | 4 | 28941921–28941924 | 4 / 0 | 4 / 0 / 0 | Complete nonempty text, 4/4 |
| 28989289 | 14 | 28989290–28989303 | 13 / 1 | 7 / 6 / 0 | Partial text, 13/14 |
| 302531385 | 18 | 302531386–302531403 | 0 / 18 | Not scored | Unavailable text in all 18 saved responses |

The five pilot cases **28929106, 28930727, 28938318, 28974949, 29000814** remain
complete with 45 nonempty OCR responses. Thus **seven cases have complete
nonempty OCR, one partial, one wholly unavailable in the saved responses**.
This describes OCR coverage, not full source-acquisition or ingestion readiness.

## Execution, requests and checkpointing

The existing orchestrator previously scheduled missing metadata and images along
with OCR, so it could not meet the narrower authorization unchanged. Added only
**`--ocr-only`**: queue object OCR operations, retain existing `nara_api.fetch()`,
transport bounds, pacer, retries, immutable response/receipt publication, cache
validation, shared failure markers and checkpoint machinery. OCR-only ledgers
have a distinct hashed `request_scope` identity so previous full-acquisition
checkpoints remain untouched. `--verify-existing` with `--ocr-only` is rejected.
Default full-acquisition behavior and ledger identities remain compatible.

Executed the existing CLI `main()` in **four sequential, single-case batches**,
ordered 28938894 → 28941920 → 28989289 → 302531385. Equivalent command per case:

```bash
cd /tmp/uap-oracle-bluebook-50
export PYTHONPATH="$PWD/src"
/home/fausto/apps/uap-oracle/.venv/bin/python -m uap_oracle.bluebook_acquire \
  --data-root /home/fausto/apps/uap-oracle/data \
  --cases CASE --ocr-only --execute
```

A local observer allowed only the exact 37
`https://catalog.archives.gov/api/v2/extractedText/CASE?objectId=OBJECT` URLs,
recorded starts/statuses without headers/credentials, and enforced the **111
maximum attempts / three per object** ceiling. Existing API bounds stayed at
**30 seconds, 16 MiB and at most three attempts**, with normal retry/Retry-After
handling. Minimum observed request-start interval was **1.000004 seconds**;
inter-case pacing was also maintained.

Actual traffic: **37 GETs, 37 logical requests, zero retries, 37 HTTP 200s,
zero request/schema/identity failures**. Request starts ran
**2026-11-24 00:27:05.755–00:27:44.711 UTC**. There were **zero metadata requests,
image downloads or image-proof requests**. No API requests were made for pilots
or the excluded canary. No failure gate needed retry or bypass.

Each newly saved raw response/receipt pair was revalidated for live HTTP-200
provenance, exact endpoint/parameters, requested case/object identity, artifact
path, retrieval timestamp and SHA-256. NARA supplied null `extractedText` for
**28989289 / 28989299** and all **18** objects of **302531385**. Those are
`unavailable / missing_text`, not pending requests or HTTP failures. No permanent
NARA-wide absence is inferred. All other 18 contain non-whitespace strings.

The four new per-case OCR-only ledgers record **18 completed / 19 unavailable**
operations; the combined offline OCR plan records **63 completed / 19
unavailable / zero failed / zero pending**. These scoped states do not imply
images or metadata are complete. A separate full offline plan still shows
**113 completed / 19 unavailable / 41 pending** operations (19 missing images,
18 image proofs, four metadata responses). No full-acquisition ledger was changed.

Actual CLI resume was exercised for all four cases with network transport
replaced by a fail-fast offline guard: **zero requests, identical operation
states, no duplicate artifacts**. Only the four new ledger mtimes refreshed;
ledger bytes/hashes and all raw/extraction/quality evidence remained identical.

## Extraction and unchanged scoring

Used existing **`nara_api.run()`**, the same handler as `uap nara extract` and
`uap nara score`, with network disabled after acquisition. Saved **37 normalized
records** under `data/derived/nara-api/<hash>.json` and **18 quality artifacts**
under `data/derived/nara-api/quality/<hash>.json`. Original raw bytes and adjacent
`.acquisition.json` receipts remain under `data/raw/nara/api/extracted-text/`.
No valid pre-existing response, extraction or score was overwritten.

The four new cases still have **no saved API metadata response**. Because metadata
requests were explicitly out of scope, extraction used the existing optional
`--records` behavior, with no metadata argument:

```bash
uap nara extract --data-root /home/fausto/apps/uap-oracle/data --input OCR_RESPONSE
# Only for the 18 successful nonempty extractions:
uap nara score --data-root /home/fausto/apps/uap-oracle/data --input EXTRACTION_OUTPUT
```

The existing adapter validated returned case/object IDs against acquisition
receipts and preserved exact OCR strings. It did **not fabricate metadata**:
new records have one raw source reference and unenriched title/filename/URL
fields. Their JPG/JP2 formats in this report come from the approved object
manifest, not guessed extraction fields. This is valid identity-bound extraction,
but not the enriched two-source record required by the existing indexer.
The pilot's enriched records and text/hash identities remain unchanged.

All new records retain **`nara_extracted_ocr` / `unverified`**, including null-text
records and texts classified `likely_usable`. Null text was normalized with
`missing_text` but **not scored**. Scoring did not correct or normalize away
transcription errors. Defaults remain `min_characters=80`, `symbol_ratio=0.20`,
`suspicious_count=3`, `broken_words=3`, `repeated_artifacts=3`.
Scores are quality indicators, not transcription accuracy measurements.

| Disposition | Previous pilot | Newly acquired | Nine-case total |
| --- | ---: | ---: | ---: |
| Nonempty, `likely_usable` | 44 | 12 | 56 |
| Nonempty, `needs_review` | 1 | 6 | 7 |
| Nonempty, `likely_failure` | 0 | 0 | 0 |
| Acquired null text, normalized `missing_text`, not scored | 0 | 19 | 19 |
| Failed requests/validation | 0 | 0 | 0 |
| Still pending OCR | 0 | 0 | 0 |
| Full existing file-level ingestion preconditions pass | 45 | 0 | 45 |

Total preserved nonempty text is **76,642 characters** (including leading/trailing
whitespace): 46,915 pilot + 29,727 new. Of the 18 new texts, **17** have local
images awaiting URL/hash proof and **one** lacks its image. All 18 also lack API
metadata enrichment. These are ingestion blockers independent of heuristic labels.
The 19 null records have no usable text to ingest.

## Full page-level coverage and readiness

“Page” is the candidate catalog-array ordinal. For pilots it matches the saved,
verified local case-PDF mapping; no viewer/narrative/printed order is inferred.
**Eligible** means existing file-level indexer preconditions pass, not verified
transcription accuracy. All “Yes” pages belong to the existing pilot input;
current PostgreSQL contents were not queried.

Legend: **P** = image decodes/hash and cached source proof pass; **U** = local
image hash/decoding valid but URL/hash proof pending; **M** = image absent.
**OK-E** = successful metadata-enriched pilot extraction; **OK-I** = successful
identity-bound extraction without metadata; **NULL-I** = identity-bound null-text
response, normalized `missing_text`. All text verification is **unverified**.
Characters count the preserved string; **—** means null, not a scored empty string.
**A** = image + metadata/mapping missing; **B** = image proof + metadata/mapping
missing; **C** = null OCR plus A; **D** = null OCR plus B.

| Case NAID | Page | Object ID | Format | Image/proof | OCR/extract | Quality | Characters | Eligible | Review/blocker |
| --- | ---: | --- | --- | --- | --- | --- | ---: | --- | --- |
| 28929106 | 1 | 28929107 | JPG | P | OK-E | likely_usable | 641 | Yes | — |
| 28929106 | 2 | 28929108 | JPG | P | OK-E | likely_usable | 694 | Yes | — |
| 28929106 | 3 | 28929109 | JPG | P | OK-E | likely_usable | 711 | Yes | — |
| 28929106 | 4 | 28929110 | JPG | P | OK-E | likely_usable | 718 | Yes | — |
| 28929106 | 5 | 28929111 | JPG | P | OK-E | likely_usable | 1545 | Yes | — |
| 28930727 | 1 | 28930728 | JPG | P | OK-E | likely_usable | 443 | Yes | — |
| 28930727 | 2 | 28930729 | JPG | P | OK-E | likely_usable | 415 | Yes | — |
| 28930727 | 3 | 28930730 | JPG | P | OK-E | likely_usable | 1638 | Yes | — |
| 28930727 | 4 | 28930731 | JPG | P | OK-E | likely_usable | 1067 | Yes | — |
| 28930727 | 5 | 28930732 | JPG | P | OK-E | likely_usable | 550 | Yes | — |
| 28930727 | 6 | 28930733 | JPG | P | OK-E | likely_usable | 192 | Yes | — |
| 28930727 | 7 | 28930734 | JPG | P | OK-E | likely_usable | 1595 | Yes | — |
| 28930727 | 8 | 28930735 | JPG | P | OK-E | likely_usable | 1255 | Yes | — |
| 28930727 | 9 | 28930736 | JPG | P | OK-E | likely_usable | 545 | Yes | — |
| 28930727 | 10 | 28930737 | JPG | P | OK-E | likely_usable | 1114 | Yes | — |
| 28930727 | 11 | 28930738 | JPG | P | OK-E | needs_review | 2965 | Yes | broken_words=5 |
| 28930727 | 12 | 28930739 | JPG | P | OK-E | likely_usable | 1355 | Yes | — |
| 28930727 | 13 | 28930740 | JPG | P | OK-E | likely_usable | 181 | Yes | — |
| 28930727 | 14 | 28930741 | JPG | P | OK-E | likely_usable | 1556 | Yes | — |
| 28938318 | 1 | 28938319 | JPG | P | OK-E | likely_usable | 597 | Yes | — |
| 28938318 | 2 | 28938320 | JPG | P | OK-E | likely_usable | 606 | Yes | — |
| 28974949 | 1 | 28974950 | JPG | P | OK-E | likely_usable | 1056 | Yes | — |
| 28974949 | 2 | 28974951 | JPG | P | OK-E | likely_usable | 499 | Yes | — |
| 28974949 | 3 | 28974952 | JPG | P | OK-E | likely_usable | 1309 | Yes | — |
| 28974949 | 4 | 28974953 | JPG | P | OK-E | likely_usable | 766 | Yes | — |
| 28974949 | 5 | 28974954 | JPG | P | OK-E | likely_usable | 374 | Yes | — |
| 28974949 | 6 | 28974955 | JPG | P | OK-E | likely_usable | 879 | Yes | — |
| 28974949 | 7 | 28974956 | JPG | P | OK-E | likely_usable | 1660 | Yes | — |
| 28974949 | 8 | 28974957 | JPG | P | OK-E | likely_usable | 1631 | Yes | — |
| 28974949 | 9 | 28974958 | JPG | P | OK-E | likely_usable | 733 | Yes | — |
| 28974949 | 10 | 28974959 | JPG | P | OK-E | likely_usable | 1308 | Yes | — |
| 28974949 | 11 | 28974960 | JPG | P | OK-E | likely_usable | 1623 | Yes | — |
| 28974949 | 12 | 28974961 | JPG | P | OK-E | likely_usable | 626 | Yes | — |
| 28974949 | 13 | 28974962 | JPG | P | OK-E | likely_usable | 1141 | Yes | — |
| 28974949 | 14 | 28974963 | JPG | P | OK-E | likely_usable | 970 | Yes | — |
| 29000814 | 1 | 29000815 | JPG | P | OK-E | likely_usable | 986 | Yes | — |
| 29000814 | 2 | 29000816 | JPG | P | OK-E | likely_usable | 1540 | Yes | — |
| 29000814 | 3 | 29000817 | JPG | P | OK-E | likely_usable | 1490 | Yes | — |
| 29000814 | 4 | 29000818 | JPG | P | OK-E | likely_usable | 956 | Yes | — |
| 29000814 | 5 | 29000819 | JPG | P | OK-E | likely_usable | 1210 | Yes | — |
| 29000814 | 6 | 29000820 | JPG | P | OK-E | likely_usable | 1701 | Yes | — |
| 29000814 | 7 | 29000821 | JPG | P | OK-E | likely_usable | 542 | Yes | — |
| 29000814 | 8 | 29000822 | JPG | P | OK-E | likely_usable | 1172 | Yes | — |
| 29000814 | 9 | 29000823 | JPG | P | OK-E | likely_usable | 805 | Yes | — |
| 29000814 | 10 | 29000824 | JPG | P | OK-E | likely_usable | 1555 | Yes | — |
| 28938894 | 1 | 28938895 | JPG | M | OK-I | likely_usable | 920 | No | A |
| 302531385 | 1 | 302531386 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 2 | 302531387 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 3 | 302531388 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 4 | 302531389 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 5 | 302531390 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 6 | 302531391 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 7 | 302531392 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 8 | 302531393 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 9 | 302531394 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 10 | 302531395 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 11 | 302531396 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 12 | 302531397 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 13 | 302531398 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 14 | 302531399 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 15 | 302531400 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 16 | 302531401 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 17 | 302531402 | JP2 | M | NULL-I | Not scored | — | No | C |
| 302531385 | 18 | 302531403 | JP2 | M | NULL-I | Not scored | — | No | C |
| 28941920 | 1 | 28941921 | JPG | U | OK-I | likely_usable | 773 | No | B |
| 28941920 | 2 | 28941922 | JPG | U | OK-I | likely_usable | 2393 | No | B |
| 28941920 | 3 | 28941923 | JPG | U | OK-I | likely_usable | 1605 | No | B |
| 28941920 | 4 | 28941924 | JPG | U | OK-I | likely_usable | 970 | No | B |
| 28989289 | 1 | 28989290 | JPG | U | OK-I | likely_usable | 1032 | No | B |
| 28989289 | 2 | 28989291 | JPG | U | OK-I | likely_usable | 290 | No | B |
| 28989289 | 3 | 28989292 | JPG | U | OK-I | likely_usable | 401 | No | B |
| 28989289 | 4 | 28989293 | JPG | U | OK-I | likely_usable | 413 | No | B |
| 28989289 | 5 | 28989294 | JPG | U | OK-I | needs_review | 1440 | No | B; broken_words=4 |
| 28989289 | 6 | 28989295 | JPG | U | OK-I | needs_review | 7873 | No | B; broken_words=28 |
| 28989289 | 7 | 28989296 | JPG | U | OK-I | needs_review | 4974 | No | B; broken_words=17 |
| 28989289 | 8 | 28989297 | JPG | U | OK-I | needs_review | 3126 | No | B; broken_words=18 |
| 28989289 | 9 | 28989298 | JPG | U | OK-I | needs_review | 67 | No | B; short_text |
| 28989289 | 10 | 28989299 | JPG | U | NULL-I | Not scored | — | No | D |
| 28989289 | 11 | 28989300 | JPG | U | OK-I | needs_review | 1236 | No | B; broken_words=3 |
| 28989289 | 12 | 28989301 | JPG | U | OK-I | likely_usable | 262 | No | B |
| 28989289 | 13 | 28989302 | JPG | U | OK-I | likely_usable | 299 | No | B |
| 28989289 | 14 | 28989303 | JPG | U | OK-I | likely_usable | 1653 | No | B |

The six new review pages are **28989294, 28989295, 28989296, 28989297,
28989298, 28989300** in case **28989289**. Five trigger `broken_words` (4, 28,
17, 18 and 3 patterns respectively); object **28989298** triggers `short_text`
(66 stripped characters). The pilot review page remains **28930727 / 28930738**,
with five broken-word patterns. None is excluded solely by its quality label.
New-page exclusions instead follow the image/metadata/provenance blockers above.
No human transcription review or accuracy attestation was performed.

## Remaining ingestion blockers and smallest next step

Reviewed `bluebook_index.prepare()`, `prepare_page()`, `index_pilot()`,
`bluebook_pilot.derived_pdf()` and `ingest.import_one()`; did not prepare/index real
data or change ingestion code. The 45 pilot pages continue to pass prior read-only
manifest, image proof, normalized/raw/text hash and mapping checks. Historical
pilot ingestion is documented in the
[pilot report](bluebook-ocr-retrieval-pilot-20261114.md), not newly database-audited.

1. **Complete source associations:** 19 images are still absent, 18 existing
   images still lack remote URL/hash proof, and four case API metadata responses
   remain unacquired. Request-bound OCR provenance does not prove image
   correspondence. Later metadata enrichment must produce new immutable
   extractions using the saved responses, retaining these first identity-only
   artifacts; do not rewrite or fabricate metadata fields.
2. **Prepare expansion mappings/index:** the indexer expects hashed pilot-style
   manifests, source proofs, explicit derived PDF page mappings, original-image,
   normalized/raw/text hashes and metadata-enriched records. Acquisition ledgers
   are not those manifests. Build the minimal offline bridge with explicit source
   roots (new images live outside default `raw/nara/597821`), and retain catalog
   ordinals separately from derived/printed/viewer pages. Do not invoke legacy
   `bluebook_pilot.run()` to build them: it would run OCR.
3. **Replace the fixed 45-page/five-case guard with an explicit approved expansion
   selection/count**, validating it and all prerequisites before derived outputs.
   Current `prepare()` makes page outputs before its final fixed-count check.
   Null OCR requires a reviewed hold/partial-case policy: case **302531385** has
   no text, and **28989289** lacks text for object **28989299**. Do not fabricate
   empty passages or silently omit objects.
4. **Keep format compatibility honest:** existing pilot JPG records fit the
   current index schema. New JPG records need enrichment/proofs/mapping first.
   JP2 extraction is format-neutral when enriched, but the indexer still requires
   JPG-specific fields and labels. A later JP2 change needs backward-compatible
   fields and a real JP2-derived-PDF fidelity check. This run found **no usable
   JP2 OCR among these nine**, so JP2 support need not gate a first new JPG slice.
5. **Preserve pilot identities and history:** retain collection
   `nara-597821-ocr-pilot`, `CASE/OBJECT.derived.pdf` document names, existing pilot
   artifacts/extraction versions and collection metadata. A new expansion input
   should be disjoint from the 45 pilot pairs, while checking completeness for
   each admitted new case. Existing IDs use collection + filename; unchanged
   hashes/versions can skip, while changed provenance can replace records.
   Avoid pilot version/schema churn or unconditional collection-metadata resets
   in the future expansion path. Verify the Blue Book `DATABASE_URL` separately
   before any later authorized ingestion rehearsal.

**Smallest next step:** separately authorize missing source image **28938895**
and case metadata for the one-page JPG case **28938894**. It already has a valid,
920-character `likely_usable` transcription. Then enrich the saved OCR, build its
source-bound mapping/index offline, and adapt only the count/selection/mapping
requirements needed for a one-new-page ingestion rehearsal. This task grants no
image, metadata or ingestion authorization beyond the completed OCR requests.

## Artifacts, preservation and tests

Latest ignored audit directory (absolute):
`/home/fausto/apps/uap-oracle/data/acquisition/bluebook-50/audits/ocr37-20261124T002657Z/`.
It preserves `authorized-pairs.json`, input/code hashes, pre/post file snapshots,
request events/counts, four per-case execution/resume results, normalized/quality
paths and hashes in `new-extractions.json`, and full 82-page
`combined-assessment.json`. `post-ocr-plan.json` and `post-full-plan.json` distinguish
OCR completion from outstanding source work. The local
`acquire-bluebook-ocr37.py` records the exact executed CLI calls, allowlist and
validation assertions. Original assessment artifacts remain under
`data/derived/nara-api/assessments/nine-case-20261123T232921Z/`.

**All 2,163 pre-existing evidence/sampling files retained identical SHA-256,
size and mtime**, including pilot images/raw OCR/metadata/normalized scores,
canary data/history, prior audits and approved selection. Added **133 operational
files**: 37 raw responses + 37 acquisition receipts + 37 normalized records +
18 scores + four new OCR-only ledgers. Audit files are additional local records.
No old full-acquisition ledger was overwritten. Raw payloads/generated evidence
remain Git-ignored; no transcription content is included in this report.

Approved CSV hashes remain:

- Cases: `091c847c875227ed94ebb2ed7654a3475076de082b73183ae7b23ca66dc50b75`
- Objects: `5aee391cb04af8da985ef8338bc5b7c23f14d4394ef6188fe0b7bad4350a7515`

**Before live requests**, ran existing acquisition/API/index-adapter tests plus
new OCR-only tests with sockets disabled, `UAP_TEST_DB=0`, Hugging Face and
Transformers offline: **107 passed, one database integration test skipped**.
Covered no metadata/image traffic even with missing sources; scope-separated
ledgers; cache/null-text reuse; failure review gating/retry; CLI planning/execution
and conflicting flags. One existing Starlette/httpx deprecation warning; no
new dependency. Synthetic index-adapter tests write temporary fixtures only.
Post-acquisition assertions validated every raw/receipt pair and normalized text,
unchanged thresholds, ledger/cache agreement, exact allowed traffic, immutable
evidence and zero-request/no-duplicate offline resumes. Scoring/model/ingestion
code and persistent services were unchanged.
