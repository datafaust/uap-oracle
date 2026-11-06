# Small source-preserving multi-query experiment — 2026-11-06

The tested original-plus-variant pipeline recovers Q2’s known source at rank 5, increasing hits @5 from 22/26 to 23/26. The initially tested follow/track rule also regresses Q1 from first to fourth, so MRR falls. A subsequent narrower follow-only policy, calculated from the same saved scores, retains the Q2 gain without the observed Q1 regression. This latter policy is explicitly post-hoc development-set tuning, not an independent validation run. No production changes were made.

## Fixed data, models and source treatment

All 26 original questions/labels remain unchanged. The caller’s original question is always retained. Same 57-report corpus, BGE-small embedding model/revision, MiniLM cross-encoder/revision, aviation-v1 query preparation, parent narratives for reranking and five unique returned documents. No heavier BGE reranker, hosted inference, new dependencies or generated answers.

Keep the two previously reviewed spacing insertions in the in-memory search view for `237UAP00003.pdf`, in both control and treatment. Its content remains “following his flight”; there is no flight → aircraft substitution. These spacing-derived representations replace that document’s original narrative/sentence vectors only in memory. Stored text, PDFs and indexes remain unchanged. This experiment therefore compares against the best-combination baseline with spacing held fixed, not against a new production index. All 26 control top-ten lists, final top-five lists and MiniLM scores reproduce the earlier saved spacing-control run (reranker score tolerance 1e-4).

## Initial policy, specified before scoring

Generate at most one alternative when the question contains whole-word aircraft and a follow/track-family word. Replace only aircraft with flights, retaining all other words and negation. The rule receives only question text, not question numbers, filenames, labels or retrieved source text. It triggers on:

- Q1: `are there any mentions of uap/ufo tracking aircraft?` → `are there any mentions of uap/ufo tracking flights?`
- Q2: `return mentions of aircraft being followed.` → `return mentions of flights being followed.`

Other questions use the unchanged single-query path. Each formulation uses the existing aviation-v1 preparation for embedding; MiniLM receives the corresponding formulation without appended glossary definitions, consistent with the existing reranker input policy.

For expanded questions:

1. Retrieve ten unique documents for each formulation using maximum narrative/sentence cosine.
2. Union both pools and deduplicate by document; preserve all original-query candidates. Do not truncate back to ten before reranking. Actual union sizes are 11 for Q1 and 14 for Q2, below the bound of twenty.
3. Run MiniLM against every union candidate for the original formulation, then again for the alternative.
4. Fuse the two complete reranked lists using equal-weight reciprocal rank fusion, `1/(60+rank)` summed over both lists.
5. Return the five highest fusion scores, with ties preserving original-query reranker order. Raw logits are not directly added or maximized across queries.

RRF constant 60 and equal weights were fixed before scoring; no constant/weight search was run. RRF ranks documents by their positions, so agreement or disagreement between formulations matters even when the original model scores have large margins.

## Actual whole-benchmark comparison

| Measure | Single query | Union, original-only rerank | Two-query rerank + RRF |
|---|---:|---:|---:|
| Known-source hits @1 | 17/26 | 17/26 | 16/26 |
| Known-source hits @3 | 21/26 | 21/26 | 20/26 |
| Known-source hits @5 | 22/26 | 22/26 | 23/26 |
| MRR @5 | 0.734 | 0.734 | 0.713 |
| Mean known-source coverage @5 | 81.4% | 81.4% | 85.3% |
| Search errors | 0 | 0 | 0 |
| Questions with a known source in actual candidate pool | 23/26 | 24/26 | 24/26 |

No existing question-level top-five hit is lost. Per-question first-known-rank changes for the primary full pipeline:

| Question | Single query | Multi-query + RRF |
|---|---:|---:|
| Q1 | 1 | 4 |
| Q2 | absent | 5 |

All other known-source ranks remain unchanged. Remaining top-five misses are Q14, Q20 and Q21. Their queries do not trigger the rule; no claim is made that this expansion solves their different failure modes. Labels remain incomplete and unlisted results are unjudged.

## Q2 mechanism

Q2’s source remains retrieval rank 14 for the original wording and enters at rank 9 for the flights formulation. Unioning the pools includes it without modifying its content or manually injecting its label. In the 14-document union, MiniLM ranks it eighth for the original formulation and second for the variant. RRF places it fifth. Candidate union alone, reranked only against the original question, leaves Q2 a miss. This confirms that carrying the variant into reranking matters, rather than only widening recall.

Final Q2 results for the full multi-query treatment:

1. `237UAP00001.pdf` — ranks [1, 1] across formulations; RRF 0.03278689
2. `237UAP00520.pdf` — ranks [3, 3] across formulations; RRF 0.03174603
3. `237UAP00007.pdf` — ranks [2, 6] across formulations; RRF 0.03128055
4. `237UAP00509.pdf` — ranks [5, 4] across formulations; RRF 0.03100962
5. `237UAP00003.pdf` — ranks [8, 2] across formulations; RRF 0.03083491

