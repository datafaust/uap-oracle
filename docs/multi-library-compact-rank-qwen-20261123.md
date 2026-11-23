# Compact evidence + rank-balanced Qwen replay — 2026-11-23

**Full answer correctness improved from 5/12 to 6/12; expected-source retention
improved from 11/14 to 14/14. All five previously correct answers remain correct.
The complete success criterion is not met: cross-library correctness stays 1/4,
and one new answer repeats a source OCR error, reducing full citation support
from 5/5 generated answers to 6/7.** No merge or deployment is part of this work.

## Implementation and decision

Implemented the winning [offline strategy](multi-library-evidence-selection-20261123.md)
in `answering.py`: compact model projection, shared exact JSON serializer for
selection and prompt construction, rank rounds 1–5 across libraries, smaller
serialized items first at equal rank, then stable collection/evidence ID ties.
Whole passages and stable citation IDs are unchanged. The projection retains
library/filename, title, PDF page range, extraction status, derived-PDF status,
case/object identities, case/PDF page numbers and OCR verification status.
Full Evidence objects, including document/chunk IDs, scores, hashes, original
JPG provenance and all source links, remain unchanged in backend/API responses.
Question, library statuses, system prompt and schema remain outside the existing
10,000-byte evidence-only cap. API evidence may exceed that cap; compact model
evidence cannot. Single-library requests retain rank order and top-five retrieval,
using the same compact representation and whole-item budget.

Retrieval Top-K, ranking, embeddings, OCR, databases, model settings, system
instructions and citation validation are unchanged. The original allocator is
frozen inside the offline experiment so its four historical controls remain
reproducible after the runtime replacement; only the historical `answering.py`
implementation-hash guard is intentionally exempted. Other implementation and
raw-run/dataset hash guards remain. Runtime selection/serialization matches the
winning experiment on every frozen question, including reversed library order.

## Run and integrity

Executed the real API route through the existing isolated TestClient runner,
sequentially, with one real Qwen call per question, no retries or warm-up.
Both libraries were selected for every request, FAA then Blue Book.
The unchanged model was `qwen3.8-27b-16k:latest`, digest
`3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843`,
temperature 0, context 16,384, output cap 1,536, thinking off.
Exact model settings, corpus snapshots and every search response (including
passage text, ranks, scores and full provenance) matched the original baseline.
Both databases used read-only transactions and snapshots matched before/after.
Persistent services and production data were not changed.

Ignored raw output: `data/evaluations/multi-library-compact-rank-20261123/live/run.json`.
SHA-256: `a0afb7a155744724641572a9b673dba828a660fee275afb439ea1c7a3c05107d`.
The raw file records exact prompts/output, full provenance, per-candidate compact
bytes, model evidence bytes, API evidence bytes and retrieval/provider/total timing.
Fresh [judgments](../benchmarks/multi_library/compact_rank_reviews.json) are bound
to that hash; [metrics](../benchmarks/multi_library/compact_rank_metrics.json)
reuse the original scorer and rubric. Partial Q5 is excluded from full correctness.

Every selected full evidence record equals its original validated search record
plus stable citation ID; exact compact prompt suffix and UTF-8 byte counts were
checked. All prior citation IDs remain selected. No cross-library leakage or
budget violations occurred. All 89 unique candidate PDF routes returned matching
hashes; all 150 candidate page ranges were valid. Source JPG hashes for expected
Blue Book labels were checked by the runner. API links and provenance remain
available to the existing frontend; no new browser/UI run is claimed.

## Comparison

| Metric | Original baseline | Compact/rank replay |
| --- | --- | --- |
| Fully correct source-answerable answers | 5/12 | **6/12** |
| FAA / Blue Book / cross fully correct | 2/4 / 2/4 / 1/4 | **3/4 / 2/4 / 1/4** |
| Partially correct generated answers | 0 | 1 (Q5) |
| All insufficient/ambiguous reasons fully correct | 2/3 | **3/3** |
| Full collective citation support | 5/5 generated | **6/7 generated**, Q5 partial |
| Citation references resolving to selected evidence | 7/7 | 11/11 |
| Retrieved expected-source occurrences retained | 11/14 | **14/14** |
| All expected sources selected, answerable questions | 6/12 | **7/12** |
| Selected passages (FAA / Blue Book) | 90 (75 / 15) | **131 (71 / 60)** |
| Per-question passage count | 6 | 8–10 |
| Model evidence UTF-8 bytes | 8,004–9,978 | **8,372–9,802** |
| Median / nearest-rank p95 total latency | 6.18 / 43.25 s | **5.26 / 41.69 s** |
| Q2–Q15 median / p95 latency | 6.14 / 8.99 s | **5.21 / 7.48 s** |

One request per question is not a stable performance distribution; n=15 p95 is
the maximum, with a slow first call in both runs. Latency includes local route
and observation overhead, excludes subsequent asset checks and browser/network
latency. No controlled speedup or generalization claim follows from this run.

