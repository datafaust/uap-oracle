# Blue Book OCR pilot — 2026-11-10

**Historical pre-fix baseline.** The TSV parsing issue below is addressed by the
[parser correction and offline rerun](bluebook-tsv-parser-fix-20261110.md).
The original counts/observations below are retained for comparison.

Completed **five derived case PDFs and 45 page-level OCR outputs**, with all 45
original JPG/page mappings verified against NARA URL bytes. This is a file-only
baseline: no database, migrations, embeddings, frontend, Encounter Atlas, or
existing FAA/extraction behavior changed. OCR is **not ready for ingestion**:
22 pages contain TSV parser leakage, including 11 marked `ok`.

## Inventory and selection

Inspected project guidance, source adapter, collection registry, ingestion,
asset/retrieval/citation contracts, extraction code/tests, and actual local inputs.
Inventory: **51 folders / 309 readable JPGs**, **10,622 repaired-catalog records**.
All local page sets match catalog object counts. Fifty `metadata.json` files
exactly match the catalog; **28929106** has none and uses the authoritative
repaired-catalog fallback. No conflicting metadata or byte-identical JPGs found.

The unrepaired export is absent here: its reported one-character repair cannot
be independently verified. No source metadata was rewritten. Catalog
`objectFileSize=12345678` values are retained but not trusted. The Atlas CSV is
unused; stable case NAIDs survive in every page map. These five case records
report unrestricted access/use; this local exercise is not a redistribution review.

Selection uses page counts and visual scan/layout diversity, recorded in
`config/bluebook-pilot.json`. Titles below preserve catalog wording in abbreviated form.

| Case NAID | Catalog case | Pages | `ok` | Low confidence | TSV leakage | Coverage |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 28929106 | Rehobuth Bomen, Delaware, June 1947 | 5 | 1 | 4 | 2 | Faint card/memo copies; metadata fallback |
| 28930727 | Fairbanks, Alaska, April 1948 | 14 | 6 | 8 | 11 | Typescript, messages, checklist, sparse reverse |
| 28938318 | Ernest Harmon AFB, September 1950 | 2 | 1 | 1 | 1 | Clear card versus faint message |
| 28974949 | Oregon City, Oregon, November 1957 | 14 | 7 | 7 | 5 | Columns, handwriting, questionnaires/diagrams |
| 29000814 | Evanston, Illinois, May 1963 | 10 | 8 | 2 | 3 | Skewed card, forms, faint cursive narrative |
| **Total** | **5 cases** | **45** | **23** | **22** | **22** | |

**All 45 used OCR**, with zero native words, zero extraction failures and zero
empty text outputs. Counts/statuses come from actual runs; confidence is a
heuristic, not accuracy. TSV leakage overlaps confidence statuses: **33/45** pages
have low confidence or detected TSV leakage. Unflagged pages are not certified clean.

## Reproduce and inspect

From the repository root, with existing Python dependencies and Tesseract:

```sh
uv run python -m uap_oracle.bluebook_pilot --inventory-only
OMP_THREAD_LIMIT=1 uv run python -m uap_oracle.bluebook_pilot --verify-source
OMP_THREAD_LIMIT=1 uv run python -m uap_oracle.bluebook_pilot
```

Defaults: `--input data/raw/nara/597821`, `--selection config/bluebook-pilot.json`,
`--output data/derived/bluebook-pilot`. Initial source verification requires network;
matching proofs allow offline repeats. A transient NARA DNS failure stopped the
first run after four cases; restarting reused those cases/proofs and completed.

Each case folder holds `<NAID>.derived.pdf`, `manifest.json`, `pages.json`, and
`page-NNN.txt`. Manifests retain raw case metadata, catalog hash, environment,
source proofs and output hashes. Page records preserve original `digitalObjects`
array order, case NAID, object ID, original filename, URL, local filename and SHA-256.
Ordinal local names are only candidates until exact URL/hash verification succeeds;
unselected inventory mappings remain explicitly unverified. Metadata/page conflicts
block processing. PDFs are labeled **derived**, source images **original NARA JPGs**,
and text **derived OCR**. `original_pdf_url` is null. No PDF source link is invented.

