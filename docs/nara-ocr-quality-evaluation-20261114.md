# NARA OCR heuristic evaluation — 2026-11-14

**The current scorer does not separate poor OCR from acceptable OCR in this
sample and should not be the sole gate for Qwen Vision review.** It returns
`likely_usable` with no reasons for all five eligible benchmark OCR pages, the
saved API transcription, and all five independent human references. Three of
the five benchmark pages still have 24.75–36.79% order-independent word error.
No scorer rule or threshold was changed, and no model was run.

## Inputs and method

Reused `eligible_pairs()`, `load_reference(require_complete=True)` and
`recognition_metrics()` from `ocr_correction_experiment.py`, plus the unchanged
`nara_api.assess()` used by `uap nara score`. Eligibility checks require the
existing independent image-review/completeness and viewer/object attestations,
reference/OCR/JPG hashes, pilot manifests, cached URL/hash proofs and page map.

Six case/page pairs match locally; **five are eligible**. `28930727-p003` (object
28930730) is excluded because its reference still contains an unresolved
illegibility annotation, despite saved completeness flags. No error rates are
claimed for that page. Four OCR pages lack references and are skipped:
`28929106-p003`, `28929106-p004`, `28930727-p001`, `28930727-p004`.

The API transcription is revalidated against its saved acquisition and normalized
output without fetching anything. Its case/object IDs bind it to the eligible
`28929106-p001` mapping/reference. The old registry's input hash attests the
earlier OCR copy, not the new API text; the latter retains its own raw-acquisition
and text hashes. These two versions are reported separately, not counted as two
independent pages. Human references were reused as attested, without new edits
or adjudication.

Rates below are **case- and punctuation-sensitive**, with no automatic correction,
whitespace normalization or table reordering. CER is character edit distance /
reference characters; WER is token edit distance / reference tokens, using
whitespace tokenization. Order-independent WER preserves token frequencies but
ignores position: `max(missing tokens, extra tokens) / reference tokens`.
These metrics count formatting/tokenization differences and do not measure
historical claim support. Case-insensitive variants and numerator/denominator
counts are retained in the local JSON report.

## Per-page results

| Case/viewer page | Object ID | OCR input | Category | Reasons | CER | WER | Order-independent WER |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
| 28929106-p001 | 28929107 | Saved API | likely_usable | none | 10.90% | 17.86% | 16.96% |
| 28929106-p001 | 28929107 | Existing benchmark | likely_usable | none | 10.59% | 17.86% | 16.96% |
| 28929106-p002 | 28929108 | Existing benchmark | likely_usable | none | 11.59% | 39.62% | 36.79% |
| 28930727-p002 | 28930729 | Existing benchmark | likely_usable | none | 7.28% | 25.86% | 25.86% |
| 28930727-p005 | 28930732 | Existing benchmark | likely_usable | none | 9.71% | 26.73% | 24.75% |
| 28938318-p001 | 28938319 | Existing benchmark | likely_usable | none | 0.84% | 5.94% | 5.94% |

The API text is 641 characters; the reference is 642. Its errors are 70 character
edits / 642, 20 word edits / 112, and 19 order-independent errors / 112. Its text
SHA-256 remains `a5eb0891baabdb8b0475b7442270cad86e39410bfc0a800c4d6be05f6637eddf`.
The earlier OCR is also 641 characters, but has a trailing LF where the API text
has a leading LF; the strings match after stripping boundary whitespace. We did
not strip either for metrics. Both have identical word-error counts.

Diagnostic counts are shown as **OCR / reference**. Every reference also returns
`likely_usable` and no triggered reasons.

| Case/page, input | Characters after scorer's `strip()` | Symbols | Suspicious combinations | Broken words | Repeated artifacts |
| --- | ---: | ---: | ---: | ---: | ---: |
| 28929106-p001, API | 640 / 641 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 28929106-p001, benchmark | 640 / 641 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 28929106-p002 | 693 / 698 | 0 / 1 | 0 / 0 | 2 / 0 | 1 / 0 |
| 28930727-p002 | 414 / 425 | 1 / 1 | 0 / 0 | 1 / 0 | 0 / 0 |
| 28930727-p005 | 549 / 555 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 28938318-p001 | 596 / 594 | 0 / 0 | 1 / 1 | 0 / 0 | 0 / 0 |

Defaults remain minimum 80 characters, symbol ratio 20%, and three occurrences
for suspicious combinations, broken words or repeated artifacts. The largest
observed symbol ratio is 0.241%; all diagnostic counts remain below their trigger
thresholds. The scorer's stripped character count is diagnostic only; source
text and metric inputs are unchanged.

## Missed errors and practical conclusion

For this report only, define **substantial measured error as order-independent
WER >=20%**. This is an illustrative reporting convention chosen for inspection,
not a calibrated threshold, scorer modification or proposed production policy.
It flags three false negatives: `28929106-p002`, `28930727-p002`, and
`28930727-p005`. All three are labeled usable with no reasons. Their
case-insensitive order-independent rates remain high: 35.85%, 25.86%, and 23.76%.
Thus reading order and capitalization alone do not explain their measured errors.
The API page's 16.96% word-content error is also invisible to the heuristic,
although below the report's illustrative cutoff.

There is no separation between these pages and the cleaner `28938318-p001`
(5.94% word error) or the human references. Length/symbol/artifact checks can
still catch obvious empty or corrupted output, but these cases demonstrate that
readable-looking OCR can contain many unflagged substitutions and broken tokens.
Do not interpret `likely_usable` as evidence that Qwen review is unnecessary.
This is a tiny, exposed convenience sample; it neither estimates archive-wide
accuracy nor demonstrates that Qwen would improve the text. Keep human-reviewed
selection until a later evaluation establishes a useful gate; no automated
backfill or heuristic tuning is introduced here.

## Reproduction and retention

From the repository root, with the existing installation and local inputs:

```bash
.venv/bin/python benchmarks/diagnostics/nara_quality/evaluate.py \
  --registry data/reference-transcriptions/registry-draft.json \
  --extraction data/derived/nara-api/ec371e3f7e7f8562398e36f582c3563a8125c9faa3120b2b695817edbc1411f6.json
```

The runner invokes the actual `uap nara score` command through its Python module
for the API extraction, with `NARA_API_KEY` removed from the subprocess environment.
It assesses all eligible benchmark pairs using the same scorer function, and
checks the CLI assessment matches that function. No credentials are read.

Only content-addressed JSON reports are retained beneath the existing ignored
`data/derived/nara-api/quality/`; they contain diagnostics, metrics, eligibility
exclusions, source/reference/acquisition hashes, settings and code hashes, without
copying transcription text. The final experiment report is
`d831757d33538e6ea8f57d5f27b49c9b55e4b604d66fdd26816eaac39e19a0f0.json`;
the API CLI score is
`7ce8346d512d77be42ae674431c609df17297648cd01237218f5d013aabeb1b5.json`.
Raw responses, all existing OCR/reference files, registry, pilot metadata/proofs
and selected JPGs passed before/after hash checks. No API requests, models,
database connections, embeddings or production ingestion were used.

Relevant tests: **105 passed** across `tests/test_nara_api.py`,
`tests/test_ocr_correction_experiment.py` and the two synthetic reporting checks
in `benchmarks/diagnostics/nara_quality/test_evaluate.py`. A repeated full
experiment reused the identical report and CLI-score paths; input hashes remained
unchanged. `git diff --check` passed.
