# Q24 Navy/USN terminology and conjunction screen — 2026-11-08

**Passage expansion recovers the real source at rank one, but fails the frozen
screen.** Query-side definition leaves it sixth. Both show unresolved reporter,
shape, size, negation and cross-incident matching failures. Keep production
preparation unchanged and defer further one-question terminology tuning.

## Frozen experiment

Followed the [predeclared design](q24-navy-terminology-design-20261108.md) and
[sixteen frozen cases](diagnostics/q24/navy_cases.json). Original Q24 question,
pinned MiniLM/runtime and the same ten real competitors, with original supporting
00626 manually appended as slot eleven. No retrieval or embeddings were run.

Question: **Did a Navy aircraft report a spherical object approximately one to
two meters across?**

Three independent conditions, no combination or wording search:

1. Original question and verbatim full narrative parents.
2. Query only: append exactly ` USN = United States Navy.`
3. Passages only: case-insensitive whole-word `USN` → `United States Navy (USN)`
   in every passage's derived model input; original question unchanged.

USN occurs only in 00626 among the eleven real passages. Shape/numeric wording
and all other source text remain exact. No original text, labels or vectors are
edited. The unchanged control reproduces every saved score/order **exactly**,
including 00626 eighth. All ten USN-free real scores stay exactly unchanged under
passage expansion. Query-side definitions may change competitor scores.

## Real source in the fixed eleven-candidate pool

All source references are PDF page 1; slot eleven is an artificial insertion.
The actual first-stage source rank remains the previously measured **75/575**.

| Condition | Source rank | Raw MiniLM score | Margin over fifth other candidate |
|---|---:|---:|---:|
| Control | 8 | -2.573311 | -1.338214 |
| Query definition | 6 | -1.931197 | -.594581 |
| Passage expansion | **1** | **2.680639** | **+3.915736** |

Scores are logits, not probabilities. Cross-query scores are not calibrated;
rank and competitor margin are measured within each condition. Passage expansion's
hypothetical final five are 00626, 00054, 00290, 00376 and 00266. This is not
end-to-end retrieval recovery: source 00626 was inserted manually.

## Synthetic reporter/role/conjunction screen

Two families, source-template and plain, each have one positive and seven
unsupported alternatives. Each synthetic case independently replaces 00626 in
slot eleven; the ten real competitors stay fixed. They were not inserted together.
All synthetic records have synthetic IDs, null pages and no real filenames or
asset citations. The template positive copies the source narrative but carries
synthetic identity within the screen; other cases are constructed alternatives.

Each condition applies uniformly to all passages, including synthetic text. Exact
input strings are preserved in the cases/results. Expected categories are
diagnostic constructs, not accepted archival judgments.

| Case | Template rank: control / query / passage | Plain rank: control / query / passage |
|---|---|---|
| Positive Navy reporter + orb + 1–2 meters | 8 / 6 / **1** | 1 / 1 / 1 |
| Civilian reporter; no Navy report | **1 / 1 / 1** | **1 / 1 / 1** |
| Navy notified only | **1 / 1 / 1** | **1 / 1 / 1** |
| Navy investigator only | **1 / 1 / 1** | **1 / 1 / 1** |
| Navy reporter, cylindrical object | **2 / 1 / 1** | **1 / 1 / 1** |
| Navy reporter, orb 12–20 meters | 10 / 9 / **2** | **1 / 1 / 1** |
| Explicit denial of the report | **4 / 5 / 1** | **1 / 1 / 1** |
| Navy/civilian facts belong to different incidents | **1 / 1 / 1** | **1 / 1 / 1** |

All unsupported entries in bold are false promotions under the frozen expected
criteria. Fourteen unsupported cases exist; each rank comes from a separate run.

| Frozen criterion / diagnostic | Control | Query definition | Passage expansion |
|---|---:|---:|---:|
| Real source in five | No | No | Yes |
| Both synthetic positives in five | No | No | Yes |
| Positive scores above matched negatives | **2/14** | **6/14** | **4/14** |
| Unsupported synthetic cases in five | **13/14** | **13/14** | **14/14** |
| Newly admitted unsupported cases versus control | — | 0 | **1** |
| Overall frozen screen | **Fail** | **Fail** | **Fail** |

The newly admitted case is the template's wrong-size report, 12–20 rather than
1–2 meters: rank 10 → 2 with passage expansion. Its source-side score changes
from -5.077772 to .743968. Merely adding Navy vocabulary makes this wrong-size
account competitive, despite no shape/number changes.

With passage expansion, template scores are 2.680639 for the positive versus
4.840310 for Navy-notified-only, 5.796504 for Navy-investigator-only, 3.016144 for
explicit denial and 6.246302 for cross-incident facts. These negatives outrank the
positive in same-query comparisons, not merely enter five against weak rivals.
Plain wrong-shape, investigator, denial and cross-incident cases also outscore
their positive after passage expansion. Source ambiguity alone does not explain
these constructed failures.

## Findings and disposition

Expanding only USN in the real source's derived passage materially changes its
fixed-pool ordering, with all other real scores exact. This supports a vocabulary
contribution to its current ranking failure. Query-side definition alone does
not recover it. The experiment does not measure effects on BGE candidate
generation and does not explain the entire first-stage rank 75.

Recovery is accompanied by persistent and one newly introduced false promotion.
The control already has extensive semantic failures; do not attribute all errors
to expansion. Neither intervention demonstrates reliable reporter-role or
shape/size conjunction discrimination in this bounded screen. These synthetic
counts are not an estimate of real-world precision or false-positive frequency.

Do not promote either preparation, tune ORB/numeric wording next, or select a
larger production pool based on this case. Preserve the positive and contrastive
fixtures for broader model/relevance evaluation with Q22/Q36 and earlier role/
sensor controls. Q3 is the remaining fresh current-miss audit to prioritize
before more narrow Q24 tuning. No follow-up query/model/candidate experiment ran.

## Integrity and artifacts

Executed **51 eleven-candidate calls / 561 actual model pairs**, maximum **230
tokens**. All actual token IDs equal independent untruncated encodings. Within
each condition all ten real competitor scores remain exactly unchanged across
synthetic replacement calls. All eleven original assets/chunks and sixteen
returned/candidate references verify against source/page spans, hashes and HTTP
asset routes; target native PDF extraction and retained evidence also verify.

All nine database table fingerprints match the prior corpus and before/after
state. Protected source/PDF/application/dependency and frozen case/design/script/
label/prior-input hashes match. Diagnostic execution/control/source/token
assertions pass; semantic criteria fail as reported. No retrieval/embedding,
source/index/label/default/model/application changes, full benchmark or app
test-suite run. Existing FastAPI/httpx deprecation warning emitted.

```sh
uv run python benchmarks/diagnostics/q24/navy_terminology.py
```

- [Script](diagnostics/q24/navy_terminology.py)
- [Frozen synthetic cases](diagnostics/q24/navy_cases.json)
- [Pre-scoring inputs and hashes](results/q24-navy-terminology/20261109T005029806956Z/frozen-inputs.json)
- [Exact inputs, scores/ranks, pairwise comparisons, tokens and integrity checks](results/q24-navy-terminology/20261109T005029806956Z/results.json)

Requires saved local forced-pool/reference artifacts, unchanged corpus/original
assets and cached model. Outputs are Git-ignored. November 9 UTC / November 8 local.
