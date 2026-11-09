# Remaining eleven misses: review and diagnostic priority — 2026-11-08

**Subsequent Q22 diagnostic completed:** both vocabulary interventions recover
the explicit alert sources but fail the negative/sensor screen; neither is
promoted. See [results](../../benchmarks/q22-ranking-results-20261108.md). The
review and recommended sequence below preserve their original pre-run context;
later v5–v7 labels and the Q40 probe are recorded in the benchmark index.

**Recommend Q22 first:** the labeled alert report is already retrieved, then
demoted. This isolates a ranking problem without first changing candidate depth,
embeddings or the optional neighboring-context feature. Review is based on the
saved token-safe reference with v4 labels; no new model experiment was run.

## Review of all eleven

| Question | Known-source stage in the saved run | What the passages show / next disposition |
|---|---|---|
| Q2: aircraft being followed | Labeled source outside pool | Top five mostly describe multiple aircraft reporting sightings, not an object following an aircraft. Existing 176-document wording/spacing and reversal diagnostics already show broader relationship/wording issues; avoid another narrow hint. |
| Q3: bright light alternates rapid/stationary/rapid | Outside pool | Leaders describe stationary lights or rapid motion separately, not the requested sequence. A useful subsequent temporal/conjunction retrieval case. |
| Q5: object described as resembling aircraft | Candidate 7 → reranked 6 | 00312 at final rank 3 says the pilot reported lights indicating an aircraft; 00300 at rank 5 mentions aircraft-like landing lights. Review those alternatives against the exact resemblance criterion before declaring a pure ranking failure. |
| Q14: aircraft appearing to fight | Outside pool | First result 00347 says the phenomenon appeared to be dogfighting. Strong candidate for human label review. Earlier wording/abbreviation interventions on 176 documents failed negation screens; do not repeat them as a production fix. |
| Q20: military fighter pilot as reporter | Outside pool | Leaders mention military ranges, investigations or nearby fighters rather than a fighter pilot reporting. Prior forced-source tests exposed both retrieval and role-ranking limitations. Preserve for broader role evaluation rather than more one-question tuning. |
| **Q22: collision-avoidance alerts** | **Candidate 3 → reranked 7** | **Explicit alert evidence is available to MiniLM but displaced by passages that do not establish alerts. First diagnostic priority.** |
| Q24: Navy reporter + spherical object + 1–2 meters | Outside pool | Leaders mention cylinders or other sizes/shapes and do not supply all conditions. A useful multi-condition/acronym retrieval case after Q22. |
| Q25: small cylinder very close below wing | Outside pool | Leaders supply only some of shape/size/position/proximity. Earlier depth, lexical, representation and window experiments already found mixed retrieval/ranking problems; no demonstrated simple fix. |
| Q36: UFO account later reconsidered as an identified flight | Outside pool | Top five omit the later reassessment. A relatively fresh temporal-update case, but both candidate generation and ordering need separation first. |
| Q40: both white and orange pulsating lights | Outside pool | Results supply pulsating lights or other color combinations, not both requested colors. A narrow conjunction/lexical candidate-retrieval case. |
| Q41: white oval directly ahead | Outside pool | First result 00259 says white, oval and off the front, traveling toward the aircraft. Strong candidate for human review of the direction criterion and an additional source label. |

“Outside pool” means outside the current known-source labels, not that every
unlisted passage is irrelevant. Q14/Q41 and possibly Q5 may receive more credit
after review; no new labels or scores are assigned here. Neighboring context
cannot introduce a different PDF into the selected results.

## Why Q22 is the best isolated next case

Question: **Did aircraft receive collision-avoidance alerts during any reported
UAP encounters?**

| Source | Candidate rank | Reranked pool rank | Relevant source wording |
|---|---:|---:|---|
| 237UAP00632.pdf, p1; existing label | 3 | 7 | `PIC REPORTS RECEIVING A` / `TCAS RA.` and another aircraft also receiving a TCAS RA |
| 237UAP00374.pdf, p1; unjudged alternative | 1 | 6 | `PIC reports` / `receiving a TCAS RA` and `UAL1687 also reports receiving a TCAS RA` |

