# Q21 explicit sensor-evidence experiment — 2026-11-07

**Subsequent disposition:** defer further checker development and continue
broader retrieval validation. The cross-incident failure below is synthetic;
it was not demonstrated in production retrieval or reviewed FAA reports.
Encounter grouping is required before promoting this checker, but is not a
new Phase 1 blocker. The [final Q21 decision](q21-disposition-20261107.md)
supersedes the priority of the proposed follow-up work below.

A bounded evidence checker separates the known Q21 support from the similar
contradictions in its fixed ten-report pool. It returns no supported report for
the literal sensor reversal, and separately identifies the TCAS-alert/no-radar
counterpart. However, synthetic challenges expose wording misses and a false
match caused by combining different incidents. Keep this diagnostic out of
production pending broader review and encounter-level evidence grouping.

## Scope and annotations

Read project guidance and inspected every stored narrative containing TCAS or
radar, plus two missing-sensor examples. The separate committed annotation file
contains 17 real reports and 17 synthetic fixtures. Annotations were reviewed by
the assistant against full extracted narratives; **they are not human-reviewed
labels or an independent holdout**. Existing benchmark questions/relevance labels
are unchanged. Rules were designed around observed source templates, so agreement
on these reports measures consistency, not generalization.

The real sample contains the ten fixed candidates and seven additional reports.
Synthetic fixtures cover all four ATC/TCAS observation combinations, missing
statements, alerts versus detection, unspecified radar, an original spelling
error, conflicting claims, questions/hypotheticals, another observed object,
unhandled paraphrases and evidence from different incidents. Fixtures are clearly
synthetic and never count as archival documents or retrieval gains.

## Checker and provenance

The diagnostic extracts four distinct fields:

- ATC observation: observed / not observed / not stated / conflict.
- TCAS observation: the same four states.
- TCAS alert: reported / not reported / not stated / conflict.
- Unspecified radar observation: kept separate from explicitly named ATC radar.

Only narrowly recognized explicit sentence patterns assign a state. Missing text
does not imply a negative observation; a TCAS RA does not imply a UAP was detected
on TCAS; absent alerts do not imply absent detection. Generic radar statements
are not silently assigned to ATC. Recognition of source spelling `OBERSVED` is
explicit in the diagnostic rule; source text is never corrected.

Every recognized statement retains raw chunk character offsets, an exact quote,
original PDF page offsets and its rule index. All 17 extracted real-source
evidence spans were verified against unchanged chunk and page substrings. The
checker scanned all 57 narratives, but state metrics use only the 17 annotated
reports; the others remain unreviewed for this evaluation.

Structured sensor requirements are supplied explicitly for five diagnostic
queries. There is no automatic natural-language query parser. A candidate is
supported only when all required clauses have explicit matching evidence.
Other outcomes distinguish contradiction, insufficient evidence and conflict.
Support-only results retain MiniLM order among supported candidates and never
fill remaining slots with unsupported reports.

## Fixed-pool experiment

The current `aviation-v1` glossary is retained. Retrieve the original Q21 once
using narrative-plus-sentence retrieval, MiniLM, ten candidates,
`follow-flights-v1`, `reviewed-spacing-v1` and the `aviation-v1` hint. The follow
policy/hints do not trigger on Q21. The pool and baseline MiniLM scores reproduce
the saved best-configuration Q21 run. Freeze all ten full parent chunks; score
the five diagnostic questions with MiniLM, then apply the explicit evidence check.
No probe query performs first-stage retrieval and no candidate is injected.

| Requested relationship | MiniLM first result | Explicitly supported results in fixed pool |
|---|---|---|
| ATC observed; TCAS not observed (original Q21) | 237UAP00606.pdf: ATC observation absent | 237UAP00611.pdf, page 1 |
| TCAS observed; ATC not observed | 237UAP00606.pdf: TCAS not stated | None |
| Both observed | 237UAP00611.pdf: TCAS observation absent | None |
| Neither observed | 237UAP00611.pdf: ATC observation present | None |
| TCAS alert received; ATC radar observation absent | 237UAP00632.pdf: supports both clauses | 237UAP00632.pdf, page 1 |

