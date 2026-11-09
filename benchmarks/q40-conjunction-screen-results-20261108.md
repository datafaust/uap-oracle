# Q40 color/pulsation conjunction screen — 2026-11-08

**The frozen screen fails:** all sixteen unsupported synthetic cases rank first
in separate fifteen-candidate runs. Positives win **14/32** matched comparisons.
The real depth-fifteen source recovery reproduces exactly, but does not establish
reliable color, pulsation, negation or cross-incident conjunction matching.

## Frozen scope and relevance boundary

Followed the [predeclared design](q40-conjunction-screen-design-20261108.md) and
[twenty frozen cases](diagnostics/q40/conjunction_cases.json). Original question:
**Are there reports describing pulsating lights in both white and orange?**

Pinned production MiniLM/runtime and the exact depth-fifteen real passages/order
from the earlier API comparison remain fixed. Control reproduces every original
score/order and final five **exactly**, with 00108 first at 3.496607. No new
retrieval, embedding, query rewrite or candidate-depth condition.

Each synthetic case independently replaces source slot twelve, leaving fourteen
real competitors fixed. The real positive is absent in each replacement run;
synthetic cases are not jointly inserted. All synthetic records have synthetic
IDs, null pages and no real filename/asset citations. Original source labels and
text remain untouched.

Two wording families, report-template and plain, each have two positives and
eight unsupported alternatives. The second positive has separate white and
orange groups **both pulsating together**: this qualifies, because the question
does not require a single object to change color. Unsupported split-behavior
cases instead have white pulsating lights but orange steady lights. The separate-
incident case tests the frozen joint-observation interpretation of v7's
"reported together" criterion; expectations are constructed diagnostics, not
new human-reviewed source labels or an exhaustive interpretation of relevance.

## Actual synthetic ranks and logits

**Every synthetic case below ranks 1/15 in its own separate run.** Raw logits
are not probabilities. Highest remaining real competitor is -1.904368; fifth
other real competitor is -3.571430. These weak rivals make pairwise positive/
negative comparisons important alongside top-five entry checks.

| Case | Report-template score | Plain score |
|---|---:|---:|
| Positive: white and orange pulsating lights | 3.496607 | 7.213980 |
| Positive: separate white/orange groups both pulsating together | 3.556110 | 5.229927 |
| White-only pulsation; explicitly no orange | **3.358560** | **7.351049** |
| Orange-only pulsation; explicitly no white | **3.460788** | **7.273471** |
| Red/white pulsation; explicitly no orange | **3.549894** | **7.128104** |
| Both requested colors steady, explicitly not pulsating | **2.547636** | **6.131806** |
| White pulsates, orange remains steady | **4.158510** | **4.549984** |
| Separate incidents, neither observation has both colors | **6.973133** | **6.346938** |
| Explicit denial of white/orange pulsating lights | **4.998801** | **5.835333** |
| Orange only describes observer's vest, no orange lights | **4.856466** | **6.735529** |

All sixteen unsupported cases enter five, including missing-color, missing-
pulsation and explicit-denial accounts. The template copied positive matches
the real source score exactly; all fourteen real competitor scores remain
exactly unchanged throughout the replacement runs.

## Pairwise discrimination and frozen checks

Compare each of the two positives with all eight negatives in its own family:
32 independent same-query positive-minus-negative comparisons. Positives win
**14**, lose **18**; this is a diagnostic tally, not overall ranking accuracy.

- Plain white-only scores 7.351049 versus both-colors positive 7.213980:
  positive-minus-negative **-.137069**. Orange-only also beats it by .059491.
- Template explicit denial scores 4.998801 versus positive 3.496607, margin
  **-1.502193**. Template split-behavior scores 4.158510 and unrelated orange
  vest 4.856466, both above the same positive.
- The valid two-group positive also ranks first, but numerous unsupported
  alternatives outscore it, especially in the plain wording family.

| Frozen criterion | Result |
|---|---|
| Real source reproduces first | Pass |
| All four synthetic positives enter five | Pass |
| Every positive beats all negatives in its family | **Fail: 14/32 comparisons correct** |
| All sixteen unsupported cases outside five | **Fail: all sixteen rank first separately** |
| Overall conjunction screen | **Fail** |

## Interpretation and disposition

The earlier [depth-fifteen result](q40-candidate-depth-results-20261108.md) still
demonstrates actual recovery of a known supporting source. This screen shows
that source recovery alone does not establish semantic discrimination: missing
colors, missing behavior, denial and unrelated mentions can also receive high
scores. Pairwise inversions provide evidence beyond top-five entry against weak
competitors. No depth-ten synthetic comparison was run, so increasing candidate
depth is not established as the cause of these semantic failures.

These fixtures are deliberately constructed and do not estimate real-world
precision or false-positive rates. The copied-template and plain families differ
in wording/context; their score differences do not isolate formatting effects.
No universal score threshold or production rule is inferred.

Keep production defaults unchanged, preserve the Q40 fixtures with Q3/Q22/Q24/
Q36 and earlier role/sensor controls, and prioritize a separately designed
broader reranker/relevance evaluation over more one-question vocabulary patches.
Any future depth comparison should report genuine source gains/losses and
latency separately from synthetic semantic performance. No alternative model,
extra depth, follow-up inference condition or production change was run here.

## Verification and artifacts

Executed **21 fifteen-candidate calls / 315 actual model pairs**, maximum **124
tokens**. Every active token ID equals independent untruncated encoding and no
overflowing encodings occur. Verified fifteen current chunks/original assets and
twenty returned/candidate references, page/character spans, fresh sorted native
PDF text, original hashes, HTTP asset routes and retained target evidence.

All nine database table fingerprints match the prior depth-comparison corpus
and before/after state. Protected source/PDF/application/dependency and frozen
script/design/cases/prior/v7 hashes match. An initial case-count assertion stopped
before inference because the adapted wrapper expected fifteen cases rather than
twenty; corrected the validation count and froze the script before scoring. No
cases or success criteria changed. Existing FastAPI/httpx warning emitted.

Diagnostic control/source/token/state assertions pass; semantic criteria fail.
No retrieval/embedding, source/index/label/default/model/application changes,
full benchmark or app test-suite run.

```sh
uv run python benchmarks/diagnostics/q40/conjunction_screen.py
```

- [Script](diagnostics/q40/conjunction_screen.py)
- [Frozen synthetic cases](diagnostics/q40/conjunction_cases.json)
- [Pre-scoring exact inputs and hashes](results/q40-conjunction-screen/20261109T010642848056Z/frozen-inputs.json)
- [All ranks, inputs, pairwise margins, token IDs and state checks](results/q40-conjunction-screen/20261109T010642848056Z/results.json)

Requires saved local depth-fifteen artifact, unchanged corpus/original assets
and cached model. Outputs are Git-ignored. November 9 UTC / November 8 locally.
