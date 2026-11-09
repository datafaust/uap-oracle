# UAP Archive Intelligence — Project Overview

**Status:** Phase 1 local retrieval foundation complete (2026-11-09); Phase 2 local grounded Q&A planned\
**Primary audience:** Codex and contributors working in this repository\
**Architecture decision:** Local Python/FastAPI + PostgreSQL/pgvector; public deployment remains deferred\
**Initial source:** U.S. National Archives and Records Administration (NARA), FAA UAP records, collection NAID `493468575`

> **Instructions to coding agents:** Treat this file as project intent and an architectural starting point, **not** as proof that particular code, directories, tables, services, or data files already exist. Inspect the repository before making changes. Prefer small, testable implementations and document technical choices. Preserve verified Phase 1 behavior. Phase 2 is limited to local, grounded answer generation; do not silently expand it into a public frontend, knowledge graph, or cloud deployment.

## 1. Mission

Build a **source-grounded document intelligence / retrieval-augmented generation (RAG) system** over publicly released U.S. government UAP records. The system should eventually let a user ask natural-language questions in a public web chatbot, inspect original documents and images, and verify claims through reliable citations to the underlying government sources.

This is an **AI/software engineering learning project and independently developed portfolio application**. The reusable engineering product is the document ingestion, retrieval, provenance, evaluation, and serving infrastructure; UAP records are the first use case. We are **not** attempting to establish the truth of UAP claims. Distinguish a report's statements from verified findings and distinguish original evidence from generated interpretations.

### Long-term capabilities (not all Phase 1)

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

This diagram shows the default vector path. Optional sentence representations,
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

**Implemented Phase 1 stack:** Python, FastAPI, PyMuPDF, PostgreSQL + pgvector (one database), Docker Compose, pytest, ordered SQL migrations, FastEmbed BGE-small-en-v1.5 embeddings and Tesseract OCR fallback. The existing workstation runs Ubuntu 24.04 with an RTX 3090 (24 GB VRAM), 16 GB RAM, Ollama, and Open WebUI. Avoid unnecessary extra services.

**Future deployment:** Same backend/core search logic, public frontend (likely Next.js/TypeScript), hosted PostgreSQL/object storage, and hosted API-based text/vision generation. Use a model-provider interface for Ollama vs cloud inference when generation is introduced. Do not add cloud infrastructure during Phase 1.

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
unless a demonstrated correctness issue blocks Phase 2.

Important tests: empty/malformed PDF; duplicate file hash; repeated ingestion; inconsistent labels (including duplicate `Latitude`); multi-page PDF; extraction failure; invalid ZIP path traversal; missing per-document URL; differing chunk length/strategy; search result page provenance.

## 8. Repository boundaries in use

```text
src/uap_oracle/        # supported CLI, ingestion, extraction, representations, API/search
migrations/           # ordered, additive SQL migrations
tests/                # application regression tests
docs/                 # current map, implementation notes, decisions, dated work logs
benchmarks/
  REGRESSION.md       # frozen datasets, judgments, reproduction boundaries
  faa_questions*.json # versioned development/selection/regression datasets
  reviews/            # preserved exact-passage judgments and review history
  artifacts/          # checksummed evidence bundles, no PDFs/model weights
  diagnostics/        # historical scripts; selected saved-output regression helpers
  results/            # ignored local generated run outputs
  proposals/          # historical question-selection proposals
data/                 # ignored local original inputs, copied assets and model cache
compose.yaml          # local PostgreSQL/pgvector and optional app container
README.md             # operator entry point
overview.md           # mission, current milestone and architecture intent
```

The flat Python package is intentional at this scale. Source mapping is in
`source.py`; FAA narrative selection does not require a generalized domain/plugin
framework. Runtime code must not import benchmark diagnostics. Historical files
stay at their original paths to preserve links, fingerprints and reproduction.

## 9. Current milestone: Phase 2 — local grounded question answering

**Status: PLANNED; not yet implemented.** This section defines the next bounded
milestone, not a claim that generation endpoints or integrations exist.

**Goal:** Add local Ollama-backed natural-language Q&A over the existing retrieved
FAA evidence. A user asks a question and receives an answer grounded in cited
original passages and PDF pages, or an explicit statement that the available
evidence is insufficient. Keep `GET /api/search` independently usable.

### Required scope

1. Implement `POST /api/ask` with a typed request/response contract. Accept a
   question and optional collection filter; return answer text, evidence/citation
   objects, evidence sufficiency indication, and useful error information.
2. Reuse supported retrieval code and existing ranked source passages. Choose
   and document one initial retrieval configuration for `/api/ask`; **do not
   change `/api/search` defaults** or restart retrieval tuning.
