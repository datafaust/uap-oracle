# Frozen v3 reference on 575 PDFs — 2026-11-08

The unchanged reference produces 29/50 known-source hits @5 on all 575 supplied
PDFs, versus 42/50 on 176 PDFs. Existing Q1–26 drops 20→8 hits; new Q27–50 drops
22→21. Zero search errors. This is a labeled-filename regression, not a measured
drop in answer accuracy: newly imported, unjudged passages sometimes directly
support questions whose original labels are absent.

## Frozen controls

Used the exact same v3 dataset bytes, implementation hashes, dedicated embedding
model/revision/dimension, MiniLM identity and optional settings as
[the 176-PDF baseline](baseline-010-v3-176.md):

```sh
uv run uap evaluate --questions benchmarks/faa_questions_v3.json --limit 5 \
  --glossary aviation-v1 --retrieval narrative-sentences \
  --reranker minilm-v1 --candidate-limit 10 \
  --query-policy follow-flights-v1 --text-view reviewed-spacing-v1 \
  --query-hint aviation-v1 --output-dir benchmarks/results/expanded-575-v3
```

Executed the existing evaluator once through the
[expanded-corpus wrapper](diagnostics/full_corpus/evaluate_expanded.py).
Grouped metrics derive from this saved run, not additional searches. All 176
original document snapshots retain their hashes/page counts/processing versions;
scoped row fingerprints also verify their pages/chunks/vectors/assets unchanged.
Only the indexed corpus grew: 575 documents, 576 pages/chunks, 576 parent vectors
and 2,246 sentence vectors. The evaluator's corpus snapshot is unchanged during
the benchmark. No source text, labels, model/default settings or application
implementation changed.

## Results

| Measure | Existing 26: 176 PDFs → 575 | New 24: 176 PDFs → 575 | All 50: 176 PDFs → 575 |
|---|---:|---:|---:|
| Known-source hits @1 | 11 → 7 | 21 → 20 | 32 → 27 |
| Known-source hits @3 | 16 → 8 | 22 → 21 | 38 → 29 |
| Known-source hits @5 | 20 → 8 | 22 → 21 | **42 → 29** |
| Hit rate @5 | 76.9% → 30.8% | 91.7% → 87.5% | **84.0% → 58.0%** |
| MRR @5 | .5538 → .2885 | .8958 → .8542 | .7180 → .5600 |
| Mean known-source coverage @5 | 66.67% → 26.92% | 91.67% → 87.50% | 78.67% → 56.00% |
| Candidate-pool known-source hits | 22 → 11 | 22 → 21 | 44 → 32 |
| Search errors | 0 → 0 | 0 → 0 | 0 → 0 |

All 13 changes in question-level hit status are losses under unchanged labels:
Q3/Q5/Q6/Q7/Q8/Q9/Q11/Q15/Q16/Q22/Q23/Q26 and Q40. No original missed question
becomes a labeled hit. Q40 (white and orange pulsating lights) is the only new
question losing a hit; Q36/Q41 remain misses. The original six remain misses.

Of the 21 final misses, 18 have no known supporting source in the candidate
pool. Q5/Q22/Q26 reach candidates but miss five after ranking. Q14/Q21, previously
ranking-stage misses, now also lack their labeled sources in the pool. These
classifications concern existing filename/page labels only.

## What the score does and does not show

Read top passages for selected misses without assigning labels or rescoring:

