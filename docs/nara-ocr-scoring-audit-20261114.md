# Final NARA OCR scoring audit — 2026-11-14

**Freeze the existing scorer as diagnostics only.** It does not establish OCR
accuracy or reliably select pages for Qwen. All 45 collected transcriptions
remain `unverified`; no source text or human reference was changed.

## All 45 collected pages

Recomputed the unchanged assessment and compared every numerical count, ratio,
reason, threshold and category with the stored score. All 45 matched. Raw hashes,
exact normalized text, score-to-transcription hash links, original JPG hashes,
manifest/page-map identities and cached source proofs were checked offline.
The local JSON audit lists every page individually; no fresh acquisition occurred.

| Case | Pages audited | likely_usable | needs_review | likely_failure |
| --- | ---: | ---: | ---: | ---: |
| 28929106 | 5 | 5 | 0 | 0 |
| 28930727 | 14 | 13 | 1 | 0 |
| 28938318 | 2 | 2 | 0 | 0 |
| 28974949 | 14 | 14 | 0 | 0 |
| 29000814 | 10 | 10 | 0 | 0 |
| **Total** | **45** | **44** | **1** | **0** |

There is **no composite numerical quality score or probability**. The numerical
outputs are the following counts and symbol ratio:

| Diagnostic | Observed minimum–maximum | Total occurrences |
| --- | --- | ---: |
| Characters after diagnostic `strip()` | 180–2,964 | 46,870 |
| Symbols | 0–7 | 38 |
| Symbol ratio | 0–2.0833% | — |
| Suspicious combinations | 0–1 | 3 |
| Broken-word matches | 0–5 | 24 |
| Repeated-artifact matches | 0–1 | 1 |

Only `broken_words` triggered, on one page: case **28930727**, local pilot PDF
page **11**, original object **28930738**. Its five matches exceed the unchanged
threshold of three: `sub-\nsequent`, `ex-\npense`, `orien-\ntation`,
`Re-\ncruiting`, and `35-\n4520`. Its other counts are 2,964 characters, two
symbols (0.06745%), zero suspicious combinations and zero repeated artifacts.
Visual inspection confirms the scan itself has those line-wrap hyphenations;
the last is a numeric regulation reference. The trigger detects a formatting
pattern, not five proven recognition errors. This page also contains real letter
errors, but has no eligible complete reference from which to calculate CER/WER.

## Five eligible human-reference comparisons

Reused the existing benchmark eligibility gates and `recognition_metrics()`;
compared the **collected API text**, not the earlier manually saved OCR copies.
The independent references remain bound to their original image hashes and
attested viewer/object mappings. The old OCR input hashes are validated by the
benchmark utilities; API acquisitions retain their own separate hashes and bind
by the same case/object and JPG identity.

Six reference pairs match locally, five pass eligibility. `28930727-p003` remains
excluded for an unresolved illegibility annotation; no metric is claimed for it.
The other 40 collected pages have no eligible reference here. Rates are strict,
case/punctuation sensitive, without whitespace correction or reading-order
normalization. Order-independent word error preserves token frequency and equals
`max(missing, extra) / reference words`. Full counts and case-insensitive variants
are retained in the ignored audit JSON.

| Reference case/viewer page | Object | Category / reasons | CER | WER | Order-independent word error |
| --- | --- | --- | ---: | ---: | ---: |
| 28929106-p001 | 28929107 | likely_usable / none | 10.90% | 17.86% | 16.96% |
| 28929106-p002 | 28929108 | likely_usable / none | 11.73% | 39.62% | 36.79% |
| 28930727-p002 | 28930729 | likely_usable / none | 7.75% | 25.86% | 25.86% |
| 28930727-p005 | 28930732 | likely_usable / none | 10.07% | 26.73% | 24.75% |
| 28938318-p001 | 28938319 | likely_usable / none | 1.18% | 5.94% | 5.94% |

