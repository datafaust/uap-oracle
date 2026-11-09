# Completed hybrid/reference passage comparison — 2026-11-09

The combined keyword/vector candidate method improves reviewed full-support **Precision@5 from 16% to 23%** and questions with a fully supporting result from **11/20 to 14/20**. Ordinary searches account for most of the improvement. Harder searches gain one supported question, but their first-full-support MRR and graded ordering decline slightly. This is a completed offline comparison of the frozen experiment, not a new retrieval run.

**Recommendation:** retain the hybrid configuration as the stronger development candidate, but **do not promote it to production/default behavior yet**. The overall gain is useful and costs about 8% more median latency than the optional reference; however, 59% of top-five passages remain unsupported, six questions still lack a fully supporting result, and important relationship/ranking regressions remain. Validate the exact unchanged configuration on a new human-authored, source-checked question set before a production adoption decision. No fresh evaluation, parameter tuning, new inference or production change was performed here.

## Inputs, review and verification

- [Frozen design](hybrid-candidate-design-20261109.md), [configuration](diagnostics/hybrid_v1/config.json) and [preliminary retrieval report](hybrid-candidate-preliminary-20261109.md) remain unchanged.
- Same twenty questions, ordinary 1–10 and harder 11–20; dataset SHA-256 `c20e54402c2f8d8795d03cbf152afa482c53e15cd966830bbba036be4c6dbb4a`. These are exposed regression questions, not a fresh holdout.
- Control is the unchanged optional reference. Experimental changes only candidate generation: BM25 over existing parent text (k1=1.2, b=.75), vector and lexical depths 50, equal RRF k=60, cutoff ten unique documents per unchanged formulation before the same MiniLM reranker and final five. Actual API defaults are not an arm of this comparison.
- Original 164 judgments plus **55/55 newly user-confirmed judgments** form a common reviewed pool of **219 exact question/passage/provenance pairs**. Current top fives contain 166 distinct pairs, 111 reused and 55 new; all 200 slots in a paired pass are judged. All 1,000 appearances across five repetitions were verified; repetitions are not independent relevance samples.
- Review was **assistant-assisted, configuration-masked conversational human confirmation**. The user saw aggregate results, received assistant recommendations and confirmed every new label. This is not independent unaided blind adjudication. New judgments comprise 7 full, 11 partial and 37 unsupported cards; these card totals are not ranked-slot metrics.
- Validated exact question/criteria, passage hashes, chunk/document identities, page ranges/character spans, full source provenance and mapping joins. Compared canonical saved chunk/source records, JSONL responses and all ten saved ranking files. Every repetition gives identical grades and rankings.
- All original indexed archive members and live historical retrieval/review artifacts verify; input fingerprints match before/after scoring. Original packets/judgments, raw responses, corpus/model records and production code remain unchanged. No database connection, model initialization, retrieval call or new timing measurement.
- Contradiction flags left null were not separately adjudicated. Null is not false; no contradiction-rate metric is reported. Grade rationales explicitly discuss contradictory/incorrect roles or observations where relevant.

## Completed comparative metrics

Full support means grade 2. Partial support (grade 1) receives no credit in full-support precision, success or MRR. Every group includes all its questions for these metrics.

| Group / arm | Full passages | Full-support Precision@5 | Questions with full support | MRR to first full @5 | Common-pool nDCG@5 |
|---|---:|---:|---:|---:|---:|
| ordinary / control | 10/50 | 20% | 6/10 | 0.5500 | 0.5602 |
| ordinary / experimental | 16/50 | 32% | 8/10 | 0.6083 | 0.8455 |
| harder / control | 6/50 | 12% | 5/10 | 0.5000 | 0.8391 |
| harder / experimental | 7/50 | 14% | 6/10 | 0.4750 | 0.8111 |
| all / control | 16/100 | 16% | 11/20 | 0.5250 | 0.6997 |
| all / experimental | 23/100 | 23% | 14/20 | 0.5417 | 0.8283 |

Overall change: **+7 percentage points Precision@5**, **+3 supported questions**, **+.0167 MRR**, **+.1287 pooled nDCG**. Ordinary Precision@5 improves 20%→32% and support coverage 6→8/10. Harder Precision@5 improves 12%→14% and support coverage 5→6/10, while MRR falls .5000→.4750 and pooled nDCG .8391→.8111.

Overall partial/unsupported ranked-slot fractions are **19%/65% control versus 18%/59% experimental**. The experimental arm gains seven fully supporting slots and removes six unsupported slots. These figures describe one paired pass with all questions, not a selectively judged subset.

