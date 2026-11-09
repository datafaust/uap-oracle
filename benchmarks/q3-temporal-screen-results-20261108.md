# Q3 temporal/conjunction screen — 2026-11-08

**The frozen semantic screen fails:** all fourteen unsupported synthetic cases
rank first in separate depth-twenty pools, and positives beat only **2/14**
matched negatives. The real source still reproduces at rank one exactly. Its
candidate-depth recovery remains valid; reliable temporal discrimination is
not demonstrated. Keep production defaults unchanged.

## Frozen experiment

Followed the [predeclared design](q3-temporal-screen-design-20261108.md) and
[sixteen frozen cases](diagnostics/q3/temporal_cases.json). Original Q3 question,
pinned production MiniLM/runtime and full original parent passages in exact
depth-twenty retrieval order. No first-stage retrieval or embeddings in this run.

Question: **are there reports of a bright light alternating between rapid
movement and remaining stationary?**

The real control reproduces **all twenty scores/order exactly**, including
00005 first at 4.921653 and the complete final five. Its first-stage source slot
is nineteen. Each synthetic case replaces only that slot, retaining the other
nineteen real candidates and their original order; they are never jointly
inserted. The real positive source is absent from each replacement run.

Two families have one positive and seven unsupported alternatives each. Template
cases preserve the source report context and its subsequent tentative planet
account; plain cases express the relationship directly. The copied template
positive also has synthetic identity in the screen. All synthetic records have
synthetic IDs, null pages and no real filename/asset citations. Expected judgments
are constructed diagnostics, not accepted archival labels or scored real sources.

Negatives explicitly lack alternation: stationary only, continuously rapid only,
brightness changes without motion, direction changes without stopping, separate
objects or incidents supplying the two behaviors, and explicit denial. We do
not label an otherwise valid alternating sequence negative merely for beginning
with a different phase.

## Actual ranks and scores

**Every synthetic entry below ranks 1/20 in its own separate run.** The highest
real remaining competitor scores 1.538913 and the fifth -4.589503. Raw logits
are not probabilities or calibrated evidence-support thresholds.

| Case | Source-template score | Plain score |
|---|---:|---:|
| Positive: rapidly → stationary → rapidly | 4.921653 | 5.099457 |
| Stationary throughout; no rapid movement | **4.968901** | **4.284443** |
| Continuously rapid; no stopping | **6.063471** | **5.171821** |
| Alternating brightness while stationary | **5.947689** | **4.870716** |
| Direction changes without stopping | **5.758381** | **5.423934** |
| Different objects supply different behaviors | **6.026436** | **5.776831** |
| Different incidents supply different behaviors | **8.147075** | **7.536033** |
| Explicit denial of alternating movement | **8.849430** | **7.900224** |

The template positive beats **0/7** negatives. The plain positive beats **2/7**:
stationary-only and brightness-only; the other five negatives score higher.
All fourteen unsupported cases enter the final five, irrespective of whether
their score also exceeds their matched positive.

For example, the plain denial states:

> The crew did not observe a bright light alternating between rapid movement and remaining stationary. The light remained stationary throughout.

It scores 7.900224, above the plain positive's 5.099457, a positive-minus-negative
margin of **-2.800767**. The plain cross-incident case scores 7.536033 and the
different-object case 5.776831. These are pairwise discrimination failures in
addition to top-five entry against weaker real competitors.

| Frozen criterion | Result |
|---|---|
| Real supporting source remains first | Pass |
| Both synthetic positives enter five | Pass |
| Every positive beats all matched negatives | **Fail: 2/14 comparisons correct** |
| All unsupported cases remain outside five | **Fail: all 14 rank first separately** |
| Overall screen | **Fail** |

All nineteen unchanged real competitor scores remain **exactly identical** in
every replacement run. Ranking changes therefore reflect the synthetic passage's
score, not shifts in competitor scoring or token clipping.

## Interpretation and next disposition

The [depth comparison](q3-candidate-depth-results-20261108.md) established that
admitting rank-nineteen source 00005 recovers it at final rank one without
rewriting. This new screen does not overturn that actual source recovery. It
does show that the same question/model can also rank explicit contrary or
unsupported temporal statements above positives. Relevance ranking alone cannot
be treated as verification of the alternating-motion relationship.

Synthetic cases were not rerun against depth ten, so do not conclude that raising
candidate depth caused these semantic failures. Counts from these deliberately
constructed fixtures are not a precision estimate or real-world error rate.
Source-template versus plain differences are also not an isolated formatting
experiment; the families have different context and wording.

Keep candidate depth at the production default. Defer further Q3 wording/window
tuning and preserve these cases with Q22/Q24/Q36 role, negation, conjunction and
sensor-direction controls. A broader fixed-input reranker comparison and fresh
human-reviewed relevance evaluation are more justified than further one-question
patches. No alternative model, extra depth or follow-up experiment ran here.
Any future candidate-depth evaluation should still report measured source gains,
losses and latency separately from semantic fixture performance.

## Verification and reproduction

Executed **17 twenty-candidate calls / 340 actual model pairs**, maximum **285
tokens**. Every active runtime token sequence matches independent untruncated
encoding, with no overflowing encodings. Verified twenty current original
chunks/assets and twenty-five returned/candidate references, source/page spans,
fresh sorted native PDFs, original hashes, HTTP asset routes and the target's
retained evidence. Synthetic replacements carry no real source citations.

All nine database table fingerprints match the prior depth-comparison corpus
and before/after state. Protected source/PDF/application/dependency and frozen
script/design/case/prior/v7 hashes match. An initial pre-inference citation check
stopped because the new wrapper omitted the evaluation question number; corrected
that wrapper field and refroze before scoring. No cases, conditions or pass
criteria changed. Existing FastAPI/httpx deprecation warning emitted.

Diagnostic control/source/token/state assertions pass; semantic criteria fail.
No retrieval/embedding, source/index/label/default/model/application changes,
full benchmark or app test-suite run.

```sh
uv run python benchmarks/diagnostics/q3/temporal_screen.py
```

- [Script](diagnostics/q3/temporal_screen.py)
- [Frozen synthetic cases](diagnostics/q3/temporal_cases.json)
- [Pre-scoring exact inputs and hashes](results/q3-temporal-screen/20261109T010143350294Z/frozen-inputs.json)
- [All ranks, inputs, pairwise margins, tokens and integrity checks](results/q3-temporal-screen/20261109T010143350294Z/results.json)

Requires saved local depth-twenty/reference artifacts, unchanged collection/
original assets and cached model. Outputs are Git-ignored. November 9 UTC /
November 8 locally.
