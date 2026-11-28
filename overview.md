# UAP Archive Intelligence — Project Overview

**Status:** Phases 1–3 complete for the local prototype (2026-11-09); **Phase 4 multi-source retrieval is active; OCR fidelity and human review remain incomplete**\
**Primary audience:** Codex and contributors working in this repository\
**Architecture decision:** Local Python/FastAPI + PostgreSQL/pgvector; public deployment remains deferred\
**Initial source:** U.S. National Archives and Records Administration (NARA), FAA UAP records, collection NAID `493468575`

> **Instructions to coding agents:** Treat this file as project intent and an architectural starting point, **not** as proof that particular code, directories, tables, services, or data files already exist. Inspect the repository before making changes. Prefer small, testable implementations and document technical choices. Preserve verified Phases 1–3 behavior. Phase 4 targets the acquired Project Blue Book scanned case sample, real OCR validation, and joint FAA/Blue Book search with accurate case/page provenance. Do not silently expand it into image understanding, cloud deployment, new retrieval strategies, or a knowledge graph.

## 1. Mission

Build a **source-grounded document intelligence / retrieval-augmented generation (RAG) system** over publicly released U.S. government UAP records. The system should eventually let a user ask natural-language questions in a public web chatbot, inspect original documents and images, and verify claims through reliable citations to the underlying government sources.

This is an **AI/software engineering learning project and independently developed portfolio application**. The reusable engineering product is the document ingestion, retrieval, provenance, evaluation, and serving infrastructure; UAP records are the first use case. We are **not** attempting to establish the truth of UAP claims. Distinguish a report's statements from verified findings and distinguish original evidence from generated interpretations.

### Long-term capabilities (phased; not all implemented)

- Natural-language search and grounded question answering over multiple government collections.
- Evidence citations tied to source document and page, with original PDF/page viewing.
- Questions about selected document pages, photographs, and diagrams using vision-capable models; eventually visual search across images.
- Hybrid lexical/vector retrieval, reranking, filtering, and systematic retrieval/citation evaluation.
- Cross-document comparison and cautious discovery of potential relationships or patterns.
- A public frontend and API with enforceable application quotas and cloud spending safeguards, targeting approximately **$50–$200/month**.
- Local installation with open models (Ollama), alongside a public deployment using hosted text/vision inference when practical.
- Optional MCP client/server integrations **after** the core retrieval functionality works.

## 2. Completed milestone: Phase 1 — local RAG foundation

**Goal:** Build a reproducible importer for the FAA collection, establish canonical collection/document/page/chunk/asset schemas, extract PDF text with an OCR fallback path, generate embeddings, and expose a **local FastAPI semantic search endpoint returning source-backed passages**.

**Status: COMPLETE (2026-11-09)** for the agreed local search foundation. Phase 1 deliberately stops at evidence retrieval; model-generated answers begin in Phase 2. Completion is based on the recorded tests and isolated clean-setup rehearsal, not a claim of production readiness or optimized retrieval.

### Implemented state and evidence (2026-11-09)

The application lives in `src/uap_oracle/`, with two SQL migrations and application
regression tests in `tests/`. Commit `2b1a7a3` preserves token-safe indexing and
adjacent context; `3542846` integrates the evaluated opt-in hybrid search preset
and reviewed evidence. Remaining local reports, diagnostics, label versions and
work-log updates are retained; commit presence does not imply a clean working tree.

- The supplied extracted directory contains **575 PDFs**. Recorded ingestion
  audits report **576 pages, 578 token-safe parent chunks/embeddings and 2,248
  sentence embeddings**, zero import failures and an unchanged repeat skipping
  all 575. These are documented run results, not a fresh database audit here.
- Native extraction is used for the supplied pages; a controlled image-only
  fixture exercises Tesseract. Raw collection JSON, page text and original PDF
  bytes are preserved separately from search representations.
- FastEmbed BGE-small-en-v1.5 supplies **384-dimensional** vectors; model revision
  and token-budget identities are recorded. MiniLM reranking is optional and
  pinned. Token-safe chunking is `page-aware-narrative-token-v3`; sentences use
  `punctuation-token-safe-v2`.
- `GET /api/search` defaults to `standard`: narrative vectors, `aviation-v1`
  glossary, reranking/hints/query policy off, original text view, context off.
  `search_mode=hybrid-v1` is an integrated opt-in preset, not a new default.
  `context=adjacent` is independently optional. All paths return passages and
  source/page references, with `/api/assets/{asset_id}` recovering local PDFs.
- Partial parent-embedding recovery was fixed: an incomplete set of current-version
  vectors is repaired without rewriting intact embeddings. The regression failed
  against the prior code and passed with the fix; three isolated database tests
  passed, along with 23 targeted tests (one skipped). Normal ingestion-run audit
  writes remain, even when an unchanged per-document import makes no writes.
- An isolated clean-setup rehearsal passed using a separate database, asset
  directory, environment and model cache: **10 PDFs, 11 pages, 12 parent
  embeddings and 41 sentence embeddings**. Unchanged reingestion skipped all
  10; token audits, provenance, hashes, HTTP search and original-PDF recovery
  passed. A cold-cache download type mismatch was fixed with regression coverage.
  See [clean-setup verification](docs/clean-setup-verification-20261109.md)
  for exact commands, versions, evidence and environmental limitations.
- The 50-question v7 development set and twenty reviewed fresh-v2 questions are
  retained as **exposed regression data**. Known-source hits and human-judged
  passage support are separate metrics; neither is answer accuracy. The reviewed
  hybrid comparison found full support for 14/20 questions versus 11/20 under the
  optional reference. This is assisted review on exposed questions, not evidence
  of generalization or a reason to change defaults.

Use [README.md](README.md) for current commands, [the documentation map](docs/README.md)
for supported paths and remaining gaps, and [regression guidance](benchmarks/REGRESSION.md)
for frozen questions, judgments and saved-output checks. Historical diagnostics
under `benchmarks/diagnostics/` are not application dependencies.

### Initial dataset

