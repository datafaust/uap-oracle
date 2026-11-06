# Q21 controlled reranker diagnosis — 2026-11-06

Q21 shows both query/context sensitivity and an inability to reliably associate the correct sensor with negation in the tested MiniLM reranker. Explicit ATC/TCAS wording promotes the supporting report, but a minimally sensor-swapped query still promotes that same report even though it contradicts the query. Query vocabulary repair alone would therefore be an incomplete fix.

## Scope and verified control

Read AGENTS.md and overview.md, inspected the dirty Git status, current reranker implementation, glossary and previous benchmark. Only this report, a diagnostic script, and Git-ignored diagnostic results/rendered pages were written. Application code, configuration, migrations, active indexes, source texts/PDFs, benchmark questions and labels are unchanged. Fingerprints match before/after for all nine database tables, application Python/migration files, pyproject.toml, uv.lock, benchmark bytes and all original assets.

Model: `Xenova/ms-marco-MiniLM-L-6-v2`, revision `a09144355adeed5f58c8ed011d209bf8ee5a1fec`, FastEmbed 0.9.1, CPUExecutionProvider, two threads. This is the existing `minilm-v1` profile; no new model or tuning was introduced. Q21 still enters the active narrative-plus-sentence pool at rank 7 and finishes at rank 9 after reranking. The original-question/full-narrative scores in the three-report experiment reproduce the ten-candidate API scores. Independently scored and batched scores match exactly, ruling out candidate ordering or batch composition as an explanation in these probes. The longest query/passage pair is 174 tokens, below 512.

## Fixed comparison set

| Role | Report | What the source actually says |
|---|---|---|
| Q21 support | 237UAP00611.pdf | UAP not observed on TCAS; observed on ATC facility radar |
| Opposite-pattern counterpart | 237UAP00632.pdf | TCAS RA received; no primary or secondary ATC radar returns |
| Previous top distractor | 237UAP00606.pdf | UAP not observed on ATC radar; no aircraft involved |

The counterpart documents TCAS alerts, not verified detection or identification of a UAP. Thus the literal “UAP observed on TCAS” reverse query is a contradiction probe for 00611, not a new authoritative relevance label asserting that 00632 proves UAP detection. All statements remain assertions in reports. No benchmark labels were added.

For each query, score both unchanged full narratives and manually selected verbatim evidence spans. The original text is never rewritten. These are diagnostic, evidence-selected spans, not a general extraction rule or an all-corpus retrieval improvement. All three freshly extracted PDF pages match stored text, and all offsets match original page substrings. The source page for 00632 was newly rendered and visually checked; the 00611 evidence was also rendered and had already been visually verified during prior diagnosis.

| Report | Chunk offsets | PDF page-1 text offsets | Verbatim evidence |
|---|---|---|---|
| 237UAP00611.pdf | [383,457) | [605,679) | UAP NOT OBSERVED ON TCAS. HOWEVER, UAP WAS OBSERVED ON ATC FACILITY RADAR. |
| 237UAP00632.pdf | [348,512) | [577,741) | UNITED 1687 ALSO REPORTED RECEIVING TCAS RA IN THAT AREA BUT DID NOT ACQUIRE TRAFFIC VISUALLY. NO PRIMARY OR SECONDARY RADAR RETURNS DEPICTED ON ATC FACILITY RADAR. |
| 237UAP00606.pdf | [163,193) | [399,429) | UAP NOT OBSERVED ON ATC RADAR. |

## Query probes

The original benchmark question is the control. Other strings are explicitly diagnostic inputs and do not replace benchmark questions. No first-stage search is rerun for probe questions, so differences measure cross-encoder scoring of the same three reports. The existing reranker receives original query strings without glossary suffixes; that input policy is held fixed.

- `original_forward`: Are there reports where air traffic control radar detected a UAP, but the aircraft’s collision-avoidance system did not?
- `explicit_forward`: UAP observed on ATC radar but not on TCAS.
- `natural_reverse`: Are there reports where aircraft received collision-avoidance alerts, but air traffic control radar did not detect the reported traffic?
- `explicit_reverse`: TCAS RA received but no returns on ATC radar.
- `sensor_swapped_reverse`: UAP observed on TCAS but not on ATC radar.

## Actual scores

All values are raw reranker scores, not probabilities. Compare reports within each condition; absolute scores across different queries are not calibrated. “Winner” and “rank” below refer only to the fixed three-report set, not the corpus or a top-five benchmark.

