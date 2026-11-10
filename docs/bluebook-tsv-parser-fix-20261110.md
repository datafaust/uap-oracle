# Blue Book TSV parser correction — 2026-11-10

The parser now treats quotes in Tesseract TSV as literal OCR characters
(`csv.QUOTE_NONE`). Default CSV quote handling previously swallowed subsequent
rows into a token; reconstruction then emitted those rows as passage text and
computed confidence from an incomplete word set.

Only TSV parsing and extraction-version metadata changed (`pymupdf-native-ocr-v3`).
Image rendering, Tesseract arguments/timeouts, line grouping, confidence arithmetic,
thresholds, and review-flag logic are unchanged. Original JPGs, metadata, page maps,
PDF assembly and source verification code are unchanged. No database ingestion,
FAA processing, embeddings, frontend work or new dependencies.

## Regression evidence

Created fixtures **before** fixing the parser:

- `tests/fixtures/ocr/quote-leak-minimal.tsv`: 304 bytes, five unchanged rows from
  the saved pilot TSV. Four word tokens include a literal quote. Before the fix,
  the following row leaks into text; the page is still marked `ok` (69.4).
- `tests/fixtures/ocr/bluebook-28929106-page-003.tsv`: unchanged full TSV capture
  from case **28929106, page 3**, previously `ok`. The old parser finds 122 words
  (60.4 confidence); correct parsing finds 240 (48.8). The same 60-point threshold
  now correctly produces `low_confidence`.

Both targeted regressions failed against the old parser, then passed after the
fix. Twelve new tests cover the two fixtures, literal paired/unpaired/doubled and
Unicode quotes, backslashes, hierarchical line reconstruction, empty structural
records, and the unchanged 59.9/60 status boundary. Mocked engine calls assert
unchanged execution arguments and PNG input.

`uv run pytest -q`: **236 passed, 4 skipped**, one existing Starlette/httpx warning.
The four skips are opt-in database tests; no live database tests were enabled.
The real controlled-fixture Tesseract test passed. These are backend test results;
no frontend or FAA corpus processing was run.

## Offline pilot rerun

Pre-fix text/manifests/reviews and source/PDF/proof hashes were preserved under
`data/derived/bluebook-pilot-tsv-baseline/`. Source JPGs were not copied or changed.

```sh
OMP_THREAD_LIMIT=1 uv run python -m uap_oracle.bluebook_pilot
```

The command omits `--verify-source`: all page provenance uses existing matching
NARA URL/SHA-256 proofs and no network requests. Updated extractor code hashes
invalidate cached text, so all five cases undergo real OCR again. Generated
outputs remain in Git-ignored `data/derived/bluebook-pilot/`.

All five cases completed successfully offline; all 45 pages used OCR, with no
extraction failures or empty text. Both the baseline TSV-row detector and a
stronger no-tab check find **zero leakage** in every JSON passage and text file.

| Case NAID | Pages | `ok` | Low confidence | TSV leakage |
| --- | ---: | ---: | ---: | ---: |
| 28929106 | 5 | 0 | 5 | 0 |
| 28930727 | 14 | 6 | 8 | 0 |
| 28938318 | 2 | 1 | 1 | 0 |
| 28974949 | 14 | 7 | 7 | 0 |
| 29000814 | 10 | 8 | 2 | 0 |
| **Total** | **45** | **22** | **23** | **0** |

Three statuses change because the parser now includes every word confidence:
28929106 p3 `ok` → `low_confidence`; 28930727 p3 `low_confidence` → `ok` and
p6 `ok` → `low_confidence`. The 60-point threshold and review-flag rule are unchanged.

## Integrity and handoff

The saved acceptance audit checks all **361 original files** (309 JPGs, fifty
metadata files, catalog and Atlas CSV) against pre-fix hashes. All are unchanged.
All **five derived PDFs are byte-identical**. All **45 page maps**, original
object IDs/filenames/URLs, case metadata and cached URL/SHA-256 proofs are unchanged.
Each embedded JPEG matches its original bytes; PDF/page indices and text sidecars
align. Engine/model hashes, pilot code and execution environment also match the
baseline, apart from the intentional extractor-code revision.

Reproduce the local audit, without network or database access:

```sh
uv run python data/derived/bluebook-pilot/verify-tsv-fix.py
```

Evidence under `data/derived/bluebook-pilot/`: `tsv-fix-audit.json`, refreshed
`integrity-audit.json` and `quality-review.json`, `tsv-fix-rerun.log`, updated
per-case manifests/pages/text, and the audit script. Historical visual observations
are explicitly labeled pre-fix; current automatic flags use the existing rules.
The preserved baseline is separate from current outputs. All generated files
remain Git-ignored. `git diff --check` passes.

A second offline invocation **skipped all five cases**; all recorded output
hashes remain unchanged (`tsv-fix-repeat.log`, `repeat-verification.json`). Handwriting, faint scans, repeated source content and reading-order
limitations remain unresolved. Zero TSV leakage does not establish transcription
accuracy. Stop here: no database ingestion, FAA corpus processing or frontend work.
