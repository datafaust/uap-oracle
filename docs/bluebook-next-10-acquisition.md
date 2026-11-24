# Next ten Blue Book cases — acquisition and OCR validation

Executed 2026-11-24 UTC on `feat/bluebook-50-progress-audit`.
**Acquisition complete: 10 cases / 35 objects; 34 nonempty OCR texts,
30 `likely_usable`, four `needs_review`, zero `likely_failure`, one null.**
All text remains **unverified**. **GO for bounded ingestion preparation of the
30 likely-usable pages; review the four flagged pages first and preserve the
null-page hold. No ingestion was performed.**

## Selection and request reconciliation

Reviewed `overview.md`, `AGENTS.md`, `PLANS.md`, the
[50-case audit](bluebook-50-progress-audit.md), its
[page inventory](bluebook-sampling/bluebook-50-progress.csv), approved manifests,
actual repaired catalog, images, receipts and acquisition checkpoints. The
read-only audit reconstructed the committed inventory successfully before traffic.
The exact recommended ten cases match the inventory's batch 1; CLI execution
uses approved-manifest order below. No discrepancy, selection change or new
sampling occurred.

| Case NAID | Expected objects | Object IDs inclusive | Usable / review / null |
| --- | ---: | --- | ---: |
| 28938022 | 4 | 28938023–28938026 | 1 / 2 / 1 |
| 28956536 | 3 | 28956537–28956539 | 3 / 0 / 0 |
| 28957037 | 3 | 28957038–28957040 | 3 / 0 / 0 |
| 28958774 | 4 | 28958775–28958778 | 4 / 0 / 0 |
| 28963873 | 4 | 28963874–28963877 | 4 / 0 / 0 |
| 28969693 | 3 | 28969694–28969696 | 1 / 2 / 0 |
| 28974395 | 4 | 28974396–28974399 | 4 / 0 / 0 |
| 28987854 | 3 | 28987855–28987857 | 3 / 0 / 0 |
| 28990390 | 3 | 28990391–28990393 | 3 / 0 / 0 |
| 28997751 | 4 | 28997752–28997755 | 4 / 0 / 0 |

The preflight reconciled **80 pending operations**: **0 new images + 35 proof
GETs + 10 metadata + 35 OCR = 80 logical requests**, at most **240 attempts**.
Existing checkpoints did not reduce this batch's estimate. Input SHA-256 values
remain:

- Cases: `091c847c875227ed94ebb2ed7654a3475076de082b73183ae7b23ca66dc50b75`
- Objects: `5aee391cb04af8da985ef8338bc5b7c23f14d4394ef6188fe0b7bad4350a7515`
- Repaired catalog: `d9f482c5b8570cc61fe73bfdf764be2722960d0532962d60a28e22d80d84205a`

## Acquisition and provenance

Exactly **80 HTTP attempts / 80 distinct approved URLs**, all **HTTP 200 on the
first attempt**; **zero retries, failed requests or integrity failures**. Minimum
request-start interval: **1.000047 seconds**.
The observer allowed only this batch's 35 catalog image URLs, ten exact metadata
requests and 35 exact object OCR requests, with a three-attempt-per-URL / 240-total
ceiling. Existing transport pacing, bounded retries, byte/time limits and
checkpointing were unchanged. No unrelated live NARA requests occurred.

| Acquired or validated item | Result |
| --- | ---: |
| Original JPGs already available / remotely byte-verified | 35 / 35 |
| New JPG / JP2 downloads | 0 / 0 |
| New metadata responses / raw acquisition receipts | 10 / 10 |
| New OCR responses / raw acquisition receipts | 35 / 35 |
| New image proof receipts | 35 |
| Completed / unavailable / pending / failed operations | 79 / 1 / 0 / 0 |
| Remaining requests in each of two offline repeat dry runs | 0 |

All image signatures, dimensions, full decoding and SHA-256 comparisons passed.
Proof receipts bind catalog URL, original filename, case/object identity, catalog
ordinal and unchanged local image bytes. Metadata agrees on all 35 object IDs,
filenames and ordering. Exact-request API receipts and response hashes passed;
OCR case/object identity and original decoded text were checked for every page.
Raw responses remain unchanged, with source text preserved character for character.

**All 35 API image URLs differ from the repaired catalog URLs.** This is the
previously documented API/catalog path variation: for example, object 28938023
has catalog path `medialive/22/9380/28938022/content/.../images/0755.jpg` and API
path `medialz/partners/dc-metro/rg-341/597821/.../0755.jpg`. Both are retained
in the inventory. Remote byte proofs establish the **catalog URL** association;
API URL byte equivalence was not requested or asserted. No collection/case URL
was substituted for a direct document URL. Ordinals below are 1-based catalog
array positions, not verified viewer order, narrative order or PDF page numbers.