The Q21 support is ninth under MiniLM and the only candidate passing its two
evidence requirements. The checker classifies seven of the ten candidates as
contradictory and two as insufficient; the fifth MiniLM result says radar
observation was absent but does not explicitly name ATC, so it is treated
conservatively as insufficient. For the literal reverse, 00611 contradicts both
required sensor states; the other nine candidates lack enough explicit evidence.
00632's alert evidence does not make it a positive label for TCAS UAP detection.

“None” means no supported candidate in this fixed pool. It is not a claim that no
such report exists in the full archive. This is a support-only diagnostic, not a
new production ranking algorithm or a 26/26 benchmark result.

## Evaluation results and failures

| Measure | Real reports | Synthetic fixtures |
|---|---:|---:|
| Cases | 17 | 17 |
| Entire four-field state annotation matched | 17/17 | 15/17 |
| Individual field values matched | 68/68 | 65/68 |
| Five-query outcomes matched annotated states and explicit fixture expectations | 85/85 | 77/85 |

Outcome expectations are computed from the manually annotated sensor states,
with an explicit same-incident override for the cross-incident fixture. They are
not independently human-adjudicated relevance judgments.

The synthetic failures are material:

1. **Paraphrase:** `ATC radar tracked the object. TCAS showed no target.` Both
   statements are missed, yielding insufficient evidence rather than support.
2. **Negation placement:** `No UAP was observed on ATC radar. UAP was observed on
   TCAS.` The first clause is missed, so the literal reverse is not recovered.
3. **Different incidents:** `FIRST INCIDENT. UAP observed on ATC radar. SECOND
   INCIDENT. UAP not observed on TCAS.` The extracted document-level states are
   individually correct, but their conjunction falsely passes Q21. These clauses
   do not establish the requested relationship within one encounter.

The first two cases account for seven outcome mismatches across the five query
types. The third adds one false support. All four direct positive/negative
combinations, missing-field cases, alert/detection distinction, generic radar,
conflicting statements, question/hypothetical cases and wrong-object fixture
behave as expected in their narrowly tested forms. This does not establish
coverage of arbitrary language, quotations or attribution.

## Implications and next work

Explicit clause checks can separate the evidence needed by this question more
reliably than the tested generic relevance ordering on the source templates
reviewed here. They also expose uncertainty instead of inferring absent sensor
observations. But a narrow rule set has recall limitations and document-level
aggregation can create false support.

Next, group evidence by encounter/subject before combining clauses, and make the
cross-incident fixture a required rejection case. Expand independently reviewed
wording/attribution challenges and obtain human review of the real annotations.
Only then compare a broader extractor or alternative reranker on these cases and
all 26 unchanged questions. Do not add a question-specific production filter or
claim benchmark improvement from this focused experiment.

## Integrity and artifacts

Before/after fingerprints match all nine database tables, application code,
migrations, dependency files, README/decisions, benchmark bytes and all 57
original PDF hashes. All source chunk/page substrings and local original-PDF
references were verified. The actual runs comprise 57 narrative scans, 34
annotated real/synthetic cases, five requirement checks per case, and 50 fresh
fixed-pool query/passage MiniLM scores, in addition to the baseline API control.
Expected diagnostic mismatches are recorded rather than hidden or asserted away.
No production code, defaults, glossary, index, source or existing relevance label
changed; no database-writing application tests ran.

- [Experiment runner](diagnostics/q21/sensor_evidence_experiment.py)
- [Bounded diagnostic evidence rules](diagnostics/q21/sensor_evidence.py)
- [Reviewable annotations and synthetic fixtures](diagnostics/q21/sensor_evidence_labels.json)
- [Complete results, raw evidence spans, rankings, failures and integrity audit](results/q21-sensor-evidence-20261107T131013320425Z/results.json)

Run `uv run python benchmarks/diagnostics/q21/sensor_evidence_experiment.py` from
the repository root. It creates a new Git-ignored result directory and requires
the saved baseline referenced in the script.