3. Assemble a bounded evidence context with stable application-assigned evidence
   IDs, actual passage text, document/page ranges and original PDF asset routes.
   Never let the LLM invent document IDs, page numbers, or source links.
4. Integrate **one configurable local Ollama text model** to generate answers
   from the retrieved evidence. Start with an installed Qwen model if suitable;
   verify exact model name, version, context and runtime settings locally rather
   than assuming a benchmarked model is still installed.
5. Validate every cited evidence ID against the retrieval context and return
   source-backed citation objects from application data. Citation existence
   checks do **not** prove that the generated claim is supported; evaluate this
   separately. Treat source reports as claims, not verified findings.
6. Handle absent, weak, conflicting or incomplete evidence without unsupported
   assertions. Make Ollama unavailability, timeouts and malformed outputs
   explicit; retain inspectable generation/retrieval metadata without exposing
   sensitive or unnecessarily large logs.
7. Add focused tests and a small manually reviewed Q&A set covering direct
   questions, multiple documents, ambiguous or conflicting source text, and
   unanswerable questions. Check answer support and citation correctness
   separately from retrieval metrics. Do not treat exposed retrieval benchmarks
   as independent validation of generated answers.

### Design boundaries

- **Keep it local and non-streaming initially.** The Phase 2 deliverable is an
  API, not a frontend. Streaming may be added later if the UI needs it.
- Keep retrieval, evidence assembly, and generation separable. Use a minimal
  model-client seam so a hosted inference provider can be added during cloud
  deployment without rewriting retrieval; **do not** build a broad provider
  framework now.
- Preserve current canonical schemas, source/page/asset integrity, ingestion,
  and independent `/api/search` behavior. Add migrations only for demonstrated
  requirements, not speculative chat history or analytics.
- Avoid new search strategies, model bake-offs, agent frameworks, MCP tools,
  image indexing or multi-collection ingestion in this milestone.

### Phase 2 acceptance criteria

- [ ] A local `POST /api/ask` question produces an Ollama-generated answer
      grounded in retrieved FAA passages, with page-backed source citations.
- [ ] Every returned citation resolves to an evidence item supplied to the
      model and a recoverable original PDF; invalid citations are not emitted.
- [ ] Insufficient/ambiguous evidence is clearly reported and tested; the
      answer does not present sightings in reports as established facts.
- [ ] Ollama errors are handled predictably and do not break `/api/search`.
- [ ] Focused tests and a small manually reviewed answer/citation evaluation
      pass are documented, including observed limitations and model settings.
- [ ] README/API usage documents how to run local Q&A and its prerequisites.

**Phase 2 done when:** the local API can answer a question about the indexed
FAA documents, show exactly which original PDF passages support it, and abstain
or qualify when the indexed evidence does not support an answer.

## 10. Later milestones and deferred work

- **Phase 3 — Research frontend:** Next.js/TypeScript chat, collection selection,
  clickable PDF/page citations and source viewer; no need to perfect retrieval
  before building a usable interface.
- **Phase 4 — Heterogeneous ingestion:** add a bounded set of longer/scanned NARA
  records, verify real-source OCR and extend extraction without FAA assumptions.
- **Phase 5 — Multimodal understanding:** first support questions about a
  selected PDF page/image using a vision model; image discovery/embeddings later.
- **Phase 6 — Public deployment:** cloud-hosted frontend/API, object storage,
  hosted inference as appropriate, abuse controls and enforceable cost safeguards
  targeting approximately $50–$200/month.
- **Future:** stronger independent retrieval validation, cross-document entity
  relationships, GraphRAG and MCP integrations when justified by user needs.

Dates and scope for later milestones are provisional; do not implement them as
part of Phase 2.

## 11. Handoff and change discipline

1. Keep `overview.md` as the living project map and use `PLANS.md` for the active
   execution sequence. Keep dated experiment/reproducibility reports unchanged.
2. Treat the November 9 isolated clean-setup rehearsal as the completion evidence
   for Phase 1 **within its documented sample and platform limits**. Do not
   imply that all historical PDFs or cloud environments were validated.
3. Preserve saved retrieval questions, exact-passage judgments, source hashes,
   and benchmark evidence. Existing exposed datasets are regressions, not a
   substitute for independent evaluation of Phase 2 answers.
4. Preserve `/api/search` defaults and the opt-in `hybrid-v1` contract; do not
   promote retrieval configurations based solely on exposed assisted review.
5. Before implementing Phase 2, inspect actual current code and `AGENTS.md` /
   `PLANS.md`. Document new decisions and verification results without claiming
   tests were run unless they were actually executed.

**Working principle:** Move from a validated local retrieval foundation to a
small, testable, citation-grounded answer pipeline. Favor demonstrable product
capability, provenance and honest uncertainty over additional tuning or
framework complexity.
