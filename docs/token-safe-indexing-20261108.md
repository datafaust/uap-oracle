# Token-safe indexing upgrade — 2026-11-08

Implemented action 1 from the [review backlog](next-actions-20261108.md). The live
575-document FAA index has been rebuilt and verified. The long-report query
that previously returned HTTP 422 with MiniLM now returns HTTP 200 and ranks
`237UAP00153.pdf` first in all four focused checks. This is a functional regression
check, not a new scored retrieval benchmark.

## Representation and input policy

- Chunking version: `page-aware-narrative-token-v3`.
- Sentence version: `punctuation-token-safe-v2`.
- Budget version: `bge512-minilm512-query128-v1`.
- Embedding model remains `BAAI/bge-small-en-v1.5`, 384 dimensions, runtime/revision
  `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
- MiniLM remains pinned to `a09144355adeed5f58c8ed011d209bf8ee5a1fec`.

Parent chunks retain the 2,000-character ceiling and must also fit the actual
BGE tokenizer's 512-token limit and MiniLM's passage budget. MiniLM reserves
128 content tokens for a query, leaving an empty-query passage pair budget of
384 tokens. Its current pair template adds three special tokens, allowing 381
passage content tokens. Token counts include model special tokens where
applicable; character length is not used to infer token count.

The splitter checks original and `reviewed-spacing-v1` inputs, prefers fitting
whitespace boundaries, and falls back to character boundaries for unbroken
text. It verifies the chosen prefix rather than assuming tokenizer length is
monotonic. Combined page spans are checked again before sharing a parent chunk.
Overlong punctuation-delimited sentences split into bounded verbatim spans,
including when backfilling a legacy parent. Page and parent offsets remain
end-exclusive and source-backed. No selected narrative characters are omitted
from the parent chunks; sentence spans retain historical whitespace trimming.

Embedding calls reject oversized inputs before inference. Search checks the
final prepared embedding query after glossary/hints, and every query formulation
against MiniLM's query reserve when reranking. Over-budget queries return HTTP
422 with an explicit explanation; there is no silent truncation or fallback.
The existing final 512-token pair guard remains. Ingestion needs only MiniLM's
pinned tokenizer, not a reranker inference session. Chunk metadata, processing
runs and new evaluations record budgets and tokenizer/model identities.

## Backup and staged verification

Before index writes, exported all nine database tables using PostgreSQL binary
COPY, saved the migration SQL and table hashes/counts, and archived existing
benchmark result artifacts. The local snapshot lives at:

`benchmarks/results/token-safe-upgrade/20261108T184059Z/`

Restored those tables into a separate temporary database and verified every
table against its snapshot hash before testing the change. Both unit and
database integration checks passed there: **63 passed**, with one existing
FastAPI/HTTPX deprecation warning. The normal suite also passed: **61 passed,
2 database tests skipped**. The real Tesseract fixture passed in both runs.

Reindexed all 575 documents on the restored copy, audited it, exercised focused
search and repeated ingestion. After those checks passed, reindexed the live
database and ran the same verification. Both imports processed all 575 without
failures. Both repeat checks skipped all 575 and preserved fingerprints of all
seven collection/document/page/chunk/vector/sentence/asset tables; processing-run
rows are intentional additions.

The backup uses the exact saved schema and PostgreSQL binary COPY format; it is
not a cross-version portable database dump. Restore into an empty compatible
database using saved migration SQL, then each table in manifest order via
`COPY <table> FROM STDIN (FORMAT BINARY)` through psycopg. Restore the processing
event identity sequence to the current maximum before new event writes. This
restore procedure was exercised on the temporary database. PDFs/assets remain
in their original local locations. Backup and run artifacts are Git-ignored.

An intermediate token audit was started before the isolated import finished;
it reported mixed stale/incomplete representations. That output is retained
as `isolated-during-ingestion-audit.json`. Final audits ran after import completion
and passed. Run the audit after ingestion settles, not during a version upgrade.

## Actual results

| Record | Before | After |
|---|---:|---:|
| Documents/original PDF assets | 575 | 575 |
| PDF pages | 576 | 576 |
| Parent chunks/embeddings | 576 | 578 |
| Sentence embeddings | 2,246 | 2,248 |

`237UAP00153.pdf` now has three chunks instead of two; `237UAP00010.pdf`
has two instead of one because the query reserve imposes a tighter passage
budget than embedding alone. All other document chunk counts are unchanged.
All chunks/sentences have new versioned identities.

The complete 2,672-character selected narrative in 00153 is covered by three
contiguous source spans. Its parent embedding counts are 379, 381 and 183 tokens;
empty-query MiniLM pair counts are 380, 382 and 184. The old 732-token parent
and 599-token sentence no longer truncate. Visual review of the original 00153
page against the new spans confirmed the aircraft list and basket wording;
source spelling/number inconsistencies remain unchanged.

The final corpus token audit checked 578 parents, 2,248 stored sentences,
578 derived parents and 2,249 derived sentences. Across those inputs, maximum
BGE length is **382 tokens** and maximum empty-query MiniLM pair length is
**383 tokens**. There are zero budget, runtime token-ID, version or sentence-span/
completeness issues. All 575 documents also pass the existing whole-corpus audit
of original PDF hashes/sizes, page hashes, model/revision/dimension and
parent/sentence provenance. Protected fingerprints verify collection metadata,
page rows, asset rows and document fields unchanged except for the intentional
chunking version and reingestion timestamp updates. Selected text coverage was
checked independently for gaps and overlaps on every page.

The focused balloon/basket query ran with MiniLM, ten candidates and five
results in both `narrative` and `narrative-sentences`, each with `original` and
`reviewed-spacing-v1`. All four calls returned HTTP 200, with 00153 first.
All 20 returned original-asset requests succeeded and matched recorded hashes.
Captured actual inference tokenization for ten embedding inputs and 40 reranker
pairs: every active token ID equals its untruncated encoding. The largest
captured query/passage pair was 392 tokens.

A tokenization-only scan of the frozen v3 questions checked all 50 questions/
51 reference query formulations: maximum query content length 27 tokens,
maximum prepared embedding input 54. All fit the supported budgets. It did not
execute or rescore retrieval.

## Reproduction and artifacts

```sh
uv run uap ingest --pdf-dir data/raw/nara/493468575/pdfs \
  --metadata data/raw/nara/493468575/catalog-export-493468575.json
