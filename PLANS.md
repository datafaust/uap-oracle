# UAP Oracle — Development Plan

**Current milestone:** Phase 4 — Scanned Documents and OCR  
**Updated:** 2026-11-14\
**Status:** Phases 1–3 complete within documented limits; Phase 4 bounded five-case file-only OCR pilot and 45-page NARA OCR retrieval pilot complete; broader case ingestion remains deferred
**Project context:** [`overview.md`](overview.md)  
**Operator instructions:** [`README.md`](README.md)

## Purpose and working rules

This is the **active, concise execution plan for Codex**. `overview.md` describes mission, architecture, verified milestones, and acceptance criteria. Inspect actual repository code and `AGENTS.md` before editing; recorded results are not a substitute for checking the running environment.

- Work **one small, verifiable task at a time**; do not implement the entire scanned-document roadmap in one pass.
- Preserve source/page/PDF provenance, PostgreSQL ingestion, `/api/search` defaults, and the existing `/api/ask` contract. Do not resume retrieval tuning as part of Phase 4.
- Keep the frontend independent of retrieval mode: `/api/ask` currently uses **standard** retrieval, limit 5; `hybrid-v1` is opt-in via `/api/search`, **not** selectable through `/api/ask`.
- Reuse the existing PyMuPDF/Tesseract, canonical document/page/asset model, and frontend/API; add dependencies or schema changes only when real scanned-document evidence justifies them. No auth, agent frameworks, speculative services, or cloud infrastructure.
- Run focused checks and record actual results. Never check off unverified tasks or imply tests were rerun. Avoid full-corpus ingestion and large benchmark reruns.

## Completed: Phase 1 — Local retrieval foundation

**Closed 2026-11-09**, within the documented local verification scope.

- Ingested **575 FAA PDFs** (576 pages), with original asset/page provenance, **578 parent** and **2,248 sentence embeddings** reported.
- Implemented PDF native extraction, synthetic-fixture OCR fallback, PostgreSQL/pgvector, FastAPI `/api/search`, local original-PDF recovery, and optional hybrid search/reranking/adjacent context.
- Fixed partial parent-embedding recovery and verified an isolated clean-setup rehearsal with **10 PDFs, 11 pages, 12 parent and 41 sentence embeddings**. This was not full-corpus clean-room or cross-platform validation.

**Verification:** [`docs/clean-setup-verification-20261109.md`](docs/clean-setup-verification-20261109.md), [`benchmarks/REGRESSION.md`](benchmarks/REGRESSION.md).

## Completed: Phase 2 — Local grounded Q&A

**Closed 2026-11-09 for the local prototype.** The API, model integration, focused tests and first live answer review were completed; this is not a production-readiness or general answer-accuracy claim.

### Implemented

- [x] Typed `POST /api/ask` request/response contract in `ask_schemas.py`: question, optional `collection_id`, answer/evidence/citations, `insufficient_evidence`, and structured error outcomes. Contract tests: **44 passed**.
- [x] Reused existing **standard retrieval, limit 5**, without changing `/api/search`; bounded complete evidence items to **10,000 serialized UTF-8 bytes** and assigned stable evidence IDs. API evidence matches what Ollama receives.
- [x] Added a minimal configurable non-streaming Ollama provider; verified installed default **`qwen3.8-27b-16k:latest`**. Inspected request settings: temperature 0, context 16,384 tokens, default output cap 1,536 tokens, structured JSON, thinking off.
- [x] Validated model citation IDs against retrieved evidence; kept original filenames, PDF page spans and `/api/assets/{asset_id}` links as server-authored metadata. Citation-ID validity does **not** establish semantic support.
- [x] Implemented evidence-only generation instructions, explicit abstention and provider errors: unavailable 503, timeout 504, malformed output/invalid citations 502. Empty evidence abstains without an Ollama call.
- [x] Added focused mocked-provider tests; implementation-step targeted suite reported **86 passed**, with one Starlette/httpx deprecation warning. README documents the local API and prerequisites.
- [x] Ran and manually reviewed **ten live `/api/ask` benchmark requests** against the local Ollama model and their returned passages; documented the outcomes and limitations.

### First live Q&A evaluation — recorded baseline

**Report:** [`docs/evaluations/phase2_first_live_ollama_api_qa_benchmark_2026-11-09.md`](docs/evaluations/phase2_first_live_ollama_api_qa_benchmark_2026-11-09.md).