| Query | Representation | 00611: Q21 source | 00632: alert/no-radar counterpart | 00606: no-radar distractor | Winner |
|---|---|---:|---:|---:|---|
| original_forward | full_narratives | -0.494 | 0.968 | 2.104 | 237UAP00606.pdf |
| original_forward | evidence_spans | 4.081 | -0.354 | 4.288 | 237UAP00606.pdf |
| explicit_forward | full_narratives | 8.184 | 5.969 | 6.821 | 237UAP00611.pdf |
| explicit_forward | evidence_spans | 9.525 | 4.517 | 7.638 | 237UAP00611.pdf |
| natural_reverse | full_narratives | -6.336 | -2.633 | -3.787 | 237UAP00632.pdf |
| natural_reverse | evidence_spans | -4.321 | 0.422 | -2.974 | 237UAP00632.pdf |
| explicit_reverse | full_narratives | -1.198 | 6.258 | -2.710 | 237UAP00632.pdf |
| explicit_reverse | evidence_spans | 0.587 | 8.358 | -2.017 | 237UAP00632.pdf |
| sensor_swapped_reverse | full_narratives | 8.221 | 5.952 | 7.007 | 237UAP00611.pdf |
| sensor_swapped_reverse | evidence_spans | 9.512 | 4.557 | 7.794 | 237UAP00611.pdf |

## Findings

1. **Original wording + full narratives reproduces the failure.** Q21 support scores -0.494, behind the opposite-pattern report (0.968) and the no-radar distractor (2.104).

2. **Shorter source context helps but does not fully correct the ordering.** With the unchanged original question, the correct evidence pair scores 4.081 and beats the alert/no-radar counterpart (-0.354), but the no-radar distractor still scores 4.288 and wins. This supports representation/context sensitivity; it does not isolate particular distracting tokens or justify evidence-only production indexing.

3. **Explicit source terminology helps in the forward direction.** “UAP observed on ATC radar but not on TCAS.” ranks 00611 first with both full narratives (8.184) and evidence spans (9.525). The three-report test does not establish that a query rewrite would fix the full benchmark.

4. **The minimal sensor swap exposes a relationship failure.** Changing only the sensor names to “UAP observed on TCAS but not on ATC radar.” still ranks 00611 first, with almost unchanged scores: 8.221 for its full narrative and 9.512 for its evidence pair. That source explicitly says the reverse. The ranking remains 00611, 00606, 00632 in both forward and sensor-swapped conditions. This is stronger evidence than the original miss alone that the model fails to distinguish which sensor is negated in this construction, even without surrounding narrative. It does not prove that the model ignores all negation.

5. **Reverse questions phrased as alerts do switch correctly.** Both the natural-language “collision-avoidance alerts without radar detection” query and the explicit “TCAS RA received but no returns on ATC radar” query rank 00632 first for both source representations. These rephrase the task with alert terminology and therefore do not isolate polarity alone. They show that the model can prefer the counterpart under some wording, rather than being permanently biased toward one document.

## Recommended next action

Use these contrastive probes as a screening test for an alternative reranker, with special attention to the contradictory sensor-swapped query. Then evaluate any promising candidate on all 26 unchanged questions using the same candidate pool, original query input and parent narratives before changing defaults. The existing simple model has an observed limitation that query acronym rewriting alone does not resolve. A different model is an experiment, not a guaranteed fix.

No production change or model comparison was made here. No all-benchmark gain is claimed: five query probes × two source representations × three fixed reports produce 30 controlled scores. Query variants and evidence selection were developed from a known failure and are not an independent holdout. The test does not measure corpus recall, candidate-depth tradeoffs or generalization.

## Artifacts

- [Reproducible script](diagnostics/q21/contrastive_reranker.py)
- [Complete scores, sources, offsets, API control and state checks](results/q21-contrastive-20261106T190421082272Z/results.json)
- [Compact results](results/q21-contrastive-20261106T190421082272Z/console.json)
- [Rendered Q21 source](results/q21-contrastive-20261106T190421082272Z/237UAP00611-page.png)
- [Visually checked counterpart source](results/q21-contrastive-20261106T190421082272Z/237UAP00632-page.png)

Run `uv run python benchmarks/diagnostics/q21/contrastive_reranker.py` from the repository root. Each run creates a new timestamped, Git-ignored results directory. Direct database reads and the API control are read-only. No database-writing application tests were run for this diagnostic-only task.
