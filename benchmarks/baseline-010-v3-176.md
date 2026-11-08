# First 50-question reference baseline — 2026-11-08

The frozen reference achieves 42/50 known-source hits @5: the historical group
reproduces 20/26 and the newly accepted group achieves 22/24. Zero search errors.
No retrieval configuration, corpus, source, index or label changes were made.

## Frozen reference

Verified the full corpus snapshot matches the prior expanded-176 reference:
176 PDFs, 177 pages, 176 chunks/parent embeddings and 731 sentence embeddings.
All recorded retrieval implementation hashes and the query embedding identity
match. Used `BAAI/bge-small-en-v1.5`, dimension 384, version
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.

Settings remain explicit optional reference settings, not new defaults:

```sh
uv run uap evaluate --questions benchmarks/faa_questions_v3.json --limit 5 \
  --glossary aviation-v1 --retrieval narrative-sentences \
  --reranker minilm-v1 --candidate-limit 10 \
  --query-policy follow-flights-v1 --text-view reviewed-spacing-v1 \
  --query-hint aviation-v1 --output-dir benchmarks/results/baseline-v3-176
```

Executed through the existing evaluator using the
[reference wrapper](diagnostics/baseline_v3/run_reference.py), which adds freeze,
reproduction, citation-integrity checks and grouped summaries. This is one actual
50-question evaluation via the same API search function; grouped reports were
calculated from the saved results without additional searches. Reranker model,
revision, runtime, provider and settings match the saved reference, excluding
initialization timing. No keyword or union experiment participates.

## Results by group

| Measure | Existing Q1–26 | New Q27–50 | All 50 |
|---|---:|---:|---:|
| Known-source hits @1 | 11/26 (42.3%) | 21/24 (87.5%) | 32/50 (64.0%) |
| Known-source hits @3 | 16/26 (61.5%) | 22/24 (91.7%) | 38/50 (76.0%) |
| Known-source hits @5 | 20/26 (76.9%) | 22/24 (91.7%) | 42/50 (84.0%) |
| MRR @5 | .5538 | .8958 | .7180 |
| Mean known-source coverage @5 | 66.67% | 91.67% | 78.67% |
| Candidate-pool known-source hits | 22/26 | 22/24 | 44/50 |
| Search errors | 0 | 0 | 0 |
| Median query time | 401 ms | 338 ms | 394 ms |

Latency is one sequential in-process run, excluding model initialization and
HTTP. Groups ran in question order; differing passage content and runtime/cache
effects prevent interpreting the group timing difference as a general speed
comparison. No performance tuning or load testing ran.

Every original final top-five chunk list and known-source rank reproduces the
historical 176-PDF benchmark. All 278 original candidate pairs reproduce
identities, cosine scores (tolerance 1e-6) and reranker scores (1e-4).

## Misses

Existing misses remain Q2/Q14/Q20/Q21/Q24/Q25, unchanged. New misses:

| Question | Known source | Observed failure |
|---|---|---|
| Q36: crew later considers UFO likely another identified flight | 237UAP00030.pdf, page 1 | Supporting source absent from candidate pool |
| Q41: white oval object directly ahead of aircraft | 237UAP00510.pdf, page 1 | Supporting source absent from candidate pool |

All other new questions have a known supporting source first except Q37, which
is second. Neither miss was probed, rewritten, relabeled or tuned in this run.
Returned unjudged alternatives have not been assessed here.

## Citation and dataset caveats

Verified all 250 returned passages against their real database chunks,
document/file identities, PDF page ranges, reconstructed page spans, original
asset hashes and local asset-route identities. This was an integrity audit,
not an exhaustive human relevance assessment of every result.

Q46 returns `237UAP00115.pdf` first, spanning pages 1–2. Separately checked that
the returned passage includes all labeled page-1 Toledo/Detroit evidence and
page-2 attachment filenames. This satisfies the document/page-text conjunction
for this run; it says nothing about the contents of unavailable videos.

Q28 returns both 00079 and 00080 as labeled sources. They are repeated report
text from the same event grouping; the event is not independent corroboration
and the source-coverage metric still operates on filename/page labels.

The new 24 are user-accepted, source-derived development proposals. They were
not selected using their retrieval scores, but several documents appeared in
earlier investigations and questions contain distinctive source-grounded
details. They are not an independently authored holdout or a representative
random sample of future user questions. All labels remain incomplete. The
91.7% new-group result and 84.0% combined result are known-source hit rates,
not answer accuracy, exhaustive recall or evidence of a model improvement.

Dataset metadata is preserved as its pre-run creation snapshot; actual
evaluation status and dataset hash are recorded in these run artifacts.

## Integrity and handoff

The evaluator's before/after corpus snapshots match. Nine protected database
table fingerprints and original/assets/application/migration/dependency/active
historical-label hashes match before/after; the v3 dataset hash is unchanged.
No production/default/source/index/label changes or application test suite.
Actual evaluation, freeze/reproduction/citation assertions and whitespace checks
passed. No additional model/retrieval experiments ran.

Steps 1–2 are complete. Preserve this first v3 baseline. Subsequent work should
review new misses and unjudged alternatives before modifying labels or settings;
any revised labels should produce a separately versioned evaluation. Corpus
expansion can then be measured against this fixed 50-question reference.

- [Frozen v3 dataset](faa_questions_v3.json)
- [Full saved evaluation](results/baseline-v3-176/20261108T172814408623Z/results.json)
- [All 50 per-question results](results/baseline-v3-176/20261108T172814408623Z/summary.md)
- [Grouped metrics and integrity checks](results/baseline-v3-176/20261108T172814408623Z/grouped-results.json)
- [Compact grouped summary](results/baseline-v3-176/20261108T172814408623Z/grouped-summary.md)

Run `uv run python benchmarks/diagnostics/baseline_v3/run_reference.py` to
reproduce the workflow. Raw artifacts are timestamped and Git-ignored. This
first run began at `2026-11-08T17:28:14.408623+00:00`.
