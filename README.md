# UAP Oracle: local retrieval foundation

Local document retrieval over original NARA FAA PDFs. Search returns source-backed passages; local Q&A adds generated answers with validated evidence references. Report text describes claims in records; it is not an official finding.

## Current state and navigation

The [15-question FAA + Blue Book RAG baseline](docs/multi-library-rag-evaluation-20261123.md)
records source-reviewed answer/citation quality, retrieval misses, context-budget
exclusions and sequential latency, with reproduction commands and unchanged pipeline behavior.

The [approved-sample OCR completion](docs/bluebook-approved-ocr-completion-20261124.md)
acquired all **154 remaining OCR responses** and indexed **83 eligible pages**,
preserving all 191 prior pages. Blue Book on port **5434** now has **274 pages,
333 parent vectors and 4,542 sentence vectors**. Retrieval, citation and original
image checks passed for all new pages; repeat ingestion inserted zero duplicates.
Across the unchanged **50-case / 381-object** sample, OCR coverage is **294
nonempty texts, 87 confirmed null responses, and zero unacquired responses**.
The **107 unindexed objects** comprise **20 review-held texts and 87 nulls**.
All OCR remains unverified. See the report for quality distributions, validation
gates, helper-only preservation pauses, the refreshed inventory and reproduction.

The [proposed 50-case Blue Book sample](docs/bluebook-sampling-20261123.md) covers
1947–1969 and reuses all five pilots. The [acquisition workflow](docs/bluebook-acquisition-20261123.md)
now supports offline manifest planning, JPG/JP2 and safe resumption. Live acquisition
and further ingestion require explicit authorization. The authorized
[next-ten acquisition](docs/bluebook-next-10-acquisition.md) completed 80 requests,
verified 35 existing JPGs and preserved 34 nonempty OCR texts: 30 likely usable,
four needing review, plus one null-text hold. Repeat dry runs schedule zero requests;
the 30 approved pages have now been ingested, with all five holds excluded.

The [preceding next-ten acquisition](docs/bluebook-next-ten-acquisition-20261124.md)
completed the inventory refresh's 90 requests for 48 objects: 36 additional pages
are eligible for ingestion preparation, nine remain held for review, one has null
OCR and two were already indexed. All OCR remains unverified. Evidence and the
93-page database were preserved; repeat dry runs schedule zero requests. No
ingestion occurred in this acquisition batch.

The [36-page ingestion preflight](docs/bluebook-next10b-ingestion-preflight.md)
prepared and validated all additional candidates: 36 eligible, ten held/null
exclusions, two already indexed and zero blocked. The authorized
[36-page ingestion](docs/bluebook-next10b-ingestion.md) is now complete: **129 pages,
159 parent vectors and 2,221 sentence vectors**. All 93 prior pages were preserved;
all 36 new pages passed retrieval/citation checks and repeat ingestion skipped all
36 without duplicate inserts. Ten held/null pages remain excluded.

The [30-page ingestion preflight](docs/bluebook-next-10-ingestion-preflight.md)
prepared hash-bound inputs and passed offline validation: 30 eligible, five
explicit holds, no conflicts with the existing 63 indexed pages. The authorized
[30-page ingestion](docs/bluebook-next-10-ingestion.md) brought the port-5434 Blue Book
database to **93 pages, 118 parent vectors and 1,728 sentence vectors**. All 63 prior
pages were preserved; repeat ingestion skipped all 30 without duplicate inserts.

The [18-page Blue Book expansion preflight](docs/bluebook-expansion-preflight-20261124.md)
passes offline provenance gates while protecting all 45 pilot identities. It
includes the null-object hold and dry-run command. The subsequently authorized
[18-page ingestion](docs/bluebook-expansion-ingestion-20261124.md) brought the
isolated Blue Book database to 63 pages.

The supplied 575-PDF collection has been imported and the token-safe retrieval
foundation is implemented. Commits `2b1a7a3` and `3542846` preserve the foundation
and opt-in hybrid integration respectively. This documentation includes remaining
local evidence and work-log updates; it does not imply all files are committed.