- NARA bulk downloads listing: https://www.archives.gov/research/catalog/catalog-bulk-downloads/uap-bulk-download
- FAA collection catalog page: https://catalog.archives.gov/id/493468575
- FAA collection JSON: https://catalog.archives.gov/medialz/bulk-downloads/uaps/JSON/catalog-export-493468575.json
- Local inputs are available under `data/raw/nara/493468575/`: collection JSON and an extracted `pdfs/` directory. Bulk inputs are ignored by Git. The original ZIP path is still unspecified; CLI `--zip`, `--pdf-dir` and `--metadata` accept operator-supplied paths.
- The NARA listing describes a ~63.10 MB FAA ZIP and the series as approximately **575 PDFs**; verify actual ZIP entries and totals during inventory instead of trusting a hard-coded count.
- Recorded full-corpus inspection found 575 PDFs across 576 pages. Most reports are short, but multi-page and layout exceptions exist; preserve those paths when working with new inputs.
- The **NARA JSON is collection/series-level metadata**, not necessarily file-by-file metadata. Inspect its shape and preserve the entire source JSON. Derive document-specific information from PDF content, filenames, and authoritative item-level sources only when available.

Example FAA report fields observed: Washington Operations Center, report date/time, title, two coordinate lines both labeled `Latitude`, and a free-text `DESCRIPTION`. **Never silently repair inconsistent source labels:** retain raw values; if a second coordinate is interpreted as longitude, mark that as derived/inferred, not as an original field.

### Phase 1 design decisions (historical; retained for reference)

1. Begin with a small representative batch of PDFs (e.g., 10–20 for parser testing), then scale to 50–100 and ultimately the complete FAA ZIP as quality permits.
2. Native PDF text extraction first; detect empty/suspicious pages and OCR selected samples or fallback pages. Keep evidence of extraction quality/failure.
3. For short reports, one **document-level chunk** may be enough. The data model must still allow many chunks per document and page-aware chunking for future long/scanned records.
4. Keep the current dedicated BGE-small-en-v1.5 embedding model and 384-dimensional schema. Record the resolved revision and use the same model/version for queries and indexed chunks. Model comparisons require a separate scope.
5. Preserve vector similarity as the default baseline. Optional sentence retrieval, MiniLM reranking and the evaluated BM25/vector hybrid preset are now implemented. Keep their fixed settings and reviewed regressions; further retrieval experiments are outside the current consolidation scope.

## 3. Architecture and component boundaries

This diagram shows the implemented retrieval foundation. The Phase 2 grounded-answer path is described in Section 9, and the Phase 3 Next.js research interface in Section 10. Optional sentence representations,
MiniLM reranking, hybrid BM25/vector fusion and post-ranking adjacent context
share its canonical documents, source spans and local asset routes. See the
implementation notes linked above for their exact contracts.

```text
NARA collection JSON --------> Collection metadata adapter ---------+
                                                                    |
NARA FAA ZIP (local path) --> Inventory / safe ZIP extraction ------+---> PostgreSQL
                                      |                             |      + pgvector
                                      v                             |
                              Original PDF assets                   |
                                      |                             |
                                      v                             |
                         PyMuPDF native text extraction             |
                                      |                             |
                            OCR fallback when needed               |
                                      |                             |
                                      v                             |
                          Canonical documents + pages --------------+
                                      |
                                      v
                       Chunking (FAA: usually whole report)
                                      |
                                      v
                            Embedding generation
                                      |
                                      v
                          chunks + chunk_embeddings
                                      |
User query --> embed query -----------+--> pgvector similarity search
                                                |
                                                v
                                   FastAPI /api/search
                                                |
                                                v
                           ranked passages + document/page provenance
```

**Implemented local stack (Phases 1–3):** Python, FastAPI, PyMuPDF, PostgreSQL + pgvector (one database), Docker Compose, pytest, ordered SQL migrations, FastEmbed BGE-small-en-v1.5 embeddings, Tesseract OCR fallback, Ollama-backed grounded Q&A using `qwen3.8-27b-16k:latest`, and a local Next.js App Router / TypeScript frontend with a server-side FastAPI proxy. The existing workstation runs Ubuntu 24.04 with an RTX 3090 (24 GB VRAM), 16 GB RAM, Ollama, and Open WebUI. Avoid unnecessary extra services.

**Phase 4 and future deployment:** The local Next.js/TypeScript research frontend now consumes the existing FastAPI contract. Next, extend the current source-agnostic ingestion pipeline to real scanned/multi-page government documents without replacing the FAA system. Eventual public deployment may use hosted PostgreSQL/object storage and hosted API-based text/vision generation. Phase 2 introduced a minimal configurable provider interface for local Ollama; hosted infrastructure remains deferred.

## 4. Canonical data model (design reference)

The tables below retain the original design rationale, not an exact SQL contract.
The implemented schema is defined by [001_initial.sql](migrations/001_initial.sql)
and [002_sentence_embeddings.sql](migrations/002_sentence_embeddings.sql).
It also includes per-file `processing_events`, document processing versions and
additive `sentence_embeddings` with source spans. The vector dimension is fixed
at 384. Consult migrations and application code before changing schema assumptions.

The schema is **source-agnostic**. NARA-specific ingestion adapters populate generic records. FAA event/aviation fields should live in `metadata` or optional later enrichment tables, not as mandatory columns in the core schema.

```text
collections 1 --- * documents 1 --- * pages
                       |                |
                       |                +--- page-specific assets (optional)
                       +--- * assets (original PDFs, derived page images, etc.)
                       +--- * chunks 1 --- * chunk_embeddings

processing_runs tracks import/extraction/indexing jobs and failures.
```

### `collections` — authoritative source grouping

| Field | Suggested type | Purpose |
| --- | --- | --- |
| `collection_id` | TEXT PK | Internal stable key, e.g. `nara-493468575` |
| `source_system` | TEXT NOT NULL | `NARA` |
| `naid` | BIGINT NULL UNIQUE | NARA collection identifier (`493468575`) |
| `title` | TEXT NOT NULL | Official collection title |
| `source_agency` | TEXT NULL | FAA (normalized from creator metadata) |
| `description_level` | TEXT NULL | NARA archival level (`series`) |
| `record_group_number` | TEXT NULL | NARA record group, if present |
| `coverage_start`, `coverage_end` | DATE NULL | **Collection** coverage, not individual incident dates |
| `expected_item_count` | INTEGER NULL | NARA-reported count, independently reconciled with actual archive |
| `access_restriction`, `use_restriction` | TEXT NULL | Preserve distinct archival notices |
| `catalog_url`, `metadata_source_url` | TEXT NULL | Authoritative URLs |
| `raw_metadata` | JSONB NOT NULL | Unmodified NARA JSON for traceability |

