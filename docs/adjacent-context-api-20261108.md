# Optional adjacent context API — 2026-11-08

Implemented API `context=adjacent` using the frozen, tested neighboring-chunk
policy. Default/explicit `context=off` retains the existing response shape.
There are no migrations, reindexing, new models or label changes.

## Behavior and provenance

After final ranking, reranking and any multi-query fusion, one bounded read-only
SQL query loads each result's anchor and immediate same-document/version
neighbors. At most two complete neighbors and 4,000 added source characters are
returned per result; previous precedes next, and oversized neighbors are skipped
without clipping or jumping to more distant chunks.

The ranked `passage`, score, match, document/page references and order are
unchanged. Each result gains `context` with profile `adjacent-chunks-v1`,
`passages`, `added_characters`, `max_added_characters` and `max_neighbors`.
Additional excerpts have their own chunk ID/index/version, PDF page range,
original page character spans, original-asset source link and extraction-quality
summary. They are labeled unranked neighboring context and have no model score.
Empty neighbor lists are explicit. Original source text remains verbatim.

The context module does not invoke an embedding model or reranker. It checks
that the current primary text, document, page range and source identity match
the ranked result before attaching context. If ingestion changes that source
between the search and this later read snapshot, the request returns HTTP 409
and asks the client to repeat the query. Invalid context values return 422.

## Verification performed

- **89 tests passed**, including all three database integration tests, in a
  separate temporary pgvector database. The database and test assets were removed
  afterward. One existing FastAPI/HTTPX deprecation warning remains. The earlier
  normal suite passed 86 tests with three database tests skipped.
- Production SQL/policy replay of all 50 saved questions/**250 results** exactly
  matches the frozen prototype, apart from the additional `extraction_ok` field.
  One neighboring chunk is added to Q38; primary fields/scores/order remain exact.
- Actual `/api/search` checks compare omitted-context and `context=adjacent` for
  Q38's reference mode, Q38's application defaults, Q2's multi-query/fusion mode
  and Q46's two-page source. All eight search requests return 200; invalid mode
  returns 422. Q38 exposes both accepted evidence statements in both modes.
- Recorded actual prepared embedding queries and reranker query/passage inputs
  are identical with the feature off/on for every live case. Full primary response
  metadata matches except measured elapsed times. Context reaches neither model.
- Q46 retains pages 1–2 and an empty neighbor list. All 19 unique original-asset
  links returned by the live cases serve PDFs with matching hashes. All nine
  live database fingerprints and protected files remain unchanged during checks.
- Controlled tests cover document/version isolation, start/middle/end bounds,
  whole-chunk skips, separate page provenance, low-confidence neighbor status,
  no-neighbor/empty results, default response compatibility, post-fusion expansion,
  and stale-primary text/hash/document/page handling. The actual SQL integration
  test spans three PDF pages and verifies both quality flags and original bytes.

## Payload and timing observations

The following sizes count canonical UTF-8 JSON for the five result objects only:

| Live case | Original bytes | With context bytes |
|---|---:|---:|
| Q38, reference settings | 5,741 | 8,619 |
| Q38, defaults | 7,758 | 9,307 |
| Q2, fusion | 7,777 | 8,397 |
| Q46, two-page source | 8,019 | 8,639 |

Even empty context lists add profile/bound metadata. Q38's default and reference
modes select different primary chunks; both obtain their complementary excerpt.
Context SQL/loading/assembly took 10.7–11.7 ms in four observational calls,
excluding retrieval, model inference and response serialization. These are not
controlled throughput or end-to-end latency results. No full 50-question model
benchmark was rerun for this presentation-only feature.

## Usage and limits

```sh
curl --get 'http://127.0.0.1:8000/api/search' \
  --data-urlencode 'q=Which report about a child believed to be aboard a UFO-shaped balloon later recorded that he had been found safe at home?' \
  --data 'collection_id=nara-493468575' --data 'context=adjacent'
```

Read `passage` as the ranked match and `context.passages` as separately cited
additional source material. This helps fragment completeness but does not pull
new documents into the top five or fix the eleven remaining known-source misses.
Immediate neighbors can include unrelated material and may not expose a whole
long report. No relevance or independent-corroboration claim follows from adjacency.
The corpus remains a small test of multi-chunk behavior; broader collections
require further evaluation. Evaluator/CLI search options are unchanged.

## Artifacts

- [API implementation](../src/uap_oracle/api.py)
- [Context policy and bounded SQL loader](../src/uap_oracle/context.py)
- [Unit/API/integration tests](../tests/test_context.py)
- [Read-only replay and endpoint verification script](../benchmarks/diagnostics/context/verify_api.py)
- [Actual endpoint results, model-input equality and fingerprints](../benchmarks/results/context-api-verification/20261108T193550168623Z/verification.json)
- [Full isolated integration test output](../benchmarks/results/context-api-verification/integration-tests.txt)

Generated verification artifacts are local and Git-ignored. Application code
changed only in the new context module and the API opt-in dispatch. Historical
experiments/results and all original source/index/label records remain intact.
