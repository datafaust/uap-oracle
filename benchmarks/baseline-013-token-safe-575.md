# Frozen reference on the token-safe 575-PDF index — 2026-11-08

One fresh 50-question run on the token-safe index scores **29/50 known-source
hits @5 with v3 labels** and **39/50 (78%) with v4 labels**, unchanged from the
corresponding pre-upgrade baselines. There are zero search errors and no hit
gains or losses. All 50 top-five filename orderings are identical to the old run.
Q38 returns a shorter passage from the same first-ranked PDF, exposing a context
limitation that the filename/page metric does not detect.

## Frozen inputs and execution

Used the existing evaluator once on the unchanged v3 question bytes, then
scored those exact saved predictions with v4. No second inference run, tuning,
model replacement, label edits or index writes occurred. The explicit reference
configuration is unchanged:

```sh
uv run uap evaluate --questions benchmarks/faa_questions_v3.json --limit 5 \
  --glossary aviation-v1 --retrieval narrative-sentences \
  --reranker minilm-v1 --candidate-limit 10 \
  --query-policy follow-flights-v1 --text-view reviewed-spacing-v1 \
  --query-hint aviation-v1
```

The measured wrapper additionally captures actual runtime tokenization and
verifies citations and protected state. Models/revisions/dimension, glossary,
hints, query policy, spacing rules and candidate depth match baseline 011.
Corpus document hashes match the same 575 originals. The intentional differences
are the versioned token-safe representation/input checks: 578 parent vectors,
2,248 sentence vectors, `page-aware-narrative-token-v3` and
`punctuation-token-safe-v2`. Original application defaults remain unchanged.

## Like-for-like label comparisons

| Measure | V3: old index → token-safe | V4: old index → token-safe |
|---|---:|---:|
| Known-source hits @1 | 27 → 27 / 50 | 37 → 37 / 50 |
| Known-source hits @3 | 29 → 29 / 50 | 39 → 39 / 50 |
| Known-source hits @5 | **29 → 29 / 50** | **39 → 39 / 50** |
| Hit rate @5 | 58% → 58% | 78% → 78% |
| MRR @5 | .5600 → .5600 | .7600 → .7600 |
| Mean known-source coverage @5 | 56.00% → 56.00% | 64.50% → 64.50% |
| Candidate-pool known-source hits | 32 → 32 / 50 | 41 → 41 / 50 |
| Search errors | 0 → 0 | 0 → 0 |

The old v3 baseline is [baseline 011](baseline-011-full-575.md); the old v4
comparison is its [label-only rescore](baseline-012-v4-label-rescore.md).

| Group, hits @5 | V3 old → new | V4 old → new |
|---|---:|---:|
| Existing 26 | 8 → 8 / 26 | 18 → 18 / 26 |
| Newer 24 | 21 → 21 / 24 | 21 → 21 / 24 |
| All 50 | 29 → 29 / 50 | 39 → 39 / 50 |

Grouped hit/MRR/coverage metrics and candidate hit counts are unchanged. Final
and candidate filename orderings are identical for all 50 questions. Independent
raw filename/page matching reproduces all overall hits @1/@3/@5 and MRR under
both label versions. Both scores use the same saved predictions; the 58% versus
78% difference still comes solely from the accepted labels.

## Passage-level limitation: Q38

Q38 asks which report about a child believed aboard a UFO-shaped balloon later
recorded that he was found safe at home. Both indexes rank `237UAP00010.pdf`,
page 1, first. The old parent contained the whole narrative. The new retrieved
parent contains the update:

> 2210: CNN reports boy found at home, safe and was never aboard the balloon.

It also refers to the father's earlier belief, but omits the initial source
statement describing the balloon as UFO-shaped. That context remains intact in
the other chunk of the same page, which is not returned because search selects
one winning chunk per document.