### `documents` — one logical source record (initially one PDF)

| Field | Suggested type | Purpose |
| --- | --- | --- |
| `document_id` | TEXT PK | Deterministic stable internal ID, not just a sequential number |
| `collection_id` | TEXT FK NOT NULL | Parent collection |
| `title` | TEXT NULL | Extracted report title or verified metadata |
| `document_date` | DATE NULL | Actual report date, if parsed and validated |
| `original_filename` | TEXT NOT NULL | ZIP entry basename/path tracked safely |
| `sha256` | TEXT NOT NULL | Hash of original PDF bytes |
| `mime_type` | TEXT NOT NULL | Typically `application/pdf` |
| `page_count` | INTEGER NULL | Actual page count from parser |
| `source_url` | TEXT NULL | **Direct document URL only if verified**; do not substitute collection page |
| `metadata` | JSONB NOT NULL DEFAULT `{}` | Source-specific fields + raw field values / extraction provenance |
| `ingested_at` | TIMESTAMPTZ NOT NULL | Processing audit |

Use a uniqueness rule such as `(collection_id, original_filename)` for source-entry identity, and hashes to detect duplicates/changes. Decide behavior for changed files (update/revision) explicitly; don't assume equal content hashes mean identical archival identity.

### `pages` — source text and page provenance

| Field | Suggested type | Purpose |
| --- | --- | --- |
| `page_id` | TEXT PK | Stable page ID |
| `document_id` | TEXT FK NOT NULL | Parent document |
| `page_number` | INTEGER NOT NULL | 1-based **PDF page index** (not necessarily a printed page label) |
| `text` | TEXT | Extracted text, unchanged as far as practical |
| `extraction_method` | TEXT NOT NULL | `native_pdf`, `ocr`, or other explicit method |
| `extraction_version` | TEXT NOT NULL | Parser/OCR settings or pipeline version |
| `extraction_status` | TEXT NOT NULL | `ok`, `low_confidence`, `failed`, etc. |
| `quality_metadata` | JSONB NOT NULL DEFAULT `{}` | Diagnostics, OCR confidence if available |

Unique constraint: `(document_id, page_number)`. Preserve page images as `assets` rather than putting binary data in this table. Original text must be available separately from search chunks to support re-chunking/re-indexing.

### `chunks` — retrieval units, not source-of-truth text

| Field | Suggested type | Purpose |
| --- | --- | --- |
| `chunk_id` | TEXT PK | Stable chunk ID for a given processing version |
| `document_id` | TEXT FK NOT NULL | Parent document |
| `chunk_index` | INTEGER NOT NULL | Order within chunking run |
| `text` | TEXT NOT NULL | **Verbatim or deterministic normalized** span of source text; do not insert an LLM paraphrase as evidence |
| `page_start`, `page_end` | INTEGER NOT NULL | Source PDF page range (inclusive) |
| `chunking_strategy` | TEXT NOT NULL | `document_level`, `page_aware`, etc. |
| `chunking_version` | TEXT NOT NULL | Reproducibility |
| `metadata` | JSONB NOT NULL DEFAULT `{}` | Character offsets / page span details if applicable |

For the FAA baseline, a short single-page report can become **one chunk spanning page 1**. For multi-page/long reports, use multiple chunks. Consider a dedicated `chunk_page_spans` join table later if precise multi-page or intra-page citation offsets warrant it. Do not assume all chunks map to exactly one page.

### `chunk_embeddings` — vectors separate from chunks

| Field | Suggested type | Purpose |
| --- | --- | --- |
| `chunk_id` | TEXT FK NOT NULL | Referenced retrieval unit |
| `embedding_model` | TEXT NOT NULL | Model identifier/name |
| `embedding_version` | TEXT NOT NULL | Model or embedding pipeline revision |
| `embedding` | VECTOR(D) NOT NULL | `D` set to actual model dimension before migration |
| Primary key | `(chunk_id, embedding_model, embedding_version)` | Enables controlled re-embedding experiments |

Query embeddings **must use the same model/version** as the indexed vectors. For Phase 1 only one embedding dimension/model is necessary. If later comparing different-dimensional models, use separate columns/tables or an intentional migration; a single `VECTOR(D)` column does not support arbitrary dimensions automatically.

### `assets` — original and derived files

| Field | Suggested type | Purpose |
| --- | --- | --- |
| `asset_id` | TEXT PK | Stable asset ID |
| `document_id` | TEXT FK NOT NULL | Parent document |
| `page_id` | TEXT FK NULL | Specific page for a rendered image or extracted figure |
| `asset_type` | TEXT NOT NULL | `original_pdf`, `page_image`, `embedded_image`, etc. |
| `mime_type` | TEXT NOT NULL | Media type |
| `original_filename` | TEXT NULL | Original filename where applicable |
| `storage_uri` | TEXT NOT NULL | Local path/URI now; object-storage key later |
| `source_url` | TEXT NULL | Verified remote original URL where available |
| `sha256` | TEXT NOT NULL | Asset integrity |
| `size_bytes` | BIGINT NULL | File size |
| `metadata` | JSONB NOT NULL DEFAULT `{}` | Page/render details, optional dimensions |

Keep original PDFs unchanged. Do not store PDF binary data in PostgreSQL. Validate local paths, sanitize ZIP entry names, and avoid accidental Git commits of bulk PDFs.

### `processing_runs` — reproducibility (lightweight initially)

Suggested fields: `run_id`, `collection_id`, `started_at`, `finished_at`, `status`, `pipeline_version`, `config` (JSONB), `file_count`, `success_count`, `failure_count`, `error_summary`. Individual document/page errors should be retained in structured logs or an associated processing-events table when useful.

## 5. Provenance and citation rules (non-negotiable)

