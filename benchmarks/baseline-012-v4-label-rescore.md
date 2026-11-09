# V4 label-only rescore on saved 575-PDF rankings — 2026-11-08

The unchanged rankings from [baseline 011](baseline-011-full-575.md) score
**39/50 known-source hits @5 (78%)** with the ten accepted v4 labels, versus
**29/50 (58%)** with v3. All ten added sources were already first-ranked results.
No retrieval, model inference, database access or index changes were performed.
This measures newly recognized supporting sources, not improved model behavior.

## Inputs and preservation

- Source results: `expanded-575-v3/20261108T181732492920Z/results.json`, SHA-256
  `b44e571530fbbeb472683d744e0423cd40f43e0e7f9658b5cc30359e08a6823a`.
- Revised labels: [faa_questions_v4.json](faa_questions_v4.json), retaining all
  50 questions and prior sources and appending exactly ten user-accepted labels.
- Source run: 575 documents, 576 pages/chunks/parent vectors and 2,246 sentence
  vectors, before the token-safe upgrade, using baseline 011's optional settings.

Recomputed only label-dependent ranks and metrics using the existing evaluator's
filename/PDF-page rules. Every added source matches its saved passage, page range,
PDF hash reference and accepted quotations. Prior original-PDF checks are in the
[review decisions](../docs/reviews/faa-label-decisions-20261108.md).
All passages, orderings, candidate pools/scores, query preparations, settings,
corpus snapshots, timing and original implementation metadata are preserved.
Prediction fingerprints match and both input files remain byte-identical.
Timing/implementation fields describe historical inference; dataset status
fields describe the label file's creation-time state.

## Results from the same saved predictions

| Measure | Existing 26: v3 → v4 | Newer 24: v3 → v4 | All 50: v3 → v4 |
|---|---:|---:|---:|
| Known-source hits @1 | 7 → 17 | 20 → 20 | 27 → 37 |
| Known-source hits @3 | 8 → 18 | 21 → 21 | 29 → 39 |
| Known-source hits @5 | 8 → 18 | 21 → 21 | **29 → 39** |
| Hit rate @5 | 30.77% → 69.23% | 87.50% → 87.50% | **58% → 78%** |
| MRR @5 | .2885 → .6731 | .8542 → .8542 | .5600 → .7600 |
| Mean known-source coverage @5 | 26.92% → 43.27% | 87.50% → 87.50% | 56.00% → 64.50% |
| Candidate-pool known-source hits | 11 → 20 | 21 → 21 | 32 → 41 |
| Saved search errors | 0 → 0 | 0 → 0 | 0 → 0 |

Questions newly credited: **Q6/Q7/Q8/Q9/Q11/Q15/Q16/Q21/Q23/Q26**, all at rank 1.
No existing hit is lost. The newer group's labels and metrics are unchanged.
Independent raw filename/page tallies reproduce all grouped hits and MRR without
using the evaluator metric helpers. Known-source coverage includes all labeled
filename/page pairs in its denominator; multiple accepted alternatives need not
all appear together in five results. These are not exhaustive recall, passage
precision or answer-accuracy measurements.

## Interpretation of the original 42→29 decline

Nine newly credited questions had been hits on 176 documents and lost their
old-source credit after expansion. Q21 was already a miss on 176 documents;
its accepted alternative adds credit beyond those nine. Four original lost-hit
questions remain misses under reviewed labels: Q3/Q5/Q22/Q40.

Do not present 42→39 as an unchanged-label corpus comparison: 42/50 used v3
on 176 documents, whereas 39/50 uses v4 on saved 575-document predictions.
Label incompleteness explained substantial lost credit, but this does not
establish that all remaining misses are model failures or that all returned
passages are relevant. These observed-miss additions are development judgments,
not holdout gains. The current token-safe index is not measured by this rescore.

## Remaining misses

Eleven questions lack a labeled top-five result:
**Q2/Q3/Q5/Q14/Q20/Q22/Q24/Q25/Q36/Q40/Q41**.

- Nine lack a labeled candidate: Q2/Q3/Q14/Q20/Q24/Q25/Q36/Q40/Q41.
- Two have a labeled candidate below five: Q5/Q22.

These categories do not judge unlisted passages. The other 95 review candidates
remain unjudged. Retain Q9's formation/motion ambiguity, tentative breakup/
Starlink statements and possible parallel-report relationships for Q6/Q15/Q21/
Q23. Separate PDFs are valid retrieval sources, not automatically independent
sightings or corroboration.

## Reproduction and artifacts

```sh
uv run python benchmarks/diagnostics/labels/rescore.py \
  --results benchmarks/results/expanded-575-v3/20261108T181732492920Z/results.json \
  --questions benchmarks/faa_questions_v4.json \
  --output-dir benchmarks/results/expanded-575-v4-label-rescore
```

- [Rescored results and provenance](results/expanded-575-v4-label-rescore/20261108T191316319418Z/results.json)
- [Grouped comparison, changed labels and remaining misses](results/expanded-575-v4-label-rescore/20261108T191316319418Z/comparison.json)
- [Per-question summary](results/expanded-575-v4-label-rescore/20261108T191316319418Z/summary.md)
- [Offline rescore script](diagnostics/labels/rescore.py)

Rescore timestamp: `2026-11-08T19:13:16.319418+00:00`. Generated artifacts are
local and Git-ignored. Preservation assertions, original-metric reproduction,
evidence checks and independent tallies passed. No application tests were rerun
for this read-only arithmetic operation.

Step 1 is complete. Step 2's fixed-settings run on the token-safe index, scored
against both label versions, has not been executed here.