Thus the document/page citation is correct and the resolution is present, while
the returned passage lacks all of the question's identifying context. The
current metric still awards a hit. Of 41 matched v4 source/page label checks,
40 retain every evidence quote in the returned passage; Q38 is the one exception.
This is not an exhaustive relevance judgment of all 250 results. No metric,
label or acceptance rule was changed after observing it.

The first MiniLM score changes from 4.6631 to 5.9699 on the shorter input; that
raw-score increase does not establish better context coverage. Q46 retains its
first-ranked two-page source 00115 and both page-1/page-2 labeled evidence.

## Token and source integrity

The pre-run whole-index token audit passes for 578 parents, 2,248 stored sentences,
578 derived parents and 2,249 derived sentences. Its maximum BGE length is 382
tokens and maximum empty-query MiniLM pair length is 383, within the configured
512-token embedding and 384-token passage-pair budgets.

Captured actual inference tokenization for **56 embedding inputs and 522
reranker pairs**. All active token IDs exactly equal untruncated encodings;
maximum observed lengths are 80 embedding tokens and 289 query/passage tokens.
Instrumentation checks each actual batch, including Q2's multiple formulations
and derived spacing embeddings. No overflow or silent truncation occurred.

Verified all **250 returned passages**, plus candidate references, against real
stored chunks/documents, reconstructed source/page spans, and original PDF
assets. In total 756 returned/candidate references resolve to 251 unique chunks;
all 251 unique original-asset routes returned HTTP 200 with matching hashes.
Sentence/derived match offsets reconstruct the returned source text. Collection
URLs and nullable direct document URLs retain their distinct meanings.

All nine database table fingerprints, original/asset file hashes, datasets,
historical result inputs, application/migration/configuration/dependency files
and the executed wrapper match before/after evaluation. No database or source
state changed during this run.

## Timing and remaining work

Median query time was 890 ms, mean 919 ms and p95 1,081 ms, versus historical
404/444/592 ms. These are single sequential in-process runs, excluding HTTP and
initialization, not controlled load tests. The fresh run includes independent
token-ID instrumentation on actual inference inputs; runtime token checks and
sentence-index validation also changed with the upgrade. Do not attribute the
entire difference to chunk sizing or present this as a clean production latency
comparison. Query-path tokenization/completeness checks merit profiling separately.

With v4, the same eleven known-source misses remain:
Q2/Q3/Q5/Q14/Q20/Q22/Q24/Q25/Q36/Q40/Q41. Q5/Q22 have labeled candidates below
five; the other nine lack a labeled candidate. Labels are incomplete and the
other 95 review candidates remain unjudged. These are development known-source
metrics, not answer accuracy, precision or exhaustive recall.

The token-safe change fixes the separately reproduced long-input truncation/
HTTP 422 problem without changing question-level hit outcomes here. It does
not solve remaining relevance failures. Before changing models, prioritize
passage context coverage for split documents, remaining relevance judgments and
a separate latency profile. Keep all settings fixed until a new experiment is
explicitly designed; no follow-up tuning ran in this task.

## Artifacts and reproduction

```sh
uv run python benchmarks/diagnostics/token_budget/evaluate_reference.py
```

Requires the unchanged local token-safe index, original assets, cached models,
v3/v4 datasets and saved baseline 011/012 result artifacts. Re-execution performs
a fresh inference run in a new output directory.

- [V3 run](results/token-safe-575-reference/20261108T191834108334Z/results.json)
- [Same predictions scored with v4](results/token-safe-575-reference/20261108T191834108334Z/v4-label-score.json)
- [Grouped comparisons, token checks, citations and state fingerprints](results/token-safe-575-reference/20261108T191834108334Z/comparison.json)
- [Q38 evidence review](results/token-safe-575-reference/20261108T191834108334Z/evidence-review.json)
- [Wrapper](diagnostics/token_budget/evaluate_reference.py)

The run began at `2026-11-08T19:18:34.108334+00:00`. Generated artifacts remain
local and Git-ignored. The actual evaluator and verification assertions passed;
no application test suite was rerun for this measurement-only task.
