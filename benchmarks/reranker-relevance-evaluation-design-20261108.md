# Broader reranker and relevance evaluation — proposed protocol, 2026-11-08

**Objective:** determine whether a reranker improves passage relevance across
the FAA collection, including the relationships our current model confuses,
without attributing candidate-generation or label changes to the reranker.

**Status:** design and input inventory only. No new scoring, model download,
benchmark run, judgments, runner implementation or production change. The
[manifest](reranker-relevance-evaluation-manifest-20261108.json) inventories
existing files/hashes; it is not a completed evaluation dataset or executable
runner configuration. Freeze final reviewed inputs before comparative scoring.

## 1. Three questions, three separately reported evaluations

| Track | Question | Inputs held fixed |
|---|---|---|
| Semantic controls | Does the model distinguish the requested relationship from a matched distractor? | Exact query, positive/negative texts, model preparation and pool |
| Real-passage ranking | Does it order fully supporting passages above partial/irrelevant ones? | Same source-backed candidates and reviewed judgments for every model |
| End-to-end retrieval | Do model/depth choices improve actual final-five evidence? | Same corpus/query/index/preparation; only declared model and depth vary |

Do not combine synthetic wins, forced-source ranks and natural known-source
hits into one score. Missing candidate evidence remains a retrieval failure;
manually supplying it cannot earn an end-to-end hit.

## 2. Starting evidence and model comparison

The recent Q22/Q24/Q36/Q3/Q40 files contain **72 synthetic cases: 12 positives
and 60 unsupported alternatives**, with preserved inputs and failure screens.
Q5 adds twelve embedding-role cases needing a separate reranker adaptation.
Earlier Q2/Q14/Q20/Q21 probes supply following-role reversal, negated dogfighting,
military-reporter roles and sensor direction/alert distinctions. They are
development controls, not an untouched holdout.

Compare exactly two locally available configurations initially:

| Model | Pinned identity | Role |
|---|---|---|
| MiniLM | `Xenova/ms-marco-MiniLM-L-6-v2`, revision `a09144355adeed5f58c8ed011d209bf8ee5a1fec` | Current optional reranker/control |
| BGE INT8 | `BAAI/bge-reranker-v2-m3-int8`, ONNX snapshot `onnx-community/bge-reranker-v2-m3-ONNX` revision `6f5ff65298512715a1e669753bc754d2bc8f367b` | Cached comparison, not presumed upgrade |

Verify weight/tokenizer/config hashes, installed runtime versions, precision,
provider, CPU threads, batch size, maximum lengths and exact inputs. The
historical BGE model hash is
`912fc1215c2dbff6499700534bd8d31253af01573861abbfc43afd1fab6cce5d`.
Its cache is present. Historical tests found both semantic errors and roughly
18–23× warm CPU latency on three pools; these are historical observations, not
current full-corpus measurements. See the
[earlier comparison](expanded-reranker-comparison-20261107.md).

No third model is silently selected after inspecting results. If neither meets
the gates below, report no qualifying replacement. A new model requires a
separate bounded selection/preflight with its revision, input format, licensing,
resource budget and evaluation protocol fixed before scoring. This plan neither
downloads a model nor asserts a current state-of-the-art choice.

## 3. First resolve batching comparability

The cached BGE configuration previously changed an unchanged passage's score
when another passage in its batch changed (up to .889434 in the recorded test).
Do not compare independent replacement-call logits as if those scores were
context-independent without checking this behavior.

1. Reproduce historical MiniLM controls in their original batch configuration
   within 1e-4 and exact order. Current real references must also resolve to
   current source chunks; legacy 176-document IDs are historical, not current.
2. Establish a **canonical singleton-scoring arm** for both models: one
   query/passage per inference batch, fixed CPU provider/two threads. Assemble
   rankings from these scores. Score each exact pair once per deterministic run.
3. Separately test batch sizes 1 and 16, original/reversed pool order and one
   distractor substitution on a frozen small sample spanning roles, negation,
   sensors, conjunctions and short/long real passages. Repeat identical inputs
   three times; capture score deltas and rank inversions. Do not average them away.
