# Narrative-only retrieval baseline

Run `20261106T180507776866Z` evaluated all 26 unchanged questions in
`faa-57-retrieval-draft-v2` against the reindexed 57-document FAA collection.
The evaluator called the API search function in process, with the collection
filter, top-k 5, and no minimum score or query instruction.

Chunking changed from `page-aware-2000-v1` to
`page-aware-narrative-2000-v2`. Extraction remained `pymupdf-native-ocr-v2`.
Embedding model remained `BAAI/bge-small-en-v1.5`, 384 dimensions, version
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.

| Measure | Full-document baseline, v2 labels | Narrative baseline |
|---|---:|---:|
| Known-source hits @1 | 5/26 | 11/26 |
| Known-source hits @3 | 11/26 | 15/26 |
| Known-source hits @5 | 15/26 | 17/26 |
| MRR @5 | 0.310 | 0.511 |
| Mean known-source coverage @5 | 45.5% | 60.3% |
| Search errors | 0 | 0 |

All 26 top-five filename rankings reproduced the prior in-memory narrative-only
experiment exactly. Q3, Q4, Q6, and Q17 became hits at five; Q2 and Q22 lost their
previous hits. Q1 remains a miss. This is an incomplete-label development
benchmark, not exhaustive relevance evaluation or an independent holdout.

Reindexing processed 57 documents with zero failures. A second ingestion skipped
all 57 unchanged documents. All original document hashes and page text matched
the pre-upgrade snapshot. Every narrative chunk matched its recorded source
character offsets; all 57 original assets passed hash checks and returned HTTP
200 through the API asset handler. The corpus remained unchanged during evaluation.

Automated verification passed 14 tests with `UAP_TEST_DB=1`, including real OCR,
database idempotence, narrative selection, fallback handling, and long/multi-page
chunk offset integrity. Original full-document baseline reports remain preserved.
Reindexing replaced active chunks and embeddings; historical chunk IDs in earlier
run artifacts no longer refer to active database rows.

Local artifacts (Git-ignored):

- [Results and provenance](results/20261106T180507776866Z/results.json)
- [Per-question summary](results/20261106T180507776866Z/summary.md)