Pooled nDCG uses gains **0/1/3** and an ideal drawn from the same per-question union of all original 164 and new 55 cards. Separate archival assets remain separate items. This is neither corpus-wide nor entire candidate-pool nDCG. **Q4/Q11 have all-zero reviewed ideals**, so their nDCG is undefined and excluded from both means: 9 ordinary, 9 harder, 18 total eligible questions. They remain in precision/success/MRR denominators. **Q5/Q13/Q18/Q20 have partial-only common pools**; good ordering there does not imply that a question is answered.

The control nDCG is recalculated against this expanded common ideal. Its historical .7784 from the original 164-card pool becomes **.6997 here without any changed control ranking or grade**. Comparing the old .7784 directly to the new experimental .8283 would mix denominators. Full-support control counts and MRR reproduce the original completed review exactly.

## All twenty question outcomes

Grades are in saved result order: **2 full / 1 partial / 0 unsupported**. “—” means no fully supporting passage. The full saved questions and source/card references are in judged-results.json.

| Q | Question | Control grades | Experimental grades | First full C → E | Outcome / material finding |
|---|---|---|---|---|---|
| 1 | Show reports of small UFOs. | 0 0 0 0 0 | 2 0 0 0 0 | — → 1 | Gain: explicit small physical size recovered. |
| 2 | Show reports of slow-moving UFOs. | 2 0 0 0 0 | 2 2 0 2 0 | 1 → 1 | Retained; one→three full passages. |
| 3 | Are there reports of UFOs appearing to fly in formation? | 2 0 0 0 0 | 2 0 0 0 0 | 1 → 1 | Retained; full formation account remains first. |
| 4 | Are there reports of pilots photographing or filming UFOs? | 0 0 0 0 0 | 0 0 0 0 0 | — → — | Common miss; all-zero reviewed pool. |
| 5 | Show reports of diamond-shaped UFOs. | 0 0 0 0 0 | 1 0 0 0 0 | — → — | Common full-support miss; diamond arrangement earns partial only. Experimental pooled nDCG 1.0 is not full support. |
| 6 | Are there reports of UFO lights changing colors? | 2 0 0 0 0 | 2 0 2 0 0 | 1 → 1 | Retained; one→two full passages. Known-source gain was not a new human-supported question. |
| 7 | Were any UFO reports later traced to errors in radar data? | 2 0 0 0 0 | 0 0 0 2 0 | 1 → 4 | Regression: erroneous-radar-data closeout falls 1→4 behind unsupported passages. |
| 8 | Show reports of UFOs described as metallic. | 2 2 0 0 0 | 2 2 0 0 0 | 1 → 1 | Retained; two full metallic passages have identical narratives in distinct PDFs. |
| 9 | Show reports of UFOs climbing very rapidly. | 1 0 0 0 0 | 0 0 2 2 0 | — → 3 | Gain: qualitative rapid-climb alternative at rank 3 and accepted source at rank 4. |
| 10 | Are there reports where pilots saw UFOs that were not observed on air traffic control radar? | 1 2 2 2 2 | 1 2 2 2 2 | 2 → 2 | Retained; four full passages each. Traffic-only radar wording receives partial. |
| 11 | Are there UAP reports describing more than ten lights in a single sighting? | 0 0 0 0 0 | 0 0 0 0 0 | — → — | Common miss; all-zero reviewed pool. |
| 12 | Are there UFO reports from local police describing a possible balloon? | 2 1 0 0 0 | 1 1 0 2 0 | 1 → 4 | Regression: police-origin possible-balloon report falls 1→4; leading pilot balloon accounts are partial. |
| 13 | Did a civilian report a cylindrical UFO that neither air traffic controllers nor their radar observed? | 1 1 1 1 1 | 1 0 1 1 1 | — → — | Common full-support miss; partial count declines five→four. |
| 14 | Are there reports where a pilot said the lights were not lasers and a nearby military range reported no activity or flares? | 2 0 0 0 0 | 2 0 0 0 0 | 1 → 1 | Retained; full laser/range exclusion remains first. |
| 15 | Are there reports of bright white lights explicitly described as not being a drone? | 2 1 1 1 0 | 2 0 1 1 1 | 1 → 1 | Retained; full not-an-UAS passage stays first, partial evidence moves lower. |
| 16 | Were three flashing lights reported moving above a thunderstorm? | 2 2 1 1 1 | 2 2 1 1 1 | 1 → 1 | Retained; two full and three partial passages in each list. |
| 17 | Were there UFO reports where a later update mentioned nearby F-22s but did not establish that they explained the sightings? | 2 0 0 0 0 | 2 0 0 0 0 | 1 → 1 | Retained; full later-F22-uncertainty account stays first. |
| 18 | Did one aircraft report orbiting lights while another aircraft, asked to check the area, reported seeing no anomalies? | 1 1 1 0 0 | 0 1 1 1 0 | — → — | Common full-support miss; partial evidence shifts lower. |
| 19 | Are there reports of an unidentified radar target and a police drone alert without any visual confirmation? | 0 1 0 0 0 | 0 2 0 0 0 | — → 2 | Gain at rank 2; rank-1 passage has a visual ATC observation and no police drone alert. |
| 20 | Are there reports where the same aircraft first described a UFO as stationary and later reported it moving? | 1 0 0 0 0 | 1 0 0 0 0 | — → — | Common full-support miss; first passage remains partial under frozen initial-stationary/later-moving criterion. |

