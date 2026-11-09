# Q36 REMARKS-only layout experiment — 2026-11-08

**Removing form material helps substantially:** the source moves from combined
first-stage rank **253 to 35**, and from **eighth to first** in the separately
held eleven-candidate reranking pool. It still fails candidate admission at depth
ten. This is a positive layout diagnosis, not an end-to-end benchmark recovery.

## Frozen scope and uniform transformation

Followed the [predeclared design](q36-remarks-layout-design-20261108.md). Kept the
original Q36 question, BGE-small model/revision, MiniLM model/revision, spacing
profile and scoring rules fixed. No query expansion, windows, paraphrase, source
correction, labels or production/index changes.

The layout rule recognizes exported-SKYWATCH headers, requires an unambiguous
standalone REMARKS heading and report footer, and selects their intervening
verbatim narrative. It is applied uniformly, without filename matching. The
575-document/576-page inventory has **one matching page**, 00030 page 1. Thus
this experiment tests one affected example and cannot demonstrate broad layout
performance. Other documents' model inputs remain unchanged.

The derived span is page 1 characters **[713, 1145)**: 432 characters versus the
original 1,228-character full-page parent. Both initial UFO and later tentative
SWA814/B737 evidence remain exact. Removed material is the form/header, REMARKS
heading, surrounding whitespace and footer. Raw PDFs/page text/chunks are intact;
derived spans retain their original page/character provenance. Visual comparison
against the original page agrees. BGE parent tokens drop **210 to 102**; MiniLM
query/parent pair tokens drop **232 to 124**. Neither control was truncated.

## Independent embedding-retrieval comparison

First reproduced all 575 baseline combined ranks/scores against the actual
retriever and re-embedded the original affected representations. Maximum control
cosine difference is 9.89e-8, within the frozen 1e-5 tolerance.

Then replaced affected parent/sentence vectors **offline only**: derive the
REMARKS parent and regenerate its sentences using the existing splitter, with
no sentence windows. All unaffected scores remain frozen to the reproduced
baseline. Deduplicate/tie-break exactly as before.

| Mode | Source rank before → after / 575 | Best cosine before → after | In ten afterward? |
|---|---:|---:|---|
| Parent only | **209 → 15** | .723635 → .767157 | No |
| Sentence only | **169 → 36** | .719652 → .760056 | No |
| Combined reference | **253 → 35** | .723635 → .767157 | **No** |

Combined tenth place stays .790486; target margin is -.023329. The original
combined top ten are identical in membership/order/scores, including the eight
reporting-center notification winners. This layout change alone would still
exclude the supporting document from the reference reranker.

The new best sentence is the initial UFO statement, now separated from the form
header: .760056 versus the old header-plus-statement .682756. The later
reassessment sentence remains essentially unchanged at .684144 (difference
within embedding-control tolerance). The complete REMARKS parent still wins
for the target at .767157. This does not resolve the isolated reassessment
sentence's dependence on earlier context or other semantic matching limits.

## Independent fixed-pool reranker comparison

Kept the original ten full-parent candidates plus the artificially appended
source in slot eleven. Original query and candidate order/identities are fixed.
The unchanged eleven-source control reproduces the prior forced-pool ranking
and every score **exactly**. Applying the layout rule changes only the one
matching source's input. All ten unaffected candidate scores remain **exactly
unchanged**.

| Measure | Original full page | REMARKS-only |
|---|---:|---:|
| Target rank | 8 / 11 | **1 / 11** |
| Target raw MiniLM score | -1.610603 | **3.162611** |
| Margin over fifth other candidate | -1.218196 | **+3.555018** |
| In hypothetical final five? | No | **Yes** |

Raw scores are logits, not probabilities. The treatment's hypothetical final
five are 00030, 00047, 00040, 00410 and 00046, all page 1. This ordering requires
manual inclusion of 00030 and is **not** the measured end-to-end search output.
The embedding experiment and reranking experiment are independent; no fresh
combined pipeline or wider candidate pool was scored.

## Findings and recommendation

The controlled comparison supports a material adverse effect from including
the layout's form/header/footer text **for this source and question**. Changing
only the source-preserving span improves its embedding similarity and makes
MiniLM prefer it over all fixed competitors. This is narrower than claiming
which header field caused the effect or establishing general temporal reasoning.

The result revises the prior ranking limitation: MiniLM failed with the full-page
fallback but succeeds on the same narrative without form material in this pool.
Candidate retrieval remains unresolved at the reference depth ten, even after
the layout change. A larger pool could introduce stronger ranking competitors;
the fixed-pool rank one does not predict a rank in a wider pool.

Keep this transformation experimental. Next freeze temporal/negation controls
around the REMARKS input (rejecting another-aircraft explanations, another
aircraft merely witnessing the sighting, later motion updates, different-event
reassessments). Then choose one separately designed candidate-generation probe,
such as uniform adjacent-sentence windows. Parent-only rank 15 suggests candidate
configuration also merits a later measured comparison; do not select a production
depth from this one development case. No new probe was run after observing scores.

## Verification and reproduction

Nine deterministic selector fixtures pass: three whitespace variants, a
nonmatching layout and five invalid/ambiguous matching layouts. Captured **41
actual runtime inputs**: 19 embedding inputs (query, existing spacing overlays,
original controls and new representations) and **22 MiniLM pairs**. Every token
sequence matches independent untruncated encoding; maxima are 210 embedding and
232 pair tokens. Verified eleven source assets and sixteen original references,
native PDF text, span reconstruction, exact retained evidence, hashes and asset
routes. Derived model inputs are recorded separately from original source text.

All nine database table/protected-file fingerprints and frozen script/design/
audit/reference/v7 hashes match before/after. Original labels, sources, stored
vectors/chunks, defaults and application code remain unchanged. No synthetic
semantic scoring, broad benchmark or application test-suite run. Diagnostic
assertions passed; FastAPI/httpx emitted its existing deprecation warning.

```sh
uv run python benchmarks/diagnostics/q36/remarks_layout.py
```

- [Script and layout selector](diagnostics/q36/remarks_layout.py)
- [Pre-scoring exact inputs and hashes](results/q36-remarks-layout/20261109T003150617489Z/frozen-inputs.json)
- [All ranks, inputs, scores, tokens, source checks and state fingerprints](results/q36-remarks-layout/20261109T003150617489Z/results.json)
- [Original supporting-page rendering](results/q36-initial-audit/20261109T001920883395Z/original-page.png)

Requires the unchanged local index, saved initial/forced-pool artifacts and cached
models. Outputs remain Git-ignored. Run was November 9 UTC / November 8 locally.