| Path | Supported behavior |
| --- | --- |
| `python -m uap_oracle.bluebook_pilot` | [Five-case file-only OCR pilot](#blue-book-file-only-ocr-pilot); derived PDFs and original JPG page maps, without ingestion |
| `uap index-bluebook-ocr`, `uap search` | [Blue Book controlled ingestion and current inventory](docs/bluebook-approved-ocr-completion-20261124.md); 274 pages in the existing port-5434 database, preserved provenance and tested repeat ingestion |
| `uap inventory`, `uap ingest`, `uap migrate` | Configurable local inputs, repeatable import, ordered SQL migrations |
| `POST /api/ask` | Local Ollama answers or abstention, with evidence and validated citation IDs |
| `POST /api/feedback` | Append a local evidence-support rating to JSONL |
| `/api/search` (omitted mode or `standard`) | Narrative vectors and aviation glossary by default; other selectors remain optional |
| `/api/search?search_mode=hybrid-v1` | Fixed evaluated BM25/vector fusion + MiniLM preset; opt-in |
| `context=adjacent`, `/api/assets/{asset_id}` | Optional cited neighbors and original local PDF recovery |
| `uap index-sentences`, `uap audit-tokens`, `uap evaluate` | Sentence backfill, token audit and known-source regression evaluation |

Use the [documentation map](docs/README.md) for implementation notes and open
handoff gaps. [Regression guidance](benchmarks/REGRESSION.md) identifies the
reviewed questions and judgments to preserve. `benchmarks/diagnostics/` contains
historical experiments and explicit reproduction helpers, not an alternate
application or a recommended tuning backlog. Dated reports retain their original
results and paths. Further experiments and feature development are outside this
consolidation.

## Setup

The [isolated setup rehearsal](docs/clean-setup-verification-20261109.md) passed
with ten representative PDFs, fresh database/assets/model caches, repeat import,
token audit and HTTP PDF recovery. It records isolation commands and the
cold-cache download fix required for a fresh install.

Install [uv](https://docs.astral.sh/uv/) and Docker Compose. From the repository root:

```sh
uv sync --extra dev
docker compose up -d --wait db
uv run uap migrate
```

Compose exposes PostgreSQL with pgvector on `127.0.0.1:5433`. The application defaults to `postgresql://uap:uap_local@localhost:5433/uap_oracle`; set `DATABASE_URL` to override it. The first embedding run downloads `BAAI/bge-small-en-v1.5` into `data/cache/fastembed`. Original PDFs are copied unchanged to `data/assets` and never stored in PostgreSQL. `data/` is ignored by Git.

The supplied local corpus uses `data/raw/nara/493468575/catalog-export-493468575.json` and `data/raw/nara/493468575/pdfs/`. Override either input path when working with the full archive:

```sh
uv run uap inventory --zip /absolute/path/to/493468575.zip --metadata /absolute/path/to/catalog-export-493468575.json
uv run uap ingest --limit 1
uv run uap ingest --zip /absolute/path/to/493468575.zip --metadata /absolute/path/to/catalog-export-493468575.json
```

`--pdf-dir` accepts an extracted directory instead of `--zip`; `--limit` processes a small first slice. `inventory` reports names, sizes, and hashes without writing to the database. Ingestion records per-file failures in `processing_events` and prints processed/skipped/failed counts. Re-running unchanged files skips them. The supplied extracted directory contains 575 PDFs; the original ZIP path remains unspecified. A newly supplied ZIP still requires inventory and entry validation.

Start local search:

```sh
uv run uvicorn uap_oracle.api:app --reload
curl 'http://127.0.0.1:8000/api/search?q=hovering%20lights&limit=5'
```

Each result includes a PDF page range, collection URL, nullable direct document URL, original filename, hash, extraction status summary, and `/api/assets/{asset_id}` link to the local original PDF. The collection page is never presented as a direct document citation. Use `collection_id=nara-493468575` to restrict a search.

### Local grounded Q&A

Requires the existing database/index and local Ollama service. Verify the model
with `ollama list`; the installed default is `qwen3.8-27b-16k:latest`.

```sh
uv run uvicorn uap_oracle.api:app --reload
curl -X POST http://127.0.0.1:8000/api/ask -H 'Content-Type: application/json' \
  -d '{"question":"What did pilots report about hovering lights?","collection_id":"nara-493468575"}'
```

The optional `collection_id` filters standard retrieval (`limit=5`, context off).
Search defaults are unchanged. Whole passages are selected within 10,000 UTF-8
bytes of compact model-facing evidence; oversized passages are omitted. Full
provenance remains in API responses for citation resolution and display. Chunk-derived
stable evidence IDs resolve citations through the response `evidence` list to
document/chunk IDs, inclusive PDF pages and original `/api/assets/...` routes.
Direct document URLs remain nullable, distinct from collection URLs.

The existing `AskResponse` contract returns `answered` with `answer.text` and
`answer.citations`, or `insufficient_evidence` with a reason and no answer.
Empty context skips generation. Errors include safe `error.code` values:
`retrieval_unavailable` / `provider_unavailable` (HTTP 503), `provider_timeout`
(504), or `invalid_model_output` (502, including unknown citation IDs).
Request validation uses HTTP 422. Generation errors retain retrieved evidence
without returning raw provider output.

Configure before starting the API:

| Environment variable | Default |
| --- | --- |
| `UAP_OLLAMA_BASE_URL` | `http://localhost:11434` |
| `UAP_OLLAMA_MODEL` | `qwen3.8-27b-16k:latest` |
| `UAP_OLLAMA_TIMEOUT` | `120` seconds (HTTP socket timeout) |
| `UAP_OLLAMA_MAX_OUTPUT_TOKENS` | `1536` |
| `UAP_OLLAMA_MAX_RESPONSE_BYTES` | `65536` |

Requests use non-streaming `/api/chat`, JSON schema output, thinking off,
16,384 context tokens and temperature 0. Keep limits positive and output tokens
within the context budget. No automatic model download occurs. See
[decisions](docs/decisions.md) for installed model verification.

Focused tests require no running model:

```sh
uv run pytest -q tests/test_ask.py tests/test_ask_schemas.py tests/test_hybrid.py
```

The prompt treats records as untrusted data, requires evidence-only answers,
distinguishes reports from established findings, and requests abstention on
weak/ambiguous evidence. Citation membership validation cannot prove claim
support or prevent every unsupported statement/prompt injection. Live answer
quality and human-reviewed Q&A evaluation remain unverified; Phase 2 acceptance
is still pending.

### Persistent local services

See [systemd deployment and rollback](docs/local-services.md) for automatic
startup using the existing PostgreSQL containers and host Python/Node runtimes.
Service installation/enabling is manual; deploy from stable `main`.

### Local frontend

With FastAPI running on `http://127.0.0.1:8000` as above (and the indexed
database/Ollama available), open a second terminal. Install Node.js 22 or newer
(Node 24 LTS recommended), then:

```sh
cd frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:3000`. The single-question page shows loading, answers,
insufficient-evidence reasons, API errors, and cited filenames/PDF page numbers.
Select a cited source to expand or collapse its original retrieved passage.
Unresolved citations produce an error; uncited passages are omitted. Each expanded
source with an available asset has an **Open original PDF** link targeting a new
tab and its starting PDF page (`#page=N`). Missing assets show an unavailable
message; invalid page numbers omit the page jump. FastAPI serves original PDFs
inline for the browser's native viewer, which also supports saving the PDF.
Browser settings may force downloads; page jumps depend on the viewer.

Next.js forwards `/api/search`, `/api/ask`, `/api/feedback`, and `/api/assets/{asset_id}` to FastAPI, so no backend
CORS setup is needed.
To change the backend origin, copy `frontend/.env.example` to
`frontend/.env.local` and set `API_BASE_URL`. Restart the dev server after changes;
production builds capture this setting, so rebuild when changing it.
Run `npm run typecheck` and `npm run build` from `frontend/` to verify;
`npm start` serves the built app locally.

#### Document search and the Blue Book pilot

The page defaults to **Ask**. Select **FAA Records**, **Project Blue Book**, or
both using the library checkboxes; at least one is required. Ask sends
`collection_ids` to `POST /api/ask`, retrieves five candidates sequentially from
each selected library using its existing retrieval configuration, and makes one
Qwen/Ollama call. Changing the selection clears the displayed answer and feedback.
Search retains its single-library selector.
Each search sends one `collection_id` to `GET /api/search`; it does not generate an answer. Ranked passages include
available similarity scores and PDF links. Blue Book search results and expanded
Ask citations show case NAID,
object ID, original case-page number, **Unverified OCR**, and the original NARA
JPG link. **Open locally derived PDF** opens the single-page PDF assembled from
that scan: its PDF page 1 is distinct from the original case-page number.
Original case-page numbers reflect catalog ordering, not printed page labels.

To use both existing databases through one API (see [pilot setup/import instructions](docs/bluebook-ocr-retrieval-pilot-20261114.md)),
run from the repository root:

```sh
docker compose up -d db
docker start uap-bluebook-pilot-db
DATABASE_URL=postgresql://uap:uap_local@localhost:5433/uap_oracle \
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@localhost:5434/uap_bluebook_pilot \
  uv run uvicorn uap_oracle.api:app --host 127.0.0.1 --port 8000
```

In another terminal:

```sh
cd frontend
API_BASE_URL=http://127.0.0.1:8000 npm run dev
```

Choose one or both libraries for Ask, or one for Search; switching requires no API restart or
frontend reconfiguration. Try the FAA question “Were three flashing lights
reported moving above a thunderstorm?” and the Blue Book question “What did the
Ernest Harmon AFB report say about a flash and a hand burn?” Ollama and the
configured Qwen model must be running for Ask. All requests and PDF links use the
same API origin. Both databases' PDF files must exist beneath `UAP_ASSET_DIR`
(default `data/assets`); this task copies or indexes no data.

`collection_id=nara-493468575` uses `DATABASE_URL` (FAA on port 5433 by default).
`collection_id=nara-597821-ocr-pilot` uses `BLUEBOOK_DATABASE_URL` when set.
If that optional variable is unset, both filters use `DATABASE_URL`, preserving
existing single-database setups, including pilot-only deployments. Omitting
`collection_id` (and `collection_ids` for Ask) uses only `DATABASE_URL`; it never
fans out across databases. Legacy Ask `collection_id` remains supported; supplying
both selector fields returns 422. An empty list returns 422 and duplicates are
searched once. CLI import/migration commands continue to use `DATABASE_URL` exclusively.
Environment settings are read at process startup; the commands above pass them
explicitly (`.env` is not automatically loaded by the application).

Unknown collection IDs return HTTP 422. An unavailable selected database returns
503 without falling back to another library; Ask retains its structured
`retrieval_unavailable` error. Connections have a five-second connection timeout.
PDF links include `?collection_id=nara-597821-ocr-pilot` for Blue Book and route
directly to that database, retaining file-boundary/hash checks. FAA links remain
unchanged. Existing standard/hybrid retrieval settings and feedback are retained.
Blue Book OCR remains explicitly unverified, including evidence sent to Qwen.
The 10,000-byte UTF-8 budget measures the exact compact evidence array sent to
Qwen, including JSON whitespace. It preserves passages, citation IDs, library and
filename identity, PDF pages, derived-PDF status and source-page OCR verification.
Full provenance, hashes and links remain in API evidence for the frontend. Ask
visits rank 1 from each library, then rank 2 through 5; at equal rank, smaller
serialized items go first, with stable collection/evidence IDs breaking size ties.
Whole items that do not fit are skipped; later ranks remain eligible. Raw scores
are never compared across libraries. Question, library statuses, system prompt
and output schema remain outside this evidence-only cap. See the
[real Qwen replay and limitations](docs/multi-library-compact-rank-qwen-20261123.md).
The [targeted instruction trial](docs/multi-library-targeted-instruction-qwen-20261123.md)
improved factual scores but lost OCR caveats; its prompt change was reverted.

Responses include `libraries` with each collection's availability, retrieved
candidate count, and selected evidence count. These counts describe context sent
to Qwen, not necessarily sources cited by its answer. A searched library can supply
zero evidence. If any selected library is unavailable, Ask returns structured HTTP
503 with the failed IDs, retains valid evidence from healthy libraries, and skips
Qwen rather than generating an answer from an incomplete search. Legacy omission
of both selectors keeps the original default-database search; when it returns no
rows (or fails), its status label is `default-database`.

```sh
curl -s http://127.0.0.1:8000/api/ask -H 'Content-Type: application/json' \
  -d '{"question":"What do the reports describe about lights?","collection_ids":["nara-493468575","nara-597821-ocr-pilot"]}'
```

See [multi-library validation and decisions](docs/multi-library-ask-20261123.md)
and the earlier [unified API validation](docs/unified-library-api-20261115.md)
and [Ask validation and limits](docs/bluebook-ask-20261115.md).

Browser regression checks use external Playwright Core and Chrome, without
adding application dependencies:

```sh
cd frontend
NODE_PATH=/path/to/tooling/node_modules node checks/citations.cjs
NODE_PATH=/path/to/tooling/node_modules node checks/feedback.cjs
NODE_PATH=/path/to/tooling/node_modules node checks/ask-library.cjs
# Optional real pilot Qwen answer and source-byte checks:
NODE_PATH=/path/to/tooling/node_modules LIVE_ASK=1 node checks/ask-library.cjs
NODE_PATH=/path/to/tooling/node_modules node checks/search.cjs
# With the frontend connected to the live pilot API:
NODE_PATH=/path/to/tooling/node_modules LIVE_SEARCH=1 node checks/search.cjs
```

`search.cjs` checks filtering, provenance, page numbering, safe links, scores,
loading/empty/error states, library changes and narrow layouts. Its optional
live check verifies returned PDF/JPG bytes against their recorded SHA-256 hashes.

Each generated answer offers **Yes / Partially / No** for “Does the cited evidence
support this answer?” Acknowledgment disables further ratings for that displayed
answer; failures allow retry. There is no comment field.
`POST /api/feedback` accepts `question` (1–500 characters), `answer` (1–65,536),
`feedback` (`yes`, `partial`, `no`), and `cited_evidence_ids` (1–50 nonblank IDs,
up to 256 characters each). Extra fields, including log paths, are rejected.
The backend creates/appends `data/evaluations/answer_feedback.jsonl` relative to
its working directory (start it from the repository root). Each line includes
these fields plus a UTC `timestamp`, `model`, and `comment: null`. Existing
`data/` ignore rules keep this local log out of Git.

Ratings, questions, answers, and evidence IDs are client-submitted, without server verification
or persistent deduplication. Duplicate prevention applies to the displayed answer;
refreshing or retrying after a lost acknowledgment can create another entry.
Because `/api/ask` exposes no model identifier, `model` records the configured
Ollama model **at feedback receipt**, not a verified generation-time identity.
Keep model configuration stable between answering and rating. Feedback does not
change retrieval or generation. Focused backend checks: `uv run pytest -q
tests/test_feedback.py`; browser checks: `frontend/checks/feedback.cjs`, using the
same external Playwright Core setup as `frontend/checks/citations.cjs`.

### Optional hybrid search

Use `search_mode=hybrid-v1` for the evaluated keyword-plus-vector approach:

```sh
curl --get 'http://127.0.0.1:8000/api/search' \
  --data-urlencode 'q=Show reports of small UFOs.' \
  --data 'collection_id=nara-493468575' --data 'search_mode=hybrid-v1'
```

This preset selects the evaluated preprocessing, BM25/vector rank fusion, ten
candidates per query formulation and MiniLM reranking. It overrides individual
search-setting selectors; `limit` defaults to 5 and supports 1–10. Collection
filtering and optional adjacent context remain available. Omitted mode or
`search_mode=standard` preserves existing behavior. No migration or reindex is needed.

The evaluator supports the same preset:

```sh
uv run uap evaluate --questions benchmarks/faa_questions_fresh_v2.json \
  --search-mode hybrid-v1 --limit 5
```

Responses expose candidate-generation details and preserve raw passages, source
hashes, page references and original-PDF routes. The [integration notes](docs/hybrid-search-mode-20261109.md)
explain the fixed settings, score meanings and request-local lexical index. The
[reviewed comparison](benchmarks/hybrid-candidate-judged-results-20261109.md) found
full support for 14/20 questions versus 11/20 under the optional reference;
complex relationships remain imperfect. This mode is opt-in, with defaults unchanged.

### Optional neighboring context

Add `context=adjacent` to expose neighboring chunks from each returned document:

```sh
curl --get 'http://127.0.0.1:8000/api/search' \
  --data-urlencode 'q=Which report about a child believed to be aboard a UFO-shaped balloon later recorded that he had been found safe at home?' \
  --data 'collection_id=nara-493468575' --data 'context=adjacent'
```

The default is `context=off`; omitted/off requests retain the existing response
shape. With `adjacent`, each result gains `context.profile`, `context.passages`,
`context.added_characters` and the configured bounds. Results without neighbors
have an empty `context.passages` list.

The versioned `adjacent-chunks-v1` policy adds at most the previous and next
chunk from the same document/chunking version, with at most 4,000 added source
characters per result. Whole chunks are skipped if they exceed that budget;
text is not clipped. Each additional excerpt has its own `chunk_id`, PDF page
range, `page_spans`, original-PDF `source` link and `extraction_ok` status. It is
marked `ranked: false` and has no relevance score. Neighbors appear previous
then next; the ranked primary excerpt remains in `passage`.

Context is attached after final ranking/fusion and is never embedded or sent
to the reranker. Primary scores, matches, page ranges and ordering stay intact.
This improves context within returned documents; it does not retrieve different
documents or recover sources ranked below the result cutoff. It works with both
retrieval modes, reranking off/on, the spacing view and the multi-query policy.
If the primary source changes between search and context loading, the optional
request returns HTTP 409 and asks the client to repeat the query. No migration,
reindex or additional model is needed. See the
[API implementation and verification](docs/adjacent-context-api-20261108.md).

The FAA collection now indexes verbatim `REMARKS` / `DESCRIPTION` narratives
under chunking version `page-aware-narrative-token-v3`. Complete extracted page
text and original PDFs remain intact. Chunk metadata records end-exclusive
character offsets into page text. Recognized SKYWATCH footers are excluded;
unknown layouts, continuation pages, missing headings, and empty narratives
fall back to full-page text with an explicit selection reason. Other collections
retain full-page selection. The 2,000-character cap and page references still apply,
with additional checks against both actual model tokenizers. Overlong spans split
at fitting whitespace boundaries, with a character fallback for unbroken text.

To upgrade an existing index, run `uv run uap ingest` with the same input paths.
The changed chunking version rebuilds chunks and embeddings; a second unchanged
run skips them. No SQL migration is needed. Existing stored chunks are replaced,
so old chunk IDs in saved results are historical references; original document
identities, page text, and PDFs are retained. Earlier benchmark reports remain
available for comparison. Narrative chunking is separate from sentence retrieval and the optional hybrid ranking preset.

Search now uses the versioned [aviation query glossary](docs/aviation-glossary.md)
by default. It adds matched aviation definitions only to query embedding input;
the original question and source passages remain unchanged. Use
`glossary=off` on `/api/search`, or `uap evaluate --glossary off`, to reproduce
unexpanded queries. No reindexing is needed. Responses and evaluation artifacts
record the glossary identity and actual derived input. In the
[glossary comparison](benchmarks/baseline-003-glossary.md), Q22 improved from rank
12 to 1 and hits @5 rose from 17/26 to 18/26 with no lost top-five hits. Only two
questions triggered expansion; broader vocabulary needs further evaluation.

## OCR and container option

Native PyMuPDF extraction runs first. Pages with fewer than 12 words invoke Tesseract OCR; page records retain method, status, word count, and OCR confidence. Install Tesseract on the host, or use the optional app container (which includes it):

```sh
docker compose --profile app build app
docker compose run --rm app uap migrate
docker compose run --rm app uap ingest --limit 1
docker compose --profile app up -d app
```

The container reads the repository's `data/` directory. For an external ZIP or JSON path, copy it under `data/` or add a local volume mount. On the current workstation, Tesseract 5.3.4 and English language data have been verified; the container remains an alternative to installing host OCR dependencies.

## Checks, index state and known limits

```sh
uv run pytest -q
UAP_TEST_DB=1 uv run pytest -q  # includes database idempotence and duplicate-hash test
docker compose run --rm app pytest -q
```

The local index contains all 575 supplied PDFs across 576 pages, matching the series metadata's item count. The [initial full ingestion report](docs/full-corpus-ingestion-20261108.md) records the staged import and frozen historical index. The subsequent [token-safe upgrade](docs/token-safe-indexing-20261108.md) rebuilt representations into 578 parent embeddings and 2,248 sentence embeddings. Both imports had zero failures; the latest repeat skipped all 575 without changing document data. Original document identities/metadata, page text and PDF assets remain intact; chunk/sentence identities changed with their processing versions.

All pages use native extraction with status `ok`; none requires the current OCR fallback. The existing image-only fixture separately exercises real Tesseract OCR. The token-safe upgrade fixes the earlier long-report embedding truncation and focused MiniLM HTTP 422 failure. Parents and sentences now fit BGE's 512-token input and MiniLM's pair budget, including the optional spacing view. MiniLM reserves 128 content tokens for each query/formulation; over-budget queries return HTTP 422 with a shortening instruction. Prepared embedding queries are separately checked after glossary/hints and fail explicitly above 512 tokens. No input is silently clipped by these paths.

Upgrade an existing index using the same original input paths, then audit it:

```sh
uv run uap ingest --pdf-dir data/raw/nara/493468575/pdfs \
  --metadata data/raw/nara/493468575/catalog-export-493468575.json
uv run uap audit-tokens --collection nara-493468575
```

Snapshot the database before upgrading if historical chunk identities are needed.
The upgrade replaces chunks/sentences; `index-sentences` alone cannot repair
oversized parent chunks. No SQL migration is needed. Ingestion uses the pinned
MiniLM tokenizer for sizing even when reranking is disabled; it downloads only
that tokenizer when needed, without initializing the reranker inference model.
The read-only audit checks stored/derived budgets, sentence completeness/spans,
tokenizer identity and runtime token IDs. Run it after ingestion finishes; mixed
old/new versions during an upgrade fail the audit explicitly.

Before the token-safe upgrade, the unchanged optional reference achieved **29/50 known-source hits @5** on 575 PDFs, versus 42/50 on 176. Existing questions changed 20→8/26; new questions 22→21/24, with zero search errors. The [fresh token-safe reference](benchmarks/baseline-013-token-safe-575.md) reproduces 29/50 under v3 and 39/50 under the reviewed v4 labels. Several unjudged new passages directly support questions whose historical filenames were missed; labels remain incomplete. See the [full-corpus comparison](benchmarks/baseline-011-full-575.md). The NARA JSON is series-level metadata, not per-file titles or document URLs. Original repeated `Latitude` labels are preserved. Parsed dates/titles are derived and remain reviewable. Review source rights/restrictions before public PDF redistribution.

See [overview.md](overview.md) for Phase 1 scope and [docs/decisions.md](docs/decisions.md) for implementation choices.

The separate [new twenty-question evaluation set](benchmarks/faa_questions_fresh_v2.json)
is finalized: ten ordinary and ten harder searches, including the approved Q20
replacement. The [first evaluation](benchmarks/baseline-015-fresh-v2-defaults-vs-reference-20261109.md)
measures **8/20 defaults versus 9/20 optional-reference known-source hits @5**:
ordinary 3/10→4/10, harder 5/10→5/10. Reference gains Q2/Q7 and loses Q1.
Five repetitions are stable; warm in-process p50/p95 are 36.45/41.00 ms versus
822.81/956.50 ms. Integrity checks pass and defaults remain unchanged. The
[blinded passage review](benchmarks/reviews/fresh-v2-20261109T151845030197Z/packet.md)
is complete (164/164 user-confirmed cards). The [judged followup](benchmarks/fresh-v2-judged-review-20261109.md)
finds full-support Precision@5 **15% versus 16%**, with at least one full result
for **12/20 versus 11/20 questions**. This was assistant-assisted, configuration-masked
review; partial support remains separate. Defaults remain unchanged. Keep these
source-derived group results separate from the existing development set.

Retrieval benchmark questions and supporting evidence are in
[benchmarks/](benchmarks/README.md). The latest [v7 labels](benchmarks/faa_questions_v7.json)
retain earlier additions and add Q5's rank-three source alongside its original.
The [fresh v7 defaults/reference comparison](benchmarks/baseline-014-defaults-vs-reference-v7.md)
measures **30/50 (60%) known-source hits @5 under actual API defaults** and
**42/50 (84%) under the optional reference**, gaining thirteen questions and
losing Q22. Warm in-process median times are about 36/882 ms; these are single-pass
observations, not load tests. Both runs have zero search errors and verified
citations; Q38 still needs neighboring context for complete evidence. Defaults
remain unchanged. The subsequent twenty-question passage review is complete;
those exposed questions now serve as regressions.
Q5's rank-five partial candidate remains outside the
positive labels; see the [Q5 decision](docs/reviews/q5-label-decision-20261108.md),
the [Q14 review](docs/reviews/q14-label-decision-20261108.md),
the [Q41 review](docs/reviews/q41-label-decision-20261108.md)
and the [earlier review qualifications](docs/reviews/faa-label-decisions-20261108.md).
The [label-only rescore](benchmarks/baseline-012-v4-label-rescore.md) gives
**39/50 known-source hits @5 (78%)**, versus 29/50, on the same saved rankings
from before the token-safe upgrade. This changes evaluation credit, not model
behavior. A [fresh run on the token-safe index](benchmarks/baseline-013-token-safe-575.md)
reproduces 29/50 with v3 and 39/50 with v4, with zero errors or truncation.
Q38 still returns the correct PDF and safe-at-home update, but its smaller chunk
omits the earlier UFO-shaped-balloon context; unchanged hit counts do not imply
unchanged passage completeness. A separate [offline neighboring-context experiment](benchmarks/neighbor-context-results-20261108.md)
restores that missing context with one cited neighboring chunk. The optional
`context=adjacent` API feature now exposes that context after ranking. Run the latest dataset with application defaults:

```sh
uv run uap evaluate --questions benchmarks/faa_questions_v7.json --limit 5
```

Historical v3 results and label bytes remain preserved. The measured optional reference uses the explicit command in the
[full-corpus report](benchmarks/baseline-011-full-575.md). Preserve the original
26-question JSON for historical comparisons and report v3's existing/new groups
separately. Dataset metadata records its pre-run creation snapshot; dated run
artifacts record actual evaluations.

This uses the same search function as the API without needing a server. It saves
ranked passages, configuration, corpus fingerprints, errors, and known-source
metrics under the Git-ignored `benchmarks/results/` directory. Labels remain draft
and incomplete. See the [first baseline report](benchmarks/baseline-001.md) for
results and their limitations.

The [updated label report](benchmarks/baseline-001-labels-v2.md) records the rescore
after five additional supporting labels were confirmed. Dated implementation and
verification notes are maintained in the [work log](docs/work-log/README.md).

The historical [narrative baseline](benchmarks/baseline-002-narrative.md) records the
verified reindex: known-source hits @5 increased from 15/26 to 17/26 and MRR @5
from 0.310 to 0.511. Q2 and Q22 regressed; Q1 still misses at five. Labels and
questions were unchanged, and these remain development-set measurements.

## Optional narrative + sentence search

Ingestion now retains the complete narrative embedding and also stores a vector
for each verbatim sentence in a separate `sentence_embeddings` table. Sentence
records include the parent chunk, model/revision, representation version
`punctuation-token-safe-v2`, chunk offsets and original page character spans.
PDFs, page text, narrative chunks and narrative vectors remain intact.

Apply the additive migration, then backfill an existing collection from stored
chunks without repeating PDF extraction or narrative embedding:

```sh
uv run uap migrate
uv run uap index-sentences --collection nara-493468575
```

New ingestion creates both representations automatically. Ingesting unchanged
inputs repairs missing sentence vectors; an unchanged repeat skips them.
Backfill commits per document, records failures in processing runs/events,
returns a nonzero CLI exit status on failure, and can be retried. Deleting a
parent chunk also deletes its sentence vectors. Representation/model revisions
are indexed separately; search uses only the current versions.

Narrative-only search remains the default. Opt in through the API or evaluator:

```sh
curl --get 'http://127.0.0.1:8000/api/search' \
  --data-urlencode 'q=Are there reports of a stationary light repeatedly turning on and off?' \
  --data 'collection_id=nara-493468575' --data 'retrieval=narrative-sentences'
uv run uap evaluate --retrieval narrative
uv run uap evaluate --retrieval narrative-sentences
```

Both modes return unique documents, ordered by each document's highest matching
score. The optional mode considers narrative and sentence vectors using the same
query preparation and cosine similarity. It scores all eligible representations
before selecting documents, so duplicate sentences cannot consume result slots.
Responses expose the retrieval mode/version. `passage`, `chunk_id` and page range
refer to the complete parent chunk; `match` identifies the winning representation
and, for sentence matches, its text, sentence ID, chunk offsets and page spans.
The local original-PDF asset link remains available.

An incomplete sentence index returns HTTP 409 in the optional mode; run the
backfill for the requested collection (or every collection if searching without
a collection filter). Narrative-only mode remains usable. No frontend toggle is
required.

Sentence splitting uses punctuation followed by whitespace/end, preserves
verbatim source spans, and leaves decimals intact. Overlong sentences also split
to fit the token budgets. Abbreviations can split
incorrectly; sentences spanning existing chunk boundaries remain separate
fragments. Narrative vectors retain context for relationships spanning sentences.
Exact maximum-score search and completeness checks suit this small local corpus;
performance and sentence-count bias need review before scaling. Sentence mode
alone includes no lexical retrieval or reranking; optional reranking is described
below. See the
[implementation benchmark](benchmarks/baseline-004-sentences.md) for measured gains
and ranking regressions on the incomplete-label development set.

## Optional local reranking

Search can retrieve a pool of reports and then use a local cross-encoder to
reorder them by relevance to the original question. The simple `minilm-v1`
profile uses FastEmbed's `Xenova/ms-marco-MiniLM-L-6-v2` model, pinned to revision
`a09144355adeed5f58c8ed011d209bf8ee5a1fec`, on CPU with two threads.
It downloads its model files into `data/cache/fastembed/rerank` on first use;
subsequent inference is local. Documents and questions are not sent to a hosted
inference service. No migration or reindexing is needed.

Install the current dependencies and opt in:

```sh
uv sync --extra dev
curl --get 'http://127.0.0.1:8000/api/search' \
  --data-urlencode 'q=Are there reports of a stationary light repeatedly turning on and off?' \
  --data 'collection_id=nara-493468575' --data 'retrieval=narrative-sentences' \
  --data 'reranker=minilm-v1' --data 'candidate_limit=10' --data 'limit=5'
uv run uap evaluate --retrieval narrative-sentences --reranker off
uv run uap evaluate --retrieval narrative-sentences --reranker minilm-v1 --candidate-limit 10
```

Both `retrieval` modes support reranking. `reranker=off` remains the default.
`candidate_limit` defaults to 10 and accepts 1–50; when reranking it must be at
least the requested result `limit`. The pool contains unique documents selected
by the existing cosine search. The reranker reads the original question, without
appended glossary definitions, together with each candidate's entire parent
chunk. Reports can have several token-safe chunks; only the retrieved parent
chunk is reviewed, and related evidence can span other chunks. The first-stage
aviation glossary remains unchanged.

Returned passages, parent chunk IDs, first-stage `match` provenance and original
PDF references are retained. `score` remains the original cosine similarity;
`rerank_score` is a separate raw model score, and results are ordered by that
score when enabled. Raw reranker scores can be negative and are not probabilities
or comparable with cosine similarity. `retrieval_rank` records the original
candidate position. `reranking` metadata records the pinned model, runtime,
original-question/full-parent-chunk input policy, candidate references and scores,
token counts and reranking duration. Evaluations also save candidate known-source
metrics and total query latency.

Reranker failure returns HTTP 503 rather than silently falling back to another
ordering. Queries exceeding 128 content tokens or query/passage pairs exceeding
512 tokens return HTTP 422 instead of silently clipping evidence. The documented
[token-safe verification](docs/token-safe-indexing-20261108.md) captured 40 actual
pairs, with a maximum of 392 tokens in that run; configured limits remain the contract.
A reranker cannot recover a document outside its candidate pool, and
relevance scoring does not certify facts or logical consistency.

On the historical 26-question development benchmark, top-10 reranking improved hits @5 from
21/26 to 22/26 and MRR from 0.647 to 0.734, recovering Q25. It did not recover
Q21 and regressed Q5/Q22 within five. Median warm query time increased from about
44 ms to 287 ms on this machine. See the [reranking report](benchmarks/baseline-005-reranker.md)
for actual runs, provenance, and limitations. The profile remains optional.

The [Q22 fixed-pool diagnosis](benchmarks/q22-ranking-results-20261108.md)
recovers received-alert reports with query definitions or passage acronym
expansion, but both fail negation and sensor-relation checks. These transformations
remain diagnostic; production reranker inputs are unchanged.

The [Q36 layout experiment](benchmarks/q36-remarks-layout-results-20261108.md)
finds that verbatim REMARKS-only input moves its source from eighth to first in
a fixed eleven-source pool and from rank 253 to 35 in combined retrieval. The
source still misses the ten-candidate cutoff. One page matches this layout.
The subsequent [temporal/negation screen](benchmarks/q36-temporal-screen-results-20261108.md)
fails: all eight unsupported synthetic cases rank first separately, and positives
beat only 3/8 matched negatives. The layout transformation remains experimental;
these results do not justify further question-specific tuning or production adoption.

The [Q24 Navy/USN test](benchmarks/q24-navy-terminology-results-20261108.md)
recovers its manually included source through passage acronym expansion, but
fails reporter-role, shape/size and negation checks, newly promoting a wrong-size
case. Query-side definition alone leaves the source sixth. Neither preparation
is adopted; first-stage candidate retrieval remains unresolved.

The [Q3 depth comparison](benchmarks/q3-candidate-depth-results-20261108.md)
recovers its original source at final rank one with twenty candidates instead
of ten, without changing the query or passages. Shared scores remain exact.
The subsequent [temporal/conjunction screen](benchmarks/q3-temporal-screen-results-20261108.md)
fails: all fourteen unsupported synthetic cases rank first separately, and positives
beat only 2/14 matched negatives. Source recovery stands as a narrow finding;
production candidate depth remains unchanged pending broader evaluation.

The [Q40 color/pulsation screen](benchmarks/q40-conjunction-screen-results-20261108.md)
also fails despite reproducing its depth-fifteen source recovery. All sixteen
unsupported synthetic cases rank first separately; positives win 14/32 matched
comparisons. Both source recoveries remain narrow findings, without establishing
reliable conjunction matching or justifying a production depth change.

The proposed [broader reranker/relevance evaluation](benchmarks/reranker-relevance-evaluation-design-20261108.md)
separates balanced semantic controls, human-judged real passages and end-to-end
model/depth comparisons. It inventories the existing controls, addresses the
cached alternative's batching sensitivity and defines proposed acceptance gates.
The broader alternative-model study remains a plan. The separate fresh-v2 review
and hybrid integration are complete; see the current documentation map.

### Optional narrow multi-query policy

The experimental `follow-flights-v1` policy keeps the original query and adds one
`aircraft` → `flights` formulation only when whole-word `aircraft` and
`follow`/`follows`/`followed`/`following` occur together. Tracking alone does not
trigger it. Enable it with MiniLM; both settings default off.

```bash
uv run uap evaluate --retrieval narrative-sentences --reranker minilm-v1 \
  --candidate-limit 10 --query-policy follow-flights-v1 \
  --text-view reviewed-spacing-v1
```

The API accepts the same names as query parameters: `query_policy=follow-flights-v1`
and `text_view=reviewed-spacing-v1`. No reindex or migration is needed. Each
formulation retrieves ten unique documents by default; the complete deduplicated
union (at most twenty) is reranked with each formulation. Equal reciprocal-rank
fusion with k=60 orders the final five. Original-query order breaks fusion ties.
When formulations select different chunks from one document, the original-query
parent is retained. The policy requires `reranker=minilm-v1`.

The separate text view defaults to `original`. `reviewed-spacing-v1` applies only
two reviewed literal space insertions (`notmovingbutisfollowinghisflight` and
`).PICobserved`) uniformly to matching chunks. It embeds derived narratives and
sentences in a bounded in-memory cache keyed by source content, provenance,
retrieval setting and model revision, and supplies the spaced parent to MiniLM.
It leaves stored vectors, source text and original PDFs unchanged. Returned
`passage` and `match.text` remain raw; `embedding_text`, `derived_search_text`, edit
records and mapped source offsets identify the derived model input. This is a
small-corpus experimental view, not a general word-splitting solution.

Responses expose formulations, prepared retrieval queries, candidate pools,
per-formulation reranker scores/ranks, and `fusion_score`. With this policy,
`score` belongs to `retrieval_query`; `rerank_score` is the original-query MiniLM
score. Union `retrieval_rank` is a pool position, not a relevance ranking. The
evaluator reports candidate-pool membership separately from final retrieval
metrics. Nonmatching queries use one retrieval/reranking pass.

On the unchanged 26-question development benchmark, enabling **both** settings
with narrative + sentence search and MiniLM improved known-source hits@5 from
22 to 23, recovering Q2 at rank 5. Neither option alone recovered Q2. Q14, Q20
and Q21 remain top-five misses; labels are incomplete, and this policy was tuned
on these development examples. See `benchmarks/baseline-006-follow-policy.md`.

To enable the optional Q14 wording hint, add `--query-hint dogfighting-v1` to
that command (API: `query_hint=dogfighting-v1`). Default: `off`. The narrow rule
requires whole-word `aircraft` and the phrase `fight one another`, ignoring case.
It appends `Related wording: aircraft dogfighting.` only to embedding input;
MiniLM receives the original question. Questions containing recognized negation
(no/not/never/without/neither/nor/cannot or n't contractions) skip the hint.
This conservative check is not a general language parser. Response
`query_hint` metadata identifies matches, applied hints and negation skips;
query preparation exposes actual model input. There is no additional query,
model, ingestion step or reindex. With the other optional settings above, the
live benchmark reaches 24/26 hits@5; Q14's expected report is third. Q20 and Q21
remain misses. This remains a development-tuned opt-in rule.

For the experimental military expansion as well, use `--query-hint aviation-v1`
(API: `query_hint=aviation-v1`) **in place of** `dogfighting-v1`. This combined
hint profile retains the dogfighting rule and adds the measured military hint
when whole-word `military` and the phrase `fighter pilots` occur together:
`Related wording: military fighter aircraft; Air Force; USAF; Navy; USN.`
The same conservative negation check applies. `dogfighting-v1` retains its prior
behavior; hints still default off. The hint profile is separate from the
`aviation-v1` glossary option. Both affect embedding input, while the original
question feeds MiniLM. Responses list matched/applied rules. These terms are
candidate-retrieval hints, not assertions or synonyms equating military branches.

```bash
uv run uap evaluate --retrieval narrative-sentences --reranker minilm-v1 \
  --candidate-limit 10 --query-policy follow-flights-v1 \
  --text-view reviewed-spacing-v1 --query-hint aviation-v1
```

This optional combination gave 25/26 known-source hits@5 on the historical
26-question development set;
Q14 and Q20 finish third, Q21 remains a miss. Q20 enters exactly at candidate
rank 10 and still has unsupported reports above it. Broader wording, military
branches and larger corpora remain unvalidated. See
`benchmarks/baseline-008-aviation-hints.md`.

The [Q21 investigation and disposition](benchmarks/q21-disposition-20261107.md)
documents the remaining miss, glossary and reranker experiments, and the decision
to defer further tuning of that question. The current glossary and optional
configuration are retained; the experimental sensor-evidence checker is not
integrated. Subsequent full-corpus validation and twenty-question review are
documented above; this disposition preserves the earlier decision. The 25/26 result is a development known-source hit rate,
not answer accuracy or proof of generalization.

## Blue Book file-only OCR pilot

The bounded Phase 4 pilot assembles **derived PDFs** from original NARA JPGs;
these PDFs are not NARA originals and are not registered with `/api/assets`.
No database, embeddings, or Encounter Atlas integration is involved.

```sh
# Tesseract must be installed; use the existing Python environment.
# Inventory all local cases without OCR or network access:
uv run python -m uap_oracle.bluebook_pilot --inventory-only
# First run verifies the 45 selected JPGs against exact catalog URL bytes:
OMP_THREAD_LIMIT=1 uv run python -m uap_oracle.bluebook_pilot --verify-source
# Repeat offline using matching verification proofs and output hashes:
OMP_THREAD_LIMIT=1 uv run python -m uap_oracle.bluebook_pilot
```

Defaults: `--input data/raw/nara/597821`,
`--selection config/bluebook-pilot.json`,
`--output data/derived/bluebook-pilot`. Run from the repository root; outputs
must remain under Git-ignored `data/`, separate from originals. Initial URL
verification requires NARA access and fails on a byte mismatch; the command
never infers provenance solely from a local ordinal filename. Cached verification
proofs bind the case, object ID, original filename, URL and JPG SHA-256.

Each case produces `<NAID>.derived.pdf`, `manifest.json`, `pages.json` and
`page-NNN.txt`. The manifest distinguishes original JPG assets, derived PDFs
(with no original PDF URL), and derived OCR text. Page records preserve the
original `digitalObjects` array order and full raw object metadata. A missing
`metadata.json` falls back to the repaired catalog; conflicting metadata or
missing/extra pages blocks processing and is recorded in `inventory.json`.
The raw/repaired catalog is never rewritten. Unchanged outputs are hash-checked
and skipped; altered outputs are regenerated. Environment/model hashes and
explicit derived page sizing are recorded. Do not run concurrent commands into
the same output directory.

See the [pilot findings and review limits](docs/bluebook-ocr-pilot-20261110.md)
before using the OCR text: extraction statuses alone do not establish
text quality. The [TSV parser correction](docs/bluebook-tsv-parser-fix-20261110.md)
records the regression fixtures and offline rerun; faint scans, handwriting and
reading-order limitations remain. Original JPGs remain under `data/raw/`; PDFs, OCR, verification
proofs and local review artifacts remain under `data/derived/`.

For offline page-by-page review, open
[`data/derived/bluebook-quality-review-20261110/index.html`](data/derived/bluebook-quality-review-20261110/index.html)
in a browser. It includes 23 current flagged pages and 10 additional historical
visual-review pages, source images beside saved OCR text, confidence/flags, and
the six reviewer classifications. Export review JSON to save judgments. See
[report scope and verification](docs/bluebook-offline-quality-review-20261110.md).

## Manual Blue Book page text experiment

`uv run uap manual-transcriptions pages --case 28929106` lists pilot object
candidates. `manual-transcriptions validate`, `review`, and explicit `ingest`
use `<case-NAID>/page-NNN.txt` plus a command-generated review record. Viewer page
identity requires an original object-ID confirmation; PDF order is insufficient.
NARA-supplied community/OCR text is validation-only pending reuse clarification.
Only independently image-verified local reference text is eligible for isolated
development ingestion. See the [operator guide](docs/manual-transcriptions.md)
for source declarations, exact-preamble handling, review, safe reruns, test setup
and source-backed search. Existing FAA commands and search defaults are unchanged.

### Phase 4B: temporary local OCR correction experiment

Run one to six explicitly selected NARA OCR pages through the existing Ollama/Qwen
provider with `uv run python -m uap_oracle.ocr_correction_experiment`; see the
[command, temporary review workflow and observed limitations](docs/ocr-correction-experiment.md).
The trial saves original/proposed text, diffs and source-JPG references only until
you finish reviewing them. Proposals remain unverified and ineligible for
indexing. The initial trial did not demonstrate transcription improvement. The six-reference
follow-up adds strict and order-independent scoring and two prompt variants, but
six matched pairs and four unmatched OCR files are now discovered automatically.
Human verification and viewer/object attestations still block accuracy measurement.
Use `--discover --references data/reference-transcriptions` for inventory and
`--benchmark --references data/reference-transcriptions/registry-draft.json` after
human registration to run both prompts; see the linked report for exact commands.
Use `--evaluate` for explicit-page reference-gated trials.

### Qwen Vision null-OCR experiment

The [ten-page offline evaluation](docs/bluebook-qwen-vision-ocr-evaluation.md)
found promising typed-text recovery, unreliable handwriting/form fields and one
repetition failure. It includes file-only reproduction commands; outputs stay
under ignored `data/experiments/`. That experiment performed no ingestion, and
independent human-reference verification remains pending.

The [follow-up recovery](docs/bluebook-qwen-vision-ocr-recovery.md) reconciles all
87 null objects, processes remaining verified local images, and packages saved
candidates in a side-by-side viewer and decision CSV. It never acquires missing
images or writes to the database.

The [targeted source recovery](docs/bluebook-missing-image-recovery-20261124.md)
subsequently acquired the remaining 72 JP2 originals and three metadata records,
with zero OCR requests. It preserves the frozen experimental inventory and provides
a separately validated acquisition overlay plus a current 381-page source-readiness
CSV. The [72-page Qwen recovery](docs/bluebook-qwen-vision-ocr-recovery-complete.md)
uses that overlay in a fresh, file-only run and extends the review package. All
transcriptions remain unverified; later local ingestion was separately authorized.

```bash
# Refresh only the existing review HTML; no inference or decision-file writes.
.venv/bin/python -B scripts/qwen_review_viewer.py \
  --refresh data/experiments/vision-ocr/recovered-72-20261124/human-review/set-02 \
  --catalog data/raw/nara/597821/catalog-export-597821-repaired.json
```

For a reproducible, separate 15-page human-review sample, see
[seeded review sets](docs/bluebook-qwen-review-sets.md). Set 2 excludes the original
ten-page evaluation and reuses the offline viewer with its own decisions CSV.

The [controlled Qwen ingestion](docs/bluebook-qwen-ocr-ingestion.md) adds **82**
provenance-valid candidates to Blue Book on port **5434**: 15 human-accepted and
67 not individually reviewed, all with `qwen_vision` extraction and **unverified**
transcription status. Five candidates remain excluded. Local totals are **356
pages / 425 parent vectors / 5,946 sentence vectors**. Existing NARA OCR and review
holds are preserved. The existing `index-bluebook-ocr` command accepts the new
hash-bound Qwen contract; see the report for preflight, target checks and safe
repeat instructions. Do not use the default FAA connection for this import.

### Blue Book visual classification experiment

The [20-page classification experiment](docs/bluebook-visual-classification-experiment.md)
uses the existing local Qwen Vision model to label document structure and visual
content separately. Results stay ignored under `data/experiments/`; a separate
scan/label HTML review set supports explicit human decisions and CSV import/export.
All classifications remain unverified. See the report for file-only validation
and fresh-run commands; this experiment does not alter OCR or retrieval.

### NARA API OCR scaffold (offline first)

`uap nara fetch`, `uap nara extract`, and `uap nara score` provide independent,
file-only acquisition, verified extracted-OCR parsing and heuristic quality checks.
For manifest-driven acquisition limited to missing object OCR, use
`python -m uap_oracle.bluebook_acquire --data-root DATA --cases CASE --ocr-only`.
The default is a read-only plan; `--execute` enables authorized live calls.
This mode never acquires metadata/images or image proofs; its scoped checkpoints
do not imply full-case ingestion readiness. See the
[OCR-only workflow](docs/bluebook-acquisition-20261123.md#ocr-only-execution) and
[nine-case coverage and quality assessment](docs/bluebook-nine-case-ocr-assessment.md).
For metadata and source images of pages with validated nonempty cached OCR, use
`python -m uap_oracle.bluebook_acquire --data-root DATA --cases CASE --provenance-only --verify-existing`.
This also defaults to a read-only plan. It refuses absent/invalid OCR evidence,
never requests OCR, leaves null-text images out of scope, and uses a separate
checkpoint identity. See the [targeted provenance audit](docs/bluebook-nine-case-provenance-audit.md).
See [offline examples, storage/versioning and live activation](docs/nara-api-pipeline.md).
No API key or network is needed to extract saved responses or run fixtures;
community-transcription parsing remains provisional.
