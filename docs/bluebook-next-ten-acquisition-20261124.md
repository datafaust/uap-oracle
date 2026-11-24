# Blue Book next ten — acquisition and scoring (2026-11-24)

Completed the latest inventory refresh's selected **10 cases / 48 catalog objects** on `main`. **36 additional pages are eligible for bounded ingestion preparation**, nine remain held for source review, one has unavailable OCR, and two were already indexed. No provenance-blocked pages. All OCR remains **unverified**; no ingestion occurred.

## Scope and acquisition

Started from clean `main` at `227c568a8d01673be111d8ecde336d85b065a375`, matching fetched `origin/main`. Read `overview.md`, agent guidance, existing acquisition reports, and `/tmp/uap-bluebook-inventory-refresh-20261124/{report.md,inventory.csv,cases.csv,audit.json}`. A fresh offline inventory/SQL reconciliation matched that refresh, including all nine database fingerprints: **93 pages, 118 parent vectors, 1,728 sentence vectors**. No unexpected baseline or selection discrepancy.

**90 logical requests / 90 HTTP attempts**, all HTTP 200 on the first attempt: **41 existing-image proof GETs + eight metadata responses + 41 OCR responses**. Zero request failures, retries, new image files or integrity failures. The other seven objects already had complete evidence, including one cached null response; completed work was skipped. The exact pending-URL allowlist prohibited unrelated traffic, capped attempts at 270 and three per URL, and retained existing pacing, transport limits, retries and checkpoints.

Minimum request-start interval: **1.000031 seconds**. All 48 JPGs now have hash-bound catalog-URL proofs, valid signatures/dimensions and full decode checks. All ten metadata records agree with approved case/object identities, filenames and catalog order. Raw OCR and metadata receipts validate exact endpoint/parameters, case/object identity and hashes. Source text matches decoded NARA `extractedText` character for character.

**48/48 API image URLs differ from catalog image URLs**. Both are retained; proof GETs bind catalog URL bytes only. API URL byte equivalence remains untested. No direct PDF URL was invented; catalog ordinals are neither printed page numbers nor a viewer/narrative-order attestation.

## Page-level readiness

Unchanged existing extract/score handlers and default thresholds: **38 likely_usable, 9 needs_review, 0 likely_failure, 1 null/unavailable**. The 41 newly acquired OCR responses all contain text: 36 likely usable and five needing review. Null is acquired evidence, not a failed request or quality score. There were no empty-string OCR responses. Scores are diagnostics, not transcription accuracy or automatic ingestion approval. Original enriched/unenriched extraction, raw text and hash-linked scores are preserved separately.

All rows have complete image/metadata/OCR-response provenance. `eligible` means preparation may begin; `held` requires source review; `unavailable` requires a separately authorized text strategy. Existing indexed pages are excluded from additional candidates.

| Case | Catalog page | Object | Characters | Score / availability | Preparation |
| --- | ---: | --- | ---: | --- | --- |
| 28969693 | 1 | 28969694 | 790 | likely_usable | already indexed |
| 28969693 | 2 | 28969695 | 1795 | needs_review (broken_words) | held |
| 28969693 | 3 | 28969696 | 1547 | needs_review (broken_words) | held |
| 28938022 | 1 | 28938023 | 462 | needs_review (repeated_artifacts) | held |
| 28938022 | 2 | 28938024 | 85 | likely_usable | already indexed |
| 28938022 | 3 | 28938025 | 3 | needs_review (short_text) | held |
| 28938022 | 4 | 28938026 | — | unavailable (null) | unavailable |
| 28930261 | 1 | 28930262 | 753 | likely_usable | eligible |
| 28930261 | 2 | 28930263 | 1155 | likely_usable | eligible |
| 28930261 | 3 | 28930264 | 805 | likely_usable | eligible |
| 28930261 | 4 | 28930265 | 1924 | likely_usable | eligible |
| 28930261 | 5 | 28930266 | 302 | likely_usable | eligible |
| 28930378 | 1 | 28930379 | 308 | needs_review (repeated_artifacts) | held |
| 28930378 | 2 | 28930380 | 215 | likely_usable | eligible |
| 28930378 | 3 | 28930381 | 793 | likely_usable | eligible |
| 28930378 | 4 | 28930382 | 1720 | likely_usable | eligible |
| 28930378 | 5 | 28930383 | 1558 | likely_usable | eligible |
| 28931893 | 1 | 28931894 | 404 | needs_review (repeated_artifacts) | held |
| 28931893 | 2 | 28931895 | 1822 | needs_review (broken_words) | held |
| 28931893 | 3 | 28931896 | 574 | likely_usable | eligible |
| 28931893 | 4 | 28931897 | 591 | likely_usable | eligible |
| 28931893 | 5 | 28931898 | 628 | likely_usable | eligible |
| 28968597 | 1 | 28968598 | 944 | likely_usable | eligible |
| 28968597 | 2 | 28968599 | 591 | likely_usable | eligible |
| 28968597 | 3 | 28968600 | 170 | likely_usable | eligible |
| 28968597 | 4 | 28968601 | 192 | likely_usable | eligible |
| 28968597 | 5 | 28968602 | 258 | likely_usable | eligible |
| 28972175 | 1 | 28972176 | 1175 | likely_usable | eligible |
| 28972175 | 2 | 28972177 | 1441 | likely_usable | eligible |
| 28972175 | 3 | 28972178 | 1472 | likely_usable | eligible |
| 28972175 | 4 | 28972179 | 75 | needs_review (short_text) | held |
| 28972175 | 5 | 28972180 | 5 | needs_review (short_text) | held |
| 28992917 | 1 | 28992918 | 909 | likely_usable | eligible |
| 28992917 | 2 | 28992919 | 453 | likely_usable | eligible |
| 28992917 | 3 | 28992920 | 598 | likely_usable | eligible |
| 28992917 | 4 | 28992921 | 529 | likely_usable | eligible |
| 28992917 | 5 | 28992922 | 778 | likely_usable | eligible |
| 28999208 | 1 | 28999209 | 1164 | likely_usable | eligible |
| 28999208 | 2 | 28999210 | 668 | likely_usable | eligible |
| 28999208 | 3 | 28999211 | 787 | likely_usable | eligible |
| 28999208 | 4 | 28999212 | 432 | likely_usable | eligible |
| 28999208 | 5 | 28999213 | 755 | likely_usable | eligible |
| 28929257 | 1 | 28929258 | 472 | likely_usable | eligible |
| 28929257 | 2 | 28929259 | 562 | likely_usable | eligible |
| 28929257 | 3 | 28929260 | 1414 | likely_usable | eligible |
| 28929257 | 4 | 28929261 | 935 | likely_usable | eligible |
| 28929257 | 5 | 28929262 | 1560 | likely_usable | eligible |
| 28929257 | 6 | 28929263 | 834 | likely_usable | eligible |