The potentially supporting tracking report 00001 remains first. Report 00003 is still counted against the original Q2 question and original label, not a rewritten benchmark entry. Its fifth-place position is at the cutoff and does not establish robustness on a larger corpus.

## Why Q1 regresses

Q1’s known tracking source remains in the union but ranks first under the original formulation and eighth under “tracking flights.” Fusion pushes it to fourth, behind partial topic matches. The full treatment’s first result is 00606, whose narrative says no ATC radar observation and no aircraft involved; it does not explicitly establish UFO tracking of aircraft. Retaining original candidates protects admission but does not protect their final order when an unhelpful variant receives equal weight. This is observed query drift, not a guarantee that broad term replacement preserves intent.

## Post-hoc follow-only policy audit

After observing the Q1 regression, narrow the text gate to follow-family words and whole-word aircraft, excluding track-family-only queries. This triggers Q2 and leaves Q1 on the single-query path. Candidate selection, model scores, fusion constant and weights are not changed. The audit selects already-measured result records under this text-only rule; it does not run fresh inference and must not be presented as independent validation.

| Measure | Single-query baseline | Follow-only policy, post-hoc |
|---|---:|---:|
| Hits @1 | 17/26 | 17/26 |
| Hits @3 | 21/26 | 21/26 |
| Hits @5 | 22/26 | 23/26 |
| MRR @5 | 0.734 | 0.742 |
| Mean known-source coverage @5 | 81.4% | 85.3% |
| Search errors | 0 | 0 |

Under this adjustment Q2 becomes a hit at five and no other known-source rank changes. This identifies a more conservative candidate to validate on additional reviewed questions; it is not sufficient evidence for production defaults or a general aircraft/flights synonym rule.

## Latency and work

Timings cover in-memory query preparation, embedding/exact search and MiniLM calls. Model initialization, experimental index construction, database reads, HTTP transport and serialization are excluded. Shared measurements are reused for the ablation and for queries that do not trigger expansion; these are controlled workload estimates, not independent production load tests.

| Question | Single query | Union, original-only rerank | Two-query rerank + RRF |
|---|---:|---:|---:|
| Q1 | 231.3 ms | 254.6 ms | 474.5 ms |
| Q2 | 272.1 ms | 377.0 ms | 733.4 ms |

Across all 26 questions, the measured/summed baseline workload is 6.95 s; the broad full treatment is 7.66 s. Median per-question time changes from about 265 to 274 ms because 24 questions are unchanged. The triggered-question costs above are more informative than the aggregate median. MiniLM pair evaluations increase from 260 to 290 for the broad policy. Follow-only reuses the Q2 timing, for an estimated total of 7.41 s; that is a post-hoc workload estimate, not a separate timed run. No new model is required.

## Integrity, limits and handoff

Before/after and final checks match all nine database tables, original PDF hashes, application/migration files, benchmark bytes, README/decisions and dependency files. Raw returned passages resolve to unchanged parent chunks, and all current chunk/page spans were verified. Spacing-corrected model input is stored separately; no semantic noun substitution occurs in source text. All result sets contain five unique documents. Query rules and RRF ordering have deterministic boundary/negation-preservation and tie-order assertions. No database-writing application tests were run because no application behavior changed.

Only diagnostic scripts/results and this report were added. The application, active index, default modes and benchmark labels are unchanged. Original benchmark questions are preserved while their derived alternatives and processing metadata are recorded. The initial broad policy was specified before scoring; the follow-only policy was developed after seeing this result and is explicitly marked post-hoc.

The experiment demonstrates a useful candidate-generation/reranking strategy for Q2 with the existing models. It also demonstrates why query variants need context restrictions and evaluation: the broad policy improves hits but worsens early ranking overall. The narrower policy is a promising next validation target, not a proven universal fix. A larger reviewed query set covering following, tracking, flight levels, formations, negation and unrelated aircraft questions is needed to judge its scope and precision. No generated-query model, lexical/hybrid retrieval or application integration was introduced.

## Artifacts

- [Main experiment script](diagnostics/multiquery/experiment.py)
- [Complete primary results, candidate pools, formulations, scores, timing and integrity checks](results/multiquery-flights-20261106T201359231422Z/results.json)
- [Post-hoc follow-only policy audit script](diagnostics/multiquery/follow_only_policy.py)
- [Post-hoc policy results](results/multiquery-flights-20261106T201359231422Z/follow_only_policy.json)
- [Final integrity audit](results/multiquery-flights-20261106T201359231422Z/final_integrity.json)
- [Console output](results/multiquery-flights-20261106T201359231422Z/console.txt)

Run `uv run python benchmarks/diagnostics/multiquery/experiment.py` from the repository root. It uses the saved spacing artifact named in the script and writes a new timestamped Git-ignored folder. The follow-only audit points to this specific saved primary run and performs no new inference.
