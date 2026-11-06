# Q2 spacing with sentence indexing and MiniLM — 2026-11-06

Reviewed spacing insertions improve Q2’s labeled source from retrieval rank 45 to 14 in the current narrative-plus-sentence setup, but it still misses the top-ten reranker pool. No whole-benchmark known-source metric improves. A separate forced-inclusion diagnostic also shows that MiniLM would not place the corrected report in the top five of that fixed comparison. No production change is justified as a Q2 retrieval fix by this experiment alone.

## Scope and controls

Read AGENTS.md and overview.md; inspected Git status, the historical spacing experiment, current sentence indexing and MiniLM code. Only diagnostic scripts/results and this report were written. No active index, application code, page text, original PDF, benchmark question or label was changed. Before/after and final fingerprints match for all nine database tables, application/migration files, README/decisions, dependency files and benchmark bytes; all original PDF hashes match.

Fixed corpus: 57 one-page narrative chunks and 237 sentence vectors. Embedding model/revision is unchanged: BAAI/bge-small-en-v1.5, dimension 384, `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`. MiniLM profile `minilm-v1`, pinned revision `a09144355adeed5f58c8ed011d209bf8ee5a1fec`, CPU/two threads. Aviation-v1 first-stage preparation and original-question reranker input remain fixed. No heavier BGE reranker is used. Five unique final documents, pool of ten, all 26 unchanged draft-v2 questions and labels.

The control independently computes exact cosine over stored narrative/sentence vectors and uses the actual MiniLM scoring function. All 26 top-ten candidate lists, final top-five lists and MiniLM scores reproduce the previous saved best-combination baseline (raw reranker-score tolerance 1e-4).

## What was split

Two manually reviewed insertion-only rules, matching the historical test:

- `notmovingbutisfollowinghisflight` → `not moving but is following his flight`
- `).PICobserved` → `). PIC observed`

Each rule was applied uniformly to all 57 narratives; only `237UAP00003.pdf` matched and changed. These are two literal reviewed corrections, not a general-purpose word-segmentation algorithm. Thus this tests downstream ranking effects across the benchmark from this particular repair; it does not establish safety or benefit for automatically splitting other fused words.

For corrected indexing, the modified narrative and all its sentence vectors were rebuilt in memory using the current sentence splitter. Other documents’ vectors remain fixed. Correcting the boundary creates an additional sentence: three become four. Correcting the fused following phrase alone leaves three sentences. Together they expose this searchable sentence:

> PIC observed a bright white light that is
> not moving but is following his flight.

Every insertion has an explicit derived-character-to-original-character mapping; inserted spaces map to null. Removing inserted characters exactly reproduces original text. The derived evidence maps to unchanged PDF page 1 characters [599,673), chunk characters [76,150). Its original text is `PICobserved a bright white light that is\nnotmovingbutisfollowinghisflight.` The narrative maps to page span [523,768). Reported search passages remain raw original chunks; corrected embedding/reranker inputs are stored separately and marked derived.

## Q2 result

| Condition | Retrieval rank | Cosine | In top-ten pool? | Direct diagnostic MiniLM score |
|---|---:|---:|---|---:|
| Original text | 45 | 0.615854 | no | -11.163970 |
| Following phrase only | 30 | 0.631930 | no | -10.574787 |
| Boundary/PIC spacing only | 45 | 0.615854 | no | -11.172380 |
| Both corrections, index + reranker | 14 | 0.657730 | no | -10.649658 |
| Both corrections in index only | 14 | 0.657730 | no | -11.163970 |
| Both corrections in reranker input only | 45 | 0.615854 | no | -10.649658 |

Direct diagnostic scores explicitly feed the target to MiniLM outside the real candidate pool; they are not returned search results and do not count as hits. Scores are raw model outputs, not probabilities. Normal search excludes the target in every condition.

The original winning representation is an address-routing fragment (“Info forwarded to the National UFO Center, P.O.”). Following-only repair makes the full narrative its strongest representation. Both repairs make the isolated observation sentence strongest, raising cosine from 0.615854 to 0.657730 and rank from 45 to 14. The second correction matters in combination because it gives the sentence splitter a boundary before the observation. This is a representation effect, not evidence that every spacing insertion helps.