- **7/10 answered:** six strong grounded answers, one partially satisfactory answer (**Q10**, temporal sequence/wording ambiguity).
- **3/10 abstained:** Q4, Q6 and Q7 were appropriate abstentions **given the five passages actually sent to Qwen**. Each has a matching source PDF in the indexed corpus that standard top-five retrieval missed: **`237UAP00626.pdf`** (Navy 1–2 m orb), **`237UAP00323.pdf`** (civilian cylinder, neither ATC personnel nor radar observed), and **`237UAP00070.pdf`** (radar target, Pentagon Police UAS alert, no visual verification).
- **Important Q7 limitation:** its source does **not** prove that the radar target and police alert referred to the same physical object. Default ranks below fifth are unknown because those runs retained only five results.
- Saved **non-comparable** alternative retrieval diagnostics: Navy source rank 75 in an optimized vector reference (not default or hybrid); civilian source combined hybrid candidate rank 15 (outside top-ten rerank pool); police/radar source reached rank 2 after `hybrid-v1` reranking. **These are not results from live `/api/ask`, which uses standard retrieval.**
- No clear invented claims or invalid citations were identified in the reviewed answers. Q10 exposed temporal interpretation limits; an earlier exploratory hovering-lights query suggested possible over-abstention. The questions were previously exposed benchmarks, **not held-out generalization tests**.

**Phase 2 signoff:** functional, locally verified grounded answering with documented limitations. A separate automatic live-service regression suite, broader held-out answer evaluation, and provider-offline `/api/search` runtime check are **not claimed completed**; track if they become necessary.

## Completed: Phase 3 — Next.js research frontend

**Goal:** A simple local web app for asking questions, reading grounded answers, exploring supporting passages, and opening the **original PDF at the cited page**. Reuse the existing FastAPI backend; do not change retrieval or Ollama as a frontend prerequisite.

### Step 1 — Frontend foundation (COMPLETE — 2026-11-09)

- [x] Inspect repository layout, `AGENTS.md`, `/api/ask` schemas, README startup commands, and any existing UI before creating files.
- [x] Create or extend a minimal **Next.js + TypeScript** app using established repo conventions; use simple styling and minimal packages.
- [x] Add a question form that calls `POST /api/ask` (optional collection filter only if easy); display an answer, loading state, abstention reason, and API/network error state.
- [x] Show basic cited-document information by resolving `answer.citations[].evidence_id` to returned `evidence[]`; **do not yet build a PDF viewer**.
- [x] Document local frontend/backend startup and API origin/proxy configuration; run build/type-check and focused checks.

**Gate:** A browser question reaches existing FastAPI and renders a real or safely mocked typed response, including abstention/error states. Record the exact verification performed.

**Verification (2026-11-09):** Added `frontend/` with Next.js App Router,
TypeScript and plain CSS. `API_BASE_URL` configures the Next.js rewrite for
`/api/ask`; backend code/settings were unchanged. `npm run build` and
`npm run typecheck` passed using a checksum-verified temporary Node 24.22.2
runtime (Node/npm were absent from PATH). Production dependency audit: zero
vulnerabilities. Temporary Playwright tooling with installed headless Chrome
checked the production build: blank-question prevention, trimmed request body,
loading/disabled controls, mocked answered response, cited-only filenames and
single/multiple PDF pages, escaped answer text, abstention, structured HTTP 503,
HTTP 422, unresolved citations, non-JSON errors, network failure and retries
clearing stale results. One live browser → Next.js → FastAPI `/api/ask` request
(“What did pilots report about hovering lights?”) returned HTTP 200,
`insufficient_evidence`, five evidence items, and rendered the reason correctly.
Live answer rendering was not exercised; answered rendering used mocks. Browser
tooling stayed outside the repository; no test dependency was added.

### Step 2 — Source-backed citations and evidence display (COMPLETE — 2026-11-09)

- [x] Present citations with original filename/title (if known), relevant passage, and accurate 1-based PDF page range.
- [x] Resolve all display metadata from response evidence, never from model-generated links/IDs; handle missing titles/URLs and multiple citations gracefully.
- [x] Add tests for citation/evidence ID resolution and empty/missing evidence states.

**Gate:** Each visible citation is traceable to a returned source record and page range.

**Verification (2026-11-09):** `npm run build` and `npm run typecheck` passed
using the existing temporary Node 24.22.2 runtime. The production build on port
3001 passed `frontend/checks/citations.cjs` with external Playwright Core and
headless Chrome: citation IDs resolved in a different order from evidence,
single/multiple PDF pages, click and keyboard expansion/collapse, exact passage
text with escaped markup, optional title, extraction warning, omitted uncited
evidence, missing direct URLs, 360px layout, empty/missing evidence, unresolved
IDs, empty citations, loading, abstention, HTTP/API/network errors and stale
result clearing. API responses were mocked; no new live backend/PDF verification
is claimed. Native disclosure controls add no dependencies. Invalid references
retain the existing answer rejection/error behavior; no source metadata is
invented. Backend, API schemas and retrieval settings were unchanged.