1. Every search result must resolve to an actual chunk, document, PDF page range, and original asset.
2. Preserve collection URL **separately** from a verified per-document URL. A link to the NARA series is **not** a direct citation to a particular PDF.
3. Do not invent NARA identifiers for individual PDFs or claim that every PDF has a separate catalog item. Identify the local asset using an internal ID, filename, hash, and collection when no direct URL exists.
4. Preserve original source text/raw fields; store corrections, inferred coordinates, normalized timestamps, or model-generated interpretations as **derived** metadata with provenance.
5. Distinguish document date from collection coverage dates and distinguish reported observations from official findings.
6. Expose extraction quality and uncertainty; low-confidence OCR should be reviewable against the page image.
7. Review source rights/restrictions before redistributing PDFs publicly; indexing and citation decisions do not confer reuse rights.

## 6. Phase 1 ingestion and search contracts

### Ingestion stages

1. **Inventory inputs:** Identify JSON and ZIP, validate archive entries and counts, hash inputs, and record the source download/version context.
2. **Create collection:** Parse and persist collection-level NARA metadata including raw JSON.
3. **Import PDFs:** Safely extract or access ZIP members; calculate SHA-256; assign stable document IDs; upsert without duplicates.
4. **Extract pages:** PyMuPDF native extraction, diagnostics, OCR when appropriate, individual extraction statuses.
5. **Chunk:** Deterministic strategy chosen based on length/document structure, preserving page refs.
6. **Embed:** Batch chunks through a dedicated model; record model/version/dimension.
7. **Persist:** Transactional inserts/upserts with repeatability and partial-failure recovery.
8. **Audit:** Report processed/skipped/failed documents and validate search/citation integrity.

### Local search API

Initial endpoint: `GET /api/search?q=<natural-language-text>&limit=5` (or equivalent POST with typed JSON). Accept an optional `collection_id` filter when straightforward to add. Return structured results, not a generated answer.

Example **illustrative contract** (scores and IDs are not real search results):

```json
{
  "query": "reports of bright strobing lights at high altitude",
  "results": [
    {
      "document_id": "example-doc-id",
      "chunk_id": "example-chunk-id",
      "title": "ENY3680 UFO-UAP ACTIVITY 08-21-2024",
      "passage": "THE PHENOMENON WAS 4 TO 5 BRIGHT STROBING LIGHTS MANEUVERING FROM FL350 TO FL400.",
      "page_start": 1,
      "page_end": 1,
      "score": 0.82,
      "source": {
        "system": "NARA",
        "collection_id": "nara-493468575",
        "collection_url": "https://catalog.archives.gov/id/493468575",
        "document_url": null,
        "original_filename": "example.pdf"
      }
    }
  ]
}
```

The endpoint must make it possible to recover the actual original local PDF asset for human verification, through a safe local API route or documented storage reference. A fabricated source link is not acceptable.

## 7. Tests and acceptance criteria

Evidence status below is based on existing reports and tests, not a new ingestion
or benchmark run. Checkmarks record demonstrated behavior. The Phase 1 milestone is complete
within the verified local scope; cross-platform deployment, full-corpus clean-room
reproduction and real-world historical-scan OCR remain unverified.

- [x] Reproduce clean local setup, migrations, ingestion, repeat ingestion and HTTP search/asset recovery against a separate database. The [isolated ten-PDF rehearsal](docs/clean-setup-verification-20261109.md) passed after a cold-cache download fix; this is a local sample verification, not a full-corpus or cross-platform signoff.
- [x] Collection JSON is preserved and linked to imported documents.
- [x] Inventory/import records filenames, hashes, sizes, page counts and per-file errors.
- [x] Recorded unchanged-input repeats avoid duplicate documents/pages/chunks/embeddings; duplicate-hash and multi-page fixtures exist. Partial parent-vector recovery was fixed and regression-tested; unchanged per-document imports make no writes, while run-level audit records remain intentional.
- [x] Representative source/text comparisons are documented; real Tesseract OCR is exercised on a controlled image-only fixture. Supplied native pages did not require fallback.
- [x] BGE-small-en-v1.5 indexes eligible chunks in pgvector with recorded revision/dimension.
- [x] FastAPI search returns ranked passages, document/page references and recoverable local PDF routes. Relevance and relationship matching remain imperfect.
- [x] Returned/candidate citations were verified against actual PDF assets in the recorded integration pass.
- [x] Twenty user-accepted questions have completed passage judgments (164 original cards plus 55 hybrid additions); retain as regression data with assisted-review and exposure caveats.
- [x] README documents local setup, ordered migrations, import, search, evaluation and known limitations.

See [the documentation map](docs/README.md) and the dated clean-setup report for
verification evidence and known limitations. Further retrieval tuning is deferred
unless a demonstrated correctness issue blocks the active product milestone.

Important tests: empty/malformed PDF; duplicate file hash; repeated ingestion; inconsistent labels (including duplicate `Latitude`); multi-page PDF; extraction failure; invalid ZIP path traversal; missing per-document URL; differing chunk length/strategy; search result page provenance.

## 8. Repository boundaries in use

```text
src/uap_oracle/        # supported CLI, ingestion, extraction, retrieval, Q&A and feedback API
frontend/             # Next.js App Router / TypeScript research interface and checks
migrations/           # ordered, additive SQL migrations
tests/                # application regression tests
docs/                 # current map, implementation notes, decisions, evaluations and dated work logs
benchmarks/
  REGRESSION.md       # frozen datasets, judgments, reproduction boundaries
  faa_questions*.json # versioned development/selection/regression datasets
  reviews/            # preserved exact-passage judgments and review history
  artifacts/          # checksummed evidence bundles, no PDFs/model weights
  diagnostics/        # historical scripts; selected saved-output regression helpers
  results/            # ignored local generated run outputs
  proposals/          # historical question-selection proposals
data/                 # ignored original inputs, copied assets, model cache and feedback JSONL
compose.yaml          # local PostgreSQL/pgvector and optional app container
README.md             # operator entry point
overview.md           # mission, current milestone and architecture intent
PLANS.md              # active step-by-step execution plan
```

The flat Python package is intentional at this scale. Source mapping is in
`source.py`; FAA narrative selection does not require a generalized domain/plugin
framework. Runtime code must not import benchmark diagnostics. Historical files
stay at their original paths to preserve links, fingerprints and reproduction.

## 9. Completed milestone: Phase 2 — local grounded question answering

**Status: COMPLETE for the local prototype (2026-11-09).** This completion means
that the local API, provider integration, citation validation, error paths and an
initial human-reviewed live evaluation are operational. It does **not** imply
production readiness, representative answer accuracy, perfect retrieval, or
independent validation on held-out questions.

