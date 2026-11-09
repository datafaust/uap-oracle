# Q3 candidate depth 10 versus 20 — 2026-11-08

**Depth twenty recovers original supporting 237UAP00005.pdf at final rank one.**
Its first-stage rank remains 19; the ten-candidate cutoff had excluded it. The
depth-ten control reproduces exactly and all ten shared MiniLM scores remain
exactly unchanged. No query/source/model rewriting or manual insertion is used.

## Frozen experiment

Followed the [predeclared design](q3-candidate-depth-design-20261108.md): two actual
local `/api/search` calls, original Q3 question, final limit five, candidate depths
10 and 20. Baseline-013 narrative-sentence retrieval, aviation glossary/hint,
follow policy, reviewed spacing, pinned embedding/MiniLM models and token-safe
575-document corpus stay fixed. Context is off. No third depth was tried.

Question: **are there reports of a bright light alternating between rapid
movement and remaining stationary?**

Reconstructed the full first-stage ordering, matching all 575 initial-audit
document ranks and scores within 1e-6. Both pools are exact prefixes of that
ordering. Source 00005 remains nineteenth. MiniLM receives the full original
narrative, including the second reporter's tentative planet account; its
initial rapid/stationary/rapid sentence and source attribution remain intact.

## Actual endpoint results

| Candidate depth | Initial source rank | Source reranked rank | Raw source logit | Margin over fifth other candidate | In final five? |
|---|---:|---:|---:|---:|---|
| 10 | 19, excluded | Not scored | — | — | No |
| 20 | 19, admitted | **1** | **4.921653** | **+9.511156** | **Yes** |

Raw scores are logits, not probabilities. All ten shared-candidate scores are
**exactly unchanged** (maximum difference 0.0), as are the depth-ten control
scores versus the saved reference. Source recovery comes from admitting new
candidates, not changing how shared passages score. Both requests return 200.

| Final rank | Depth ten | Depth twenty |
|---|---|---|
| 1 | 237UAP00277.pdf | **237UAP00005.pdf — supporting source** |
| 2 | 237UAP00482.pdf | 237UAP00112.pdf |
| 3 | 237UAP00481.pdf | 237UAP00343.pdf |
| 4 | 237UAP00616.pdf | 237UAP00380.pdf |
| 5 | 237UAP00523.pdf | 237UAP00618.pdf |

All twenty-depth final results are newly admitted candidates (first-stage ranks
19, 15, 18, 17 and 11). The previous first result becomes sixth, raw logit
-4.589503; that is the fifth other competitor used for the source's margin.

## New final-five passage review

All references are PDF page 1. These are assistant support notes, not new labels.

1. **00005**, score 4.921653: full source narrative explicitly states a bright
   light `moves rapidly then is stationary then moves` / `rapidly again`.
   The subsequent AAL197 account tentatively says probably a planet; neither
   statement is silently removed or converted to an established finding.
2. **00112**, 1.538913: bright yellow lights `alternating in brightness and
   number`, `near stationary`. This is brightness/number variation, not explicit
   rapid/stationary/rapid motion.
3. **00343**, .299051: bright light `turning and then stationary at times`.
   This is a closer partial motion match, but rapid movement and the complete
   requested sequence are not explicitly established in the passage.
4. **00380**, -1.385928: `bright lights orbiting and stationary`, with an asserted
   StarLink map correlation. It does not explicitly establish the full sequence
   for one light; retain source attribution rather than asserting identification.
5. **00618**, -2.448242: `RAPIDLY MOVING DIM AND BRIGHT LIGHTS`, no stated stationary
   interval.

The result recovers one labeled source; it is not a judgment that all five are
fully relevant. Full returned passages are saved in the response artifact. The
[initial audit](q3-initial-audit-20261108.md) contains the exact source chunk and
depth-ten passages.

## Disposition

This demonstrates a **Q3 candidate-cutoff recovery** under the unchanged reference
configuration. It does not prove general temporal understanding or justify a
global candidate-depth change. Unlike Q24/Q36's initial forced-source failures,
the unchanged full narrative succeeds here when admitted against actual deeper
competitors. No additional forced-pool test is needed to establish that outcome.

Next, freeze a temporal/conjunction screen using the unchanged question and
source preparation: stationary-only, rapid-only, brightness changes without
motion, direction changes without stopping, separate objects/incidents supplying
the behaviors, and explicit denial versus the positive sequence. Require
positive-over-negative preference and no unsupported promotions; synthetic
cases carry no real citations. Source recovery alone is insufficient, especially
given the other new leaders' partial feature matches.

If that screen passes, evaluate candidate depth more broadly on fixed reviewed
labels and fresh cases, reporting losses as well as gains and measured latency.
Historical larger-pool tests had mixed results. Production defaults stay unchanged;
no all-question score or global improvement is claimed. No follow-up screen or
additional inference condition was run in this task.

## Integrity and timing

Verified all **twenty candidates** against current chunks/documents/page spans,
fresh sorted native PDF text, original hashes and HTTP original-asset routes.
Captured **30 actual MiniLM pairs**: every active token ID equals independent
untruncated encoding, zero overflowing encodings, maximum **285 tokens**.
Supporting evidence remains in the complete returned source passage.

All nine database table/protected-file fingerprints and frozen script/design/
initial-audit/reference/v7 hashes match before/after. Corpus tables also match the
initial Q3 audit. No source/index/label/model/default/application changes or
application test-suite run. Actual endpoint, source/token/state/control assertions
pass. Existing FastAPI/httpx deprecation warning emitted.

Single instrumented request times were 1,121 ms and 1,442 ms, with model
initialization outside the calls. These sequential observations are not repeated
load tests or a clean latency comparison; shared scores, not timing, isolate
the ranking change here.

```sh
uv run python benchmarks/diagnostics/q3/candidate_depth.py
```

- [Script](diagnostics/q3/candidate_depth.py)
- [Pre-scoring design/input hashes](results/q3-candidate-depth/20261109T005742290082Z/frozen-inputs.json)
- [Actual responses, scores, token IDs and integrity fingerprints](results/q3-candidate-depth/20261109T005742290082Z/results.json)

Requires unchanged local index, saved reference/initial audit and cached models.
Outputs remain Git-ignored. November 9 UTC / November 8 locally.