## Page-level OCR and preparation inventory

All rows have complete image/metadata/raw-OCR provenance. The existing
`uap nara extract` and `uap nara score` command handlers ran offline with
**unchanged default thresholds**, without Qwen, fallback OCR or correction.
Saved both original unenriched and metadata-enriched extraction artifacts;
scored only the 34 successful text extractions. Null is not a low-quality score.
Total preserved text: **30,094 characters**
(including whitespace); the scorer counts stripped characters separately.

| Case | Catalog page | Object | Original JPG | Characters | Score / availability | Diagnostic reason |
| --- | ---: | --- | --- | ---: | --- | --- |
| 28938022 | 1 | 28938023 | 0755.jpg | 462 | `needs_review` | repeated_artifacts |
| 28938022 | 2 | 28938024 | 0756.jpg | 85 | `likely_usable` | — |
| 28938022 | 3 | 28938025 | 0757.jpg | 3 | `needs_review` | short_text |
| 28938022 | 4 | 28938026 | 0758.jpg | — | `unavailable` | null OCR; skip |
| 28956536 | 1 | 28956537 | 1150.jpg | 741 | `likely_usable` | — |
| 28956536 | 2 | 28956538 | 1151.jpg | 1417 | `likely_usable` | — |
| 28956536 | 3 | 28956539 | 1152.jpg | 220 | `likely_usable` | — |
| 28957037 | 1 | 28957038 | 0168.jpg | 572 | `likely_usable` | — |
| 28957037 | 2 | 28957039 | 0169.jpg | 964 | `likely_usable` | — |
| 28957037 | 3 | 28957040 | 0170.jpg | 1397 | `likely_usable` | — |
| 28958774 | 1 | 28958775 | 00359.jpg | 812 | `likely_usable` | — |
| 28958774 | 2 | 28958776 | 00360.jpg | 1131 | `likely_usable` | — |
| 28958774 | 3 | 28958777 | 00361.jpg | 2195 | `likely_usable` | — |
| 28958774 | 4 | 28958778 | 00362.jpg | 678 | `likely_usable` | — |
| 28963873 | 1 | 28963874 | 0325.jpg | 724 | `likely_usable` | — |
| 28963873 | 2 | 28963875 | 0326.jpg | 450 | `likely_usable` | — |
| 28963873 | 3 | 28963876 | 0327.jpg | 495 | `likely_usable` | — |
| 28963873 | 4 | 28963877 | 0328.jpg | 240 | `likely_usable` | — |
| 28969693 | 1 | 28969694 | 1058.jpg | 790 | `likely_usable` | — |
| 28969693 | 2 | 28969695 | 1059.jpg | 1795 | `needs_review` | broken_words |
| 28969693 | 3 | 28969696 | 1060.jpg | 1547 | `needs_review` | broken_words |
| 28974395 | 1 | 28974396 | 0882.jpg | 746 | `likely_usable` | — |
| 28974395 | 2 | 28974397 | 0883.jpg | 974 | `likely_usable` | — |
| 28974395 | 3 | 28974398 | 0884.jpg | 1051 | `likely_usable` | — |
| 28974395 | 4 | 28974399 | 0885.jpg | 1291 | `likely_usable` | — |
| 28987854 | 1 | 28987855 | 0009.jpg | 893 | `likely_usable` | — |
| 28987854 | 2 | 28987856 | 0010.jpg | 795 | `likely_usable` | — |
| 28987854 | 3 | 28987857 | 0011.jpg | 533 | `likely_usable` | — |
| 28990390 | 1 | 28990391 | 0145.jpg | 1161 | `likely_usable` | — |
| 28990390 | 2 | 28990392 | 0146.jpg | 1239 | `likely_usable` | — |
| 28990390 | 3 | 28990393 | 0147.jpg | 515 | `likely_usable` | — |
| 28997751 | 1 | 28997752 | 1307.jpg | 994 | `likely_usable` | — |
| 28997751 | 2 | 28997753 | 1308.jpg | 1064 | `likely_usable` | — |
| 28997751 | 3 | 28997754 | 1309.jpg | 1242 | `likely_usable` | — |
| 28997751 | 4 | 28997755 | 1310.jpg | 878 | `likely_usable` | — |