### Step 3 — Original PDF viewing (COMPLETE — 2026-11-09)

- [x] Open original PDF bytes through the existing safe `/api/assets/{asset_id}` route.
- [x] Support a viewer/page jump to the citation's page when practical; otherwise show page number and a clear fallback. Do not treat the NARA collection URL as a direct PDF link.
- [x] Test source opening with an actual FAA asset and page-fragment construction; native viewer page navigation remains browser-dependent as documented below.

**Gate:** Users can verify an answer against the original PDF and cited page.

**Verification (2026-11-09):** `npm run build` and `npm run typecheck` passed
with the existing temporary Node 24.22.2 runtime. The production build on port
3002 passed `frontend/checks/citations.cjs` using external Playwright Core and
headless Chrome: returned asset URLs, positive integer page fragments, invalid
pages without fragments, missing/unsafe asset URLs, new-tab/security attributes,
and existing citation expansion, responsive layout and response states. Links
use only `evidence.source.asset_url`, restricted to local asset paths, through
the added Next.js rewrite. No backend, schemas or dependencies changed.

Live FastAPI search metadata for **`237UAP00127.pdf`**, PDF page 1, drove a mocked
answer; the actual PDF request through Next.js returned HTTP 200,
`application/pdf`, `%PDF-` bytes and the matching source SHA-256. Clicking the link
successfully downloaded the expected filename. FastAPI's existing
`Content-Disposition: attachment` caused Chrome to download rather than display
a PDF tab; actual viewer page jumping is therefore **not verified**. Links set
`target="_blank"` and `#page=N`; the UI retains the page number and explains that
browsers may download or ignore the jump. Full live Q&A remains Step 4.

**Inline-viewing follow-up (2026-11-09):** FastAPI now explicitly sets
`Content-Disposition: inline`, retaining the sanitized filename, PDF MIME type,
asset lookup, directory boundary and SHA-256 checks. The Next.js rewrite and
link construction are unchanged; PDFs can still be saved from the native viewer.
Asset header/byte/security regression tests and existing ask/schema tests:
**81 passed**. The updated browser check passed in installed headless Chrome
against the local Next.js proxy: `237UAP00127.pdf` opened in the native PDF viewer
with matching SHA-256 and no download event. A second run used mocked citation
metadata for page 2 of the real two-page `237UAP00115.pdf`; Chrome's page selector
confirmed page 2. The existing invalid-page and unsafe-link checks also passed.
No headed-browser or other-browser testing was performed; user settings may
still force downloading or affect page navigation.

### Enhancement — Minimal answer feedback (COMPLETE — 2026-11-09)

- [x] Add evidence-support ratings (**Yes / Partially / No**) beneath generated answers,
  acknowledgment, and duplicate-click prevention while pending and after success.
- [x] Add `POST /api/feedback` via the existing Next.js proxy. Validate bounded
  question/answer/evidence IDs and rating values; reject extra fields and client paths.
  Append UTC timestamp, submitted content, configured model and `comment: null` to
  `data/evaluations/answer_feedback.jsonl` (already covered by `data/` Git ignore).
- [x] Document usage and limits; leave `/api/ask`, retrieval, generation, dependencies,
  and database schemas unchanged.

**Verification:** `uv run pytest -q tests/test_feedback.py tests/test_ask.py
tests/test_ask_schemas.py`: **97 passed**, existing Starlette/httpx deprecation warning.
`npm run build` and `npm run typecheck` passed with temporary Node 24.22.2.
External Playwright Core/headless Chrome passed `frontend/checks/feedback.cjs`
(all three ratings, original displayed question, in-flight/saved duplicate prevention,
acknowledgment, new-answer reset, failure/retry and absence on abstention) and the
existing `frontend/checks/citations.cjs` regression check. A mocked answer followed
by a **real browser → production Next.js proxy → isolated FastAPI → JSONL** submission
returned 201 and wrote the expected single entry. Test logs stayed outside the repo;
`git check-ignore` confirmed the intended log path is ignored. No live generation
was needed or rerun. Model identity is configured-at-receipt because `/api/ask`
contains no model field; feedback content is unverified client input. Deduplication
is per displayed answer, without persistence or server-side idempotency.

### Phase 3 closeout and outstanding verification