| Q | Passages | Evidence bytes | Total s | Answer/source review |
| --- | --- | --- | --- | --- |
| 1 | 9 | 8,831 | 41.69 | Newly fully correct: flashing lights, above FL370, 10–15 NM; F00252 cited. |
| 2 | 8 | 9,541 | 5.80 | Remains fully correct; both Navy/orb citations supported. |
| 3 | 8 | 9,627 | 4.44 | Abstains; SWA986 still absent from retrieval. |
| 4 | 8 | 9,078 | 4.86 | Remains fully correct; rank-5 radar source retained and cited. |
| 5 | 10 | 9,155 | 7.07 | Laboratory analysis retained; correct requested laboratory, but extra launch-site name repeats OCR error. Partial. |
| 6 | 9 | 9,405 | 5.54 | Remains fully correct; Harmon card and OCR caveat supported. |
| 7 | 9 | 9,206 | 5.16 | Remains fully correct; now includes unverified-OCR caveat. |
| 8 | 9 | 9,360 | 4.80 | Abstains; Evanston activity/Bootes page still absent. |
| 9 | 9 | 9,165 | 4.91 | Abstains; requested SWA986 half of comparison absent. |
| 10 | 8 | 9,391 | 7.48 | Correct supported comparison; drops baseline OCR caveat. |
| 11 | 9 | 9,802 | 5.26 | Sketch retained at rank 3; abstains because SWG615 still absent. |
| 12 | 9 | 8,372 | 4.75 | Abstains; N809T still absent. |
| 13 | 9 | 8,673 | 7.24 | Correct speed abstention; distinguishes unrelated Fairbanks speeds. |
| 14 | 8 | 9,377 | 6.48 | Both expected sources retained; correct abstention, fixes Harmon-as-person rationale. |
| 15 | 9 | 8,977 | 5.14 | Correct ambiguous-referent abstention. |

## Claim review, regressions and limits

Visually checked original FAA PDFs F00252, F00626, F00368 and F00611 and original
Blue Book Delaware analysis page 2, Harmon card and Oregon City card against the
new answers and their cited passages. These cover every generated answer's
substantive claims collectively. Q5 cites three near-duplicate analysis copies;
they do not establish independent corroboration. Its requested laboratory is
correct, and the tentative identification, address and inquiry conditions match
the original. However, it adds **“Fort Wiles”**, copied from damaged OCR where the
original reads **“Fort Miles.”** This is a source-fidelity failure despite valid
citation IDs and an explicit unverified-OCR caveat. We do not silently repair OCR
or count Q5 as fully correct/supported to satisfy the success criterion.

Q10 retains factual/citation correctness but loses its prior OCR caveat; Q7 gains
that caveat. This follows the original rubric, which tracks uncertainty omissions
separately from factual correctness. Q13/Q14 abstention reasons embed raw valid
evidence IDs despite the existing prose-only instruction; these are not structured
API citations. No answered comparison asserts that the incidents corroborate one
another or describe the same object.

Q1 succeeds despite the passage still lacking SWG615's callsign: the cited
original header confirms it, but model context alone cannot verify that identity.
This successful replay does not close the representation gap. Five answerable
questions remain blocked by top-five retrieval; Q11 also has damaged sketch OCR.
Seven of 21 expected-source occurrences never reached retrieval. More retained
context cannot recover them. Size tie-breaking favors short text at equal rank,
and useful long passages may still be skipped. Single-library routing, empty
results, provider failures, citations and asset links pass focused tests, but no
new live single-library generation benchmark was run. This is an exposed,
agent-reviewed development set, not independently adjudicated or held out.

## Reproduction and tests

```sh
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@localhost:5434/uap_bluebook_pilot \
  .venv/bin/python benchmarks/multi_library/run.py \
  --output data/evaluations/multi-library-compact-rank-repeat

.venv/bin/python benchmarks/multi_library/score.py \
  --run data/evaluations/multi-library-compact-rank-20261123/live/run.json \
  --reviews benchmarks/multi_library/compact_rank_reviews.json \
  --output benchmarks/multi_library/compact_rank_metrics.json

.venv/bin/pytest -q tests/test_ask.py tests/test_ask_schemas.py \
  tests/test_library_routing.py benchmarks/multi_library/test_selection.py \
  benchmarks/multi_library/test_benchmark.py
```

Use a new ignored output directory and fresh hash-bound judgments for any new
live run. Saved-run tests skip when their ignored inputs are absent; they never
call Qwen. The offline comparison CLI still reproduces the four historical
strategies using the saved baseline. Raw runs/comparison payloads remain ignored.

Executed focused suite: **109 passed**, one existing Starlette/httpx deprecation
warning. `git diff --check` passed. Both saved-run guards executed with local raw
inputs present.
