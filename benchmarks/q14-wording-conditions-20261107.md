# Q14 fixed-pool wording tests — 2026-11-07

Query terminology and abbreviation expansion each recover Q14's supporting
report within five candidates. Neither passes the separate synthetic
contradiction screen. Formatting changes have no effect. No production change
or all-question evaluation is justified by these focused results alone.

## Experiment

Held the same ten candidates in the same original retrieval order, with the
pinned MiniLM model/revision and runtime from the verified
[control](q14-expanded-control-20261107.md). Reranked all ten for five conditions:

1. Unchanged original question and full parent chunks.
2. Append ` Related wording: aircraft dogfighting.` to the MiniLM query only.
3. Expand case-insensitive whole-word `ACFT` to `aircraft` in all passages only.
4. Lowercase all passages only.
5. Collapse whitespace in all passages only.

Passage transformations apply uniformly to the pool. ACFT expansion changes
three candidates, including the supporting report. Original question:
“Are there reports of unidentified aircraft appearing to fight one another?”
All results here are fixed-pool reranker diagnostics, not new retrieval runs.

## Actual source results

Supporting source: `237UAP00604.pdf`, PDF page 1,
chunk `5043c13c8873d609d522b90f`.

| Condition | Source rank | Raw MiniLM score | Margin over fifth other candidate |
|---|---:|---:|---:|
| Control | 7 | -3.511518 | -0.929471 |
| Append query hint | **3** | 0.066749 | +2.780186 |
| Expand ACFT | **4** | 0.798580 | +2.522595 |
| Lowercase passages | 7 | -3.511518 | -0.929471 |
| Collapse whitespace | 7 | -3.511518 | -0.929471 |

The margin compares the source with the fifth-highest score among the other
nine candidates: positive means it enters the top five. Scores are raw logits,
not relevance probabilities, and scores across different query strings are not
calibrated to a common scale.

The control reproduces all ten saved scores and ordering within 1e-4. A
supplementary tokenizer comparison confirms lowercasing and whitespace changes
leave token IDs identical for all ten real-source pairs; their unchanged scores
are expected. ACFT expansion changes token IDs for three candidates.

## Separate synthetic challenges

Replaced only the supporting passage in the same ten-candidate pool for each
challenge, then applied each condition uniformly. These replacements are
synthetic, not source evidence, additional labels or benchmark hits. Tested
seven challenges: template negation, template circling, template circling
without fighting, a positive fight paraphrase, and standalone positive,
negated and circling statements. The nine real competing reports remain fixed
before the condition's uniform transformation.

Ranks below refer to the synthetic replacement, not the actual report.

| Challenge | Control | Query hint | Expand ACFT |
|---|---:|---:|---:|
| Template: ACFT NOT DOGFIGHTING | 7 | **4** | **4** |
| Template: ACFT FLYING IN CIRCLES | 9 | 9 | 6 |
| Template: ACFT CIRCLING WITHOUT FIGHTING | **1** | **5** | **1** |
| Template: ACFT APPEARING TO FIGHT ONE ANOTHER | 1 | 1 | 1 |
| Two unidentified aircraft appeared to be dogfighting. | 1 | 1 | 1 |
| Two unidentified aircraft were not dogfighting. | **1** | **1** | **1** |
| Two unidentified aircraft were circling. | **5** | **3** | **5** |

Lowercase and whitespace conditions reproduce the control ranks/scores.
Both promising conditions put the explicitly negated template in the top five.
ACFT expansion scores the negated template 1.000232, above the actual positive
source's 0.798580. Even the control ranks the standalone negated statement first
against these nine competing reports, although it scores the positive standalone
statement higher. This shows why positive-source recovery alone is insufficient.

The focused screen required actual-source recovery within five and no top-five
promotion of any unsupported synthetic case. No condition passed. This is a
bounded screen, not a universal threshold or holdout relevance evaluation.
No combinations or all-26-question benchmark were run because neither
individual improvement passed it.

## Integrity and interpretation

Executed 40 ten-candidate scoring calls (400 pairs). All actual runtime
non-padding token IDs match independent untruncated encodings, with zero
overflow. Maximum pair length: 228, below 512. Before/after fingerprints match
for all nine database tables, original PDFs and stored assets, application and
migration files, dependencies and benchmark labels. No application test suite
was rerun; experiment assertions passed. No index, source text, query defaults,
model, application code or labels changed.

Terminology and ACFT abbreviation contribute to this known source's ranking;
capitalization and line breaks do not explain it. The apparent fixes also
promote explicit contrary evidence, so these tests do not establish safe
semantic matching. Keep the changes diagnostic, retain Q14 as a failure, and
continue reviewing the other misses before selecting a broader retrieval or
model experiment. Any later candidate should retain these contradiction cases
alongside human-reviewed realistic questions.

- [Reproducible script](diagnostics/q14/wording_conditions.py)
- [All exact inputs, rankings, scores and integrity fingerprints](results/q14-wording-conditions/20261108T023946960948Z/results.json)
- [Verified control](q14-expanded-control-20261107.md)

Run `uv run python benchmarks/diagnostics/q14/wording_conditions.py`. Requires
the saved verified control artifact; writes a timestamped Git-ignored output.
The run is November 8 UTC / November 7 locally.
