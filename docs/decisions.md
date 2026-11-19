# Phase 1 decisions

- **Q22 vocabulary interventions remain diagnostic (2026-11-08):** Both query
  definitions and uniform passage acronym expansion recover the two real alert
  accounts in the fixed pool, but fail frozen negation/sensor screens and newly
  promote sensor-only statements. Retain original production inputs and labels;
  preserve the fixtures for broader model comparisons. See
  [the results](../benchmarks/q22-ranking-results-20261108.md).

- **Opt-in neighboring context (2026-11-08):** Promote the tested
  `adjacent-chunks-v1` policy behind API `context=adjacent`, default off. Add
  only immediate same-document/version neighbors, at most two whole chunks
  and 4,000 source characters, after ranking/fusion. Keep primary evidence and
  scores intact; return separate chunk/page/span/asset citations and extraction
  status for unranked context. A bounded read-only SQL load checks the primary
  text/page/source identity; a stale source returns 409 instead of mixing
  snapshots. No new model input, schema, index or evaluator metric is introduced.
  Production replay matches the frozen prototype; actual default/reference,
  fusion and multi-page endpoint checks pass. See the
  [implementation report](adjacent-context-api-20261108.md).

- **Token-safe representations (2026-11-08):** Replace character-only splitting
  with `page-aware-narrative-token-v3` and `punctuation-token-safe-v2`. Keep the
  2,000-character ceiling, but measure actual BGE input tokens and pinned MiniLM
  pairs, including special tokens and the reviewed spacing view. Reserve 128
  MiniLM query content tokens, leaving at most 384 tokens for an empty-query
  passage pair (381 passage content tokens for the current tokenizer). Reject
  oversized prepared embedding queries and reranking queries explicitly; retain
  the final pair guard. This bounded query policy avoids dynamic per-query
  rechunking and silent evidence clipping. Record tokenizer hashes, budgets and
  model revisions with chunks/runs/evaluations. The importer rebuilds chunk and
  sentence identities while preserving original document/page/PDF provenance.
  Full-corpus reindex/audit/repeat and actual inference-token checks passed;
  no model, query-expansion defaults or benchmark labels changed. Cross-chunk
  context retrieval and relevance remeasurement remain follow-up work. See the
  [upgrade report](token-safe-indexing-20261108.md).

- **Defer further Q21-specific tuning (2026-11-07):** Retain the current glossary
  and saved optional configuration achieving 25/26 known-source hits @5. Preserve
  Q21 as a documented failure and keep sensor-evidence rules diagnostic only.
  Query wording can promote contradictory sources; the checker's cross-incident
  failure was synthetic and was not demonstrated in production retrieval or
  reviewed FAA reports. Resolving it is required before promoting that checker,
  not before continuing Phase 1. Prioritize larger-batch ingestion and fresh
  human-reviewed questions over further fitting to this development set.
  Defaults remain unchanged. See the
  [Q21 disposition](../benchmarks/q21-disposition-20261107.md).

- **Query glossary (2026-11-06):** Default `aviation-v1` appends matched, FAA-sourced terminology to query embedding input without changing stored vectors or passages. Responses/evaluations record the profile, hash, and derived query. An explicit `off` option preserves the narrative-only control. TCAS hints include both RA and TA vocabulary rather than equating every alert with an RA. The 26-question comparison improved hits @5 from 17 to 18 and MRR from 0.511 to 0.549; only Q21/Q22 triggered expansion. See `docs/aviation-glossary.md` and `benchmarks/baseline-003-glossary.md` for limitations.