4. Use within-the-same-pool pairwise comparisons for the balanced controls below.
   Scores across batch/configuration arms stay separate. A batch-16 configuration
   with >1e-4 unrelated-score drift or ranking changes does not qualify as a
   drop-in replacement; singleton remains eligible only if it meets latency gates.

This separates an implementation/numerical effect from semantic preference.
It does not assume quantization is the proven cause of drift. If a model fails
preflight, retain the failure and proceed with eligible arms only; do not change
settings until it happens to pass.

## 4. Normalize accumulated controls without rewriting history

Prepare a versioned registry, preserving original files and raw historical scores.
Each record needs stable control ID, query, question group, wording family,
phenomenon tested, exact positive/negative text, expected judgment with rationale,
source artifact/hash, synthetic/real/derived kind, pool policy and exposure status.
Use synthetic IDs and null archival references for invented text; historical
fixtures that inherited template IDs must be cleaned in the new registry.
Do not copy real citations onto synthetic text.

Group results equally across **Q2/Q3/Q5/Q14/Q20/Q21/Q22/Q24/Q36/Q40**, then equally
by wording family inside each group. Report micro counts too, but do not let a
large fixture file or its paraphrases dominate the headline. Keep near-duplicate
templates linked. Q5's original embedding results are not reranker results;
Q21's seventeen extraction/assertion fixtures are not automatically retrieval
relevance labels. Q2 formatting/wording variants are not all negatives. Review
their mappings before adoption, and publish excluded/ambiguous records.

Run two protocols on the normalized controls:

**Historical replacement replay.** Preserve each old question/pool/slot and
source preparation, including Q3 depth twenty and Q40 depth fifteen. Report
source recovery, positive/negative margins, unsupported top-five entry and
exact control reproduction under MiniLM. Keep Q36 REMARKS and Q24 USN expansion
as explicitly derived auxiliary arms; do not blend them into a new default.
Old 176-document pools remain a separately labeled legacy stratum.

**Balanced relevance controls (primary semantic comparison).** Retain a real
fully supporting passage or reviewed synthetic positive and insert one matched
negative alongside it, with the same frozen real background for each model.
Use both positive formulations where valid, e.g. Q40 separate white/orange groups
both pulsating together. Freeze insertion positions/order before scoring. Grade
the positive and negative in the same call; compare positive-over-negative
ordering, rank-one contradiction, and whether a negative displaces full evidence
from five. Use a common background policy per question group, independent of
the model being evaluated.

The balanced protocol matters: a replacement pool can have **no fully relevant
passage left**. Ranking must still return five, and high placement among weak
rivals is not by itself calibrated false-positive probability or an abstention
failure. Preserve the old strict screen outcomes, but use pairwise inversions
and judged real ranking—not replacement-entry counts alone—to choose a model.
Do not retrofit a score threshold or add answer generation/abstention to this task.

Review important boundaries before scoring: reports of alerts versus TCAS UAP
detection; Navy as reporter versus investigator; tentative reassessment versus
confirmed identity; same observation versus different incidents; Q40 two valid
color groups; Q5 qualified aircraft-resemblance wording. Freeze disputes or mark
them ambiguous and exclude from primary rates with explicit coverage counts.

## 5. Review real passage relevance, not only document labels

Starting dataset is immutable **v7: 50 questions, 72 supporting source/page
records**, incomplete labels. Independently version all richer judgments; never
overwrite historical v3–v7 or reinterpret old published scores silently.

Build a blind review pool from source-backed union of:

- Every question's frozen top twenty candidate passages, all accepted supporting
  source/page evidence, and relevant saved diagnostic/alternative-model candidates.
- Missing accepted sources supplied for review/conditional ranking only, clearly
  flagged outside retrieval. Include each required evidence-bearing chunk, not
  an arbitrary chunk covering the same page.
- Top-five outputs from the predeclared model arms after scoring, in a separate
  blinded adjudication pass. If these expose unjudged candidates, complete common
  judgments before a precision/nDCG claim; no adding/removing queries selectively.

Hide model name, source rank and raw scores from the relevance reviewer. Assign
`2=fully supports the query`, `1=partial support`, `0=does not support`, or
`unjudged/ambiguous`. Retain exact evidence, filename/hash, PDF page/character
spans, attribution/uncertainty, reviewer and rationale. Grade what the returned
passage actually contains, not a conclusion inferred from its filename or a
different page. Mark contradiction as an additional flag, not as an invented
negative source score. Assistant proposals do not become human judgments.

