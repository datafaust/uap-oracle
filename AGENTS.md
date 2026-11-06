# Agent guidance

Read [overview.md](overview.md) before planning or changing the project. It defines the mission, proposed architecture, data model, provenance rules, and Phase 1 acceptance criteria. Treat it as project intent, not evidence that any component already exists. Inspect the repository and available local inputs before choosing an implementation.

## Goal and current scope

Build a source-grounded document retrieval system for publicly released U.S. government UAP records. The first milestone is a **local, reproducible RAG foundation** for the NARA FAA collection (NAID `493468575`): inventory and import PDFs, preserve collection metadata, extract page text with a tested OCR fallback, chunk and embed the text, and serve ranked, source-backed passages through a local FastAPI search endpoint.

Phase 1 ends at retrieval. Do not add generated answers, a chatbot, a public frontend, cloud deployment, GraphRAG, multimodal search, or MCP integration to its critical path. Design simple seams for later work only when an immediate implementation needs them. The project is an engineering and learning application; do not present reported UAP observations as established facts.

## Working approach

1. Verify what exists. The FAA ZIP path has not been specified, and bulk source files should not be assumed to be in Git. Accept input paths through CLI arguments or configuration. Inspect actual ZIP entries, the NARA JSON shape, and representative PDFs before hard-coding parsing rules or counts.
2. Start with a small end-to-end slice: one PDF to document, page, chunk, embedding, and search result with a verifiable citation. Exercise a representative batch before scaling to the full archive.
3. Keep core collection, document, page, chunk, embedding, asset, and processing-run records source-agnostic. Put FAA-specific fields in metadata or an optional domain module. Preserve raw source metadata and text separately from normalized or inferred values.
4. Favor small, testable components and document material design deviations in a short decision log. Use the preferred stack in `overview.md` as a starting point, then confirm dependencies, local models, and actual embedding dimensions before fixing implementation details.
5. Make ingestion repeatable. Use stable identities, hashes, versioned extraction/chunking/embedding settings, transactional writes where practical, and useful per-file failure records. A rerun of unchanged inputs must not duplicate records.

## Source and citation integrity

- Every returned passage must resolve to a real chunk, document, PDF page range, and original asset that a person can inspect.
- Keep the NARA collection URL distinct from any **verified** direct document URL. Never invent per-document NARA IDs or substitute the collection page as a direct PDF citation.
- Preserve original PDFs unchanged and source text as faithfully as practical. Mark corrections, inferred coordinates, parsed dates, and model output as derived data with provenance. In particular, do not silently relabel the duplicate `Latitude` fields seen in sample reports.
- Distinguish a document's date from collection coverage dates, and a report's assertion from an official finding. Surface extraction failures and low-confidence OCR so readers can review the source page.
- Before public redistribution of PDFs, review the applicable source rights and restrictions.

## Data and implementation safety

- Validate ZIP members against path traversal and unsafe filenames. Keep bulk PDFs, caches, and generated data out of Git; store original assets outside PostgreSQL and record their location and hash.
- Use native PDF text extraction first. Detect empty or suspicious pages and exercise an OCR fallback on suitable samples or a controlled fixture. Do not assume every PDF is one page or machine-readable.
- For short reports, a document-level chunk is acceptable, but retain page-aware provenance and support multiple chunks per document. Chunks are retrieval units, not replacements for source page text.
- Record the dedicated embedding model, revision, and dimension. Embed queries with the same model/version used for indexed chunks. Start with vector similarity; add hybrid retrieval and reranking after a measured baseline.
- Search responses should contain passages, scores, document/page references, and a safe way to recover the original local PDF. Do not generate answers or fabricated source links in the Phase 1 API.

## Verification and handoff

Test the risks listed in `overview.md`, especially repeated ingestion, malformed or multi-page PDFs, OCR behavior, duplicate hashes, inconsistent source labels, ZIP path traversal, missing direct document URLs, and citation/page integrity. Visually compare representative extracted text against original PDFs. Build a small human-reviewed query set and report retrieval metrics only from actual runs.

When reporting work, state what was inspected, implemented, and tested; identify any missing inputs or unverified assumptions. Keep the README current with clean local setup, migrations, importer usage, search examples, and known limitations as those components are built.