- **Local runtime:** `uv` runs Python; Compose supplies one PostgreSQL/pgvector database. An optional app image includes Tesseract for portable OCR. The database uses host port 5433 because 5432 was occupied on the development machine.
- **Schema:** One SQL migration keeps collection, document, page, chunk, embedding, asset, and processing-run records separate. NARA mapping lives in `source.py`; raw collection JSON and original page text are retained. A source entry's collection ID and relative name determine document identity; a hash tracks bytes and detects changes.
- **Embeddings:** FastEmbed's `BAAI/bge-small-en-v1.5` produces 384-dimensional vectors in a local test. The indexed model version records the FastEmbed version and resolved model snapshot commit. The same model/version is required for query results. Exact pgvector cosine search is the baseline; the HNSW index allows later growth.
- **Chunks:** A deterministic page-aware 2000-character cap produces one chunk for short reports and multiple chunks for longer pages. Chunks keep PDF page ranges; page text stays separate. This is a baseline to review against a larger sample.
- **Narrative baseline (2026-11-06):** `page-aware-narrative-2000-v2` selects verbatim REMARKS/DESCRIPTION spans for recognized layouts in collection `nara-493468575`, dropping SKYWATCH footers. Source selection lives in the NARA adapter; the core chunker accepts an optional span selector and otherwise retains full pages. Unknown/continuation pages and missing/empty narratives fall back to full text, with the reason and original character offsets in chunk metadata. Complete page text and PDFs are preserved. The version bump triggers reindexing through the existing importer. This adopts the measured narrative-only candidate, not the unhelpful maximum-score combination; see `benchmarks/full-narrative-001.md`. The model/revision and query preparation are unchanged. Existing chunk rows are replaced, while saved baseline results remain historical artifacts.
- **Source links:** NARA series metadata has no verified direct URL for these PDFs. Search returns the collection URL separately and a local asset route for the original file. No document NAIDs are inferred from filenames.
- **OCR:** Pages with under 12 native words attempt Tesseract OCR. Low confidence and failures are recorded. The threshold is an initial heuristic to revisit with scanned examples from the full archive.

- **Additive sentence representations (2026-11-06):** Retain narrative chunks and
  vectors and index verbatim sentence spans in a separate, cascading child table.
  `punctuation-sentences-v1` uses deterministic punctuation boundaries, records
  parent/page offsets, and shares the current model/revision with narrative search.
  This avoids replacing active narrative identities or changing source extraction.
  New ingestion indexes both; `uap index-sentences` backfills stored text and logs
  per-document failures without extracting PDFs again. Default retrieval remains
  `narrative`; opt-in `narrative-sentences` selects the maximum score per document
  before top-k and returns parent context plus the winning sentence provenance.
  Partial sentence indexes produce HTTP 409 rather than silent mixed coverage.
  Both modes return unique documents. Migration files are additive and idempotent,
  applied in filename order. Exact search and span validation favor correctness
  over large-corpus performance. See `benchmarks/baseline-004-sentences.md`.

- **Optional local reranker (2026-11-06):** Add opt-in `reranker=minilm-v1` after
  existing unique-document cosine retrieval, with a default pool of ten reports
  and stable ordering by raw cross-encoder score. Use FastEmbed's supported
  MiniLM-L-6 cross-encoder with pinned Hugging Face revision and CPU inference;
  no new model server, database schema, or index changes. Add huggingface-hub as
  an explicit dependency for pinned snapshot downloading. First-stage glossary
  preparation stays fixed; reranking reads the original question and complete
  retrieved parent chunk. Preserve cosine scores and citation fields, expose
  separate reranker scores/candidate ranks, and record model, settings, timing
  and candidate-pool metrics. Oversized pairs fail instead of truncating evidence;
  model failure fails explicitly without silent fallback. Keep the default off:
  measured overall gains coexist with Q21 failure, early-rank regressions and
  extra latency. See `benchmarks/baseline-005-reranker.md`.

- **Optional narrow query policy and derived spacing view (2026-11-06):** Expose
  `query_policy=follow-flights-v1` and `text_view=reviewed-spacing-v1`, defaulting
  to off/original. Keep original-query candidates, union one bounded flights
  variant for follow intent only, rerank the full union twice with existing
  MiniLM, and fuse equal ranks at k=60. No additional model or index mutation.
  Expose spacing separately because the successful experiment depended on two
  reviewed space insertions; cache derived vectors in memory and preserve raw
  returned passages and mapped original offsets. This avoids silently changing
  ingestion or source text to reproduce a development-only gain. Corpus-wide
  measured improvement is 22→23/26 hits@5, with no known-source regressions;
  broader tracking expansion had regressed Q1 and remains excluded. Defaults
  unchanged; see `benchmarks/baseline-006-follow-policy.md` for controls/limits.

