# Optional follow-only query policy: implementation verification

2026-11-06. Actual in-process API evaluations against the unchanged local corpus:
57 PDFs/pages/narratives and 237 stored sentence vectors, BGE-small 384 dimensions
at the previously recorded revision, existing MiniLM-v1, aviation-v1 glossary,
ten candidate documents per formulation, five unique returned documents.
Dataset `faa-57-retrieval-draft-v2`, all 26 unchanged development questions.

| Optional settings | Hits @1 | Hits @3 | Hits @5 | MRR @5 | Coverage @5 | Errors |
|---|---:|---:|---:|---:|---:|---:|
| Neither | 17/26 | 21/26 | 22/26 | .733974 | 81.41% | 0 |
| Reviewed spacing only | 17/26 | 21/26 | 22/26 | .733974 | 81.41% | 0 |
| Follow policy, raw text | 17/26 | 21/26 | 22/26 | .733974 | 81.41% | 0 |
| Follow policy + reviewed spacing | 17/26 | 21/26 | 23/26 | .741667 | 85.26% | 0 |

The narrow policy triggers only Q2. With both options, its expected
`237UAP00003.pdf` enters the union and finishes fifth; Q1 stays first.
Q2 is the only known-source rank change versus the control; Q14/Q20/Q21 remain
misses. All 26 final top-five document lists match the saved narrow-policy
experiment. This is now independently run through the actual API implementation,
but remains development tuning, not holdout validation. Unlabeled sources are
unjudged, not automatically irrelevant.

The original query and one aircraft→flights variant retrieve ten documents each.
The complete original-first document union is reranked with both formulations;
equal RRF at k=60 determines final order. Parent context and raw citations remain.
Reviewed spacing inserts spaces only in two exact patterns, consistently across
the corpus; it does not replace flight with aircraft in source text. Derived
representations live in a bounded in-memory cache, not the active index.
Neither option alone produces the Q2 top-five gain. Both remain opt-in.

Q2 elapsed approximately .311s control, .375s spacing only, .909s raw policy,
and .769s combined in these runs. Separate processes ran partly concurrently;
these are operational observations, not a controlled latency comparison. Cold
spacing requests include derived-vector creation; multi-query matches perform
two reranker passes on up to twice the configured candidate pool.

Verification: 39 tests passed with database integration enabled. Tests cover the
narrow trigger, negation preservation, tracking exclusion, complete unique union,
rank fusion ties/pool validation, insertion-only reconstruction, source offsets
across pages, cache/model revision keys, raw evidence preservation and API
validation, alongside existing ingestion/retrieval/reranker tests. The read-only
integrity audit confirms all nine database tables exactly match the prior
experiment, all 57 original asset hashes verify, and labels are unchanged.

Artifacts:

- [Combined live results](results/follow-policy-live/20261106T211217000707Z/results.json)
- [Unchanged control](results/follow-policy-control/20261106T211247913175Z/results.json)
- [Spacing-only control](results/follow-policy-spacing-control/20261106T211254352026Z/results.json)
- [Raw-text policy control](results/follow-policy-raw/20261106T211255831373Z/results.json)
- [Integrity and comparison audit](results/follow-policy-integrity.json)
- [Reproducible read-only audit script](diagnostics/follow-policy/verify.py)
