# Unified FAA + Blue Book API — 2026-11-15

One FastAPI instance now routes each selected `collection_id` to its existing
database. FAA uses `DATABASE_URL` (local port 5433); the Blue Book pilot uses
optional `BLUEBOOK_DATABASE_URL` (local port 5434). If the optional setting is
absent, existing single-database behavior remains. See [startup commands](../README.md#document-search-and-the-blue-book-pilot).

## Implementation and decision

The working tree was clean, `main` was fetched/pulled, and the merged library-aware
Ask change (`1c53243`, PR #7 merge `9f73b29`) was verified before branching.
Inspected database/settings, Ask/Search, retrieval variants, adjacent context,
asset safety, frontend PDF validation, evidence assembly and feedback.

A request-local connection wrapper routes only the selected library, using the
existing SQL collection filter. Omitted collection uses the default database
only. There is no database probing, fan-out, shared mutable selection, or fallback
after a database failure. CLI imports/migrations retain `DATABASE_URL` behavior.
Known library IDs are explicit; unknown IDs return 422 before embedding or SQL.
Connection failures use a five-second connection timeout and safe 503 errors;
Ask preserves its existing `retrieval_unavailable` response contract.

Blue Book PDF URLs carry `?collection_id=nara-597821-ocr-pilot`, including URLs
built by vector, lexical, spacing and adjacent-context retrieval. This is required
to recover citations from the same database without ambiguous IDs or dependence
on another library's availability. Ask's evidence validator and the two frontend
link checks accept exactly that optional suffix; FAA URLs are unchanged. File
boundary, hash and inline-PDF checks remain. Source links, case/object identities,
original case-page versus derived PDF page, and unverified status remain intact.

Existing BGE versions/dimensions, glossary/preset options, maximum-score document
grouping, Qwen/Ollama configuration, standard top-five Ask and the 10 KB evidence
budget are unchanged. No migrations, ingestion, reindexing, model/ranking changes,
new dependencies, deployment configuration or frontend layout changes.

## Executed checks

- `.venv/bin/pytest -q tests`: **381 passed, 6 skipped**. Focused routing/schema
  check: **52 passed**. The six skips require opt-in isolated database fixtures.
  Existing Starlette/httpx deprecation warning remains.
- `npm run build` and `npm run typecheck`: passed.
- External Playwright Core + headless Chrome: `citations.cjs`, `feedback.cjs`,
  `search.cjs`, `ask-library.cjs`: passed. Blue Book fixtures now use routed PDF
  links. The optional live Search check also passed, including original NARA JPG
  and proxied derived PDF HTTP 200 with matching SHA-256. Fixed that check's final
  library expectation to match its selected Blue Book library when live mode is on.
- Started both existing containers (`uap-oracle-db-1`,
  `uap-bluebook-pilot-db`). One final FastAPI process on 8000 and one Next.js
  production server on 3000 handled **FAA Ask → Blue Book Ask → FAA Search →
  Blue Book Search**, without restarting either server or changing configuration.
  Responses contained only the selected library. Actual installed Qwen model:
  `qwen3.8-27b-16k:latest`.
- FAA question: “Were three flashing lights reported moving above a thunderstorm?”
  returned `answered`, citing `237UAP00252.pdf`, PDF page 1. The attributed answer
  described three flashing lights above a thunderstorm, FL370 and 10–15 NM.
- Blue Book question: “What did the Ernest Harmon AFB report say about a flash
  and a hand burn?” returned `answered`, citing case **28938318**, object
  **28938319**, original case-page **1**, derived PDF page **1**. Qwen attributed
  the silhouette, flash and hand burn to the report and retained its
  insufficient-data-for-evaluation conclusion. Evidence retained `extraction_ok:
  false` and `verification_status: unverified`; expanded browser citation showed
  **Unverified OCR**, the original JPG and routed derived PDF links.
- All evidence PDFs from those two live answers returned HTTP 200 through Next.js
  and matched their recorded hashes. Visually compared both cited PDF pages with
  the answers/passages: the sampled statements above are supported. This is agent
  review, not human OCR verification or a broader answer-quality metric.
- Stopped Blue Book's database: its Search, Ask and PDF returned 503; FAA Search
  and Qwen Ask still succeeded. Repeated with FAA stopped and Blue Book healthy:
  the same isolation checks passed. Restarted both databases and confirmed Search
  and cited PDFs recovered without restarting FastAPI. Database startup readiness
  must complete before requests succeed; an immediate post-start request initially
  returned 503 and succeeded once PostgreSQL was ready.
- Live `context=adjacent` and `search_mode=hybrid-v1` Search requests passed for
  both libraries using the same API process.
- Live feedback returned HTTP 201 and wrote to an isolated ignored smoke log,
  leaving the operator's normal feedback file untouched. Unknown collection
  Search returned 422. Mocked regression tests also check unknown Ask/PDF IDs,
  failure/recovery in both directions, no fallback/provider calls on failure,
  default/single-database configuration and adjacent-context routing.

Ignored local artifacts: `data/evaluations/unified-api/{faa,bluebook}-ask.json`,
`{faa,bluebook}-search.json`, cited-page PNGs and `feedback-smoke.jsonl`.
The live runner and browser tooling were temporary, outside tracked code.

## Limits

This routes the two existing collections, one per request. It does not add a
canonical full Blue Book collection or simultaneous multi-library search. Local
PDF paths must remain accessible beneath the configured asset directory. OCR
remains unverified; two answered smoke questions do not establish general answer
accuracy. The existing evidence-size limit may exclude retrieved items with rich
provenance. Missing pilot data/containers must be restored using the existing
pilot instructions; this change neither provisions nor duplicates the corpus.