JPEG bytes are embedded unchanged. **144 pixels/inch placement** is a derived
sizing convention, not source DPI; existing 2x OCR rendering retains source pixel
dimensions. No deskew, cleanup, deduplication or text correction. Recorded engine:
PyMuPDF **1.28.2**, Tesseract **5.3.4**, `pymupdf-native-ocr-v2`, trained-data/code
hashes, `OMP_THREAD_LIMIT=1`. Generated artifacts remain Git-ignored under `data/`.
See the README for repeatability rules; do not run concurrent writers to one output.

## Visual review and issues

**Agent-assisted inspection**, not human transcription or measured error rate:
contact sheets covered all selected pages, with enlarged original-image comparisons
including 28929106 pp3–4, 28930727 p4, 28938318 p1, 28974949 p1 and 29000814 p10.
Representative OCR text was compared; no exhaustive proofreading is claimed.

- **28929106:** poor contrast; pp2–4 appear to be copies/separate scans of the same
  memo, with distinct hashes/marks/crops. All retained. Page 3 is marked `ok` despite
  mangled words/TSV leakage. Catalog spelling/dates were not silently normalized.
- **28930727:** checklist p4 retains recognizable labels but reads altitude
  `2000-3000` as `20007000`. Page 7 has fragmented headings/reading order;
  sparse p13 yields noise rather than useful prose.
- **28938318:** clear p1 still contains TSV rows and reordered form fields;
  p2's faint message is mostly lost. Clear source appearance does not imply usable OCR.
- **28974949:** p1 interleaves separate summary/comments columns. Handwriting,
  checkmarks and diagrams on later forms are partially lost or garbled. Similar
  templates and cards pp1/6 contain distinct content; do not deduplicate them.
- **29000814:** p1 is skewed. Page 10 recovers printed instructions but garbles
  faint cursive narrative; printed boilerplate must not stand in for witness responses.

`quality-review.json` saves per-page flags and visual notes; `review-*.png` contact
sheets support navigation. `pages.json` retains baseline text/status unchanged.

**Parser diagnostic:** rerunning the same rendered PNG/TSV command for 28929106
p3 yields 179 rows / 122 nonempty text fields with existing CSV quote handling,
including one field containing embedded rows. Diagnostic `csv.QUOTE_NONE` parsing
yields 352 rows / 240 fields and no embedded-row fields. Raw TSV and comparison
JSON are saved in `diagnostics/`. Quoted OCR tokens are being treated as CSV
quoting. The shared extractor was left unchanged to preserve FAA behavior.

## Verification and smallest next step

`uv run pytest -q tests/test_bluebook_pilot.py tests/test_ocr_engine.py tests/test_assets.py tests/test_pipeline.py`:
**25 passed**, one existing Starlette/httpx deprecation warning. Covers source order,
catalog fallback, page provenance, unchanged JPEG embedding, deterministic PDFs,
URL/hash rejection, inconsistent inputs, duplicate identities, repeatability,
tampered-output recovery, real fixture OCR, and existing FAA/asset regressions.

`integrity-audit.json` records **45 embedded images matching original JPG bytes**,
correct PDF/page mappings and output hashes; all **309 JPGs** match inventory hashes.
All 45 source-proof identities/hashes match page records. Git ignore checks pass.
The final offline repeat **skipped all five cases** without re-extraction.

**Next: fix TSV quote parsing with a regression fixture and re-review these same
five cases before any ingestion.** Then plan a one-case database slice with explicit
original-JPG/derived-PDF asset handling: the current importer, retrieval and asset
route assume original PDFs. Oregon City's derived PDF is **125,943,051 bytes
(120.1 MiB)**, above the existing 100 MiB `PdfInput` limit; resolve this deliberately
before attempting that case. No limits or production paths were changed here.
The pilot stops here; broader Phase 4 retrieval remains unimplemented.