All five final passages omit an explicit received-alert statement. The second
result says the UAP was not observed on TCAS; that is not the same claim as
receiving an alert, nor does it by itself prove no alert occurred. Other leaders
discuss radar absence, visual sightings or no evasive maneuvers. Those concepts
must not be substituted for collision-avoidance alerts.

The two positive-looking sources appear to be parallel reports of the same
encounter, based on matching FOE/FL260 traffic descriptions and the UAL1687
account. That is an assistant inference, not established event identity or
independent corroboration. 00374 remains a proposed source, not an accepted label.

The embedding query already receives glossary definitions for TCAS, RA and TA.
MiniLM receives only the original natural-language question. This is a concrete
input difference worth testing, **not yet proof** that abbreviation mismatch
caused the ranking failure. Larger candidate pools cannot solve this particular
exclusion by themselves: both alert accounts are already in the ten candidates.

## Recommended diagnostic sequence

1. **Review and freeze the existing ten candidates.** Classify each against the
   question: explicit received alert, traffic displayed without an alert claim,
   sensor non-observation, or no relevant alert statement. Confirm exact PDF
   quotes and preserve attribution/uncertainty. Human-review 00374 before any
   label addition; do not equate TCAS traffic detection with an RA/TA.
2. **Reproduce the control with no retrieval changes.** Reuse the exact ten parent
   passages, original question, pinned MiniLM revision/runtime and saved order.
   Require the original scores/order within the prior diagnostic tolerance
   (1e-4), including 00374 sixth and 00632 seventh. Capture actual token IDs and
   verify complete model inputs; do not assume input guards alone prove coverage.
3. **Test two independent vocabulary hypotheses.** Keep the pool fixed. Compare
   the control with a clearly recorded TCAS/RA/TA clarification of the reranker
   query, and separately with uniform source-acronym expansion in derived model
   inputs. Apply any transformation to every candidate consistently. Preserve
   verbatim evidence/PDFs and keep each intervention separate; do not search for
   one lucky wording or change embedding retrieval simultaneously.
4. **Screen false promotions as well as recovery.** Include positive received-alert
   wording, explicit no-alert wording, TCAS traffic without an RA, ATC-radar-only
   observation and generic notifications. Synthetic fixtures must be labeled
   synthetic and never acquire real-source citations. Retain relevant earlier
   sensor-reversal cases. Measure both real positive sources' ranks and scores
   relative to unsupported competitors; a higher raw score alone is insufficient.
5. **Choose a broader experiment only after diagnosis.** If a preparation change
   helps positives and passes the negative screen, evaluate it across the frozen
   50 and fresh human-reviewed cases before promotion. Otherwise document the
   limitation and move to broader reranker comparisons or untouched cases such
   as Q36. Do not change defaults or add an alert-specific production checker
   based on this one development query.

Freeze these controls and success criteria before scoring. Desired diagnostic
success is recovering relevant alert evidence without newly promoting explicit
negative/unsupported cases; partial or mixed results stay experimental. This is
a bounded screen, not a universal model-quality threshold.

## Evidence and scope

- [Verified Q22 ten-candidate packet](q22-diagnostic-pool-20261108.json)
- [Current token-safe reference](../../benchmarks/baseline-013-token-safe-575.md)
- [Earlier Q2 diagnosis](../../benchmarks/q2-expanded-representation-20261107.md)
- [Earlier Q14 controls](../../benchmarks/q14-wording-conditions-20261107.md)
- [Earlier Q20 forced-source diagnosis](../../benchmarks/q20-forced-pool-20261107.md)
- [Earlier Q25 depth diagnosis](../../benchmarks/q25-candidate-depth-20261108.md)

Inspected all eleven questions, current labels and all 55 top-five passages,
verifying original PDF hashes and fresh native text. Verified all ten Q22 parent
passages against current chunks and original PDFs; inspected the target's full
page and relevant historical investigations. Historical 176-document numeric
ranks are not treated as current 575-document measurements. No new retrieval,
inference, label/application/default/index/database changes or test-suite run.