- **Optional dogfighting embedding hint (2026-11-06):** Add separate
  `query_hint=dogfighting-v1`, default off, to query preparation only. Require
  aircraft and exact phrase “fight one another”; conservatively skip recognized
  negation. Preserve the original question for MiniLM and expose hint identity,
  rule hash and actual prepared input. This reproduces the measured Q14 gain
  without replacing source terms or introducing more retrieval/reranker passes.
  The narrow rule is development-tuned; broader paraphrases need separate review.

- **Optional combined aviation hints (2026-11-06):** Extend `query_hint` with
  `aviation-v1`, retaining dogfighting and adding the tested broad military hint
  behind military + fighter pilots matching and existing negation blocking.
  Keep default off and preserve `dogfighting-v1` behavior/hash. Expose matched
  and applied rules. This shares existing query preparation rather than adding
  another independent toggle or changing source metadata. Live benchmark25/26;
  the military rule remains narrow and experimental, not a complete vocabulary.


- **Optional evaluated hybrid preset (2026-11-09):** Add `search_mode=hybrid-v1`
  to API/CLI, keeping `standard` as the default and preserving its response shape.
  The preset owns the seven evaluated preprocessing/ranking selectors, overriding
  their individual values; collection, final limit (1–10) and viewing context remain
  independent. Port the frozen BM25 (1.2/.75), vector/lexical depth 50 and RRF k=60
  into an application component with a ten-document per-formulation cutoff and
  existing union/reranker behavior. Preserve selected branch scores and add explicit
  fusion provenance to prevent confusing cosine, BM25, RRF and reranker logits.
  Build lexical statistics once per request in its read-only database snapshot,
  avoiding stale or cross-collection cache entries at this corpus size. No schema,
  indexing, ingestion or model change. See [integration notes](hybrid-search-mode-20261109.md).


- **Documentation consolidation (2026-11-09):** Treat `src/uap_oracle/`, the CLI,
  API and ordered migrations as supported application paths. Retain dated
  experiments, proposals, label versions, judgment history and bundles at their
  existing paths so links and frozen hashes remain meaningful. Add a current
  documentation map and regression guide rather than moving historical files.
  The overview now records implemented local retrieval and remaining handoff
  gaps. Reviewed questions remain exposed regression data; hybrid stays opt-in.
  No retrieval experiments, feature changes, index changes or label edits are
  part of this consolidation.

- **Local Q&A Step 2 (2026-11-09):** Reuse existing search with standard defaults
  and limit 5; preserve the GET route and retrieval implementation. Include whole
  passages within 10,000 serialized JSON UTF-8 bytes, skipping oversized items,
  with SHA-256 chunk-derived IDs stable across rank changes. Keep source metadata
  application-owned and reject the whole answer on invalid citations or malformed
  output. Empty evidence abstains locally; weak/conflicting evidence abstention
  is prompted and requires manual evaluation. No unmeasured cosine threshold.
  A synchronous single-method provider protocol and stdlib HTTP client avoid a
  provider framework or new dependency. HTTP 503/504/502 carry safe schema error
  codes; generation errors retain evidence. Verified local connectivity using
  `ollama list`, `/api/tags`, and
  `ollama show qwen3.8-27b-16k:latest --parameters`: installed digest
  `3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843`,
  Q4_K_M, 27.3B, stored num_ctx 16384 (advertised maximum 262144).
  Requests fix num_ctx 16384, temperature 0, thinking off, default output 1536
  tokens. URL, model, socket timeout, output tokens and response byte limit are
  configurable. Tests mock HTTP/model output. No live generation, semantic
  claim-support evaluation or full benchmark was run.

## 2026-11-10 — Bounded Blue Book file-only OCR pilot

Use a separate `python -m uap_oracle.bluebook_pilot` command and the existing
`extract_pages` implementation. The current database importer/asset route labels
PDFs as `original_pdf`; feeding locally assembled PDFs through that path would
misrepresent provenance. Keep this pilot outside ingestion until that distinction
is deliberately addressed. Preserve case NAIDs for a future Atlas join, without
loading enrichment into evidence.

