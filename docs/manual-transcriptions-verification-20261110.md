# Manual transcription verification — 2026-11-10

Scope: manual-input adapter and independently created synthetic local reference
text. No real NARA transcription/OCR panel was downloaded, retained or embedded.
The normal application database was not used for ingestion tests. This does not
complete the real Blue Book corpus ingestion milestone.

## Inspected

Read AGENTS, overview, PLANS, README and the existing untracked Blue Book status
report; inspected pilot implementation/tests, SQL migrations, importer, chunking,
embeddings, retrieval, context and asset delivery. Initial branch: `main`, commit
`c1cf3ba`; the only initial uncommitted file was
`uap-oracle-bluebook-status-20261110.md` (left untouched and excluded).

Actual pilot CSV columns are `case_id,page_num,naid,object_id,source_file`.
`page_num` is a local PDF/catalog-array ordinal, not independently established
Catalog viewer order. The implementation therefore requires operator-confirmed
viewer/object identity and does not automatically equate the two page numbers.

Read the NARA API terms, contribution policy and website-use policy linked in the
[operator guide](manual-transcriptions.md). Manual text reuse permission remains
unresolved; all NARA text sources are blocked from persistence/embeddings.

## Automated execution

- `uv run pytest -q`: **279 passed, 5 skipped**. The skips are the five opt-in
  database tests, not successful integration results. Existing Starlette/httpx
  deprecation warning remains.
- New focused unit coverage: **43 tests** (plus one opt-in database test), covering
  UTF-8/raw bytes, missing/empty/malformed inputs, unsafe paths/symlinks, exact vs
  partial preambles, source conflicts, real historical-style headings, unchanged
  spelling/CRLF, mapping ambiguity, JPG/PDF/catalog/CSV integrity, stale reviews,
  duplicate claims, review attestations, and the NARA permission/quality gates.
- `uvx ruff check src/uap_oracle/manual_transcriptions.py
  tests/test_manual_transcriptions.py`: passed. No project dependencies added.

The following actual database invocation used a **fresh migrated database**
`uap_manual_test_20261110`, isolated `data/manual-test/assets`, existing local
PostgreSQL/pgvector and actual cached BGE-small/query embeddings:

```sh
DATABASE_URL=postgresql://uap:uap_local@localhost:5433/uap_manual_test_20261110 \
UAP_ASSET_DIR=data/manual-test/assets UAP_TEST_DB=1 uv run pytest -q \
  tests/test_manual_transcriptions.py::test_manual_database_roundtrip \
  tests/test_database_integration.py \
  tests/test_context.py::test_database_neighbor_query_pages_assets_and_quality \
  tests/test_sentences.py::test_ingest_backfill_search_and_partial_index_repair
```

Result: **5 passed**, none skipped. These execute all five normally skipped
integration tests, separately from the default run.

The manual test exercises the real CLI `ingest` after generated image review,
actual PostgreSQL storage and BGE vectors, standard HTTP search, original-object
metadata in returned evidence, local derived-PDF HTTP recovery and embedded-JPG
hash verification. Synthetic viewer page 1 deliberately maps to PDF page 2 and
original object `298`; viewer page 2 maps to PDF page 1/object `299`.

The synthetic source image was visually inspected against the independently
created reference, including `con`, historical-style headings, line breaks,
`1947` and `No object identified`. Synthetic cached URL proofs exercise the pilot
contract; they are **not live verification of NARA URLs or real viewer order**.

Unchanged reingestion skipped the case with byte-for-byte-equivalent database
source/chunk/vector snapshots. Changed raw bytes invalidated review; explicit
re-review replaced the active page without duplicates. Adding a second page and
then selecting only the first retained both accepted pages. Conflicting indexed
viewer/object mappings fail without altering source rows. A controlled per-case
failure rolls back changes and records a failed event/partial-failure run.

Existing FAA ingestion regressions passed: duplicate PDF bytes with distinct
source identities, changed PDFs, repeat ingestion, partial parent-vector repair,
sentence backfill/repair, source citations and neighboring-page/asset quality.
The complete default suite also preserves ask/schema/asset/retrieval tests.
No frontend or `/api/ask` implementation changed; no live Ollama/browser test was
needed or claimed. No retrieval relevance or transcription-accuracy metric is
claimed from these functional tests.

## Real local provenance checks

Offline checks of the first source page for cases `28929106`, `28938318` and
`29000814` reconciled original object metadata, local JPG hashes, cached URL-byte
proofs, CSV entries, derived PDF hashes and embedded JPG identity. These are local
source/PDF checks with explicit test object selections; **not confirmations of
the Catalog viewer's current page order**.

Before/after SHA-256 comparison found all **309 acquired source JPGs and five
pilot PDFs unchanged**. The ignored local hash inventory is
`data/manual-test/provenance-check.json`. No originals, pilot manifests, PDFs or
source-verification proofs were rewritten by the adapter.

## Remaining limits

- Real viewer/object confirmations, independent text reviews and permission to
  retain/index NARA-supplied text are pending. All 45 availability counts are
  user-reported availability findings, not verified accuracy.
- The API adapter is deferred pending a real response contract and storage terms.
- Use `/api/search` for this experiment; richer source-page fields are not added
  to `/api/ask` or the frontend. Frontend PDF wording still assumes originals.
- Review records are local attestations; commands are intended for one operator
  at a time. There is no withdrawal CLI. Incorrect already-indexed mappings must
  be reconciled in the isolated test case before reimport.
- Generated raw assets may remain after a rolled-back case or reviewed update;
  they stay under ignored local storage. No garbage-collection/history UI was added.