## Whole-benchmark results

Every condition uses the same top-ten/return-five policy and unchanged questions/labels. All six conditions produce identical known-source metrics:

| Measure | Control and every tested correction condition |
|---|---:|
| Hits @1 | 17/26 |
| Hits @3 | 21/26 |
| Hits @5 | 22/26 |
| MRR @5 | 0.734 |
| Mean known-source coverage @5 | 81.4% |
| Candidate known-source hits @10 | 23/26 |
| Search errors | 0 |

All per-question first-known ranks and per-source coverage remain unchanged. Remaining misses stay Q2, Q14, Q20 and Q21. Q2 still returns the potentially supporting `237UAP00001.pdf` first, which says the UFO is apparently tracking the aircraft, but that report is not currently labeled for Q2. No labels were edited.

Unchanged metrics do not mean zero effect on other results. The final filename lists change for these questions:

| Condition | Questions with changed top-five lists |
|---|---|
| Following phrase only | Q17 |
| Boundary/PIC spacing only | Q3, Q26 |
| Both corrections, index + reranker | Q3, Q17 |
| Both corrections in index only | Q3, Q17 |
| Both corrections in reranker input only | none |

With both corrections, Q3’s fifth result changes from `237UAP00638.pdf` to the repaired `237UAP00003.pdf`; Q17’s fifth changes from `237UAP00606.pdf` to `237UAP00609.pdf`. Both known supporting reports remain first. All other final filename lists match the control. This turnover comes from changed competition for the ten candidate slots; unrelated documents’ text/vectors were not modified. These additional results are not exhaustively judged, so unchanged known-label metrics do not establish unchanged precision.

## Separate forced-pool diagnostic

To isolate MiniLM’s response, manually add the target to the unchanged original ten reports and score all eleven. This uses the known label and is explicitly not a fair retrieval benchmark or candidate-depth experiment.

| Target input | Rank among fixed 11 | MiniLM score |
|---|---:|---:|
| original | 9 | -11.163970 |
| both | 7 | -10.649658 |

Even after both spacing corrections, the target ranks seventh in this forced eleven-report comparison. The current first-ranked tracking report remains first. Thus exclusion from the top ten is not the only issue: these spacing changes also fail to make MiniLM order the known source within five when explicitly supplied. No widened production candidate pool was tested.

## Interpretation and limits

The historical narrative-only experiment moved the target from 49 to 26. The current combined setup moves it from 45 to 14 when both corrected narrative and sentence views are available. Spacing and sentence boundaries clearly contribute to the low retrieval score, but the tested repair is insufficient to resolve the known-source miss in our current best configuration. Broader automatic word splitting remains untested.

Keep these as diagnostic findings rather than enable a general splitting rule. Source-preserving derived text remains a possible indexing design, but the measured changes provide no aggregate benchmark gain here. Q2’s label coverage and the already-first tracking report deserve separate human review; that is distinct from repairing the missing known source. Further retrieval/reranking tests should retain the unchanged query and document controls and avoid treating manually injected targets as successful retrieval.

No application test suite was rerun because no application behavior was changed. The actual experiments include six complete 26-question runs, control reproduction, source/page-span assertions, five-unique-document checks, insertion-only provenance mapping and final protected-state verification. The benchmark remains an incomplete-label development set, not an independent holdout.

## Artifacts

- [Main experiment script](diagnostics/q2/spacing_sentences_minilm.py)
- [Complete six-condition results, derived views/maps and integrity checks](results/q2-spacing-sentences-20261106T193455957447Z/results.json)
- [Forced-pool diagnostic script](diagnostics/q2/forced_rerank.py)
- [Forced-pool diagnostic results](results/q2-spacing-sentences-20261106T193455957447Z/forced_pool.json)
- [Final integrity audit](results/q2-spacing-sentences-20261106T193455957447Z/final_integrity.json)
- [Console output](results/q2-spacing-sentences-20261106T193455957447Z/console.txt)

Run the main experiment from the repository root with `uv run python benchmarks/diagnostics/q2/spacing_sentences_minilm.py`; each run creates a timestamped Git-ignored result folder. The supplemental forced-pool script points to this specific saved run. Both use read-only direct database access.