**Implemented request path:**

```text
Question (optional collection_id)
    -> POST /api/ask (FastAPI)
    -> existing standard vector retrieval, limit=5
    -> bounded source-backed evidence context (up to 10,000 serialized UTF-8 bytes)
    -> local Ollama: qwen3.8-27b-16k:latest
    -> structured model response and application citation/status validation
    -> answer + cited evidence, insufficient_evidence, or explicit error
    -> original PDFs via /api/assets/{asset_id}
```

### Implemented contract and behavior

- `POST /api/ask` accepts a natural-language question and optional
  `collection_id`; typed schemas in `ask_schemas.py` describe answer, evidence,
  citations, abstention and error responses. Non-streaming generation is used.
- `/api/ask` reuses **standard retrieval (`limit=5`)**; `/api/search` remains
  independently usable and unchanged. The optional `hybrid-v1` preset is
  available through `/api/search` but **is not currently selectable in**
  `/api/ask`. Do not imply hybrid benchmark results represent the live Q&A path.
- Evidence is taken from actual retrieved passages, deduplicated by chunk,
  assigned stable `E-` IDs based on chunk identifiers, and bounded to 10,000
  serialized UTF-8 bytes including metadata. The API response exposes the same
  evidence items supplied to Ollama, including actual page spans, filenames,
  collection provenance and local original-PDF asset routes. Complete passages
  that exceed the remaining budget are omitted rather than truncated.
- `generation.py` provides a small configurable Ollama provider interface with
  `UAP_OLLAMA_MODEL` override and a default model of
  **`qwen3.8-27b-16k:latest`**. The inspected configuration explicitly sends
  temperature `0`, `num_ctx=16384`, `num_predict=1536` by default, streaming
  disabled, thinking disabled, and a structured JSON schema. Timeout defaults
  to 120 seconds and the response-byte cap to 65,536. The running process's
  environment was not independently captured during the benchmark.
- The system prompt limits claims to supplied evidence, treats source text as
  untrusted data, distinguishes witness reports from verified facts, and asks
  the model to abstain on insufficient support. Model citations contain only
  evidence IDs; the server rejects unknown citation IDs and invalid response
  structure. **ID validation is not claim-level entailment validation.**
- Empty assembled evidence causes application-side abstention without a model
  call. With nonempty context, a valid model abstention is passed through.
  Provider unavailability, timeout and invalid model output are distinct API
  errors (HTTP 503, 504 and 502 respectively); invalid citations and other
  malformed model responses share `invalid_model_output`.
- Focused schema tests were reported as **44 passed** after the contract step;
  targeted implementation tests were reported as **86 passed**, with one
  Starlette/httpx deprecation warning. These are recorded Codex test results,
  not tests rerun when this overview was revised.
- README documents local use. PostgreSQL/pgvector normally runs in Docker;
  FastAPI can run directly under Uvicorn on the Ubuntu host, with Ollama as a
  separate local service. Host-run FastAPI avoids container-to-host Ollama
  networking changes required by the optional app container.

### First live API/LLM benchmark (2026-11-09)

The first manually reviewed exercise used **ten previously exposed FAA benchmark
questions**, the standard top-five evidence returned by the actual `/api/ask`
requests, and local **`qwen3.8-27b-16k:latest`** output. See the detailed report:
[Phase 2 first live Ollama API Q&A benchmark](docs/evaluations/phase2_first_live_ollama_api_qa_benchmark_2026-11-09.md).

| Observed outcome | Count | Interpretation |
| --- | ---: | --- |
| Returned a generated answer | 7/10 | Six strong source-supported answers; one partial/qualified case (Q10). |
| Returned `insufficient_evidence` | 3/10 | Q4, Q6 and Q7 correctly abstained *relative to the passages actually supplied*. |
| Supporting PDF absent from standard top five | 3/10 | Later source checks found an available matching PDF for each abstention. |
| Clear fabricated claims identified in reviewed answers | 0 | Limited to ten manually reviewed, previously used questions. |

**Confirmed standard-mode top-five retrieval misses:**

- **Q4 — Navy aircraft / 1–2-meter orb:** `237UAP00626.pdf`, p. 1, reports
  `USN CNV3460, C130` and an `ORB 1-2 METERS IN DIAMETER`. “Spherical” is a
  paraphrase of “orb”; exact default retrieval rank below fifth is unknown.
- **Q6 — Civilian cylindrical object / neither ATC personnel nor radar saw it:**
  `237UAP00323.pdf`, p. 1, records those details in one report; outside the
  standard top five, exact default rank unknown.
- **Q7 — Radar target / police drone alert / no visual confirmation:**
  `237UAP00070.pdf`, p. 1, includes a radar target, Pentagon Police UAS alert,
  and no visual verification. **It does not establish that the radar target
  and alert concerned the same physical object.** Outside the standard top
  five, exact default rank unknown.

Separate *saved, non-comparable* retrieval diagnostics explain some misses:
Q4's **75th-place** rank comes from an optimized vector-reference run, **not**
from `/api/ask` standard retrieval or a hybrid-v1 evaluation; Q6 was **15th**
in a hybrid combined candidate list and missed its top-ten reranking cutoff;
Q7 reached **2nd after reranking under `hybrid-v1`** in a separate benchmark.
These figures do **not** describe live Ollama API rankings and do not justify
changing `/api/ask` defaults without a controlled end-to-end comparison.

**Other observed limitations:** Q10's retrieved source describes a light
**moving rapidly → stationary → moving rapidly again**, not necessarily an
initial stationary report followed by a separate later report; Qwen's answer
missed that temporal nuance. A separate exploratory *hovering lights* query
returned an arguably over-conservative abstention despite a passage describing
stationary lights. Duplicate or closely related FAA PDFs also require care:
multiple source files do not automatically represent independent observations.

**Evaluation boundary:** This is a live functional smoke/regression exercise,
not a held-out, statistically representative generation-accuracy study. Manual
review used the supplied API JSON and reported follow-up source findings; it
was not an independent audit of every original PDF or Ollama request log.
Preserve the baseline and provenance; defer retrieval optimization and broader
prompt/model experiments until they address a demonstrated product need.

### Phase 2 acceptance record