Full-support question gains: **Q1/Q9/Q19**; losses: **none**. Common full-support misses: **Q4/Q5/Q11/Q13/Q18/Q20**. Q7 and Q12 retain support but demote it from first to fourth. Pooled nDCG improves on six questions, declines on five and is unchanged on seven; two are undefined. Q5 and Q20 illustrate why a perfect ordering of partial passages does not constitute full support.

## Source coverage, runtime and practical limits

The prior frozen retrieval measurements remain distinct from human passage judgments: accepted-source/evidence coverage rose **4→7/10 ordinary, 5→6/10 harder, 9→13/20 overall** in both candidates and top fives. Known-source gains were Q1/Q6/Q9/Q19; human full-support gains are Q1/Q9/Q19 because Q6 already had a fully supporting alternative. No newly assigned label changes the frozen accepted-source dataset.

Use the original measured warm in-process latency, not this offline scorer runtime: **p50 821.78→891.12 ms (+8.4%)**, **p95 984.07→1114.95 ms (+13.3%)**. Five alternating repetitions per arm, 100 samples/arm, median p50 and nearest-rank p95. These are not HTTP/load measurements. Original search/token/citation failures were zero, rankings/candidate pools were stable, and before/after protected fingerprints agreed. No additional inference ran for scoring.

No byte-identical PDF assets were found; eleven exact narrative duplicate groups span 24 distinct PDFs. For example, Q8 returns two identical metallic narratives as separate assets. Preserve the API slots in primary scoring but do not interpret them as independent supporting events. Event-level deduplication would require an explicitly defined separate analysis; it was not silently applied here.

The main practical limitation remains relationship-sensitive ranking: candidate evidence can be present yet appear below passages that share vocabulary while missing the required role, exclusion or sequence. Candidate generation passes its frozen descriptive gate (more complete accepted evidence, no subgroup decline, no lost known-source @5 hits), but that gate was never a production qualification criterion. No new promotion thresholds or statistical significance claims are introduced after results. Twenty exposed, source-derived questions and an assisted single-reviewer process do not establish generalization.

## Reproduce and preserve

```sh
uv run pytest -q benchmarks/diagnostics/hybrid_v1/test_score_completed.py \
  benchmarks/diagnostics/fresh_v2/test_score_review.py
uv run python benchmarks/diagnostics/hybrid_v1/score_completed.py
```

**Seven focused tests pass**: exact-pair/provenance separation, common-pool deduplication/conflicting grades, rejection of unjudged records, partial versus full credit and zero-ideal handling. The scorer reuses the existing graded scoring function, validates all 219 judgments, all 1,000 appearances and exact raw-response equality, and writes new timestamped outputs. It does not overwrite the original reports or run new retrieval.

- [Final scored outputs](results/hybrid-v1-scoring/20261109T173146628160Z/judged-results.json), [verification](results/hybrid-v1-scoring/20261109T173146628160Z/verification.json), and [before](results/hybrid-v1-scoring/20261109T173146628160Z/input-fingerprints-before.json)/[after](results/hybrid-v1-scoring/20261109T173146628160Z/input-fingerprints-after.json) fingerprints.
- [Confirmed new judgments](reviews/hybrid-v1-20261109T164821038655Z/human-judgments.json), [review completion](reviews/hybrid-v1-20261109T164821038655Z/review-completion.json), [private mapping](reviews/hybrid-v1-20261109T164821038655Z/mapping-private.json), and [original judgments](reviews/fresh-v2-20261109T151845030197Z/human-judgments.json).
- [Durable scoring bundle](artifacts/hybrid-v1-scored-20261109T173146628160Z.tar.gz) and [checksums](artifacts/hybrid-v1-scored-20261109T173146628160Z.sha256), with raw saved retrieval artifacts, source code, both reviews and scoring outputs; no PDFs/model weights.
- An initial offline scoring pass at `results/hybrid-v1-scoring/20261109T173040737909Z` is preserved. The verifier was then adjusted to verify original documentation/code bytes inside the frozen archive, allowing later documentation changes while continuing to enforce immutable live retrieval/review artifacts. The final pass produces identical graded outputs; no labels, scoring formula, configuration or rankings were tuned.
- Original experiment, preliminary report and review-completion records retain their historical pending-scoring status. This dated report records the completed authorized second session.

The human-review boundary has been satisfied for every compared top-five pair. The remaining adoption boundary is independent validation of the fixed method, not additional assistant labeling or a change to production behavior.
