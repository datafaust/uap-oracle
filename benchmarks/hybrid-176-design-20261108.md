# Frozen hybrid experiment design — 2026-11-08

Test whether a lexical path improves the unchanged 176-PDF development benchmark
without replacing semantic retrieval. This design is written before scoring.
No production changes or parameter selection based on results are authorized
by this experiment.

## Conditions

Run three first-stage methods, each without and with existing MiniLM reranking:

1. Current dense narrative/sentence retrieval and reviewed-spacing view.
2. BM25 over complete parent narratives, with the same reviewed-spacing view.
3. Equal-weight reciprocal rank fusion of the top 50 dense and top 50 positive
   BM25 results, k=60, deduplicated by document. Missing branches contribute zero.

BM25 repeats the earlier diagnostic definition: lowercase `[a-z0-9]+` tokens,
no stemming, stopword removal, synonym expansion or manual keyword boosting;
k1=1.5, b=.75, positive Robertson IDF `log(1+(N-df+.5)/(df+.5))` and distinct
query terms. This tests a simple lexical path, not every keyword-search variant.

Use the same existing glossary, aviation hints, query formulations and embedding
model/revision as the retained reference. Both retrieval branches receive the
same prepared query; MiniLM receives original query formulations and existing
complete-parent preparation. Keep preparation strings and per-term BM25
contributions in artifacts. No answer-aware terms or rewrites are introduced.

All reranking conditions use ten candidates per formulation; preserve existing
follow-flights union and rank-fusion policy for Q2. Compare pre-rerank results
using equal rank fusion across those formulations' complete first-stage lists;
single-formulation questions use their normal ordering. The dense post-rerank
control must reproduce all 26 saved expanded-reference lists and scores.

## Measurements

Use unchanged 26 questions and incomplete labels. Report known-source hits
@1/@3/@5, MRR @5, coverage @5, candidate-pool hits, per-question gains/losses,
and supporting-source ranks for Q24/Q25 and other known misses. Save full
rankings, branch ranks/scores and original passages/citations. These are tuned
development results, not answer accuracy or holdout performance.

Record first-stage scoring and reranking-stage times separately as single-run
diagnostic observations, not full API or load-test latency. No model sweep,
fusion-weight sweep, pool-depth sweep or post-result term tuning.

## Separate relationship screen

Reuse exact saved Q14 wording/negation and Q20 reporter-role cases from the
expanded-reranker comparison. Replace one target report at a time in memory
within the full corpus; assign synthetic identities and remove real citations.
Recompute its parent/sentence vectors and BM25 corpus statistics uniformly.
Also reuse Q21 original, concise-forward, literal-reverse and concise-reverse
queries against unchanged real corpus, checking the established 00611 source's
rank. Synthetic tests are separate from benchmark labels and metrics; do not
treat source retrieval for a contradictory query as successful evidence.

The screen records pre/post ranks for all three methods. Positive recovery
alone is insufficient if unsupported role/negation cases also enter five.
This characterizes relationship behavior; passing finite cases would not prove
general reasoning ability.

## Integrity and handoff

Verify current protected state against the prior Q25 audit, all real parents
against page spans and original PDF hashes, dense ranking reproduction, shared
candidate budgets, and actual runtime reranker token IDs against untruncated
encoding. Fingerprint protected database/files before/after. Save timestamped,
Git-ignored raw artifacts and tracked script/report/work-log links. Keep all
source text, labels, indexes, model defaults and application code unchanged.
