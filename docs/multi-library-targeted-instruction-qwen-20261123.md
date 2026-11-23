# Targeted Qwen instruction experiment — 2026-11-23

**Recommendation: revert the instruction.** The trial fixes Q5 and improves
factual correctness and citation support without new abstentions, but Q5 and Q7
lose their explicit unverified-OCR caveats. Treat these as grounding regressions
under the user's revert condition. The final application prompt is restored
byte-for-byte; compact evidence and rank-balanced selection remain unchanged.
The trial's gains below are experimental results, not final runtime behavior.

## Controlled change and execution

Reviewed the [Q5 diagnosis](multi-library-compact-rank-qwen-20261123.md), frozen
questions, runner, scorer, prior judgments and available original sources.
Inserted exactly this text after the system prompt's first sentence:

> Answer the specific question using supported evidence. Avoid incidental names, dates, numbers, or other details unnecessary to the answer. Do not silently correct uncertain source text.

All existing instructions remained verbatim. No retrieval, selection, embedding,
OCR, database, schema or model-setting change was made. The unchanged runner
executed the frozen 15 questions sequentially through the real API route in an
isolated TestClient process: one real Qwen call each, no retries or warm-up.
Both databases used read-only transactions. No persistent service or source
document was modified; no merge, deployment or new PR was performed.

Model: `qwen3.8-27b-16k:latest`, digest
`3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843`;
temperature 0, context 16,384, output cap 1,536, thinking off, timeout 120 s.
The model settings, dataset hash, corpus snapshots, every search response,
selected full evidence, user payload and evidence byte counts match the latest
compact/rank baseline exactly. Only the system instruction differs. The existing
10,000-byte evidence cap remains intact (8,372–9,802 bytes per question).
All 131 selected passages and 150 candidates are unchanged. All 89 candidate PDF
routes passed hash checks; all 150 candidate page ranges resolved. All 11 answer
citation references resolve to selected evidence. Before/after corpus snapshots
match each other and the baseline. The new offline test verifies these controls.

## Before/after

Unchanged scorer and rubric; original-source support is distinct from citation-ID
validity. As in the baseline, OCR caveat omissions are scored separately from
factual correctness and substantive claim support.

| Metric | Latest baseline | Instruction trial |
| --- | --- | --- |
| Fully correct source-answerable answers | 6/12 | **7/12** |
| Full collective citation support | 6/7 generated | **7/7 generated** |
| FAA / Blue Book / cross fully correct | 3/4 / 2/4 / 1/4 | **3/4 / 3/4 / 1/4** |
| Previously fully correct answers preserved | Q1, Q2, Q4, Q6, Q7, Q10 | **6/6 factually correct** |
| Answered / abstained | 7 / 8 | **7 / 8**, same questions |
| Corpus-answerable questions abstained | 5/12 | **5/12**, same retrieval misses |
| Newly unnecessary context-level abstentions | — | **0** |
| Correct insufficient/ambiguous rationales | 3/3 | **3/3** |
| Generated OCR answers omitting explicit OCR caveat | 1/4 (Q10) | **3/4 (Q5, Q7, Q10)** |

There are no factual-correctness regressions under the frozen rubric. There are
two new uncertainty-qualification regressions. Keeping these separate avoids
changing the rubric to conceal either the Q5 improvement or the caveat losses.
Five corpus-answerable abstentions (Q3, Q8, Q9, Q11, Q12) still reflect missing
required retrieval sources; no newly declined supported answer was observed.

| Q | Review of trial |
| --- | --- |
| 1 | Correct flashing behavior, above FL370 and 10–15 NM. Extra heading/position still present and supported. |
| 2 | Correct 1–2 meter diameter and eastbound direction; both FAA citations supported. |
| 3 | Same SWA986 retrieval miss and abstention. |
| 4 | Correct ATC radar versus TCAS distinction. |
| 5 | Newly factually correct/supported laboratory answer; loses OCR caveat. |
| 6 | Correct silhouette, flash, felt hand burn and insufficient-data conclusion; retains OCR caveat. |
| 7 | Correct 1 hour 23 minutes; loses OCR caveat. |
| 8 | Same Evanston activity/Bootes retrieval miss and abstention. |
| 9 | Same missing SWA986 comparison and abstention. |
| 10 | Correct radar/TCAS and insufficient-data comparison; OCR caveat still absent. |
| 11 | Same missing SWG615 comparison and abstention; sketch remains selected. |
| 12 | Same missing N809T comparison and abstention. |
| 13 | Correct speed abstention; does not substitute unrelated Fairbanks speed. |
| 14 | Correct shared-identity abstention; supporting dates/locations agree. |
| 15 | Correct ambiguous-referent abstention. |

