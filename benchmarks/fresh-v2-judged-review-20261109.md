# FAA fresh-v2 completed passage review — 2026-11-09

**All 164 question/passage cards are reviewed and explicitly confirmed by the user.**
The saved rankings contain at least one fully supporting passage for **12/20 questions under defaults and 11/20 under reference**. Full-support Precision@5 is **15% versus 16%**. The optional reference improves some ordering but does not improve harder-question full-support success and remains substantially slower. Keep defaults unchanged.

This followup supplements [baseline 015](baseline-015-fresh-v2-defaults-vs-reference-20261109.md). Its original dataset, measurements, packet, mapping and artifact archive remain unchanged. No search, model inference, ingestion, migration, reindexing, source-label additions or production changes were performed for scoring.

## Review coverage and provenance

All twenty questions and all 164 distinct question/chunk/passage cards have grades, rationales, reviewer identity, timestamps, passage hashes and explicit confirmation provenance. Counts: **20 full support, 28 partial support, 116 unsupported**, no unjudged cards. These map to **200 ranked appearances per paired pass**, or 1,000 across five repetitions. A shared card can appear in both configurations; counts of unique cards are not counts of ranked results.

The reviewer is the user in this conversation; no separate name or alias was supplied. The user had already seen the comparison report, proposed labels, requested assistant assessments and explicitly confirmed the final judgments. Several labels changed after assistant feedback. This is **assistant-assisted, configuration-masked human confirmation**, not independent unaided blinded adjudication. Original immutable packet grade placeholders remain unjudged; the separate [human judgment file](reviews/fresh-v2-20261109T151845030197Z/human-judgments.json) is authoritative for the completed review.

Partial grades reflect related but insufficient evidence. They never receive credit in full-support Precision@5, hit rate or MRR. All grade-1 rationales identify missing conditions. Q20/P05 receives partial credit for moving–stationary–moving behavior without the frozen initial-stationary-report/later-moving-update sequence. Q9/P08 receives full credit for qualitative fast-moving-and-climbing wording. These are documented reviewer decisions, not exhaustive semantic ground truth.

## Scoring saved results

| Group / configuration | Full-support passages | Precision@5, full only | Questions with full support @5 | MRR to full support @5 | Pooled nDCG@5 |
|---|---:|---:|---:|---:|---:|
| Ordinary / defaults | 10/50 | 20% | 7/10 | 0.4917 | 0.6668 |
| Ordinary / reference | 10/50 | 20% | 6/10 | 0.5500 | 0.6292 |
| Harder / defaults | 5/50 | 10% | 5/10 | 0.4500 | 0.6242 |
| Harder / reference | 6/50 | 12% | 5/10 | 0.5000 | 0.9276 |
| All / defaults | 15/100 | 15% | 12/20 | 0.4708 | 0.6455 |
| All / reference | 16/100 | 16% | 11/20 | 0.5250 | 0.7784 |

Precision@5 averages grade-2 passages divided by five over every question, including queries with no full result. Partial and unsupported fractions across all questions are **17%/68% defaults versus 19%/65% reference**. The five repetitions produce identical cards and grades; they validate repeatability and are not independent relevance samples.

**Pooled nDCG has a narrower meaning:** gains are 0/1/3 for grades 0/1/2, with the ideal ordering drawn only from the common reviewed union of these two configurations’ top fives. This is not corpus-wide or full candidate-pool nDCG. Q4 and Q11 have all-zero reviewed pools, so nDCG is undefined and excluded for both arms: **9 ordinary, 9 harder, 18 total eligible questions**. Precision, success and MRR still include all ten/ten/twenty questions.

The reference’s higher harder-group nDCG largely rewards ranking partial evidence. For example, Q13, Q18 and Q20 can have pooled nDCG 1.0 without any fully supporting passage in either reviewed list. **A perfect ordering of insufficient passages does not satisfy a constraint question.** Full-support success is the primary practical check here. Duplicate narratives in separate PDFs retain separate returned-result slots and grades, as the API returned them; this does not establish independent witnesses or corroboration.

## Per-question judged comparison

Grades are listed in original result order, revealed only after every card was graded: **2 full, 1 partial, 0 unsupported**. A dash means no fully supporting passage in five.