**Status: COMPLETE for the local prototype (2026-11-09).** The local Next.js research UI, source-backed expandable citations, original-PDF viewing, and optional evidence-support feedback are implemented. Recorded focused checks cover frontend build/typecheck, browser UI states, source/PDF proxy integrity and native Chrome PDF viewing, and a real browser-to-API JSONL feedback submission. The most recent feedback implementation reported **97 passing targeted backend tests**. These are recorded execution results, not tests rerun during this documentation edit.

**Remaining non-blocking validation (not marked passed):**

- [ ] One consolidated **real, non-mocked** browser → `/api/ask` → Ollama **answered** workflow, including human source support review, citation expansion and original PDF/page verification.
- [ ] Live browser handling when Ollama becomes unavailable; fully integrated error paths were tested primarily through mocks.
- [ ] Headed Chrome / additional-browser PDF page navigation and mobile-device checks if needed before a public release.

**Known feedback limits:** JSONL ratings are reviewer opinions, not factual verification. Frontend prevents duplicate submissions for a displayed answer, but the backend does not guarantee idempotent submissions; model ID is derived from configuration at feedback receipt, not a model identity recorded with the answer. The `comment` field is reserved as `null` without a UI input. Logs remain under Git-ignored `data/evaluations/`.

## Active: Phase 4 — Scanned documents and OCR

**Goal:** Ingest and research a **small second collection of genuinely scanned, longer government PDFs**, while preserving the working FAA collection, citation/page provenance, and local Q&A/frontend behavior. Start with real-source OCR; visual interpretation of photographs/diagrams belongs to Phase 5.

### Step 1 — Select and inspect scanned sources (five-case pilot)

- [x] Inventory the acquired NARA `597821` sample: 51 cases / 309 original JPGs. Record five selected cases in `config/bluebook-pilot.json`; preserve repaired-catalog fallback and original digital-object order. Assembled PDFs are explicitly **derived**, with original JPG identity kept separately.
- [x] Inspect the five selected cases for page counts, native text coverage, skew, typescript, handwriting and diagrams; record difficult pages and review limits in the pilot report.
- [x] Inspect the FAA-only registry/series adapter and original-PDF importer/asset/retrieval assumptions. Keep the derived-PDF pilot separate and document the required provenance/size decisions before ingestion.

**Pilot scope:** Five derived case PDFs and page-level OCR under Git-ignored `data/`, focused provenance/repeatability tests and a findings report. No database, embedding, frontend or Encounter Atlas changes. See [pilot findings](docs/bluebook-ocr-pilot-20261110.md).

**Gate:** A traceable, locally available sample and short source/extraction-quality inventory are documented; no unverified source assumptions.

### Step 2 — Exercise real-scanned-page OCR

- [x] Run unchanged PyMuPDF/Tesseract extraction on five derived PDFs / 45 real scanned pages. Original JPG mappings verified against catalog URL bytes; offline repeat skips all five cases.
- [x] Compare representative text/images; record the pre-fix baseline of 22 low-confidence pages and TSV leakage on 22 pages (including 11 marked ok), reading-order issues, handwriting gaps and probable repeated memo scans. No extraction failures/empty outputs. See the [executed report](docs/bluebook-ocr-pilot-20261110.md).
- [x] Fix literal-quote TSV parsing with a minimal reproducer and a previously `ok` full-page fixture. Full backend suite: 236 passed, 4 opt-in database skips. Offline rerun: zero TSV leakage on 45 pages, unchanged originals/PDF bytes/page mappings/source proofs. See [parser correction](docs/bluebook-tsv-parser-fix-20261110.md).

**Pilot result:** Five derived PDFs and corrected page-level outputs delivered; 22 pages `ok`, 23 `low_confidence`, no failed/empty pages, zero TSV leakage. Confidence thresholds and review-flag logic are unchanged; scan/handwriting/layout quality still needs review. Stop at this pilot; database ingestion remains deferred.

**Gate:** Real scanned pages yield auditable text and honest extraction-quality statuses; no claim that OCR understands image content.

### Step 3 — Ingest the second collection end to end

- [ ] Use existing canonical collection/document/page/chunk/asset tables; verify source-agnostic identifiers, idempotency and correct page spans for longer documents.
- [ ] Index useful OCR text using the existing embedding pipeline; avoid breaking the FAA ingestion or search baseline.
- [ ] Preserve page image references or a documented way to render original pages for future visual questions, without implementing image embeddings now.

**Gate:** The bounded scanned subset can be reingested without duplicates and cited passages resolve to its original PDFs/pages.

