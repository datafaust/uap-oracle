# UAP Archive Intelligence — Project Overview

**Status:** Pre-implementation / Phase 1 planning\
**Primary audience:** Codex and contributors working in this repository\
**Architecture decision:** Develop locally, deploy the public application to the cloud later (Architecture #2)\
**Initial source:** U.S. National Archives and Records Administration (NARA), FAA UAP records, collection NAID `493468575`

> **Instructions to coding agents:** Treat this file as project intent and an architectural starting point, **not** as proof that particular code, directories, tables, services, or data files already exist. Inspect the repository before making changes. Prefer small, testable implementations and document technical choices. Do not silently expand Phase 1 into a chatbot, knowledge graph, or cloud deployment.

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

## 2. Current milestone: Phase 1 — local RAG foundation

**Goal:** Build a reproducible importer for the FAA collection, establish canonical collection/document/page/chunk/asset schemas, extract PDF text with an OCR fallback path, generate embeddings, and expose a **local FastAPI semantic search endpoint returning source-backed passages**.

**Phase 1 is search, not LLM answer generation.** Keep model-generated answers and the public chat interface out of the critical path until we can measure retrieval quality and validate citations.

### Initial dataset

- NARA bulk downloads listing: https://www.archives.gov/research/catalog/catalog-bulk-downloads/uap-bulk-download
- FAA collection catalog page: https://catalog.archives.gov/id/493468575
- FAA collection JSON: https://catalog.archives.gov/medialz/bulk-downloads/uaps/JSON/catalog-export-493468575.json
- ZIP is user-downloaded; its actual local filesystem path is **not yet specified**. Build an importer that accepts a path through a CLI argument or configuration. Do not assume the data was committed to the repository.
- The NARA listing describes a ~63.10 MB FAA ZIP and the series as approximately **575 PDFs**; verify actual ZIP entries and totals during inventory instead of trusting a hard-coded count.
- User inspection suggests short, similarly formatted FAA sighting reports. Validate representative samples and handle exceptions; do not assume all reports are one page or all are machine-readable.
- The **NARA JSON is collection/series-level metadata**, not necessarily file-by-file metadata. Inspect its shape and preserve the entire source JSON. Derive document-specific information from PDF content, filenames, and authoritative item-level sources only when available.

Example FAA report fields observed: Washington Operations Center, report date/time, title, two coordinate lines both labeled `Latitude`, and a free-text `DESCRIPTION`. **Never silently repair inconsistent source labels:** retain raw values; if a second coordinate is interpreted as longitude, mark that as derived/inferred, not as an original field.

### Scope control

1. Begin with a small representative batch of PDFs (e.g., 10–20 for parser testing), then scale to 50–100 and ultimately the complete FAA ZIP as quality permits.
2. Native PDF text extraction first; detect empty/suspicious pages and OCR selected samples or fallback pages. Keep evidence of extraction quality/failure.
3. For short reports, one **document-level chunk** may be enough. The data model must still allow many chunks per document and page-aware chunking for future long/scanned records.
4. Use one dedicated embedding model in Phase 1; record its name/version and vector dimensions. Choose only after inspecting dependencies and available local models.
5. Implement vector similarity search first, with a small human-verified test set. Add PostgreSQL text search/hybrid fusion and reranking in later milestones, without architectural redesign.

## 3. Architecture and component boundaries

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

**Preferred Phase 1 stack:** Python, FastAPI, PyMuPDF, PostgreSQL + pgvector (one database), Docker Compose, pytest, SQL migrations (e.g., Alembic), a dedicated local text embedding model, and optional OCRmyPDF/Tesseract or another justified OCR implementation. The existing workstation runs Ubuntu 24.04 with an RTX 3090 (24 GB VRAM), 16 GB RAM, Ollama, and Open WebUI. Avoid unnecessary extra services.

**Future deployment:** Same backend/core search logic, public frontend (likely Next.js/TypeScript), hosted PostgreSQL/object storage, and hosted API-based text/vision generation. Use a model-provider interface for Ollama vs cloud inference when generation is introduced. Do not add cloud infrastructure during Phase 1.

## 4. Canonical data model (proposed baseline)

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

Phase 1 is complete when:

- [ ] An operator can configure paths and run the importer from a clean local setup.
- [ ] Collection JSON is preserved and linked to imported documents.
- [ ] An inventory records original filenames, hashes, file sizes, page counts, and errors.
- [ ] Re-running ingestion with unchanged data does not duplicate logical records, pages, chunks, or embeddings.
- [ ] Representative PDFs are visually inspected against extracted text; an OCR fallback is exercised on at least one appropriate page/sample or documented as not applicable and tested using a controlled fixture.
- [ ] At least one dedicated embedding model indexes eligible chunks in pgvector.
- [ ] FastAPI search returns ranked, relevant passages with correct document and PDF page references.
- [ ] Source citation references are checked against actual files, not merely generated by an LLM.
- [ ] An initial set of approximately 15–20 manually reviewed queries records relevant documents/pages and answerability. Retrieval metrics are reported **only from actual runs**.
- [ ] README explains local setup, database migration, importer usage, search examples, and known limitations.

Important tests: empty/malformed PDF; duplicate file hash; repeated ingestion; inconsistent labels (including duplicate `Latitude`); multi-page PDF; extraction failure; invalid ZIP path traversal; missing per-document URL; differing chunk length/strategy; search result page provenance.

## 8. Suggested repository boundaries (adapt to what already exists)

```text
src/
  ingestion/       # NARA adapter, archive inventory, extraction/OCR, chunking
  core/            # canonical schemas, embedding adapter, retrieval, citations
  api/             # FastAPI routes, request/response models
  evaluation/      # labeled queries, retrieval metrics, audit tooling
  domains/faa/     # optional FAA-specific field extraction, never required by core
migrations/        # versioned SQL/Alembic migrations
tests/
data/              # local untracked originals/cache/outputs
compose.yaml       # local Postgres + pgvector (+ API when useful)
README.md
overview.md
```

Avoid building a generalized plugin system or scattering source-specific `if source == 'FAA'` checks throughout the retrieval engine. Normalize adapter outputs to shared types.

## 9. Deferred until after Phase 1

- Ollama-generated grounded answers and citations; public chatbot UI.
- Full lexical/vector hybrid fusion and reranking benchmarks.
- Multimodal vision questions and image embeddings.
- Larger NARA collections including long/scanned Project Blue Book records.
- Cross-document entity extraction, relationship mapping, and GraphRAG.
- MCP integrations, agent workflows, user accounts, billing.
- Cloud deployment, traffic management, provider-side quotas and spending controls.

Design extension points lightly, but **do not implement these prematurely**.

## 10. First tasks for Codex

1. Inspect the repository and local environment; report what exists and what assumptions need confirmation.
2. Inspect a representative sample of user-downloaded FAA ZIP entries plus the actual NARA JSON; summarize structure, page counts, extraction quality, and anomalies before locking parser behavior.
3. Propose the minimal SQL migrations and Python Pydantic/domain models aligned with Section 4; preserve raw metadata and provenance.
4. Implement and test a small end-to-end vertical slice: **one PDF → document + page + chunk + embedding → search result with traceable citation**.
5. Extend it to a reproducible batch importer, then add evaluation queries and retrieval measurements.
6. Keep a short decision log for any design deviations, including reasons and tests.

**Working principle:** Build a working, measurable, citation-safe retrieval system first. Prefer correctness, inspectability, and repeatability over new features or framework complexity.