| Question | New first-ranked source | Observed source wording/content |
|---|---|---|
| Q6, basketball-sized objects | 237UAP00258.pdf | Two black basketball-sized balloons with wires |
| Q7, multiple aircraft reporting same sighting | 237UAP00075.pdf | Multiple aircraft reporting the same phenomenon |
| Q8, three white lights | 237UAP00264.pdf | Three white lights traveling westbound |
| Q9, triangular light arrangement | 237UAP00482.pdf | Lights moving in a triangular pattern |
| Q11, fast-moving lights | 237UAP00618.pdf | Rapidly moving dim and bright lights |
| Q15, orbiting lights at different altitudes | 237UAP00353.pdf | Multiple lights orbiting at varying altitudes |
| Q16, circling lights | 237UAP00129.pdf | Two to three white lights circling |
| Q21, ATC-positive/TCAS-negative | 237UAP00356.pdf | UAP not observed on TCAS; observed on ATC facility radar |
| Q23, bright/smoking breakup | 237UAP00363.pdf | Very bright device with smoke, appearing to break up or disappear |
| Q26, possible Starlink connection | 237UAP00357.pdf | Lights may correlate to Starlink satellites |

These are assistant-reviewed candidates for human relevance assessment, not new
labels or extra credited hits. Some may describe the same incident as another
archival report; event identity was not established here. Q21 illustrates why
absence of one historical supporting filename does not imply absence of evidence.

Other leaders are still partial matches: Q3's first passage describes stationary
lights without the full fast/stationary/fast sequence, Q20's first report mentions
a military range rather than a fighter-pilot reporter, Q25's first describes a
nearby cylinder without the required close wing passage, and Q40's first says
pulsating without both requested colors. The run therefore cannot be explained
solely as either label incompleteness or poor ranking.

Before further retrieval tuning, pool and human-review alternative sources,
version the revised labels separately, and retain these unchanged-label results.
Do not call an assistant's favorable passage reading a corrected benchmark score.

## Integrity, source caveats and timing

All 250 returned passages resolve to real chunks/documents/PDF page ranges and
original local assets with matching hashes; page-span reconstruction and asset
route identities verify. Full ingestion independently audited every document's
pages/parent/sentence spans and hashes. Q46 still returns 00115 first covering
pages 1–2; its source references retain both-page coverage. Q28 retains the two
distinct PDF assets containing repeated report text, not independent witnesses.

Overall median query time changed 394→404 ms, mean 412→444 ms and p95 530→592 ms.
These are single sequential in-process runs excluding initialization/HTTP, not a
load test or a controlled performance comparison. Group medians on 575 PDFs are
435 ms existing / 378 ms new. Runtime order, caching and passage lengths vary.

During a separate batch smoke test, the long 00153 first parent and one sentence
were found to exceed the embedding tokenizer budget; a targeted MiniLM search
returns HTTP 422 for an oversized pair. None of the actual 50 benchmark queries
errored. Do not attribute this measured hit-rate decline to that token guard.
See the [ingestion report](../docs/full-corpus-ingestion-20261108.md) for exact
token counts and the required future representation fix.

The benchmark's protected database/file fingerprints and v3 dataset bytes are
unchanged before/after evaluation; import-time data additions are intentional.
No application test suite or additional retrieval/model experiment ran.

## Artifacts and next work

Preserve this full-corpus baseline. The next engineering issue is token-aware
parent/sentence sizing with explicit no-truncation checks; that needs a separate
versioned change and evaluation. The next evaluation issue is human review of
unjudged alternatives, especially the broad historical questions. Questions are
source-derived development data and labels remain incomplete; no holdout,
exhaustive relevance or answer-accuracy claim is supported.

- [Full run](results/expanded-575-v3/20261108T181732492920Z/results.json)
- [All-question summary](results/expanded-575-v3/20261108T181732492920Z/summary.md)
- [Grouped comparison and integrity checks](results/expanded-575-v3/20261108T181732492920Z/comparison.json)
- [Inventory/import/repeat report](../docs/full-corpus-ingestion-20261108.md)

Run began at `2026-11-08T18:17:32.492920+00:00`. To reproduce the wrapper, run
`uv run python benchmarks/diagnostics/full_corpus/evaluate_expanded.py
--inventory-dir benchmarks/results/full-corpus-575/20261108T181156300944Z` as one
command. It requires the saved local inventory/audit/reference artifacts.
