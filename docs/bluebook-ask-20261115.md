# Library-aware Ask — 2026-11-15

Ask now shares the existing FAA/Blue Book selector with Search and sends its
selected `collection_id` using the existing request contract. Switching libraries
remounts Ask, clearing the question, answer, errors and feedback state; a late
response cannot populate the newly selected library.

The evidence schema adds optional `asset_type` and `source_pages` from existing
retrieval results. These fields reach both Qwen and the client unchanged and
count toward the existing 10,000-byte serialized evidence limit. Absent fields
remain omitted for FAA. This small additive contract change is necessary because
Ask previously discarded Blue Book provenance. Search and Ask share the original
JPG/provenance display and its NARA HTTPS URL checks. Citation metadata remains
server-authored, resolved by evidence ID. No request, ranking, embedding, OCR,
ingestion, database schema, dependency or LLM configuration changes.

## Executed validation

Prerequisite: clean working tree, updated `main`, PR #6 merge commit
`3045f69c53b8e20ab804c4e67cc3dcff509cb6a2` verified as an ancestor.
Inspected the existing Ask/search/evidence/feedback paths and pilot provenance.

- `.venv/bin/pytest -q tests`: **373 passed, 6 skipped** (opt-in database tests);
  existing Starlette/httpx deprecation warning. Focused Ask/schema/feedback suite:
  **98 passed**, including unchanged provenance delivered to Qwen and the client,
  collection filtering and byte-budget enforcement with Blue Book metadata.
- Frontend production build and TypeScript check passed. External Playwright Core
  and headless Chrome passed `citations.cjs`, `feedback.cjs`, `search.cjs` and
  `ask-library.cjs`. Checks include FAA citations/feedback, Blue Book attribution,
  original case-page 3 versus derived PDF page 1, unsafe links and switching
  libraries during a pending request. Browser fixtures are mocked except below.
- **Real browser → Next.js → FastAPI → BGE/pgvector → Qwen/Ollama:** used the
  existing isolated Blue Book database on **5434**, then manually restarted the
  same API port against the existing FAA database on **5433**. One backend at a
  time; no simultaneous collection retrieval or automatic database routing.
  Installed/default model: `qwen3.8-27b-16k:latest`; settings unchanged.
- Blue Book question: “What did the Ernest Harmon AFB report say about a flash
  and a hand burn?” returned HTTP 200, `answered`, citing case **28938318**,
  object **28938319**, original case-page **1**, derived PDF page **1**. Answer
  attributed the silhouette, flash and hand burn to the report and retained its
  insufficient-data conclusion. Compared the answer/excerpt visually with the
  original JPG; supported on this sample, without verifying OCR generally.
  Expanded browser citation displayed **Unverified OCR**, correct case/object
  IDs and both original JPG / locally derived PDF links. Both returned HTTP 200
  with matching recorded SHA-256 hashes.
- The same live response also preserved uncited evidence from case **29000814**,
  object **29000816**, original case-page **2** versus derived PDF page **1**.
  Independently fetched its original JPG and local PDF: both hashes matched.
  The focused browser fixture separately verifies this distinction in a cited
  source, without assuming every retrieved item is cited.
- FAA question: “Were three flashing lights reported moving above a
  thunderstorm?” returned HTTP 200, `answered`, citing **237UAP00252.pdf**.
  Answer matched its passage about flashing lights, thunderstorm, FL370 and
  10–15 NM. Browser citation expansion, original-PDF hash and feedback controls
  passed. Feedback submissions/retry/reset behavior used existing mocked browser
  checks and isolated backend tests; live checks did not append test ratings to
  the operator's feedback log.

Local response artifacts (ignored):
`data/evaluations/bluebook-ask-phase2/live-bluebook.json` and `live-faa.json`.
See README for startup and the optional `LIVE_ASK=1` browser check.

## Limits

The pilot remains unverified OCR. These two agent-reviewed live questions are
smoke checks, not answer-accuracy metrics or human OCR verification. Existing
standard top-five retrieval and the 10 KB whole-item evidence budget remain:
the Blue Book live answer received **two** evidence items. Rich provenance can
exclude other retrieved passages from generation. Exploratory Delaware searches
also exposed standard-ranking misses; no retrieval improvements are claimed.
The selector filters the connected database; unavailable collections cannot
answer. Manual backend/database switching remains required for this setup.
