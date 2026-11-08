# Frozen candidate-union experiment — 2026-11-08

Follow the previous dense/BM25/fused-top-ten experiment without changing its
lexical analysis, queries, vectors, labels or reranker. Write this design before
scoring. Determine whether preserving dense candidates while adding lexical
candidates improves final results, and whether any gain exceeds simply using
more dense candidates.

## Three fixed conditions

1. **Dense10:** ten vector candidates per existing query formulation; reproduce
   the saved 20/26 reference.
2. **Dense20:** twenty vector candidates per formulation, a budget-ceiling
   control for increased reranking work.
3. **Union10+10:** retain every Dense10 candidate and add the top ten positive
   BM25 candidates per formulation, deduplicated by document. No RRF cutoff,
   resampling, manual keyword boosts or removal of dense candidates.

Keep all dense pools first in original formulation order, then append lexical
pools in formulation order. Original dense parent wins if branches select the
same document. No global cap after union. Most questions have at most twenty
unique candidates; Q2 retains its existing two formulations and can have up to
forty. Dense20 has the same ceiling, not necessarily the same realized workload.
Insertion position is not a comparable relevance rank.

MiniLM reranks the complete pool for each original formulation, using existing
parent/spacing preparation and post-rerank query-policy fusion. Return five.
Do not add another fusion after MiniLM. BM25 remains lowercase alphanumeric,
no stopword removal or stemming, k1=1.5/b=.75 and positive IDF. Both branches
retain identical existing glossary/hint preparation.

## Verification and measurements

Run all 26 unchanged development questions on 176 PDFs. Reconstruct dense and
BM25 ranks against current state and match the preceding artifact. Report hits
@1/@3/@5, MRR @5, source coverage, candidate coverage, gains/losses and the six
known misses. Compare union with Dense10 and Dense20, and contextualize against
the previous fused-top-ten result without retuning it.

Assert Dense10 is a subset of every union pool. Report unique pool counts and
actual scored-pair counts (Q2 has two passes), common-candidate score changes,
and warm instrumented reranker-stage times. One sequential measured pass per
condition; timings are observations, not a load test or API latency estimate.

Reuse all 15 prior full-corpus relationship cases with their exact branch
top-ten lists. Rerun Dense10 and Union10+10 on those same scenarios. Keep them
separate from benchmark metrics; check positive and unsupported target ranks
and any new false promotions. Dense20 challenge evaluation is outside this
focused screen because prior artifacts save only the branch top tens.

Verify all real chunk/page spans and original hashes, actual runtime token IDs
against untruncated encodings, saved Dense10 candidate scores, model identities
and protected database/file fingerprints. Save exact pools, passages, branch
ranks and full rerank outputs. No source/index/label/application/default changes.

No candidate-count, preprocessing, weight or reranker sweep follows the results.
Incomplete tuned labels and synthetic screens cannot establish generalization;
fresh human-reviewed questions remain required before promotion.