| Q | Defaults grades | Reference grades | First full rank D / R | Outcome |
|---|---|---|---|---|
| 1 | 0 0 2 0 0 | 0 0 0 0 0 | 3 / — | loss |
| 2 | 2 0 0 0 0 | 2 0 0 0 0 | 1 / 1 | both full-support hits |
| 3 | 0 0 0 2 0 | 2 0 0 0 0 | 4 / 1 | both full-support hits |
| 4 | 0 0 0 0 0 | 0 0 0 0 0 | — / — | common miss |
| 5 | 1 0 0 0 0 | 0 0 0 0 0 | — / — | common miss |
| 6 | 2 0 0 0 0 | 2 0 0 0 0 | 1 / 1 | both full-support hits |
| 7 | 0 0 0 0 0 | 2 0 0 0 0 | — / 1 | gain |
| 8 | 2 2 0 0 0 | 2 2 0 0 0 | 1 / 1 | both full-support hits |
| 9 | 2 0 0 0 0 | 1 0 0 0 0 | 1 / — | loss |
| 10 | 1 1 2 2 2 | 1 2 2 2 2 | 3 / 2 | both full-support hits |
| 11 | 0 0 0 0 0 | 0 0 0 0 0 | — / — | common miss |
| 12 | 2 1 0 1 1 | 2 1 0 0 0 | 1 / 1 | both full-support hits |
| 13 | 0 0 1 1 1 | 1 1 1 1 1 | — / — | common miss |
| 14 | 0 2 0 0 0 | 2 0 0 0 0 | 2 / 1 | both full-support hits |
| 15 | 2 1 1 1 0 | 2 1 1 1 0 | 1 / 1 | both full-support hits |
| 16 | 2 1 0 1 1 | 2 2 1 1 1 | 1 / 1 | both full-support hits |
| 17 | 2 0 0 0 0 | 2 0 0 0 0 | 1 / 1 | both full-support hits |
| 18 | 0 1 0 0 0 | 1 1 1 0 0 | — / — | common miss |
| 19 | 0 0 0 0 0 | 0 1 0 0 0 | — / — | common miss |
| 20 | 0 1 0 0 0 | 1 0 0 0 0 | — / — | common miss |

Full-support gain: **Q7**. Losses: **Q1 and Q9**. Common full-support misses: **Q4/Q5/Q11/Q13/Q18/Q19/Q20**. The reference loses a full rapid-climb result on Q9 while retaining only an altitude/vertical-speed change passage. It recovers the erroneous-radar-data closeout on Q7. Q1’s accepted small-size evidence remains a loss.

Compared with the initial incomplete known-source metrics (8/20 versus 9/20), the reviewed success rates (12/20 versus 11/20) expose relevant alternatives. Q2 already has a full result under defaults; Q6 has a full alternative under both; Q8 has two full metallic passages; Q10 has several full aircraft-plus-radar-non-observation passages despite missing its original labelled PDF. These new passage grades do not amend the frozen accepted-source dataset or rewrite historical results.

## Interpretation and next step

The retrieval/citation infrastructure is reproducible, and source checks passed in baseline 015. The remaining problem is search usefulness: neither configuration reliably retrieves complete evidence for several relationships, and most top-five slots are unsupported under the approved criteria. The reference improves first-full ranking and graded ordering but adds only one full-support passage across 100 slots, covers one fewer question and costs about 22.6 times the median CPU latency (**36.45 versus 822.81 ms**, historical warm in-process measurement from this same saved run). This bundled comparison does not isolate reranker effects.

**Next: prepare one bounded candidate-retrieval experiment before substantial application buildout.** Keep production defaults unchanged. Predeclare one lexical/vector candidate-union comparator, the same ten-candidate budget and final five, and fixed models/corpus. Design on existing development data; these twenty are now exposed regression data. Use the current reviewed grades only for identical query/passage pairs; any newly retrieved passage needs a fresh human judgment before exact comparative relevance claims. Freeze the experiment and scoring before inference, and examine known-source candidate coverage, full support, regressions and latency together.

No next experiment was implemented or run here. The review provides evidence to design that limited comparison, not a justification for an open-ended tuning cycle, reference promotion or generated answers. The source-derived twenty-question set and assisted single-reviewer process limit generalization. If an independent qualification decision is needed, obtain unaided second-reviewer adjudication of critical cases on a new masked packet.

## Reproduction, verification and artifacts

```sh
uv run python benchmarks/diagnostics/fresh_v2/score_review.py
uv run pytest -q benchmarks/diagnostics/fresh_v2/test_score_review.py
```

The scorer is an offline extension of the existing diagnostic wrapper, not a new retrieval framework. It checks complete card coverage, grades, passage hashes, source/page/chunk identities and every mapping occurrence against all ten saved runs. All 1,000 occurrences validate; every repeated ranking/grade list agrees. Frozen packet and dataset hashes pass. Three focused tests pass: partial versus full credit, undefined all-zero ideals, and common-pool normalization. No database or inference is used.

- [User-confirmed judgments](reviews/fresh-v2-20261109T151845030197Z/human-judgments.json) and [all-question review progress](reviews/fresh-v2-20261109T151845030197Z/review-progress.md).
- [Complete judged results, per-question grades and input fingerprints](reviews/fresh-v2-20261109T151845030197Z/judged-results.json).
- [Offline scorer](diagnostics/fresh_v2/score_review.py) and [focused tests](diagnostics/fresh_v2/test_score_review.py).
- [Original blinded packet](reviews/fresh-v2-20261109T151845030197Z/packet.md) and [separate configuration mapping](reviews/fresh-v2-20261109T151845030197Z/mapping-private.json).
- [Preserved raw-run archive](artifacts/fresh-v2-20261109T151845030197Z.tar.gz).
- [Completed-review archive](artifacts/fresh-v2-judged-review-20261109.tar.gz) and [checksums](artifacts/fresh-v2-judged-review-20261109.sha256).
