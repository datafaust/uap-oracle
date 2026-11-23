# Offline multi-library evidence selection — 2026-11-23

**Recommend a compact model view plus rank-balanced selection, considering smaller
items first within each equal rank.** On the frozen 15-question development set,
this retains all 14 retrieved expected-source occurrences versus 11 currently,
with 131 passages versus 90. No previously selected expected source or citation
from the five answered cases is lost. **Production behavior is unchanged.**

## Scope and reproduction

The [experiment](../benchmarks/multi_library/selection.py) reads the existing
[baseline](multi-library-rag-evaluation-20261123.md) run and frozen questions.
It verifies the raw run against the review SHA-256, the dataset hash, and the
saved production implementation hashes. Baseline selection and bytes must match
every saved response exactly. Source matching reuses the existing evaluator's
library-qualified filename and inclusive PDF-page matching.

```sh
.venv/bin/python -m benchmarks.multi_library.selection \
  --run data/evaluations/multi-library-rag-20261123/live/run.json \
  --output data/evaluations/multi-library-selection-20261123/comparison.json

.venv/bin/pytest -q benchmarks/multi_library/test_selection.py \
  benchmarks/multi_library/test_benchmark.py tests/test_ask_schemas.py
```

Executed checks: **55 passed**, one existing Starlette/httpx deprecation warning.
The saved-run test skips if its ignored input is absent; it never recreates the
run. Actual local execution included that test. No Qwen, application API, database,
OCR, embedding, retrieval or reindexing calls were made. Generated payloads and
per-question results remain Git-ignored; the CLI refuses an unignored output path.

## Representation and allocation

The model view retains unchanged `evidence_id`, `passage`, `title`, PDF page
range, `extraction_ok`, collection ID, original filename and derived-PDF status.
Blue Book pages retain case NAID, object ID, case-page and derived-PDF-page
numbers, and explicit OCR verification status. The stable citation ID resolves
through full evidence to document/chunk IDs and original assets.

Hashes other than the citation ID, URLs, storage paths, acquisition records,
dimensions, file sizes, opaque document/chunk IDs and similarity scores are
excluded from this model view. Full validated `Evidence` objects retain all those
fields for backend/frontend responses; the projection does not mutate inputs.
Source-specific page identity and unverified OCR remain explicit, without
equating derived PDF pages with original case-page positions.

The exact compact JSON string is both the experimental payload and the basis
for selection's **10,000 UTF-8-byte** budget. Serialization keeps production's
`ensure_ascii=False` and default JSON whitespace. Only the evidence array counts,
as today; question, library statuses, system instructions and schema remain
outside that cap. Retrieval stays at five candidates per library, with whole
passages, existing IDs and independent rankings.

Four controls were compared:

- **Current:** full provenance and the production equal-byte allocator.
- **Compact/equal:** identical allocator, budgeting the compact model view.
- **Compact/rank, request order:** visit rank 1 from each library, then rank 2,
  through rank 5; skip whole items that do not fit.
- **Compact/rank, smaller first:** same rank rounds, but consider smaller
  serialized items first within each rank. Stable collection/evidence IDs break
  size ties. No raw scores, query text, expected labels or per-question exceptions
  determine selection. Smaller lower-ranked items cannot precede higher ranks.

The equal-byte experiment substitutes only a scoped model serialization class
inside the existing allocator, then restores full Evidence objects. This is an
offline test seam, not a proposed runtime monkeypatch.

## Results and regressions

All requests originally searched FAA then Blue Book. Retention below counts
question/source occurrences: **14** of the **21** expected occurrences reached
retrieval. The other seven cannot be recovered by selection. Q15 labels are
ambiguity anchors, not exhaustive relevance judgments.

| Strategy | Passages (FAA / Blue Book) | Retrieved expected sources retained | All expected sources, answerable questions | Lost baseline expected sources |
| --- | --- | --- | --- | --- |
| Current | 90 (75 / 15) | 11/14 | 6/12 | — |
| Compact/equal | 132 (71 / 61) | 13/14 | 6/12 | Q4 radar |
| Compact/rank, request order | 131 (71 / 60) | 14/14 | 7/12 | None; Q4 lost when order reversed |
| **Compact/rank, smaller first** | **131 (71 / 60)** | **14/14** | **7/12** | **None, including reversed order** |

The recommended variant selects **8–10 passages per question** versus six;
compact evidence occupies **8,372–9,802 bytes**, below the unchanged cap.
Compacting the original selected evidence alone saves **72,509 of 137,912 bytes
(52.6%)**; increased passage capacity is measured separately by replaying selection.

| Question | Previously excluded source / regression | Recommended selection |
| --- | --- | --- |
| Q4 | Compact/equal loses radar source at FAA rank 5, including its previously used citation | Keeps FAA ranks 1–5 and Blue Book ranks 1–3 |
| Q5 | Delaware laboratory analysis, Blue Book rank 3, excluded | All five ranks from both libraries retained |
| Q11 | Evanston sketch, Blue Book rank 3, excluded | Sketch retained; FAA SWG615 still absent from retrieval |
| Q14 | Harmon card, Blue Book rank 4, excluded | Both expected sources retained; four passages per library |

The recommended strategy preserves **every citation ID from Q2, Q4, Q6, Q7 and
Q10**, the five previously answered cases. It also preserves all baseline expected
source hits. Reversing the library groups yields identical selected ID sets for
all 15 questions. Plain request-order round robin is identical for only 11/15 and
loses Q4's expected source after reversal; this is why the equal-rank size tie
rule is included. The recommended strategy trades one passage relative to
compact/equal for retention of Q4's reviewed relevant source.

## Decision and limits

The smallest supported future implementation is one shared model projection and
serializer used by both budget accounting and prompt construction, plus the
rank-round allocator with equal-rank size ordering. Retain the full public evidence
schema, citation validation and frontend provenance. No changes to retrieval,
Top-K, embeddings, model settings or the 10 KB cap are justified here.

This meets the **offline known-source retention** criterion, not a guarantee of
unchanged answers or exhaustive relevance. Four FAA passages are displaced in
aggregate; unlisted passages remain unjudged. Size ordering favors shorter text
at equal ranks, and whole-item skipping can still omit useful long passages.
Q1's missing header/callsign, retrieval misses and OCR errors remain unresolved;
Q11 still cannot supply its complete requested comparison. More context can also
distract a model. No new answer accuracy, latency or claim-support metrics were
measured. The benchmark is exposed and agent-reviewed, not held out or independently
adjudicated. Keep production unchanged pending a separately authorized
implementation and generation evaluation.