uv run uap audit-tokens --collection nara-493468575
uv run python benchmarks/diagnostics/token_budget/verify_upgrade.py \
  --snapshot-dir benchmarks/results/token-safe-upgrade/20261108T184059Z \
  --inventory benchmarks/results/full-corpus-575/20261108T181156300944Z/inventory.json \
  --output benchmarks/results/token-safe-upgrade/20261108T184059Z/reverification.json
```

The verification script requires the saved pre-upgrade fingerprints/inventory
and runs one repeat ingestion after its read-only checks and focused searches.
The general `audit-tokens` command is read-only and needs no historical artifacts.

- [Snapshot manifest](../benchmarks/results/token-safe-upgrade/20261108T184059Z/manifest.json)
- [Restore verification](../benchmarks/results/token-safe-upgrade/20261108T184059Z/restore-verification.json)
- [Isolated verification](../benchmarks/results/token-safe-upgrade/20261108T184059Z/isolated-verification.json)
- [Live import](../benchmarks/results/token-safe-upgrade/20261108T184059Z/live-ingest.json)
- [Live verification, source audit, runtime inputs and repeat](../benchmarks/results/token-safe-upgrade/20261108T184059Z/live-verification.json)
- [Read-only CLI audit](../benchmarks/results/token-safe-upgrade/20261108T184059Z/live-cli-token-audit.json)
- [Frozen-query token scan](../benchmarks/results/token-safe-upgrade/20261108T184059Z/frozen-query-token-scan.json)
- [Verification script](../benchmarks/diagnostics/token_budget/verify_upgrade.py)

## Remaining limits

The 128-token reranker query reserve is an explicit local policy, not a model
quality claim. Shorter parent fragments can lose context across boundaries;
search still returns only the winning chunk per document. Token-safe text
coverage does not certify relevance or logical support for a whole question.
The token checks add CPU work; no performance comparison was run here.

Historical benchmark results and labels remain unchanged. Their chunk IDs refer
to the old index, recoverable from the snapshot, and the old 29/50 score does
not measure this upgraded index. Human relevance review and a separately frozen
full benchmark comparison remain the next evaluation work. The unrelated partial
parent-vector recovery issue from backlog action 5 remains open.
