# Optional hybrid search mode — 2026-11-09

The evaluated keyword/vector method is now available as `search_mode=hybrid-v1`
on the existing local `/api/search` endpoint and `--search-mode hybrid-v1` on
`uap evaluate`. Existing requests default to `standard`, preserving their
settings, rankings and response shape. This integrates the reviewed candidate
method; it does not replace the default or add generated answers.

## Use it

With the existing database, indexed corpus and cached models:

```sh
uv run uvicorn uap_oracle.api:app
curl --get 'http://127.0.0.1:8000/api/search' \
  --data-urlencode 'q=Show reports of small UFOs.' \
  --data 'collection_id=nara-493468575' \
  --data 'search_mode=hybrid-v1' --data 'limit=5'
```

To use the same application path in the known-source evaluator:

```sh
uv run uap evaluate --questions benchmarks/faa_questions_fresh_v2.json \
  --search-mode hybrid-v1 --limit 5
```

The twenty questions are exposed regression data. The CLI records known-source
metrics and full responses; it does not automatically apply human relevance
grades. There is no need to rerun evaluation merely to enable this mode.
No migration, ingestion, new model, dependency or reindex is needed.

## Preset contract

`hybrid-v1` selects the complete evaluated pipeline. It takes precedence over
individual glossary/retrieval/reranker/candidate-limit/query-policy/text-view/
query-hint settings. Supply those selectors with `search_mode=standard` when
independent control is wanted. API schema validation still rejects invalid
selector values. Effective preparation/settings are exposed in the response.

| Setting | hybrid-v1 |
|---|---|
| glossary | aviation-v1 |
| vector representations | narrative-sentences |
| reranker | minilm-v1 |
| candidate limit | 10 per formulation |
| query policy | follow-flights-v1 |
| text view | reviewed-spacing-v1 |
| query hint | aviation-v1 |
| final limit | default 5; supported 1–10 |

`collection_id` continues to filter the search. Omitting it searches across
collections and computes lexical statistics over that selected corpus.
`context=adjacent` remains independently available, with context attached only
after final ranking. The default is `context=off`.

BM25 uses full stored parent chunks with the existing insertion-only spacing
view, lowercase ASCII alphanumeric tokens, distinct query terms, no stop words,
stemming or added abbreviation expansion, k1=1.2 and b=.75. It uses the original
existing question formulation without embedding-only glossary/hints. The vector
branch keeps the existing query embedding preparation and representation scoring.

Each branch selects up to fifty unique documents. Equal-weight RRF with k=60
combines them, breaking ties by original filename/document ID, then selects ten
unique documents before reranking. The vector-selected parent wins when the
branches select different chunks of one document; otherwise use the lexical
parent. Query-policy formulations retain their original-first union and existing
post-reranker fusion, potentially reranking up to twenty documents per pass.
Returned passages and citations always refer to the raw source parent.

Responses add `search_mode` and `candidate_generation`, recording method,
normalization, depths, fusion settings and actual per-formulation counts.
`candidate_fusion` on results, reranker candidates and formulation candidates
records component scores/ranks, selected parent branch and parent chunk IDs.
`score` is the selected branch's score: cosine for a vector-selected parent,
BM25 for lexical-only. `candidate_fusion.score` is RRF and `rerank_score` is the
existing MiniLM logit; these numerical scales are not interchangeable.

The lexical index is request-local and built once from the same read-only,
repeatable-read database snapshot as vector retrieval. It is reused across that
request's formulations, with no cross-request cache or invalidation mechanism.
This small-corpus implementation performs a full text scan/statistics build per
request. The earlier diagnostic's latency excluded its lexical initialization;
no new latency benchmark is claimed for this integration. Models retain their
existing caches and versions.

## Verification

Read project guidance, overview, current code/dirty tree and the frozen diagnostic
implementation/configuration. Preserved unrelated work and historical artifacts.
Application code uses a normal retrieval component, with no diagnostic imports
or monkeypatching in the request path.

- Full test suite: **112 passed, 3 skipped**, one existing Starlette/httpx
  deprecation warning. Skips are opt-in database integration tests. New focused
  tests cover BM25/fusion/parent ties, empty inputs, source preservation, snapshot
  and collection isolation, default behavior, preset overrides, candidate budgets,
  multi-formulation unions, post-ranking context, invalid limits, and API/CLI/
  evaluator metadata.
- Offline production component scores, lexical order, fused pools and selected
  parents match all twenty saved experimental traces exactly.
- One real API regression pass: **20/20 default**, **20/20 optional reference**,
  **20/20 hybrid** requests reproduce saved fields, rankings and scores. The
  documented hybrid grouping description and added explanatory metadata are
  intentional response additions. Prepared hybrid reranker queries/passages and
  candidate chunk IDs match all twenty saved traces exactly.
- Verified **300 returned passages and 700 returned/candidate references**, with
  **149 distinct original PDF routes** returning the expected bytes/hashes. Source
  page-span reconstruction and match spans verify using existing citation helpers.
- Read-only before/after fingerprints agree for nine database tables, source/raw
  PDFs and metadata, cached models, frozen datasets/reviews/results and the
  implementation during the verification run. No corpus/index/model changes.
- The session was interrupted after all sixty API checks and citation checks
  were saved. Only the final fingerprint verification was resumed; no inference
  was repeated and no new relevance or latency experiment was conducted.

Raw verification is at
`benchmarks/results/hybrid-v1-integration/20261109T174555876075Z/`, including
before/after fingerprints, responses, citation results and `verification.json`.
A durable [integration bundle](../benchmarks/artifacts/hybrid-v1-integration-20261109T174555876075Z.tar.gz)
and [checksums](../benchmarks/artifacts/hybrid-v1-integration-20261109T174555876075Z.sha256)
preserve the evidence outside ignored results without PDFs/model weights.

Verification commands, when implementation changes justify another regression:

```sh
HF_HUB_OFFLINE=1 uv run pytest -q
HF_HUB_OFFLINE=1 uv run python benchmarks/diagnostics/hybrid_v1/verify_integration.py
```

The [completed relevance comparison](../benchmarks/hybrid-candidate-judged-results-20261109.md)
remains the quality evidence, with its exposed-data/assisted-review limitations
and Q7/Q12 rank regressions. This integration introduces no new quality claim.