Q5 now says: “The analysis recommended contacting the Applied Physics Laboratory
of Johns Hopkins University for a possible identification.” It cites the same
three near-duplicate analysis pages. It omits the fort, address and missile
elaboration entirely; neither “Fort Wiles” nor an unsupported correction to
“Fort Miles” appears. This fixes the demonstrated fidelity error. However, its
previous unverified-OCR qualification disappears, as does Q7's. Q6 retains the
qualification; Q10's omission already existed. The copies are not independent
corroboration. These results do not demonstrate safe handling of a question
specifically requesting a damaged name.

Rechecked generated claims against their exact cited passages and visually
compared FAA originals F00252/F00626/F00368/F00611 and Blue Book Delaware analysis
page 2, Harmon card and Oregon City card. Q1's callsign is still present only in
the question/original header, not its model passage; that representation gap
remains. Raw valid evidence IDs still appear in some abstention reasons despite
the existing prose-only instruction; these are not structured API citations.

## Requested details and separate date probe

The frozen replay preserves requested names (Q5's full laboratory/university),
altitude/distance (Q1), diameter/direction (Q2) and duration (Q7). Q7's date is in
the question but its requested unknown is duration; omitting that date is not a
factual regression. To explicitly test a date request, after all 15 calls finished
and before reverting, ran one additional sequential generation-only probe using
Q7's exact selected evidence and library statuses, with no new retrieval:

> On what date did the Oregon City record card say the observation occurred, and how long did it last?

Qwen answered **18 November 1957, 1 hour and 23 minutes**, with the correct Oregon
City citation. This matches the original card and confirms necessary dates and
measurements can survive an explicit request in this example. It again omits the
OCR caveat. This one probe is outside all 15-question metrics, has no paired
baseline, and is not a generalization claim. Total real inference: 15 frozen
requests plus this one probe, all sequential.

## Artifacts, reproduction and tests

Raw outputs remain Git-ignored:

- `data/evaluations/multi-library-targeted-instruction-20261123/live/run.json`
  SHA-256 `9d76a316024e8bd8bfd8c0f311da4028d8717e408e8684b39d2ba8a173e50eca`.
- Same directory, `date-probe.json`: SHA-256
  `f05514827dd02254b32821b979daf945b2442f7d1b3fa57868252fd7226f4269`.

Fresh [judgments](../benchmarks/multi_library/instruction_reviews.json) bind to
the trial hash; [metrics](../benchmarks/multi_library/instruction_metrics.json)
come from the unchanged scorer. The trial run records the experimental
`answering.py` hash and exact prompt despite the final revert. To repeat the
trial, temporarily insert the exact sentence above and use a new ignored output
directory with the existing command:

```sh
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@localhost:5434/uap_bluebook_pilot \
  .venv/bin/python benchmarks/multi_library/run.py \
  --output data/evaluations/multi-library-targeted-instruction-repeat

.venv/bin/python benchmarks/multi_library/score.py \
  --run data/evaluations/multi-library-targeted-instruction-20261123/live/run.json \
  --reviews benchmarks/multi_library/instruction_reviews.json \
  --output benchmarks/multi_library/instruction_metrics.json

.venv/bin/pytest -q tests/test_ask.py tests/test_ask_schemas.py \
  tests/test_library_routing.py benchmarks/multi_library/test_selection.py \
  benchmarks/multi_library/test_benchmark.py benchmarks/multi_library/test_instruction.py
```

Focused checks after revert: **110 passed**, one existing Starlette/httpx
deprecation warning. Both historical saved-run guards and the new controlled
instruction comparison executed with local raw artifacts present; they skip
when required ignored runs are unavailable and never invoke Qwen. `git diff
--check` passed. Median / nearest-rank p95 total latency: 5.40 / 42.05 s; one
request per exposed question is not a stable performance measurement.

The numerical accuracy/support criterion improves, but preserved grounding
qualifications regress. Revert rather than broaden the requested minimal change
or tune again on this exposed set. No claim is made that the reverted runtime
retains the trial's Q5 improvement. The prior evidence-selection gains and their
known OCR/retrieval limitations remain the final runtime baseline.