- [x] Local Ollama-backed `/api/ask` returns generated answers from retrieved FAA evidence.
- [x] Answers cite server-validated evidence IDs with original PDF/page provenance.
- [x] Explicit insufficient-evidence and provider/error paths are implemented and tested.
- [x] `/api/search` behavior and its optional hybrid preset remain independent.
- [x] Focused automated tests and initial manual live Q&A review are documented.
- [x] Local usage and prerequisites are documented in README.

**Phase 2 signoff:** Complete for the local prototype, with documented
standard-mode retrieval misses, answer-interpretation caveats, and no claim of
production readiness.

## 10. Completed milestone: Phase 3 — local research frontend

**Status: COMPLETE for the local prototype (2026-11-09), based on reported implementation and targeted verification.** The application now provides a basic browser-based research chatbot over the indexed FAA records, rather than requiring manual API requests. This is **not** a public deployment or comprehensive cross-browser/end-to-end signoff.

### Delivered capabilities

1. **Frontend foundation:** `frontend/` contains a minimal Next.js App Router / TypeScript application with simple CSS, a question form, and a configurable API proxy to local FastAPI. It uses `POST /api/ask` and displays loading, generated answers, insufficient-evidence explanations, and API errors. Local development uses Node.js **22+**; the frontend ordinarily runs on port 3000 and host-run FastAPI on port 8000. Read README for actual commands and environment variables.
2. **Inspectable evidence:** Cited evidence IDs are resolved against the `evidence[]` returned by `/api/ask`. The frontend shows cited filenames and PDF page ranges and lets users expand/collapse the **original retrieved passage**. Uncited evidence is not displayed by default. Missing/invalid references are handled without manufacturing source metadata.
3. **Original-PDF access:** Citations link through the existing Next.js proxy to FastAPI's authoritative `source.asset_url` and open a new tab using `#page=N` where possible. A real FAA PDF was retrieved through the proxy with HTTP 200 and matching SHA-256. At one verification point Chrome downloaded the PDF because FastAPI supplied `Content-Disposition: attachment`; subsequent inline-viewing remediation and browser-specific page-jump behavior must be checked against the current repository before claiming they work universally. Do not assume a custom PDF viewer is implemented.
4. **Human-in-the-loop answer feedback:** Under an answered response, the user can select **Yes / Partially / No** to judge whether the cited evidence supports the generated answer. A small frontend control calls a validated FastAPI feedback endpoint through the existing proxy. It appends an entry to Git-ignored `data/evaluations/answer_feedback.jsonl` with timestamp, question, answer, configured model identity, vote, cited evidence IDs, and a reserved `comment: null` field. There is **no comment input**, PostgreSQL migration, feedback dashboard, training loop, or automatic prompt/search change. Duplicate-click prevention applies to the **currently displayed answer only**; model identity reflects configuration **at feedback receipt**, not independently captured generation-time identity. Feedback is a user's judgment, not certified ground truth.

### Recorded verification and boundaries

- Frontend foundation: reported build, typecheck, browser state/citation checks, dependency audit, and a live HTTP 200 insufficient-evidence interaction; answered-state rendering was initially mock-tested.
- Evidence UI: reported build/typecheck and browser checks covering citation matching, expansion, missing references, narrow/mobile layout and existing response states.
- PDF access: reported build/typecheck/browser checks plus successful retrieval of an actual FAA PDF through the proxy with matching hash; browser-inline and cited-page navigation limitations noted above.
- Feedback addition: **97 backend tests passed** in the reported focused test run, along with frontend build/typecheck, feedback and citation browser checks, and one **real proxied JSONL submission**. The feedback addition left `/api/ask`, generation and retrieval behavior unchanged. These are recorded Codex results, **not tests rerun when updating this overview**.
- Full real-browser answered → expanded citation → inline PDF at cited page, and explicit controlled Ollama-outage scenarios are worth retaining as regression checks if not already verified. Phase 3 completion represents a working local prototype, not exhaustive E2E validation.

**Phase 3 acceptance record (prototype scope):**

- [x] Local browser can submit questions through the existing FastAPI Q&A API.
- [x] Loading, answer, insufficient-evidence and API-error UI states implemented and tested (live abstention; mocked answered-state verification initially).
- [x] Citation metadata is resolved from real returned evidence, with expandable source passages.
- [x] PDF asset links use authoritative backend asset routes; a real proxied PDF and its bytes/hash were verified.
- [x] Simple Yes / Partially / No feedback is logged through a validated, Git-ignored JSONL path.
- [x] Frontend startup, proxy configuration and development prerequisites are documented.
- [ ] Browser-independent inline PDF display and exact `#page=N` navigation confirmed across supported browsers (follow-up; not a blocker for basic research UI).

**Phase 3 signoff:** Complete for the **local functional research prototype**, with documented browser/viewer and validation limitations. Preserve UI/API contracts and source provenance while broadening document coverage.

## 11. Current milestone: Phase 4 — Project Blue Book OCR and multi-source retrieval

**Local retrieval update (2026-11-28):** Blue Book contains 356 indexed pages:
274 original NARA OCR pages plus 82 Qwen candidates, with 425 parent and 5,946
sentence vectors. Of the new Qwen pages, 15 have hash-bound human Accept decisions
and 67 are not individually reviewed; all remain unverified. Five Qwen candidates
and 20 NARA OCR texts remain excluded. See the [executed ingestion report](docs/bluebook-qwen-ocr-ingestion.md).
This expands local retrieval coverage without closing OCR-accuracy or human-review
gates below. Earlier dated exploration/status statements describe their original
scope, not this updated database count.


**Status: ACTIVE — source acquisition and catalog cross-reference completed; OCR evaluation, ingestion and unified retrieval NOT YET VERIFIED (2026-11-10).** Expand the working FAA research system to the **NARA Project Blue Book sanitized case files, series NAID `597821`**, using the representative scans already collected. Do not conflate this textual case-file series with **NAID `542184`**, a different Project Blue Book still-picture/film series that includes radar imagery.

**Goal:** Import real scanned historical case files using the existing collection/document/page/chunk/asset model; OCR the scans with reviewable quality metadata; make FAA and Blue Book **text** searchable through the existing APIs; preserve original-page citations. Maintain a clear route for later image retrieval and optional geographical exploration without making either a Phase 4 blocker.

### Acquired and inspected source material — exploration record (2026-11-10)

