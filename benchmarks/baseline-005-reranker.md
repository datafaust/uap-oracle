# Optional MiniLM cross-encoder reranker — 2026-11-06

Implemented an opt-in local reranker after existing cosine retrieval. It improves the measured aggregate benchmark but does not fix Q21. Keep reranking off by default pending broader review.

## Implementation and model choice

Profile `minilm-v1` uses `Xenova/ms-marco-MiniLM-L-6-v2`, revision `a09144355adeed5f58c8ed011d209bf8ee5a1fec`, through installed FastEmbed 0.9.1, CPUExecutionProvider, two threads. FastEmbed supports this small cross-encoder directly: [official reranker documentation](https://qdrant.tech/documentation/fastembed/fastembed-rerankers/). Chosen as a simple available local baseline, not through a model-selection sweep. Added an explicit huggingface-hub dependency for pinned snapshot downloads; no additional inference service or heavyweight framework. Existing resolved package versions stayed unchanged; uv refreshed lockfile metadata.

API parameters: `reranker=off|minilm-v1`, `candidate_limit=1..50` (default 10, at least returned limit when enabled). Existing retrieval modes remain independent. Default search remains narrative-only, glossary aviation-v1, reranker off. No database migration, ingestion, representation addition or reindexing was performed for this feature.

First-stage retrieval keeps the existing glossary and selects unique documents by maximum narrative/sentence cosine before applying candidate_limit. The reranker reads each full retrieved parent chunk alongside the original question, without glossary suffixes. For this corpus each parent chunk contains the complete narrative; this is not whole-document aggregation across multiple future chunks. It returns raw scores, with ties preserving initial retrieval order.

Original passages, chunk/page references, asset URLs and first-stage sentence match provenance remain intact. The response keeps `score` as cosine and adds `rerank_score` and `retrieval_rank`; the former controls final ordering when enabled. `reranking` metadata records identity/input policy, every candidate reference/score, token counts and timing. The evaluator records per-source candidate ranks, candidate metrics and query latency. Missing/non-finite model scores fail explicitly; model failure returns HTTP 503. Pairs over 512 tokens return HTTP 422 rather than silently truncating evidence. All 260 scored benchmark pairs fit; maximum length 178 tokens.

## Actual all-question comparison

Compared the same 26 unchanged draft-v2 questions/labels, current 57-document narrative-plus-sentence index, embedding model/revision and aviation-v1 first-stage glossary. The control reproduces all 26 previous result lists. Each query returns five unique documents; enabled mode reranks exactly ten candidates. Candidate first-five IDs match control first-five IDs on every question. No query rewriting, topic glossary changes, sentence pairs, lexical retrieval or model tuning was added.

| Measure | Reranker off | MiniLM, pool 10 |
|---|---:|---:|
| Known-source hits @1 | 15/26 | 17/26 |
| Known-source hits @3 | 18/26 | 21/26 |
| Known-source hits @5 | 21/26 | 22/26 |
| MRR @5 | 0.647 | 0.734 |
| Mean known-source coverage @5 | 73.7% | 81.4% |
| Search errors | 0 | 0 |

Q25 becomes a hit at rank 2. No existing question-level top-five hit is lost. Q1 and Q19 stay first. First-known-rank changes are below; unlisted questions keep the same first-known rank, although additional supporting-source coverage can change. Full per-source ranks are in saved JSON.

| Question | Off | On |
|---|---:|---:|
| Q3 | 5 | 1 |
| Q5 | 1 | 3 |
| Q6 | 3 | 1 |
| Q8 | 2 | 1 |
| Q11 | 4 | 2 |
| Q12 | 3 | 2 |
| Q22 | 1 | 4 |
| Q24 | 5 | 1 |
| Q25 | absent | 2 |

## Q21 and candidate limits

Q21 remains a miss. Its source `237UAP00611.pdf` enters the pool at rank 7 but falls to rank 9 after reranking (raw score -0.494358). The leading result remains `237UAP00606.pdf` (2.104255), whose passage says the UAP was not observed on ATC radar, contrary to the required ATC-positive / TCAS-negative relationship. This small reranker does not reliably distinguish that relationship on this example. Negative scores are raw model values, not negative probabilities.

The remaining top-five misses are Q2, Q14, Q20 and Q21. Q2/Q14/Q20 have no known supporting source in the top-ten pool, so their misses cannot be fixed by reordering this pool. Q21 supplies a candidate but the second-stage ordering remains wrong. Candidate known-source hits @10 are 23/26, with mean known-source coverage 85.3%; these are incomplete-label measures, not exhaustive recall. No other candidate depth or reranker model was tested.

## Timing and verification

| Warm total query latency | Off | On |
|---|---:|---:|
| Median | 43.8 ms | 286.9 ms |
| Mean | 44.0 ms | 278.5 ms |
| p95 | 48.4 ms | 322.4 ms |

These are actual sequential CPU timings for one 26-query run per condition on this machine, not a production load test. Model initialization and downloads are excluded from per-query timings and initialization is recorded separately. The initial model download/load took about 20 seconds in the setup probe; the subsequent benchmark model initialization took about 122 ms. Median added latency was about 243 ms.

`UAP_TEST_DB=1 uv run pytest -q`: 34 passed. New tests cover original-query/full-passage input, stable sorting and ties, preserving cosine/citation fields, score validation, empty pools, oversize rejection, lazy off behavior, HTTP parameter validation, actual local reranking with source provenance, HTTP 503 without silent fallback, and evaluator candidate metrics/timing/error records. Existing extraction/OCR/ingestion/sentence tests pass. The existing FastAPI/Starlette test-client deprecation warning remains.

Before/after fingerprints match for all nine database tables, including both embedding indexes and processing records. Benchmark bytes and all original PDF hashes remain unchanged. Audited all 260 returned citations against stored parent chunks/page spans, and checked all 57 original-PDF routes return HTTP 200 with matching hashes. No generated answers, frontend, source-text edits or label changes were introduced. Existing unrelated uncommitted work is preserved.

## Interpretation

This simple profile is useful as an optional experiment: aggregate early ranking and coverage improve, Q25 is recovered, and no question-level top-five hit is lost. It is not an answer validator and does not resolve the original Q21 relationship failure. Q5 regresses from rank 1 to 3 and Q22 from 1 to 4, and latency increases. Retain the off control and avoid changing defaults based on this incomplete-label development set. Broader reviewed queries and an explicitly measured alternative model or candidate depth would be needed before stronger recommendations.

## Artifacts

- [Reproducible comparison/audit script](diagnostics/rerank/experiment.py)
- [Control run](results/rerank-minilm-20261106T185711343185Z/control/20261106T185711553231Z/results.json)
- [Reranked run](results/rerank-minilm-20261106T185711343185Z/reranked10/20261106T185712869113Z/results.json)
- [Comparison, changes, latency and source/index integrity audit](results/rerank-minilm-20261106T185711343185Z/comparison.json)

Reproduce with `uv run python benchmarks/diagnostics/rerank/experiment.py`. Results go to a new timestamped, Git-ignored folder. The script runs evaluations sequentially, validates citations and candidate consistency, and checks the database/source state remains unchanged.
