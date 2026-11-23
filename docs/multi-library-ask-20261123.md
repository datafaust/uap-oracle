# Multi-library Ask — 2026-11-23

Inspected `overview.md`, `PLANS.md`, source/API contracts, database routing,
retrieval, generation, Ask/Search UI, source rendering and feedback. Main was
clean and updated from origin before branching. This change implements the
explicit multi-library request without changing stored documents or embeddings.

## Decisions and contract

- `POST /api/ask` accepts a nonempty `collection_ids` array. Singular
  `collection_id` remains supported; sending both is rejected. Duplicates are
  searched once; unknown IDs are rejected before retrieval. Omitting both retains
  the legacy default-database search, without probing the Blue Book database.
- Call the existing `search(..., limit=5, collection_id=...)` sequentially for
  each explicit selection. Library database routing and retrieval defaults remain
  independent; raw scores are never sorted across libraries. No query strategy,
  embedding, model, database, deployment or service configuration changes.
- Evidence IDs hash the pair `(collection_id, chunk_id)` to avoid cross-database
  collisions. All source text, page ranges, asset links, OCR `unverified` status
  and source-page provenance remain server supplied.
- Reserve equal serialized byte shares, selecting up to three complete passages
  per library within its share. Then revisit unselected candidates in rank
  round-robin order, first targeting three per library, then permitting up to
  five when spare capacity remains. Try later passages even if earlier ones are
  oversized. The 10,000-byte UTF-8 JSON evidence limit includes provenance.
  Fairness is by reserved bytes; passage counts can differ with OCR/provenance size.
- One provider call with the combined context; zero calls with no evidence or
  any unavailable library. Fail closed on partial retrieval: HTTP 503 identifies
  unavailable libraries and retains healthy evidence, without generating a
  misleading partial answer. Unknown selections still return HTTP 422.
- `libraries` reports availability, `retrieved_count`, and `evidence_count`.
  Selected context is distinct from model-cited sources. Available libraries with
  zero evidence are explicit. Legacy default-database requests report actual
  returned collections, or `default-database` if there are no rows or a failure.
- Ask uses checkboxes and disables submission for an empty selection; Search
  keeps its existing single selector. Changing selection resets the current
  response and feedback. Citations and source navigation retain their controls.

## Verification

Focused backend command:

```sh
.venv/bin/pytest -q tests/test_ask.py tests/test_ask_schemas.py \
  tests/test_library_routing.py tests/test_feedback.py tests/test_hybrid.py
```

**129 passed**, one pre-existing Starlette/httpx deprecation warning. Tests cover
all combinations, sequential routing and one provider call, colliding chunk/asset
IDs, legacy omission, invalid/duplicate selections, both partial-outage directions,
empty evidence, cross-library leakage, Unicode byte accounting, oversized items,
fair allocation/reuse, citation membership, Blue Book provenance and feedback.

Frontend `npm run typecheck` and `npm run build` passed. External Playwright Core
and Chrome checks passed: `citations.cjs`, `feedback.cjs`, `ask-library.cjs`, and
`search.cjs`. These use mocked API responses and cover multi-selection, no
selection, in-flight selection reset, per-library counts, partial outages, safe
source links, unverified OCR display, feedback, narrow layout and Search regression.

Live API checks used an isolated Uvicorn process on port 8011, existing FAA
PostgreSQL on 5433 and Blue Book on 5434, existing BGE cache and configured
`qwen3.8-27b-16k:latest`. Existing services were not restarted or reconfigured.
All six real requests returned HTTP 200; every returned local PDF URL recovered
successfully. Evidence stayed within budget; citation IDs resolved uniquely and
all evidence belonged to selected libraries. Provider call count is verified by
focused tests, rather than inferred from timing.

| Question | Libraries | Seconds | Evidence bytes | FAA / Blue Book passages | Outcome / cited library |
| --- | --- | ---: | ---: | --- | --- |
| Lights/flashes near aircraft | FAA (first call) | 46.60 | 4,297 | 5 / 0 | Answered / FAA |
| Same | Blue Book | 5.01 | 9,292 | 0 / 2 | Insufficient evidence |
| Same | Both | 10.62 | 8,463 | 5 / 1 | Answered / FAA |
| Same | FAA (warm repeat) | 6.60 | 4,297 | 5 / 0 | Answered / FAA |
| Ernest Harmon AFB flash/hand burn | Blue Book | 6.05 | 9,292 | 0 / 2 | Answered / Blue Book |
| Same | Both | 5.81 | 8,631 | 5 / 1 | Answered / Blue Book |

The initial 46.60 seconds includes first-request initialization; its precise
breakdown was not measured. These few sequential smoke checks are not a latency
benchmark or retrieval accuracy evaluation. Answer lengths and warm state differ.
Manual passage/answer review found the Harmon answers attributed the reported
flash/hand burn and insufficient-data conclusion to the case record; the broad
Blue Book abstention identified the lack of aircraft evidence. Combined answers
cited only the relevant library, without claiming cross-library agreement.
Citation membership does not certify semantic support. OCR remains unverified;
no new scan review, reindexing, ingestion or source-document edits were performed.