Preserve catalog `digitalObjects` order, falling back to the repaired catalog
when per-case metadata is absent. Local `page-NNN.jpg` names provide candidate
positions only: require matching bytes from exact catalog URLs before accepting
page provenance. Record and block conflicting metadata or page sets.

Embed original JPEG bytes unchanged into derived PDF pages at an explicit
**144 pixels per inch placement**. This is a derived sizing convention, not a
source DPI claim; the existing extractor's 2x rendering consequently uses the
source pixel dimensions. Preserve aspect ratio, orientation, margins and all
pages; no deskewing, cleanup, deduplication or OCR corrections in this baseline.
Record environment, trained-data/code hashes and output hashes for repeatability.
See [the executed pilot report](bluebook-ocr-pilot-20261110.md).

## 2026-11-10 — Treat Tesseract TSV quotes as literal OCR tokens

Use `csv.QUOTE_NONE` for Tesseract TSV. The engine emits literal recognized quote
characters rather than CSV-escaped fields; default quote handling can swallow
later rows into text and omit word confidences. A minimal excerpt and unchanged
full TSV capture from Blue Book case 28929106 page 3 reproduce this, including the
misleading previous `ok` classification. Version the parser correction as
`pymupdf-native-ocr-v3`; keep rendering, engine execution, reconstruction order,
confidence arithmetic/thresholds and review-flag logic unchanged. Do not process
FAA or write database records as part of this correction. See the
[regression and offline rerun report](bluebook-tsv-parser-fix-20261110.md).

## 2026-11-10 — Bounded external page text adapter

Manual Blue Book text uses a small `ExternalPageText` record and the existing
page/quality/document metadata and asset tables; no schema migration or provider
framework. The pilot CSV proves local PDF order, not Catalog viewer order.
Require operator-confirmed original object identity and bind image review to
text/artifact hashes in a command-generated local registry. Keep text origin
separate from acquisition and from review; NARA community/OCR sources remain
validation-only pending reuse clarification. Independently created reference
text alone can be indexed in the current experiment.

Reuse existing chunking, BGE-small and sentence embeddings. Chunk approved pages
separately so missing/unreviewed pages never enter a citation span. Merge approved
pages per case and rebuild that case transactionally on a reviewed change.
Explicit `derived_pdf` assets require additive retrieval/asset-route support;
never register a pilot PDF as `original_pdf`. FAA response fields/defaults remain
unchanged. Derived search evidence adds original object/page references. Frontend
and `/api/ask` behavior are outside this experiment; inspect it through `/api/search`.

### 2026-11-10 — Phase 4B OCR correction stays temporary and outside ingestion

- Reuse `OllamaProvider` and the pilot's cached original-JPG proofs; run exactly
  three explicit viewer/object selections. Branch from `main` without pulling
  in the separately open manual importer PR, which was inspected for provenance
  and permission conventions.
- NARA text retention permission remains unresolved. Use an automatically cleaned
  directory under ignored `data/experiments/ocr-correction/`; commit only code,
  synthetic tests and content-free findings. No persistent-retention option.
- Require uncertain spans to remain verbatim, flag every changed line for review,
  and calculate CER/WER only with independent image-reviewed reference evidence.
  Neither valid JSON nor model uncertainty establishes accuracy or index eligibility.
- The initial three-page trial did not demonstrate improved transcription. Keep
  this a diagnostic experiment; no importer, FAA, API or frontend integration.

### 2026-11-15 — Route selected libraries to existing local databases

Use `collection_id` to select a request-local connection: FAA retains
`DATABASE_URL`; the Blue Book pilot optionally uses `BLUEBOOK_DATABASE_URL`.
Unset optional configuration preserves single-database operation. Route PDF
citations explicitly with the same collection ID; never probe another database
or fall back on failure. Preserve retrieval/generation settings and all source
provenance. This avoids migrating or duplicating existing corpora while enabling
one API instance. See [implementation and executed checks](unified-library-api-20261115.md).
