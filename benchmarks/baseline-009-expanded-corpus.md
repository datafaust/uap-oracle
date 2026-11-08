# Expanded-corpus reference evaluation — 2026-11-07

The retained best 57-PDF configuration achieved 20/26 known-source hits @5
on the expanded 176-PDF corpus, down from 25/26. No tuning was performed.
Run timestamp: `2026-11-08T02:12:58.305023+00:00` (November 7 locally).

## Controls and execution

```sh
uv run uap evaluate --questions benchmarks/faa_questions.json --limit 5 \
  --glossary aviation-v1 --retrieval narrative-sentences \
  --reranker minilm-v1 --candidate-limit 10 \
  --query-policy follow-flights-v1 --text-view reviewed-spacing-v1 \
  --query-hint aviation-v1 --output-dir benchmarks/results/expanded-176
```

Dataset hash, implementation hashes, embedding identity, reranker identity
(excluding initialization timing), glossary, retrieval mode, query policy,
text view and query hints match the saved reference run. All 57 original
document snapshot entries retain identical hashes, page counts and processing
versions. The corpus now contains 176 documents/chunks and 731 sentence
embeddings. The evaluator confirmed its corpus snapshot unchanged during the run.

## Results

| Measure | Previous: 57 PDFs | Expanded: 176 PDFs |
|---|---:|---:|
| Known-source hits @1 | 17/26 (65.4%) | 11/26 (42.3%) |
| Known-source hits @3 | 23/26 (88.5%) | 16/26 (61.5%) |
| Known-source hits @5 | 25/26 (96.2%) | 20/26 (76.9%) |
| MRR @5 | 0.7673 | 0.5538 |
| Mean known-source coverage @5 | 92.95% | 66.67% |
| Candidate-pool known-source hits | 26/26 | 22/26 |
| Median query latency | 302 ms | 411 ms |
| Search errors | 0 | 0 |

Latency excludes model initialization and is a single-run observation.
Candidate positions reflect the saved union pool convention, not necessarily
a globally comparable similarity rank.

## Misses and changes

| Question | Topic | Previous final rank | Expanded result |
|---|---|---:|---|
| Q2 | Aircraft being followed | 5 | Known source absent from candidate pool |
| Q14 | Unidentified aircraft appearing to fight | 3 | Source in candidate pool at position 9; absent from final five |
| Q20 | Military fighter pilots | 3 | Known source absent from candidate pool |
| Q21 | ATC-positive / TCAS-negative detection | Miss | Source in candidate pool at position 8; absent from final five |
| Q24 | Navy report of a small spherical object | 1 | Known source absent from candidate pool |
| Q25 | Small cylinder close beneath a wing | 2 | Known source absent from candidate pool |

Five former hits became misses; Q21 remains a miss. Six other questions have
lower first-known-source ranks while retaining top-five hits: Q5 (3→5),
Q7 (1→5), Q8 (1→2), Q9 (1→2), Q16 (1→2), and Q26 (1→4).

The four candidate-pool misses show that reranking alone cannot recover all
current labeled-source misses with the retained candidate settings. Q14 and
Q21 also warrant ranking review. These observations do not establish the exact
cause or justify a particular tuning change. Review new competing passages and
their relevance before changing labels or settings.

Labels remain incomplete and tuned development labels; additional returned
sources are unjudged. This is a known-source regression, not a measured answer
accuracy or exhaustive relevance score. No generated answers were produced.

## Integrity and next work

Verified all 130 returned passages against stored chunks, document identities,
PDF page ranges and original asset hashes. No application/default changes,
reindexing or label edits were made during evaluation. No application test suite
was rerun for this benchmark-only operation.

Preserve this expanded-corpus baseline. Next, review misses and newly competing
sources, distinguish candidate retrieval from final ranking failures, and
collect fresh human-reviewed queries before further tuning.

- [Full saved results](results/expanded-176/20261108T021258305023Z/results.json)
- [Generated per-question summary](results/expanded-176/20261108T021258305023Z/summary.md)
- [Previous 57-PDF reference](baseline-008-aviation-hints.md)

Raw results remain local and Git-ignored.