Complete judgments for every top-five result in compared arms before reporting
exact Precision@5/nDCG@5 on a question. Otherwise show coverage and best/worst
unjudged bounds, using the same common judged question subset for all models;
never treat unjudged as irrelevant or silently drop a model's hard cases.

Q38's selected passage lacks original balloon context with context off; measure
that explicitly. Q46 needs its two-page conjunction checked. Keep `context=off`
for primary model inputs; separately grade the existing optional adjacent-context
presentation after ranking, without counting neighbors as ranked results.
Preserve parallel archival assets; do not treat repeated narratives as independent
witnesses. Group verified related events/paraphrases in uncertainty analysis;
unverified event associations get a separately reported sensitivity analysis.

## 6. Fresh evaluation before tuning on the enlarged suite

All fifty current questions and historical controls are development data.
Prepare **twenty new human-authored, source-verified queries**: ten ordinary
information needs and ten relationship/constraint challenges covering the ten
groups above. Seek different supporting event/source families from the controls.
Freeze text, sources, relevance criteria, group assignments and judgments before
comparative scoring; log any prior exposure or overlap. A new paraphrase of a
known failed event is not an independent holdout. If selection is source-derived,
state that limitation rather than presenting it as representative user traffic.

Add four separately labeled insufficient-evidence diagnostic requests if useful.
"No known supporting passage in the review pool" does not prove corpus-wide
unanswerability. These queries are outside primary positive-label MRR/nDCG and
outside the current evaluator's supported label contract. No score-based
abstention accuracy is claimed.

Designate the twenty as a one-time evaluation set: do not select wording,
thresholds or a third model based on its results and continue calling it holdout.
Any refinement after exposure requires a new fresh set. If human judgments are
unavailable, complete control/known-source work but withhold judged relevance
and qualification claims; do not substitute model-generated ground truth.

## 7. Fixed-pool ranking first; depth experiment separately

Freeze the 575 PDFs/576 pages, asset hashes, current chunk/sentence/model
identities, implementation/dependency hashes and actual prepared query strings.
Use the existing optional reference preparation for comparisons. Also measure
the actual API defaults as a separately labeled retrieval baseline; reference
settings are not the defaults.

Primary real-ranking comparison: both models receive the **same frozen top-twenty
retrieval pool**, original query policy and original full-parent model passages,
without manual source insertion. A separate label-completed pool may diagnose
conditional ranking, but never earns retrieval hits. Do not rebuild embeddings
or promote Q36 layout/Q24 expansion in the primary model comparison.

Q2's follow policy uses multiple formulations, candidate unions, repeated
reranking and fusion. Freeze all its per-formulation pools, prepared reranker
queries, union order and fusion rules; replay the same graph for both models.
Depth means per-formulation depth: a union may exceed twenty. Do not silently
cap it or substitute a single original-query pass. Synthetic roles can separately
test one original question, clearly distinguished from this API policy.

After fixed-pool analysis, run the declared shadow matrix **MiniLM/BGE × depths
10/20**, final five fixed, on the fifty development questions and twenty fresh
questions. Every arm uses prefixes of the same frozen per-formulation retrieval
rankings and identical fusion policy. Fifteen remains Q40's historical diagnostic
depth, not a newly optimized third global arm. Report exactly which labels are
present before ranking and which are retained/demoted afterward.

Current API exposes only MiniLM as an optional reranker. BGE needs a diagnostic
adapter/offline replay of the same pipeline; do not claim its scores were produced
by an API model selector that does not exist or change production routing here.
The existing evaluator supplies binary known-source metrics, not the graded
judgment, balanced-fixture or arbitrary-model machinery proposed in this plan.

## 8. Scorecard and explicit decision rules

Report per group, fifty-question development/fresh sets separately, and aggregate:

- **Candidate evidence:** accepted-source hit/coverage at 10/20 and evidence-span
  presence; label-completed pool coverage separately. This is known-label coverage,
  not exhaustive corpus recall.
