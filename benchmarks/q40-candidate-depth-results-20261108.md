# Q40 candidate depth 10 versus 15 — 2026-11-08

Increasing only Q40's candidate depth to 15 recovers the original supporting
source, `237UAP00108.pdf`, **at final rank 1**. The final result limit stays five.
Its first-stage rank remains 12; the ten-candidate cutoff had excluded it from
MiniLM. Once included, MiniLM favors its white-and-orange pulsating-light account.

## Frozen controls

Followed the [predeclared design](q40-candidate-depth-design-20261108.md): two
actual `/api/search` requests, candidate depths 10 and 15, identical original Q40
wording, 575-document token-safe corpus, BGE-small and pinned MiniLM models,
narrative-plus-sentence retrieval, glossary/hint/policy/spacing settings and
final limit five. Context is off. No additional depths or tuning were tried.

The complete first-stage ordering reproduces the saved top ten and confirms
the original source at rank 12. Both pools are exact prefixes of that ordering.
The depth-ten result and candidate scores reproduce baseline 013.

## Actual results

| Candidate depth | Source initial rank | Source reranked rank | In final five? | HTTP status |
|---|---:|---:|---|---:|
| 10 | 12, excluded | Not scored | No | 200 |
| 15 | 12 | **1** | **Yes** | 200 |

| Final rank | Depth 10 | Depth 15 |
|---|---|---|
| 1 | 00239: pulsating, no colors | **00108: white and orange pulsating lights** |
| 2 | 00137: red/green/white | 00239 |
| 3 | 00138: red/green/white | 00137 |
| 4 | 00292: white lights brightening | 00138 |
| 5 | 00221: white lights maneuvering | 00292 |

The source's MiniLM raw score is 3.496607; the previous first result scores
-1.904368. Raw model scores are not probabilities. All ten shared candidates
have **exactly unchanged MiniLM scores** across the conditions (maximum difference
0.0). Rank changes come from admitting the newly scored supporting source,
not shifts in shared-candidate scoring.

This demonstrates a candidate-cutoff recovery for Q40. It does not explain all
causes of the dense source rank 12, validate every other final passage or show
that increasing candidate depth helps the full benchmark.

## Source integrity, tokens and timing

Verified all 15 candidate chunks against their document/page ranges, reconstructed
page spans, original asset hashes and working PDF asset routes. Both actual
requests succeeded. Captured all 25 actual MiniLM query/passage pairs; active
token IDs equal untruncated encodings, with maximum pair length 124 tokens.
All nine database table fingerprints and protected source/asset/application/
dependency/input files remain unchanged. The frozen design, script and v7 label
hashes also match. No label, source, index, application or default changes.

One instrumented sequential call per condition took 839 ms and 908 ms respectively,
including HTTP-client handling and token-capture checks, with model initialization
outside the timed calls. This is not a repeated performance comparison or load
test. Only the two Q40 requests ran; there is no new all-question benchmark or
aggregate score claim. Application tests were not rerun for this diagnostic;
actual source/control/token/state assertions passed.

## Disposition and reproduction

Keep production candidate depth at its current default. This result supports
including depth 15 in a later fixed-label full-benchmark comparison, measuring
both recovered evidence and any losses from additional competitors. Earlier
larger-pool experiments produced mixed results, so one recovery does not justify
a global change. Raising only the final result count would not have helped
while this source remained outside the ten-candidate pool.

```sh
uv run python benchmarks/diagnostics/q40/candidate_depth.py
```

- [Frozen design](q40-candidate-depth-design-20261108.md)
- [Script](diagnostics/q40/candidate_depth.py)
- [Actual responses, scores, token inputs and fingerprints](results/q40-candidate-depth/20261108T235137179074Z/results.json)

Saved at `2026-11-08T23:51:37.179074+00:00`. Generated artifacts remain local
and Git-ignored; re-execution requires the unchanged local index and cached models.