**Mechanical preparation candidates: 34; skipped null pages: 1; provenance-blocked
pages: 0; already indexed within this batch: 0.** Diagnostic labels do not confer
human text validation. Recommend preparing the **30 likely-usable pages** first;
**hold four `needs_review` pages for source review**. This is a preparation
recommendation, with no scoring-threshold or adapter-policy change. No new page
is indexed or ready to serve yet: a future authorized preparation must validate
derived PDFs, source mappings and ingestion manifests against the unchanged
63-page baseline.

Object **28938026**, catalog page 4, has a successfully acquired null response:
retain it as unavailable, without automatic refetch. Case 28938022 is complete
for acquisition but only **3/4 text-bearing**; the other nine cases have nonempty
OCR on every approved object.

Visual spot comparison covered original JPGs **28956537** and **28938025**.
28956537's form has OCR errors in date/location/conclusion fields and reading
order despite `likely_usable`; that label is not an accuracy claim. 28938025 is
a heavily degraded page whose OCR is only a newline and two digits (three
characters); it is particularly unsuitable for useful retrieval without review.
No transcription was corrected and no human-verification attestation was added.
These two checks are not a full 35-page transcription review or OCR accuracy metric.

## Preservation and focused verification

**All 2,381 pre-existing protected files retained identical SHA-256, size and
mtime**, checked after acquisition and again after extraction/scoring. Coverage
includes raw/derived evidence, original assets, reference/manual transcriptions,
existing acquisition artifacts and approved sampling files. Acquisition added
126 operational files (90 raw API/receipt files, 35 image receipts, one new
ledger); extraction/scoring and local audit files are additional ignored outputs.
Earlier evidence, manifests and historical ledgers were not overwritten. Two
pre-existing untracked files under `scripts/` were untouched and excluded.

The existing read-only port-5434 audit passed before acquisition. A final explicit
`default_transaction_read_only=on` connection confirmed identical fingerprints
for all nine Blue Book tables: 1 collection, 63 documents/pages/assets,
86 chunks/parent vectors, 1,335 sentence vectors, four processing runs and zero
processing events. No application database write path, embeddings, indexing,
migrations, retrieval/Qwen/scorer changes, service restart, Docker change or
deployment occurred.

Focused tests, Python sockets disabled, `UAP_TEST_DB=0`, bytecode/cache writes
disabled: **102 passed** (`tests/test_bluebook_acquire.py`,
`tests/test_nara_api.py`). Offline validation checked raw/extraction/text/score
hash links and default thresholds. **Two complete CLI dry runs with Python
networking disabled scheduled zero requests**, revalidating completed and null
operations from receipts. The historical 50-case progress CSV remains unchanged;
it is now a pre-acquisition snapshot, so its equality-check audit should be
reconciled separately before reuse as a current inventory.

## Local evidence and reproduction

Raw API responses and receipts: `data/raw/nara/api/`. Originals remain at
`data/raw/nara/597821/samples/<CASE>/page-<ORDINAL>.jpg`; new proof receipts are
`data/acquisition/bluebook-50/images/<CASE>/<OBJECT>.acquisition.json`.
Normalized extractions/scores: `data/derived/nara-api/` and its `quality/` folder.
Batch ledger: `data/acquisition/bluebook-50/batches/27ff2f493b7f952de8b647b7139299dba37090ec2cb4d80fbd7220b91665ce5d.json`.

The Git-ignored audit directory
`data/acquisition/bluebook-50/audits/next10-20261124/` retains `acquire.py`,
`validate.py`, pre/post plans, file snapshots, request events/counts,
`database-preservation.json`, two dry-run outputs and **`inventory.json`**.
That inventory supplies per-page original/catalog/API URLs, asset/receipt/raw/
normalized/score paths and hashes, exact text hash, classification and preparation
status. Inventory SHA-256:
`e692eb8c9de567c1f39c995abef496f2def73f53274ec837644856f68de8bfb1`.
Raw artifacts remain Git-ignored; this documentation does not bundle them.

Repeat the existing read-only planner from the repository root:

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m uap_oracle.bluebook_acquire \
  --data-root data --verify-existing --cases \
  28956536 28957037 28969693 28987854 28990390 \
  28938022 28958774 28963873 28974395 28997751
```

For individual extraction/score reproduction using inventory paths:

```bash
.venv/bin/uap nara extract --data-root data --input OCR_RESPONSE --records METADATA_RESPONSE
.venv/bin/uap nara score --data-root data --input NORMALIZED_EXTRACTION
```

Do not score the null extraction. Do not rerun live acquisition merely to verify
completion. Next action: prepare a bounded, reviewed ingestion manifest for the
30 likely-usable pages, explicitly carrying the four review holds and one null
hold; validate derived-PDF fidelity and idempotency before any separately
authorized ingestion. **No-go for ingesting all 35 pages as usable text.**