### Step 4 — Search, Q&A and human source checks

- [ ] Run a small set of real questions against the new collection through `/api/search` and `/api/ask`, optionally filtered by collection ID.
- [ ] Review answer support, OCR uncertainty and citation-to-PDF/page alignment against the scans; record failures and limitations separately for OCR, retrieval and generation.
- [ ] Verify the existing Next.js source and PDF workflow remains usable for both collections; update README and evaluation notes with actual results.

**Gate / Phase 4 done when:** a user can research the selected scanned government PDFs through the existing application, with usable OCR text, grounded answers, honest uncertainty and original-page citations. This does not yet mean vision-based image comprehension works.

## Deferred — not Phase 4 blockers

- **Phase 3 follow-ups:** consolidated fully live answered browser workflow and further cross-browser checks, if needed before public release.
- **Retrieval:** controlled `/api/ask` standard-vs-`hybrid-v1` comparison and justified later improvements; no benchmark-specific tuning now.
- **Phase 5:** vision Q&A about a selected PDF page/image, then possible visual/image retrieval; OCR text alone is not multimodal understanding.
- **Phase 6:** public cloud deployment, hosted inference, storage, quotas/abuse controls and ~$50–$200/month cost guardrails.
- **Future:** held-out evaluation, cross-document relationships, GraphRAG and MCP when justified.

## Codex handoff format

Report briefly: **files changed; targeted checks run and their results; decisions; remaining blocker (if any); next smallest step.** Keep large logs out of the handoff. Check off only completed, verified work.

### Bounded manual-text experiment (2026-11-10)

A manual page-text adapter now validates operator-confirmed viewer/object mappings,
explicit text origins and hash-bound image review. Only independently authored
local reference text is eligible for isolated ingestion; NARA community/OCR text
remains validation-only pending reuse clarification. The real 45-page pilot is
not indexed by this task. See [operator instructions](docs/manual-transcriptions.md)
and [executed checks](docs/manual-transcriptions-verification-20261110.md).
This does not close the real-source ingestion or joint-search gates above.

### Phase 4B — bounded local LLM OCR correction experiment (2026-11-10)

Implemented a standalone temporary-output, text-only Ollama trial for exactly
three explicitly mapped pages. Two live passes on the same three pages found
one uncertainty-contract rejection, one unchanged page and one newline-only
change; no transcription improvement or CER/WER is claimed. Independent human
review remains pending. No ingestion or Phase 4 completion gate changes.
See [commands, findings and limitations](docs/ocr-correction-experiment.md).


### Phase 4B — human-reference evaluation follow-up (2026-11-10)

Added bounded six-page support, a non-attesting hash/registry helper, permissive
prompt variant, strict/case-insensitive CER/WER, frequency-preserving
order-independent counts and per-edit human-review fields. Discovered six
references but no reference registry, three with unresolved annotations and two
without NARA OCR inputs. Zero eligible pairs; no new live model run or recognition
accuracy claim. Evaluation remains pending complete human attestations, confirmed
viewer mappings and missing inputs. See [report and exclusions](docs/ocr-correction-experiment.md#human-reference-evaluation-follow-up--2026-11-10).


### Phase 4B — recovered-input benchmark inventory (2026-11-10)

Recovered inputs now yield six matched pairs and four expected unmatched OCR
files. Added case/page discovery, per-pair exclusions and a two-prompt runner with
per-page scores and weighted aggregates, reusing the existing experiment/provider.
Prepared an unverified six-entry hash-bound registry draft. All six candidate
objects pass existing local provenance checks, but no reference has a saved human
verification/completeness or viewer-mapping attestation; one reference still has an
unresolved illegibility annotation. Six excluded, zero evaluated; no live model
call or accuracy claim. Completion remains blocked on explicit human verification.
Full tests: 283 passed, 4 skipped; experiment tests: 47 passed. See the
[updated report and registration commands](docs/ocr-correction-experiment.md#recovered-input-matched-pair-benchmark--2026-11-10).

### Phase 4 — NARA OCR embedding pilot (2026-11-14)

Indexed 45 unverified OCR pages across the five selected cases in an isolated
pgvector database using existing ingestion, BGE and retrieval. Repeat import
skipped all 45; five known-page queries hit expected pages in top five (ranks
1, 1, 1, 2, 1). Case/object/JPG/acquisition provenance and HTTP PDF recovery
were checked for all pages. This does not complete broader real-OCR review or
combined FAA/Blue Book evaluation. See [commands and evidence](docs/bluebook-ocr-retrieval-pilot-20261114.md).