All five human references also receive `likely_usable` without reasons.
The three pages above 20% order-independent word error are missed under the
[earlier report's illustrative false-negative convention](nara-ocr-quality-evaluation-20261114.md).
That convention is not a production threshold. The API page versions differ in
boundary whitespace from the old benchmark OCR, explaining differing CER values
between reports; word-error counts are unchanged. Case-insensitive word-content
errors on the three missed pages remain 35.85%, 25.86% and 23.76%, so case and
reading order alone do not account for them.

## Visual spot-check: flagged page plus five usable pages

Compared existing original JPGs to the stored transcriptions across all five
cases. Page numbers below are **local pilot PDF positions**, not inferred Catalog
viewer positions. These are limited visual observations, not new human-reference
attestations or complete page transcriptions. Nothing was corrected in storage.

| Case / PDF page / object | Document type | Concrete observation |
| --- | --- | --- |
| 28930727 / 11 / 28930738 | Typed orders with redactions | The five flagged wraps are present in the source. Separately, source `ORDER` becomes `ORDFR`; the rule does not identify that substitution. |
| 28929106 / 1 / 28929107 | Faint summary card | Source `pilot` becomes `milot`; numeric speed information visible in the scan is absent from the OCR sentence. No rule triggers. |
| 28930727 / 2 / 28930729 | Typed assessment memo | Source `aircraft` becomes `airorart`; `plane` becomes `plang`. One preserved line-wrap match stays below the trigger of three. |
| 28938318 / 1 / 28938319 | Clear summary card | Much of the narrative and the conclusion are preserved; `Newfoundland` becomes `Newfvundland` and `silhouette` becomes `si lhouette`. The usable label does not mean error-free. |
| 28974949 / 3 / 28974952 | Typed report with handwritten annotations | Typed `EASTWARD` becomes `EASTWARE`, and `0423Z` becomes `04232`. Handwritten marginal notes are garbled; none of the rules triggers. |
| 29000814 / 6 / 29000820 | Questionnaire with handwritten answers | The handwritten answer loses `home` and changes `an` to `am`. Circled choices such as `Overhead` and `Northwest` are flattened into undifferentiated option lists; the two-column questions are interleaved. No rule triggers. |

Thus the sole review reason can reflect authentic typesetting, while spelling,
number/time corruption, omitted information and lost form structure remain
unflagged. There are no whole-page references for the orders, annotated Oregon
report or Evanston questionnaire, so no error rates are extrapolated to them.

## Frozen diagnostic contract and reproduction

Defaults are unchanged: short text below 80 characters, symbol ratio at least
20%, and at least three suspicious combinations, broken words or repeated
artifacts. Empty text or symbol ratio at least 60% gives `likely_failure`.
Existing explicit threshold overrides remain available; this audit used defaults
only. There is no tuning, reranking or new decision policy.

New score output declares `diagnostic_only: true`. Every category is a successful
diagnostic result: none automatically invokes Qwen, changes `unverified`, writes
to ingestion or rejects a transcription for its quality label. Input/provenance
validation remains separate. Existing stored scores were reused without rewriting
them. The executable assessment logic is unchanged; only its diagnostic docstring
and result-purpose marker were added. Tests cover all three categories with model
and database calls forbidden, source bytes unchanged, and CLI success preserved.

Treat the labels as review metadata during the next phase, never as a substitute
for human verification or as a prerequisite for indexing. No retrieval or
embedding code was changed. This small, exposed sample does not estimate
archive-wide accuracy or show that a model would improve any page.

```bash
.venv/bin/python benchmarks/diagnostics/nara_quality/evaluate.py \
  --collection data/derived/nara-api/02fe3c70895bd4488f62d5e7fea68dad87df4c59ca9e7096f9e971a2022d7683.json \
  --registry data/reference-transcriptions/registry-draft.json
```

The content-addressed output is
`data/derived/nara-api/quality/ff69d7fc8e2000fc23b8428f3cafbb448ea2c4187b1bae5a61d3d3cb8767c6ae.json`.
It stores all 45 diagnostics, original-image/normalized-output/score hashes,
source paths, reference metrics, settings and code hashes, without copying text
or images. The six original scans are recoverable from `jpg_path` and object ID
in that report. Temporary resized views were used for two large scans; originals
were untouched. All experimental JSON remains Git-ignored.

Verification: **110 relevant tests passed** across `test_nara_api.py`,
`test_ocr_correction_experiment.py` and the diagnostic reporting tests.
Stored source/reference/metadata/JPG hashes and normalized/score files passed
before/after checks. No NARA requests, additional data collection, model calls,
database connections, embeddings or retrieval operations were performed.