The [page inventory](bluebook-sampling/bluebook-next10b-20261124.csv) gives exact candidate object IDs, catalog/API URLs, original filenames, evidence paths/hashes, score reasons and preparation status for all 48 objects. It supplements the historical 50-case progress snapshot; it does not change the approved case or object manifests.

## Review holds and limitations

Reassessed both cached-text cases with unchanged scoring and visual source comparison; all four original holds remain. Peck object **28938023** is a degraded form with missing labels, OCR substitutions and rearranged fields (`repeated_artifacts`); **28938025** has only three OCR characters despite visible degraded page content (`short_text`). English Channel **28969695** interleaves two newspaper columns and poorly reads handwritten notes; **28969696** mixes clipping fragments with typed notes and contains broken words. Both retain `broken_words` diagnostics. No transcription was corrected, no hold released and no human-verification attestation added.

Visual spot comparison also covered newly acquired Ladd object **28930262**, against the original scan. The Ladd record card illustrates a misread date, dropped location text and a B-29/E-29 substitution in the OCR despite its diagnostic label. This is a limited source comparison, not a full-page transcription review or accuracy metric. Even likely-usable OCR may lose form structure, names, dates or investigator conclusions; archived assertions remain attributed to their reports.

Acquisition has no remaining response/image/provenance gaps within these ten cases. Unavailable text and held OCR remain explicit. Eligible pages still require separately authorized derived-PDF assembly, page/citation mapping and hash-bound ingestion-manifest validation; none are newly searchable. Do not ingest held or unavailable pages by default.

## Verification and reproduction

- **102 focused tests passed**: `tests/test_bluebook_acquire.py` and `tests/test_nara_api.py`, with Python networking disabled, model downloads offline, database tests disabled and pytest cache/bytecode writes disabled.
- **2,670 pre-existing protected files** retain SHA-256, size and nanosecond mtime after acquisition and extraction/scoring. Coverage includes raw/derived evidence, original assets, reference/manual transcriptions, acquisition receipts/ledgers and approved sampling artifacts.
- Read-only SQL before/after: identical fingerprints for all nine Blue Book tables; 93 documents/pages/assets, 118 chunks/parent vectors, 1,728 sentence vectors, six processing runs, zero processing events. No database writes, ingestion, embeddings, reindexing or migrations.
- The live observer exited with code 143 during its post-acquisition file snapshot, after all 90 responses, the completed ledger and request summary were saved. An offline recovery revalidated all receipts and the full pre-existing-file snapshot; no requests were repeated and no evidence discrepancy was found.
- Two complete offline CLI repeat dry runs schedule **zero requests**, with no pending/failed operations. Null OCR is retained as unavailable and not refetched. Checkpoints and immutable receipts support resumption without overwriting valid evidence.
- No scorer/model/retrieval change, Qwen inference, OCR correction, dependency addition, service restart or Docker/Ollama change. Raw evidence and local observers remain Git-ignored.

Local evidence: `data/raw/nara/api/`, unchanged originals in `data/raw/nara/597821/samples/`, image proofs and ledgers in `data/acquisition/bluebook-50/`, normalized extraction/scores in `data/derived/nara-api/`. Audit directory **`data/acquisition/bluebook-50/audits/next10b-20261124/`** retains observer/validator scripts, exact request events, summaries, pre/post plans, file snapshots, preservation checks, two dry-run outputs and the full hash-linked `inventory.json`.

Inventory SHA-256: `9de249c967f11e9f0cd9cda8876e3064b0564f8005663a61dbe027dd476cf1ce`.

Repeat read-only completion validation (no `--execute`):

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m uap_oracle.bluebook_acquire \
  --data-root data --verify-existing --cases \
  28969693 28938022 28930261 28930378 28931893 \
  28968597 28972175 28992917 28999208 28929257
```

**Recommendation:** proceed only with preparation of the **36 `eligible` rows** in the page inventory. Preserve all nine review holds and the unavailable-text hold. Ingestion remains outside this authorization.