- **NARA case-file catalog:** `https://catalog.archives.gov/medialz/bulk-downloads/uaps/JSON/catalog-export-597821.json`. The downloaded ~90.8 MB export contained **one missing comma between adjacent top-level records**; the user made a separate repaired copy and parsed **10,622 case records**. **Preserve the raw original and record the one-character repair; do not silently overwrite authoritative source bytes.** The catalog includes case `naId`, titles often naming places/dates, and per-page `digitalObjects` with `objectId`, `objectFilename`, `objectUrl`, and Fold3 object designators. Numeric archive PDF filenames such as `28929106.pdf` matched case NAIDs in inspected examples; do not presume every archive entry maps this way without checking.
- **Remote archive access:** The large `597821-pdfs-1.zip` is approximately 81.1 GiB; full/HEAD requests produced a CloudFront HTTP 400 in exploration, while byte-range GET returned HTTP 206. A remote ZIP directory read listed **1,263 PDF entries** in that archive part. Downloading entire archive parts is **not required** for the small test collection: page JPGs can be fetched individually using verified catalog `objectUrl`s.
- **Local scanned sample:** The user downloaded **51 Blue Book case folders / 309 JPG page files (~1.6 GB)** across cases selected from the 1940s, 1950s and 1960s. This is a **reported local exploration inventory**, not data verified as present in the repository or ingested in PostgreSQL. Each selected case can be associated with its NARA catalog record. Check actual sample directories, SHA-256 hashes, page ordering and completeness before importing. The catalog's `objectFileSize` was repeatedly `12345678` in inspected entries; treat it as unreliable until checked against downloaded bytes.
- **Representative image inspection:** Case `28929106` (NARA title **“Rehobuth Bomen, Delaware, June 1947”**) contains a typed historical report, investigative narrative, overlapping/near-duplicate pages and an index page with broader context. This confirms useful OCR material **and** demonstrates faded print, page duplication and potentially mixed logical-document boundaries. Preserve NARA spellings verbatim; do not silently infer that every scan in a case describes a separate event, or that every scan is independent corroboration.
- **Separate visual seed set:** A handful of NARA-hosted photographic/diagram/compilation images were examined (including catalog IDs `218517905`, `295136826`, `295136829`, `295136832`). Some archival items show multiple photographs/frames or captions on one page. They are **Phase 5 research inputs**, not photographs already segmented, described, embedded or indexed. A multi-photo scan needs parent-page preservation and potentially separately linked region crops; automatic segmentation remains untested.

### Encounter Atlas — optional geospatial enrichment (already cross-referenced)

The independently compiled **Encounter Atlas Project Blue Book dataset** supplies normalized case locations, approximate latitude/longitude, location precision and dates, indexed by NARA case ID. It is **not an OCR corpus**, does not replace original NARA records, and does not establish precise sighting coordinates.

- Local cross-reference used the downloaded `encounter-atlas-bluebook.csv` and case-folder NAIDs, producing `bluebook_geocoded_sample.csv`: **51/51 matches**, **50/51 with coordinates**, **33/51 classified `place` or `coords`**, and **one without coordinates**. These counts are from the user's local join, **not an implemented application feature or independently rerun audit**.
- **Join key:** Match Encounter Atlas `nara_id` to each NARA case `naId`; keep the authoritative NARA case title, case ID and per-page digital-object metadata distinct from third-party derived location metadata. Preserve the Atlas dataset version/origin, coordinates and `location_precision`; do not use geocoded points as if they were observations measured at that position.
- `place` and `coords` are candidates for an initial map prototype, **with visible uncertainty** (`place` is often a place centroid, not an exact event point). `region`/`country` values may be broad or misleading: e.g., the sampled “30 Miles NW Lake Meade, Nevada” case mapped to a **region** coordinate that should not be treated as a location 30 miles northwest of the lake. Missing/imprecise matches should remain explicit.
- **Import implication:** A case-level stable NARA identity (`nara-597821`, case `naId`) must survive scan-to-PDF assembly, OCR, chunks and asset links so the Atlas CSV can be joined **later without rerunning OCR or embeddings**. A lightweight derived-metadata field/sidecar is preferable to PostGIS or schema migration unless a concrete query requires otherwise. **Do not embed Atlas-derived claims as witness testimony or treat them as citation evidence.**
- **Later spatial prototype (not a Phase 4 prerequisite):** Map the subset with suitable location precision, link markers to the case and source scans, and optionally filter by date/region. Geographic *proximity* to mountains is not evidence that a witness reported an object *over* mountains; semantic document search and geographic search answer different questions.

### Case import and provenance decisions to resolve before coding

1. **Source format:** Acquired authoritative digital objects are **JPG scans**, not necessarily original NARA case PDFs. Existing ingestion and browser PDF links expect PDFs. Prefer the smallest practical bridge (e.g., deterministic **derived case PDF** assembled in catalog page order) while **retaining each original JPG byte-for-byte**, original per-page NARA URL/object ID, content hash and the derivation manifest. Never label an assembled PDF as the original NARA PDF. Assess whether the derived PDF is suitable for page-link viewing; if not, add only the minimum safe view path required.
2. **Identity and ordering:** One *logical case* can span multiple source page images; map collection → case/document → ordered pages → chunks → assets. Treat 1-based case page indices as derived from catalog object ordering, distinct from JPG frame names (`0500.jpg`, etc.) and printed page numbers. Do not assert scans are in correct narrative order until representative source review.
3. **Text fidelity:** Persist OCR output and the extraction method/settings/version separately from source scans. Use extraction statuses/diagnostics; handle sparse/illegible pages, handwritten annotations, mixed forms, sidebars, scan rotation, and near-duplicate text without pretending OCR resolved uncertain readings. If later comparing vision transcriptions, label them as derived alternatives rather than silently replacing the source.
4. **Multiple-page and multiple-image material:** Chunk with correct page ranges and avoid overcounting near-duplicate scans as corroboration. Preserve all original pages. **Image-region detection, crop extraction, vision descriptions and direct image embeddings remain Phase 5**, not mandatory for OCR ingestion.
5. **Collection independence:** Create/verify a separate collection for NAID `597821`, retain FAA NAID `493468575` intact, and test that unfiltered search may return either collection while `collection_id` filtering still works. The `/api/ask` standard top-five retrieval window may omit relevant records across collections; measure this behavior on real queries before changing retrieval or introducing source quotas/concurrent paths.

