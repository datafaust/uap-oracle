# Q36 unchanged-source forced-pool check — 2026-11-08

**The supporting source finishes eighth of eleven, below the final-five cutoff.**
Manually admitting 237UAP00030.pdf does not recover Q36 with the current full-page
input and MiniLM. The control and all ten shared scores reproduce exactly.

## Experiment

Followed the [frozen two-call design](q36-forced-pool-design-20261108.md):
original question, pinned production MiniLM revision/runtime and the same ten
saved full parent passages in original retrieval order. First reproduced the
ten-candidate control; then appended the unchanged supporting parent as slot 11.
No candidate was removed, shortened or rewritten. No fresh retrieval or embedding.

Question: **Are there reports where a crew initially described a UFO but later
considered it likely to be another identified flight?**

The source's actual measured first-stage rank remains **253/575**. Slot 11 is
an artificial diagnostic insertion, not an improved candidate-retrieval rank.

## Actual results

| Measure | Result |
|---|---:|
| Control maximum difference from saved MiniLM scores | 0.0 |
| Shared-candidate maximum score difference after insertion | 0.0 |
| Supporting source's forced-pool rank | **8 / 11** |
| Supporting source's raw MiniLM score | **-1.610603** |
| Fifth original competitor's score | -0.392407 |
| Target margin against fifth competitor | **-1.218196** |
| Target in hypothetical final five | **No** |

Raw scores are logits, not probabilities. Final five remain exactly unchanged:

| Rank | PDF, all page 1 | Raw MiniLM score |
|---|---|---:|
| 1 | 237UAP00047.pdf | 1.509154 |
| 2 | 237UAP00040.pdf | 1.425955 |
| 3 | 237UAP00410.pdf | 0.706711 |
| 4 | 237UAP00046.pdf | 0.450330 |
| 5 | 237UAP00143.pdf | -0.392407 |
| 6 | 237UAP00134.pdf | -0.409826 |
| 7 | 237UAP00252.pdf | -1.596015 |
| **8** | **237UAP00030.pdf — supporting source** | **-1.610603** |
| 9 | 237UAP00043.pdf | -1.809765 |
| 10 | 237UAP00439.pdf | -3.396182 |
| 11 | 237UAP00300.pdf | -4.655469 |

The [initial audit](q36-initial-audit-20261108.md) includes verbatim final-five
passages and source evidence. None of those five supplies the required later
reassessment. The target still contains both its initial UFO report and the
crew's later tentative SWA814/B737 explanation, including the header/footer
material retained by the unknown-layout fallback.

## Interpretation and next step

Q36 exhibits **both candidate-generation and conditional ranking limitations**
under the tested configuration: the source is excluded at rank 253, and when
manually supplied is still eighth. Better candidate retrieval alone is therefore
insufficient for this fixed pool/current text. This is not a claim that every
possible pool, model or source representation would behave identically.

Next, separately test the documented layout hypothesis: compare unchanged
full-page input against a deterministic verbatim REMARKS-only span. Apply one
rule consistently across matching layouts, hold the question/model fixed and
keep embedding-retrieval effects separate from fixed-pool reranker effects.
Do not combine this with query rewriting or sentence windows. Even a recovery
would require later temporal/negation/other-aircraft controls before promotion.
Header dilution remains unproven by this run; no additional probe was performed.

## Verification and artifacts

Two scoring calls, **21 actual model pairs**, maximum **232 tokens**. Every
actual token sequence equals its independent untruncated encoding. All eleven
source chunks/page spans, native PDF text, original hashes and local asset
routes verify (16 returned/candidate references, eleven unique assets). The
database table fingerprints also match the initial audit's corpus state.

All nine database table/protected-file fingerprints and frozen script/design/
reference/audit/v7 hashes match before/after. No source, labels, index, model,
production inputs/defaults or database changes; no synthetic probes, full
benchmark or application test-suite run. Diagnostic assertions passed. A
FastAPI/httpx deprecation warning was emitted.

```sh
uv run python benchmarks/diagnostics/q36/forced_pool.py
```

- [Script](diagnostics/q36/forced_pool.py)
- [Pre-scoring inputs and hashes](results/q36-forced-pool/20261109T002516314709Z/frozen-inputs.json)
- [Exact rankings, passages, tokens, citation checks and fingerprints](results/q36-forced-pool/20261109T002516314709Z/results.json)

Requires the saved local initial audit/reference, unchanged collection/original
assets and cached model. Outputs are Git-ignored. Execution was November 9 UTC /
November 8 locally. This result is a diagnostic failure, not a benchmark recovery.
