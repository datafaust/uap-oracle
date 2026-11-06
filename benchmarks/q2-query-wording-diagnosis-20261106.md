# Q2 query-side flight wording — 2026-11-06

The reverse test also recovers Q2’s labeled source in this controlled setup without substituting the document’s content. Keep its reviewed spacing corrections and actual “following his flight” wording; change only the query noun aircraft → flights. Retrieval moves from rank 14 to 9, and MiniLM using the same query variant puts the source second. Together with the prior document-side probe, this supports wording sensitivity in both stages. It does not establish a general query-rewriting rule.

## Fixed setup

Control question: `return mentions of aircraft being followed.`

Diagnostic variant: `return mentions of flights being followed.`

Only that one query word changes; passive voice, command framing, punctuation and other words are fixed. Neither query triggers aviation-v1 glossary expansion. The document’s search view retains the previous two reviewed spacing insertions, with the observation sentence:

> PIC observed a bright white light that is
> not moving but is following his flight.

This is the same split-derived text used in the prior control. No flight → aircraft substitution or any new document edit is made. Stored page/chunk text and the active index still contain their original unmodified extraction; spacing-corrected vectors remain in memory only. The observation maps to original PDF page 1 [599,673), chunk [76,150), in `237UAP00003.pdf`. Other documents’ stored narrative/sentence vectors remain fixed.

Corpus: 57 one-page narrative chunks, 57 narrative vectors and 237 stored sentence vectors, with the target’s split-derived narrative and four sentences replacing its original representations only in this experiment. Embedding model/revision and MiniLM reranker/revision match prior tests. Use maximum narrative/sentence cosine per unique document, ten candidates, full parent narratives for MiniLM, five final results. No heavier BGE reranker is used.

## Separate-stage results

| Condition | Embedding query noun | MiniLM query noun | Retrieval rank | Cosine | Rank after MiniLM | Top-five hit? |
|---|---|---:|---:|---:|---:|
| control | aircraft | aircraft | 14 | 0.657730 | not admitted | no |
| embedding_query_only | flights | aircraft | 9 | 0.616556 | 6 | no |
| rerank_query_only | aircraft | flights | 14 | 0.657730 | not admitted | no |
| both | flights | flights | 9 | 0.616556 | 2 | yes |

Using flights in embedding input alone admits the target at ninth, but MiniLM still reading the original aircraft question places it sixth, outside five. Using flights only in MiniLM cannot help the actual path because the target remains excluded at retrieval rank 14. Applying the query variant to both stages finishes second.

Notice that the cosine decreases from 0.657730 to 0.616556 while rank improves: all competitors are rescored for a different query, so rank is relative and absolute similarities across queries are not calibrated relevance probabilities. The observation sentence remains the target’s strongest representation.

## Results with the query variant at both stages

1. `237UAP00001.pdf` — MiniLM raw score -6.836297
2. `237UAP00003.pdf` — MiniLM raw score -8.411903
3. `237UAP00509.pdf` — MiniLM raw score -10.581632
4. `237UAP00634.pdf` — MiniLM raw score -10.644169
5. `237UAP00625.pdf` — MiniLM raw score -10.932604

The existing tracking report 00001 remains the final first result. However, it moves from retrieval rank 1 under the original query to rank 10 under the flights variant, exactly at the pool boundary. Thus replacing the query changes competition substantially; a success for 00003 is not proof that other useful candidates are unaffected. The additional returned documents are not exhaustively relevance-judged.

## Fixed-pool reranker check

Manually append the target to the same original ten candidates, retain identical document text, and change only the reranker query. This is an eleven-report diagnostic using the known label, not a fair retrieval metric.

| Query | Target rank among fixed 11 | MiniLM raw score |
|---|---:|---:|
| original | 7 | -10.649658 |
| flights | 2 | -8.411903 |

The ranking change from seventh to second under a fixed pool independently supports query-wording sensitivity in MiniLM. Scores are raw model outputs, not probabilities.

## Summary of both experiment directions

All rows use the split-text baseline and otherwise fixed models/settings:

| Document’s final noun | Query noun at both stages | Retrieval rank | Final MiniLM rank |
|---|---|---:|---:|
| flight | aircraft | 14 | excluded |
| aircraft (hypothetical substitution) | aircraft | 3 | 2 |
| flight (actual source wording retained) | flights | 9 | 2 |

The previous document-side substitution gives stronger initial ranking, but the query-side variation achieves inclusion and second place without rewriting source content. Both directions show that these models do not reliably bridge this wording difference for this report. The experiments do not isolate literal token overlap from semantic specificity, establish that flight and aircraft are universally interchangeable, or show that this is the only failure cause.

A useful source-preserving direction is to test additional query formulations while retaining the original query, then measure their combined candidate selection and reranking behavior on all 26 unchanged questions. This result alone does not justify silently replacing every aircraft query with flights: the terms differ in scope, and this variant moves another useful report to the candidate cutoff. No query expansion, fusion or production preparation change was implemented.

## Verification and limits

Read AGENTS.md/overview.md, inspected Git status and the current code/prior artifacts. The split control reproduces retrieval rank/cosine, ten candidate IDs and MiniLM scores from the previous document-side experiment (score tolerance 1e-4). The original forced-pool score also reproduces the previous result. All candidates resolve to real unchanged parent chunks; raw returned passages are kept separate from spacing-corrected model inputs. No source content is substituted in this experiment. Model token checks pass, with maximum MiniLM pair length 162 versus its 512-token limit.

Protected before/after fingerprints match for all nine database tables, original PDF assets, application and migration files, benchmark bytes, dependency files, README and decisions. No application code, index, source text, benchmark question or label was changed. Only the diagnostic script/results and this report were written. No database-writing application tests were rerun for this read-only experiment.

This is a Q2 diagnostic, not an all-26 benchmark run or a measured general improvement. The alternate query was selected after examining a known failure and must remain distinguished from the unchanged benchmark question. Labels are incomplete; the already-first tracking report may also support Q2, but that requires separate label review.

## Artifacts

- [Reproducible script](diagnostics/q2/flights_query_probe.py)
- [Complete four-condition results, fixed-pool tests and state checks](results/q2-flights-query-20261106T195801022112Z/results.json)
- [Console output](results/q2-flights-query-20261106T195801022112Z/console.txt)
- [Previous document-side experiment](q2-flight-aircraft-diagnosis-20261106.md)

Run `uv run python benchmarks/diagnostics/q2/flights_query_probe.py` from the repository root. It reads prior diagnostic artifacts named in the script, writes a new timestamped Git-ignored result folder, uses read-only database transactions, and asserts protected state is unchanged.
