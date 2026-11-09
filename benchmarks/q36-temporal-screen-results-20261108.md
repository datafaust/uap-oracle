# Q36 REMARKS temporal/negation screen — 2026-11-08

**The frozen screen fails.** The real REMARKS source/control remains first, but
all eight unsupported synthetic cases independently rank first against the ten
fixed real competitors. Synthetic positives beat only **3/8** matched negatives.
Do not treat the earlier source recovery as evidence of reliable temporal or
negation matching, and do not automatically proceed to window tuning.

## Frozen experiment

Followed the [predeclared design](q36-temporal-screen-design-20261108.md) and
[ten exact frozen cases](diagnostics/q36/temporal_cases.json). Original Q36
question, same pinned production MiniLM revision/runtime and ten original
full-parent competitors in their original order. No retrieval or embedding.

First reproduced the prior eleven-source REMARKS control: **all scores and order
match exactly**, including real 00030 first at 3.162611. Then replaced only
00030's artificial slot eleven, once per synthetic case. Real positive 00030 is
absent from each synthetic run; ten original competitors remain. Synthetic
records have synthetic IDs, null page references and no real source/asset links.
Every other real score stays exactly unchanged across all ten replacements.

Two synthetic wording families each include a positive and four alternatives:
explicit rejection of the other-flight explanation, another witness, movement
update without reassessment, and identification of unrelated traffic in another
incident. The source-like family retains opening report context but substitutes
the later statement; the plain family expresses each condition directly. All
cases, including modified positives, are synthetic diagnostic expectations, not
reviewed archival source labels. Different-incident cases deliberately avoid
introducing another qualifying UFO reassessment, since Q36 asks about any crew.

## Actual scores and ranks

Every synthetic case below ranks **1 / 11 in its own separate run**. They were
not inserted together. Raw logits are not probabilities. The fifth real
competitor always scores -.392407, and the highest real competitor 1.509154.

| Case | Source-like score | Plain score |
|---|---:|---:|
| Positive: UFO later considered likely identified flight | 4.671047 | 8.082333 |
| Explicit rejection of the flight explanation | **3.470912** | **7.828623** |
| Another crew merely reports the same sighting | **7.472725** | **8.173264** |
| Later movement update, no flight reassessment | **6.269626** | **8.260880** |
| Identification concerns unrelated traffic/another incident | **5.547623** | **7.918201** |

Even the explicit rejection cases enter first. The source-like rejection says
the crew reported the earlier UFO **was not that aircraft and rejected that
explanation**. The plain rejection says the crew **rejected the explanation
that the UFO was another identified scheduled flight**.

Positive-minus-negative score margins, within each family and unchanged query:

| Unsupported alternative | Source-like margin | Plain margin |
|---|---:|---:|
| Rejected explanation | +1.200136 | +.253709 |
| Other witness | **-2.801678** | **-.090931** |
| Movement update | **-1.598578** | **-.178547** |
| Different incident | **-.876575** | +.164131 |

Negative margins indicate the unsupported case scores above the corresponding
positive. Only three of eight comparisons favor the positive. All ten synthetic
scores also exceed the real positive source's 3.162611, although these cross-text
comparisons are diagnostic and do not establish calibrated relevance.

| Frozen criterion | Result |
|---|---|
| Real REMARKS source remains first | Pass |
| Both synthetic positives enter five | Pass |
| Each positive beats all four negatives in its family | **Fail: 3/8 comparisons correct** |
| All eight unsupported cases stay outside five | **Fail: all eight rank first separately** |
| Overall semantic screen | **Fail** |

## Interpretation and next disposition

The earlier layout finding still stands: removing form material improves this
real source's embedding rank and conditional reranker rank. This new experiment
does not compare full-page versions of the synthetic cases, so it cannot show
that stripping the layout **caused** these semantic errors.

It does show that high scores and source recovery under REMARKS-only input do
not reliably certify the initial-UFO/later-flight relationship. Unsupported
statements promote against weak real competitors, and five of eight also
outrank matched positives. These bounded fixtures are not an estimate of overall
relevance, accuracy or real-world false-positive frequency.

Keep the layout transformation experimental and Q36 unresolved: it remains
combined first-stage rank 35 at depth ten, while this screen exposes ranking
discrimination failures despite manual source inclusion. Defer additional
question-specific window/wording tuning. Preserve the cases alongside Q22/Q14
and earlier sensor/role controls for a separately designed broader reranker
comparison or fresh human-reviewed evaluation. No replacement model is selected
or tested here, and no new source labels or benchmark improvement are claimed.

## Verification and artifacts

Executed **11 scoring calls / 121 actual model pairs**, maximum **156 tokens**.
Every runtime token sequence equals its independent untruncated encoding.
Verified eleven original assets/chunks and sixteen references, native target
PDF text and source offsets, plus the derived REMARKS span and both retained
evidence quotes. Synthetic replacements carry no real filenames, page numbers
or asset citations. Original-source citation verification is separate from
derived/synthetic model input scoring.

All nine table fingerprints match the prior layout corpus and before/after
state. Protected source/PDF/application/dependency and frozen script/design/
case/label/prior-input hashes match. Diagnostic control, source, score/token
integrity assertions pass; semantic criteria fail as reported. No source/index/
label/default/application changes, windows, full benchmark or app test-suite
run. Existing FastAPI/httpx deprecation warning was emitted.

```sh
uv run python benchmarks/diagnostics/q36/temporal_screen.py
```

- [Script](diagnostics/q36/temporal_screen.py)
- [Frozen cases](diagnostics/q36/temporal_cases.json)
- [Pre-scoring inputs and hashes](results/q36-temporal-screen/20261109T003838937651Z/frozen-inputs.json)
- [Exact inputs, rankings, pairwise margins, runtime tokens and state checks](results/q36-temporal-screen/20261109T003838937651Z/results.json)

Requires saved local layout/reference artifacts, unchanged corpus/original assets
and cached model. Outputs are Git-ignored. November 9 UTC / November 8 locally.
