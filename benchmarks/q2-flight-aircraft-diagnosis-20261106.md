# Q2 flight → aircraft diagnostic — 2026-11-06

The single-word substitution supports the user’s hypothesis: in the split-text view, changing only “following his flight” to “following his aircraft” moves Q2’s supporting report from retrieval rank 14 to 3. If MiniLM also reads that hypothetical wording, the report finishes second. Index-only and reranker-only ablations show that word choice affects both stages. This is a counterfactual diagnostic, not an approved source correction or a production retrieval improvement.

## Exact control and scope

Question remains exactly `return mentions of aircraft being followed.` No glossary rule matches it. Keep narrative-plus-sentence retrieval, maximum score per document, top-ten candidate pool and MiniLM reranking with five returned documents. Existing BGE-small embedding model/revision, MiniLM model/revision, corpus, source labels, sentence splitter and all unrelated text are fixed. No heavier BGE reranker was loaded.

Use the prior “both spacing corrections” view as the control, reproducing rank 14 and cosine 0.657730. Its observation sentence is:

> PIC observed a bright white light that is
> not moving but is following his flight.

The experimental sentence differs only in its last noun:

> PIC observed a bright white light that is
> not moving but is following his aircraft.

Only that occurrence of “flight” is replaced in an in-memory copy of `237UAP00003.pdf`’s narrative. Other occurrences/documents are not rewritten; the original question’s passive voice and source sentence’s active voice are unchanged. Narrative and sentence vectors for the target are rebuilt in memory. The number of target sentences stays four.

Unlike spacing insertion, flight → aircraft is a semantic substitution. The actual source does not contain this experimental sentence. The source word “flight” anchors to page 1 characters [666,672), chunk [143,149); the whole observation anchors to page 1 [599,673). These are provenance anchors to original text, not claims that the altered wording is verbatim evidence. Original PDF, extracted page text, stored narrative/sentence rows and all returned citation passages remain unchanged. Derived model inputs are saved separately and explicitly marked hypothetical.

## Results for the labeled report

“flight” and “aircraft” below refer to the split-derived views, with all other wording held fixed.

| Condition | Index input | MiniLM input | Retrieval rank | Cosine | MiniLM rank in actual pool | In returned five? |
|---|---|---|---:|---:|---:|---|
| control | flight | flight | 14 | 0.657730 | not admitted | no |
| index_only | aircraft | flight | 3 | 0.701992 | 7 | no |
| rerank_only | flight | aircraft | 14 | 0.657730 | not admitted | no |
| both | aircraft | aircraft | 3 | 0.701992 | 2 | yes |

With both stages changed, the target’s MiniLM raw score is -7.449608. MiniLM still places `237UAP00001.pdf`, whose narrative says the UFO is apparently tracking the aircraft, first. Final experimental five:

1. `237UAP00001.pdf` — -1.728664
2. `237UAP00003.pdf` — -7.449608
3. `237UAP00007.pdf` — -8.724869
4. `237UAP00520.pdf` — -10.229548
5. `237UAP00512.pdf` — -10.355452

All scores in that list are raw reranker outputs, not probabilities. Cosine and reranker scores are different quantities.

## Separating the mechanisms

**Retrieval:** the observation sentence remains the strongest representation. Its cosine increases from 0.657730 to 0.701992. The full narrative changes more modestly, from 0.631090 to 0.639507. Other target sentences and every other document’s representation remain unchanged. The top-ten pool admits the target at third and drops the previous tenth document; no source is manually inserted in these actual retrieval-path conditions.

**Reranking:** changing the index alone admits the target, but MiniLM reading “flight” ranks it seventh, still outside five. Changing only MiniLM’s input cannot help the actual path because the target is still excluded at retrieval rank 14. Both changes together finish second.

A separate fixed-pool test holds the original ten candidates constant and manually adds the target as an eleventh solely for diagnosis:

| Hypothetical target wording | MiniLM rank among fixed 11 | Raw score |
|---|---:|---:|
| split_flight | 7 | -10.649658 |
| split_aircraft | 2 | -7.449608 |

This shows the reranker’s response is not solely an effect of the newly selected candidate pool. Manual inclusion uses the known label and is not counted as successful retrieval.

## Verification and interpretation

Read AGENTS.md and overview.md, inspected Git status and current sentence/reranker code before testing. The split control reproduces the previous saved pool and final top-five list; MiniLM scores reproduce within 1e-4. Exact cosine is computed independently over unchanged stored competitor vectors. All input pairs fit the model limit; maximum MiniLM pair length is 162 tokens versus 512. Fresh target vectors are generated with the same indexed embedding model/revision. Source spans and hypothetical anchors are checked against current parent chunk/page text.

Before/after fingerprints match for all nine database tables, original assets, application/migration files, benchmark bytes, README/decisions and dependency files. No application code, default, source text, active index or label was changed. Only the diagnostic script, ignored results and this report were added. Application tests were not rerun for this diagnostic-only task.

The result demonstrates that this local wording difference is a contributing factor for Q2 in both embedding retrieval and MiniLM ordering. It does not distinguish literal word overlap from a change in semantic specificity, prove that noun mismatch is the only cause, or justify a global flight → aircraft rule. A flight can denote a journey or formation rather than an individual vehicle. This is a one-question, target-only counterfactual—not a whole-benchmark gain or independent generalization result.

The next source-preserving hypothesis test would vary the query toward the source’s flight wording while leaving the original document content unchanged. No query-side probe was run here, consistent with starting with the aircraft replacement. No production rewriting is recommended from this test alone.

## Artifacts

- [Reproducible script](diagnostics/q2/flight_aircraft_probe.py)
- [Complete four-condition results, representation scores, forced-pool test and state audit](results/q2-flight-aircraft-20261106T194738871303Z/results.json)
- [Console output](results/q2-flight-aircraft-20261106T194738871303Z/console.txt)

Run `uv run python benchmarks/diagnostics/q2/flight_aircraft_probe.py` from the repository root. It reads the saved spacing-control artifact named in the script, writes a new timestamped Git-ignored results folder, uses read-only database transactions, and verifies protected state remains unchanged.