### Bounded execution sequence

1. **Inventory and provenance (NEXT):** Locate the 51 local case folders, reconcile page filenames/order with case `digitalObjects`, verify count and sample quality, hash files, record raw/repaired NARA catalog provenance and the joined Encounter Atlas CSV. Check permissions and reuse restrictions. Choose a bounded **~10-case** first ingestion slice from the already acquired sample; **no additional bulk download required**.
2. **Real OCR quality baseline:** Run existing native extraction/Tesseract where applicable on approximately **10 representative scanned pages**. Manually compare text against images, especially named places, dates, object descriptions, negations and investigator conclusions. Record extraction failures, reading order, handwriting, weak print and duplicates. Optionally compare **3–5 difficult pages** with a vision-based transcription *offline* to decide whether it warrants future implementation; no broad model bake-off or automatic rewriting of evidence.
3. **Minimal source adapter and ingestion:** Determine the smallest source-specific adapter/derived-PDF approach compatible with existing SQL and APIs. Retain original JPGs and page/object provenance, idempotently ingest cases, record extraction versions/status, and generate existing BGE-small embeddings. Preserve the FAA pipeline and regression behavior; avoid broad schema changes or a new vector store.
4. **Multi-source search and answer verification:** With both FAA and Blue Book indexed, test `/api/search` and `/api/ask` using source-specific and cross-source queries. Inspect OCR passages against original scans, cited page links, and whether each corpus is discoverable under the actual standard top-five retrieval setting. Explicitly document missed relevant sources and abstentions instead of treating them as model failures.
5. **Optional metadata attach / spatial feasibility check:** Demonstrate a read-only join of ingested Blue Book case IDs to the saved 51-case Encounter Atlas CSV, retaining provenance and precision. **Map UI, spatial predicates, PostGIS, and cross-modal image retrieval are not required to close Phase 4**; do not change retrieval ranking merely to display coordinates.

### Phase 4 acceptance criteria

- [x] Source selection and exploratory acquisition: **51 reported NARA Blue Book cases, 309 scanned JPGs**, plus usable catalog/case identifiers; verify local files upon import.
- [x] Exploratory Encounter Atlas join: **51/51 matched**, **50 geocoded**, **33 place/coordinate-level**; enrichment not yet integrated into application.
- [ ] Original JPG and catalog provenance auditable; source-vs-derived PDF and 1-based case-page identities correctly recorded.
- [ ] Actual historical scans exercise OCR with human quality review, extraction versions and uncertainty surfaced, not only a synthetic fixture.
- [ ] Multi-page extraction/chunking and correct scanned-page citations verified; near-duplicate scans do not imply independent events.
- [ ] Repeat case imports are idempotent and FAA indexing, search defaults, Q&A and PDF access do not regress.
- [ ] Both FAA and Blue Book source-backed evidence can be found and inspected through the existing research workflow; known retrieval limitations documented.
- [ ] Import procedures, source manifests, OCR findings and limitations recorded in README / `docs/`.

**Boundaries:** Phase 4 is **multi-source OCR-backed text research**. Do not add a second vector database, automatic visual segmentation, image embeddings, geospatial query engine, map UI, large-scale ingest, GraphRAG, or cloud services in this milestone. Encounter Atlas enrichment should be preserved as a **future joinable capability**, not a blocker. Source images remain available for Phase 5. Consult `PLANS.md` for the active Codex execution sequence.

### Later milestones (deferred)

- **Phase 5 — Multimodal document understanding:** Analyze selected page images and NARA photographic records with a vision-capable model. Evaluate whole-page vs individual-region extraction for multi-photo compilations, preserve parent/region coordinates and source IDs, generate searchable descriptions, then compare direct image embeddings and fusion with text retrieval. All model interpretations must remain distinct from source-authored captions.
- **Phase 6 — Public deployment:** Public frontend/API, object storage, hosted inference as appropriate, abuse controls and enforceable cost safeguards targeting approximately **$50–$200/month**.
- **Future / optional spatial track:** Attach the Encounter Atlas enrichment and prototype a provenance-aware case map and geographic filters after OCR works; defer PostGIS until needed. Also defer held-out evaluation, controlled standard/hybrid `/api/ask` comparisons, cross-document entity relationships, GraphRAG and MCP integrations until justified.

## 12. Handoff and change discipline

1. Keep `overview.md` as the living project map and `PLANS.md` as the active execution sequence. Dated experiment and reproducibility reports are attributable evidence, not claims of freshly repeated tests.
2. Phases 1, 2 and 3 are complete **within their documented local prototype boundaries**. Do not imply full-corpus clean-room reproduction, representative generation accuracy, universal inline PDF support, or public deployment.
3. Preserve Phase 2's structured `/api/ask` evidence/citation contract, provider error behavior, original PDF asset routes and ten-question live benchmark. The exposed questions are regression/smoke checks, not a statistically representative accuracy estimate.
4. Preserve `/api/search` standard defaults and opt-in `hybrid-v1`. `/api/ask` currently uses standard top-five retrieval. Three source-backed benchmark questions missed that evidence window; do not misattribute their abstentions to Ollama or quietly promote a benchmarked alternative.
5. Preserve feedback as append-only **reviewer judgments**, not automatic ground truth or training signals. Keep feedback file paths fixed and ignored by Git; check the actual running backend before relying on configuration-derived model identity.
6. For Phase 4, inspect real repository state and `AGENTS.md` / `PLANS.md` before coding. Use the acquired Blue Book JPG sample and case-level NARA catalog identity, verify OCR and derived-PDF/page provenance, and preserve FAA behavior. Keep Encounter Atlas geocodes as separate derived metadata joined on case NAID; do not pull image understanding or map infrastructure forward without a separate scope decision.
7. Keep sighting descriptions attributed to their source reports. Valid citation IDs do not prove claim support, and similar archived records do not automatically constitute independent corroboration.

**Working principle:** Expand the working FAA research interface to original Blue Book scans using auditable case/page provenance and bounded OCR evaluation. Preserve an optional, precision-aware Encounter Atlas location join and a path to later visual retrieval without mixing original evidence, derived geocodes or model descriptions.
