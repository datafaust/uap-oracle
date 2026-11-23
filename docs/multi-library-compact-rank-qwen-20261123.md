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

## Diagnostic follow-up — saved artifacts only

**Root cause: upstream NARA OCR corruption, propagated by unnecessary model
elaboration. Citation resolution and compact selection are intact.** Q5 is the
only observed new original-source fidelity failure in this replay, but unverified
OCR plus incidental detail generation is a general vulnerability. The five
baseline successes did not lose factual/citation support: the denominator grew
from five answers to seven, and one new answer was partial. Keep the recorded
6/7 support result; do not relabel OCR fidelity as mere citation-ID validity.

### Exact claim and source chain

Q5 asks only which laboratory the Delaware analysis recommends contacting. Its
answer correctly names the Applied Physics Laboratory of Johns Hopkins University,
but adds **“ram-jet missiles fired from Fort Wiles by this laboratory.”** The
original scans read **“Fort Miles.”** The tentative missile explanation remains qualified; the incorrect launch-site
name is the material claim that prevents full support.

All three citations resolve within case `28929106`; filenames are
`28929106/<object_id>.derived.pdf`. Each wrapper has **PDF page 1**, distinct from
original case pages 2–4:

| Original case page / object | Exact citation ID | Relevant exact model-passage text |
| --- | --- | --- |
| 2 / `28929108` | `E-80c2fca37029a854d806eece60b2c501d5446ca3d28df0d1e1029c674010f7cc` | `as fired from Fort wiles by the Applied Physios Laboratory of` |
| 4 / `28929110` | `E-02580d2abb679b680fce6ca2136f9d1a2e0249da06300ea6f0804b7908c73b67` | `as fired from Fort by the Applied Physics Laboratory of` |
| 3 / `28929109` | `E-713d6e87c572669ac2c50aa84aa9a9da3c080af081f460e33d93615ade46e841` | `as fired from Fort viles by the Applied Pigsios Laborutory of` |

For each object, compared the exact `provider_messages` evidence with the saved
API response under `data/raw/nara/api/extracted-text/28929106-<object>-*.json`
(`digitalObjects[].extractedText`), its hash-addressed normalized record under
`data/derived/nara-api/`, and the original
`data/raw/nara/597821/samples/28929106/page-00{2,3,4}.jpg`. Raw → normalized →
model passage strings are identical, including the bad spellings. Records identify `text_source=nara_extracted_ocr`, not local Tesseract or verified
human transcription. All three scans read Miles; the derived PDFs embed the
original JPG bytes.

The model received `extraction_ok=false` and `verification_status=unverified`
for every cited analysis page, plus case/object/page identities. It received
text, not the images or a corrected transcript. The separate local reference
draft `data/reference-transcriptions/28929106/page-002.txt` also reads Miles;
its hash matches its draft registry, but it was **not** model input. The file
under `data/manual-transcriptions/` repeats the bad OCR; its directory name alone
does not establish independent verification.

The added tentative explanation and address match the scans. However, OCR copies
disagree on the street number (`8021`, `8621`, `3621`); Qwen selects the correct
`8621` without explaining the discrepancy. This is another vulnerability, not a
second false claim. These near-duplicate analyses are not independent corroboration;
none supplies Miles in model text.

### Classification and scope

- **OCR error, established:** the saved upstream extraction already changes Miles
  to `wiles`/`viles` or drops it. Compaction preserves this text verbatim.
- **Model detail selection/interpretation, established:** Qwen promotes one noisy
  spelling into a polished proper name and adds a launch site/address not requested
  by the question. Its final generic OCR caveat does not make that name accurate.
  Saved output cannot establish the model's internal reason for choosing it.
- **Citation misuse:** no wrong-ID, wrong-page, wrong-library or broken-provenance
  failure was found. The citations locate the correct analysis, but valid IDs and
  textual agreement with bad OCR do not establish agreement with the original.

All 15 baseline/replay system messages and search responses are identical.
Baseline Q5 excluded these analysis passages and abstained; improved coverage
exposes an existing OCR defect in a new answer. No text/warning corruption was found. This run does not isolate the generation
effects of metadata versus allocation or establish failure frequency elsewhere.

Rechecked the baseline successes against replay answers, exact supplied passages
and original FAA PDFs/JPGs:

| Question | Finding / similar vulnerability |
| --- | --- |
| Q2 | Size/direction supported by F00626/F00368; retain distinction between aircraft flight level and object altitude. Two records need not be independent corroboration. |
| Q4 | F00611 supports ATC radar versus TCAS distinction; no new mismatch found. |
| Q6 | Harmon scan supports flash, felt burn and insufficient-data conclusion. Both answers retain OCR caveat; flattened form text can still obscure field/checkbox associations. |
| Q7 | Oregon City card supports 1 hr 23 mins. Replay gains the caveat omitted in baseline. Other checkbox alternatives in OCR must not be treated as selected findings. |
| Q10 | Both originals support factual comparison and added fields. Replay drops its OCR caveat despite the retained flag, showing inconsistent uncertainty instruction compliance. |

Also rechecked new Q1: its distance, altitude and light description match F00252,
but SWG615 exists only in the PDF header/question, not its supplied passage/title.
This remains an identity-verification gap, not evidence of a second false claim.
No additional material original-source mismatch was established in these answers.

### Smallest justified next step

Recommend testing this narrow addition to generation instructions before release;
**do not implement it or claim efficacy from this diagnostic**:

> Answer the requested facts and necessary qualifications only. Omit incidental
> names, numbers and background details when OCR is uncertain or copies disagree;
> do not silently reconcile them. State uncertainty about requested facts instead
> of guessing. Answer supported parts without abstaining solely because unrelated
> details are uncertain. Retain an explicit unverified-OCR caveat for OCR claims.

For Q5, the desired behavior is a short laboratory/inquiry answer with the OCR
qualification, omitting the fort/address entirely. This could reduce exposure without blanket OCR abstention. It cannot teach Miles
from evidence containing only wiles/viles: automatic substitution is unjustified.
A question specifically asking the fort's name needs explicit uncertainty or
verified transcription evidence. The existing generic OCR instruction did not
prevent this failure.

A separately authorized sequential replay should check Q5's core answer/citations,
all five prior successes, Q7/Q10 caveats, answerable abstentions and the three
insufficient cases, retaining the same retrieval/model/budget. Prevention and unchanged abstention rates remain untested. Keep compact selection
and full provenance; no broader pipeline fix is justified by this diagnosis.

Diagnostic verification: both saved run SHA-256 values match committed reviews;
frozen dataset hash matches both runs; checked all 11 citation references to nine
unique sources, three Q5 raw/normalized/JPG/derived-PDF hash chains and all sent
passage strings. Visually compared all three Q5 originals plus four FAA originals,
Harmon and Oregon City. FAA cited text matches after whitespace normalization.
Existing offline scorer reproduces committed metrics byte-for-byte. No API calls,
Qwen inference, OCR runs, database access or production changes were made; this
follow-up changes documentation only. Historical test results above remain
historical; no new application tests were needed.