- **Real ranking:** judged nDCG@5 with gains 0/1/3 for grades 0/1/2, full-support
  Precision@5 (grade 2 only), MRR@5 to first full passage, and paired query-level
  gains/losses. Known-source hit@5/MRR@5 under unchanged v7 remain a separate column.
  Pooled graded recall is explicitly relative to the reviewed pool.
- **Controls:** macro/family and per-group pairwise preference; strongest-negative
  rank, rank-one explicit contradiction when a full positive is present, and
  displacement of full evidence. Preserve historical strict-screen/replacement
  counts separately with denominators and missing/ambiguous cases.
- **Integrity/runtime:** search/scoring errors, token overflow, source/citation
  failures, batch drift, initialization, warm reranker p50/p95 and API/shadow
  end-to-end latency separately. At least three untimed warmups, five timed
  repetitions of a fixed twenty-query sample, alternating model order; exclude
  integrity instrumentation from timed passes but verify identical scored inputs.
  Record CPU/RAM/thread/provider/batch/runtime details; no GPU inference is assumed.

Use paired query-group bootstrap intervals and raw changes, with verified
event/paraphrase grouping; report small-sample uncertainty and sensitivity to
inferred groupings. Do not claim statistical certainty from a few controls.

The following are **proposed project acceptance thresholds**, not empirical
findings or industry standards. Freeze them with the reviewed suite before runs;
do not lower them after results because neither model qualifies:

1. **Integrity:** no silent truncation, fabricated citations, source mutation or
   unexplained control mismatch. No scoring errors on supported frozen inputs.
2. **Semantics:** balanced-control macro pairwise preference at least 90%, every
   question group at least 80%, and no rank-one explicit denial/reversed-role
   contradiction in the designated unambiguous critical cases while a full
   positive is present. Ambiguous cases are fixed/excluded before scoring.
3. **Judged relevance:** fresh-set nDCG@5 gain at least .05 absolute over MiniLM
   at the same depth; full-support Precision@5 decline no more than .02 on either
   fresh/development set. No more than one net lost known-source hit on fifty
   development queries; list every loss. Bootstrap intervals qualify conclusions,
   rather than turning a point-estimate pass into proof of general improvement.
4. **Runtime for local CPU promotion:** twenty-candidate reranker p95 at most
   2,000 ms and at most 3× comparable MiniLM p95. The Q2 union exception must be
   reported separately. Slower quality gains may be research findings, not a
   production replacement. Measure new timing; historical numbers do not decide
   this gate alone.
5. **Overall:** promotion requires all gates on the exact proposed model/runtime/
   preparation/depth arm and review of regressions. Passing controls alone,
   known-source gains alone, or a large raw-logit improvement is insufficient.
   A depth-only change needs the same integrity/semantic/runtime gates and a
   fresh-set relevance gain versus that model at depth ten, not a model-swap claim.

If neither configuration qualifies, report that outcome and keep defaults.
Broader model work or better source-grounded relevance data can follow in a
new design; no query-specific production checker is inferred from the fixtures.

## 9. Deliverables and order of execution

1. **Normalize and review inputs:** publish the control registry/pair mappings,
   human-review packet, graded judgment version, fresh-query split and immutable
   corpus/model/input manifest. Preserve development/legacy/derived provenance.
2. **Preflight and reproduce:** source/token audits, current MiniLM controls,
   singleton/batch repeatability and stable adapters. Save failures before scores.
3. **Score fixed pools:** historical replays and balanced controls, then blinded
   real-passage ranking with both frozen models. Any early stopped arm is reported
   as ineligible; never quietly remove it from the comparison.
4. **Measure pipeline arms and latency:** frozen 10/20 matrix, common judgments,
   no retrieval/index rewrites, paired gains/losses and timing described above.
5. **Publish scorecard/disposition:** exact commands, manifests/hashes, all raw
   rankings, control outcomes, judgment coverage, source checks, limitations and
   per-gate pass/fail. Preserve essential bundles outside ignored results with
   checksums in a documented durable location; no bulk PDFs in Git.

The first implementation task is the **normalized reviewable control registry
and common source-backed relevance packet**, not another inference sweep. The
new graded evaluator/adapter is necessary work still to implement. No production
change, generated-answer evaluation or cloud deployment belongs in this protocol.
