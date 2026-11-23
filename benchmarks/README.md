# Benchmark questions and evidence

Start with [REGRESSION.md](REGRESSION.md) for frozen inputs, completed judgments,
application commands and verification prerequisites. Reviewed questions are
regression data, not an untouched holdout or a prompt to resume tuning.

| Material | Current role |
| --- | --- |
| `multi_library/` | [15-question FAA + Blue Book RAG baseline](../docs/multi-library-rag-evaluation-20261123.md): frozen source-reviewed expectations, sequential observer/scorer, judgments and metrics |
| `faa_questions_v7.json` | Fifty-question development regression set; earlier label versions stay unchanged |
| `faa_questions_fresh_v2.json` | Twenty user-accepted, subsequently reviewed/exposed regression questions |
| `reviews/`, `artifacts/` | Exact-passage judgments, history and checksummed saved evidence |
| `diagnostics/` | Historical experiments and selected reproduction helpers; no runtime imports |
| Dated reports, `proposals/`, earlier question versions | Historical findings and selection history, not current action items |

Application entry points live in `src/uap_oracle/`; use `uap evaluate` for
known-source regression runs. The benchmark scripts are not a second supported
search service. Files stay in place to preserve report links and hashes.

## Current integration and completed review

**Optional hybrid mode integrated:** `search_mode=hybrid-v1` on the local API and
`uap evaluate --search-mode hybrid-v1` select the evaluated fixed pipeline.
[Integration notes](../docs/hybrid-search-mode-20261109.md) document usage and limits.
The regression pass reproduces all twenty saved outputs for defaults, optional
reference and hybrid, with matching hybrid model inputs and verified citations.
This is implementation equivalence, not a new quality study. Existing defaults
and all historical benchmark/judgment artifacts remain unchanged.


**Completed hybrid passage comparison:** the [judged report](hybrid-candidate-judged-results-20261109.md)
incorporates all **55/55 new user-confirmed cards**, alongside the unchanged original
judgments. Versus the optional reference, full-support Precision@5 improves **16%→23%**
and questions with full support **11→14/20**: ordinary **6→8/10**, harder **5→6/10**.
Common-pool nDCG is **.6997→.8283** (219 reviewed pairs; Q4/Q11 undefined for both).
Q7/Q12 fall from first to fourth; harder MRR and nDCG decline slightly. Review was
assistant-assisted and configuration-masked, not independent unaided adjudication.
Recommendation: keep hybrid as the stronger development candidate; validate the fixed
method on fresh human-authored questions before promoting it to production/defaults.
No new retrieval, tuning or production change. [Scorer](diagnostics/hybrid_v1/score_completed.py),
[confirmed labels](reviews/hybrid-v1-20261109T164821038655Z/human-judgments.json),
[durable scoring bundle](artifacts/hybrid-v1-scored-20261109T173146628160Z.tar.gz) and
[checksums](artifacts/hybrid-v1-scored-20261109T173146628160Z.sha256).
The preliminary experiment and review-completion documents below remain historical snapshots.


## Historical reports and selection history

The entries below preserve earlier measurements and recommendations in sequence.
Pending-review, next-step and adoption wording describes the dated snapshot;
the completed review and opt-in integration above supersede those statuses.
The dates/corpora/label versions matter: scores below are not all current-index
measurements and must not be combined.

**Bounded candidate diagnostic complete (pre-review snapshot):** the [frozen BM25/vector design](hybrid-candidate-design-20261109.md)
and [preliminary report](hybrid-candidate-preliminary-20261109.md) compare the unchanged
optional reference with BM25/vector RRF, fixed ten-document reranker budget.
Complete accepted evidence improves **4→7/10 ordinary, 5→6/10 harder, 9→13/20 overall**
in both candidates and top five, with no lost known-source @5 hits. Q7/Q12 regress
from rank 1→4; warm in-process median rises 822→891 ms. No search/token/citation
failures or repetition variability. **55 new pairs need human-confirmed grades**;
final comparative relevance scoring and adoption conclusions remain pending.
Use the [masked packet](reviews/hybrid-v1-20261109T164821038655Z/packet.md), keeping the
[private mapping](reviews/hybrid-v1-20261109T164821038655Z/mapping-private.json) separate.
The [handoff](reviews/hybrid-v1-20261109T164821038655Z/handoff.json) defines exact judgment
reuse and the common 219-pair reviewed pool. These twenty questions are exposed
regression data; production behavior is unchanged. Reproduce only this frozen arm pair:

```sh
HF_HUB_OFFLINE=1 uv run python benchmarks/diagnostics/hybrid_v1/run.py
uv run python benchmarks/diagnostics/hybrid_v1/verify_saved.py \
  --run benchmarks/results/hybrid-v1/20261109T164821038655Z
```

The [checksummed bundle](artifacts/hybrid-v1-20261109T164821038655Z.tar.gz) preserves
raw responses, branch/model-input traces, fingerprints, code and review files outside
ignored results, excluding PDFs/model weights; [checksums](artifacts/hybrid-v1-20261109T164821038655Z.sha256).


**Finalized new evaluation set:** [fresh evaluation v2](faa_questions_fresh_v2.json)
contains twenty user-accepted questions: ordinary searches **1–10** and harder
relationship/constraint searches **11–20**. Exact evidence, page references,
original/asset hashes and available character spans are verified. Q11 counts
lights rather than presumed objects; Q20 uses 00521's same-aircraft
stationary-to-moving update, replacing the exposed 00153 basket/string proposal.
The input SHA-256 is
`c20e54402c2f8d8795d03cbf152afa482c53e15cd966830bbba036be4c6dbb4a`.
Preserve these bytes for comparisons; version future changes.

**First evaluation complete:** [fresh-v2 defaults/reference report](baseline-015-fresh-v2-defaults-vs-reference-20261109.md)
measures **8/20 versus 9/20 known-source hits @5**. Ordinary searches improve
3/10→4/10; harder searches remain 5/10. Reference gains Q2/Q7 and loses Q1.
Five alternating repetitions have identical rankings; warm in-process p50/p95
are 36.45/41.00 ms versus 822.81/956.50 ms. No search/token/citation failures;
defaults and index unchanged. The [164-card blinded packet](reviews/fresh-v2-20261109T151845030197Z/packet.md)
now has **164/164 user-confirmed judgments**. The separate
[completed relevance review](fresh-v2-judged-review-20261109.md) measures
full-support Precision@5 **15%/16%** and questions with a full result **12/20 versus
11/20** for defaults/reference. Review was assistant-assisted and configuration-masked;
full and partial support are scored separately. Keep defaults unchanged.
The report links complete raw runs, a durable checksummed archive and reproduction
commands. Keep ordinary/harder/all-twenty groups separate from the unchanged
fifty-question development benchmark. This set is
source-derived and informed by earlier work, not an independent traffic holdout.
Frozen source labels remain non-exhaustive and unchanged; separately confirmed
passage grades include relevant alternatives. Filename/page hits alone do not
establish full support. The initial known-source report remains historical.

The [ordinary-only v1](faa_questions_fresh_v1.json),
[harder proposal v1](proposals/faa_questions_fresh_challenges_v1.json), and
[harder proposal v2 with exact source review packet](proposals/faa_questions_fresh_challenges_v2.md)
remain unchanged as selection history. Their pending statuses describe those
earlier snapshots; the combined v2 records final user acceptance.

**Latest full-corpus measurement:** [v7 API defaults versus optional reference](baseline-014-defaults-vs-reference-v7.md)
scores **30/50 versus 42/50 known-source hits @5**, with thirteen gains and Q22
as the sole loss. Warm in-process medians are about 36/882 ms, with single-pass
timing limitations. Both runs have zero search errors; 500 returned passages,
candidate citations and 268 distinct PDF asset routes verify. Q38 lacks complete
evidence in either primary passage. Labels remain incomplete development data;
defaults stay unchanged pending fresh human passage evaluation.

**Proposed broader evaluation:** [reranker/relevance protocol](reranker-relevance-evaluation-design-20261108.md)
defines separate semantic, judged real-ranking and end-to-end tracks, MiniLM/
cached BGE comparisons, batching preflight, balanced positive/negative pools,
human judgments/fresh queries, explicit proposed gates and a 10/20 depth matrix.
The [input inventory](reranker-relevance-evaluation-manifest-20261108.json) hashes
72 recent synthetic cases, legacy inputs, v7 and both cached model weights.
The broader alternative-reranker study remains design only: normalized controls,
graded runner and alternative-model scoring remain to implement. The separate
fresh-v2 two-configuration comparison and blinded top-five packet above are now
complete. The broader alternative-model study itself has no completed model
comparison; the opt-in hybrid integration above is a separate completed change.

**Q40 color/pulsation screen:** [frozen depth-fifteen controls](q40-conjunction-screen-results-20261108.md)
fail despite exact reproduction of source 00108 first. All sixteen unsupported
synthetic cases rank first separately; four valid positives enter five but win
only 14/32 matched comparisons. Separate white/orange groups both pulsating
together count as positive. All 315 runtime pairs/fifteen assets verify, shared
scores stay exact, and production state is unchanged. Broader evaluation is next.

**Q3 temporal/conjunction controls:** [frozen depth-twenty screen](q3-temporal-screen-results-20261108.md)
fails despite exact reproduction of all twenty scores and real source at rank
one. All fourteen unsupported synthetic cases rank first separately; positives
beat only 2/14 matched negatives. All 340 actual pairs/twenty assets verify and
nineteen real competitor scores remain exact. Source recovery stands, but does
not establish semantic discrimination; retain defaults and defer narrow Q3 tuning.

**Q3 depth 10 versus 20:** [actual API comparison](q3-candidate-depth-results-20261108.md)
recovers original 00005 (initial rank 19) at **final rank one** with depth twenty.
The control and all ten shared scores remain exact; all five final documents
come from newly admitted candidates. Twenty source assets and 30 actual
untruncated token pairs verify. No default change or aggregate score claim;
temporal/conjunction screening is the next recommended diagnostic.

**Q3 initial audit:** [supporting chunk, final five and representation ranks](q3-initial-audit-20261108.md)
locate original 00005 at combined/sentence rank **19/575**, parent rank 14.
The complete alternating-motion sequence is intact in one 30-token sentence;
all ten initial winners are partial-feature sentences. Layout/source/token checks
pass. Recommend a frozen depth-10-versus-20 test, final five fixed; no new
reranking or intervention ran. All ranks/top-ten scores and eleven assets verify.

**Q24 Navy/USN diagnosis:** [controlled results and role/conjunction screen](q24-navy-terminology-results-20261108.md)
move real source 00626 from rank 8→6 with a query definition, or **8→1** with
uniform derived passage expansion. Neither passes: unsupported top-five cases
are 13/14, 13/14 and 14/14; matched positives win only 2/14, 6/14 and 4/14.
Passage expansion newly promotes a wrong-size case. All 561 actual token pairs
and source/state checks pass. No production change; defer narrow Q24 tuning.

**Q24 forced-pool check:** [two-call results](q24-forced-pool-results-20261108.md)
place supporting 00626 **eighth of eleven**, logit -2.573311, after unchanged
manual inclusion. Control and all ten shared scores reproduce exactly; final
five remain identical. Q24 has both candidate and conditional ranking failures.
All 21 runtime pairs and eleven source assets verify. A separate Navy/USN
terminology and role/conjunction diagnostic is recommended; no production change.

**Q24 initial audit:** [source, final five and representation ranks](q24-initial-audit-20261108.md)
locate supporting 00626 at combined rank **75/575**, sentence 15 and parent 223.
All three conditions are intact in one correctly selected narrative sentence;
no layout/truncation loss. Parent competition adds sixty documents above it.
Top-five passages omit the required conjunction. Eleven source assets and all
first-stage ranks/top-ten scores verify. The subsequent forced-pool check is
recorded above; the initial audit itself did not rerank. No production/index/label changes.

**Q36 temporal/negation screen:** [frozen results](q36-temporal-screen-results-20261108.md)
fail despite exact reproduction of the REMARKS source at rank one. All eight
unsupported synthetic cases rank first in separate fixed-pool runs; matched
positives beat only 3/8 negatives. All 121 runtime pairs verify, real competitor
scores/state stay unchanged. Retain the layout finding, defer further Q36
tuning and keep the semantic cases for broader evaluation; no production change.

**Q36 REMARKS-only hypothesis:** [independent layout comparisons](q36-remarks-layout-results-20261108.md)
improve the supporting source from combined rank 253→35 (parent 209→15,
sentence 169→36), and fixed-pool MiniLM rank 8→1. One page matches the uniform
exported-SKYWATCH rule; all ten unaffected reranker scores remain exact.
The source still misses candidate depth ten, so no end-to-end recovery is
claimed. All 41 runtime inputs verify; source/index/defaults/labels unchanged.

**Q36 forced-pool check:** [two-call results](q36-forced-pool-results-20261108.md)
place unchanged supporting 00030 **eighth of eleven** after manual insertion.
The original ten scores reproduce exactly and remain unchanged; final five
stay identical. Q36 has both candidate and conditional ranking limitations.
All 21 runtime pairs and eleven source assets verify; no production/label/index
changes or benchmark recovery. A separate layout comparison is recommended.

**Q36 initial audit:** [source, final five and representation analysis](q36-initial-audit-20261108.md)
locate original 00030 at combined rank 253/575 (parent 209, sentence 169).
Eight candidates win through repeated reporting-center notification text;
the target uses a full-page layout fallback and separates the reassessment into
its own sentence. Source evidence is intact. All first-stage ranks/top-ten
scores and 11 source assets verify; no fresh reranking or intervention.

**Q22 isolated ranking diagnosis:** [fixed-pool results](q22-ranking-results-20261108.md)
reproduce the control exactly. Query definitions recover 00374/00632 at ranks
1/3; uniform passage expansion at 2/3. Both fail the frozen screen: explicit
no-alert statements outrank matched positives, and sensor-only cases newly enter
five. All 342 runtime pairs and ten source citations verify; no production,
label, retrieval/index changes or full-benchmark improvement claim.

**Q40 depth test:** [10 versus 15 candidates](q40-candidate-depth-results-20261108.md)
recovers original 00108 (initial rank 12) at **final rank 1** with depth 15 and
final five fixed. Shared-candidate scores are unchanged; 25 actual token pairs
and all 15 source citations verify. No default change or aggregate benchmark
claim; broader depth evaluation remains separate.

**Q5 semantic-role screen:** [controlled results](q5-semantic-role-results-20261108.md)
show positives above observer-only wording in 3/4 families and above negation
in 4/4. One observer-only statement outranks the positive; all twelve synthetic
cases exceed the real-document top score. The frozen screen fails; no production
change, label/index edits or partial-credit work. Synthetic cases are not sources.

**Q5 original-source diagnosis:** [parent/sentence audit](q5-representation-audit-20261108.md)
reproduces all 575 ranks and finds original 00007 at parent rank 4, sentence
rank 5 and combined rank 7. The correct evidence sentence wins for the target,
but generic observer/reporting sentences score above it. No truncation, source
edits, new reranking, partial-credit work or default changes. A semantic-role
screen is now documented above; no production intervention has been adopted.

**Latest reviewed dataset: [v7](faa_questions_v7.json).** Q5 adds accepted rank-three
source 00312 page 1 alongside original 00007. Rank-five 00300 remains a partial
review proposal outside the positive labels. All previous sources remain; v7
is now scored in [baseline 014](baseline-014-defaults-vs-reference-v7.md).
See the [Q5 decision and grading explanation](../docs/reviews/q5-label-decision-20261108.md).

**Earlier [v6](faa_questions_v6.json) review:** Q14 accepts 00347 page 1
alongside original 00604 page 1. The phenomenon/aircraft wording qualification
and possible parallel-report relationship remain explicit. All v5 labels remain;
v6 has not been scored. See the [Q14 decision](../docs/reviews/q14-label-decision-20261108.md).

**Earlier [v5](faa_questions_v5.json) review:** Q41 accepts
00259 page 1 alongside original 00510 page 1, with the less precise front-position
wording and likely parallel-report qualification retained. All previous labels
remain. V5 has not been scored; historical 39/50 measurements below use v4.
See the [Q41 decision](../docs/reviews/q41-label-decision-20261108.md).

**Latest experiment: [bounded neighboring context](neighbor-context-results-20261108.md).**
Offline replay restores Q38's missing source context with one separately cited
neighbor and 1,576 added characters. Exact evidence coverage rises 40→41/41
matched source/page labels; rankings and the 39/50 hit score stay unchanged.
Eight controlled prototype tests pass. The policy is now integrated as optional
API `context=adjacent`, default off; see the
[production verification](../docs/adjacent-context-api-20261108.md). It preserves
rankings/model inputs and does not change the benchmark hit metric.

**Latest measurement: [token-safe 575-PDF reference](baseline-013-token-safe-575.md).**
One fresh 50-question run scores 29/50 with v3 and 39/50 (78%) with v4, matching
the respective old-index baselines. Zero search errors or observed truncation;
all returned citations verify and protected state is unchanged. Q38's correct
document remains first, but its shorter passage omits the initial UFO-shaped
balloon context. The filename/page hit metric does not detect that limitation.

**Earlier reviewed labels: [v4](faa_questions_v4.json).** The user accepted ten
additional rank-one sources for Q6/Q7/Q8/Q9/Q11/Q15/Q16/Q21/Q23/Q26. Independent
source review agrees, preserving Q9's formation/motion ambiguity, tentative
breakup/Starlink wording and possible parallel-report relationships. All question
text and previous source records are unchanged. The
[label-only rescore](baseline-012-v4-label-rescore.md) credits **39/50 (78%)**
of the unchanged saved 575-document rankings, versus 29/50 with v3. All ten
added sources were already first-ranked. The fresh token-safe run reproduces
those hit counts; v3 and historical scores remain intact. See the
[decision report](../docs/reviews/faa-label-decisions-20261108.md) and
[review packet](../docs/reviews/faa-label-review-20261108.md). Other 95 candidates
in that packet remain unjudged.

**Historical v3 result on 575 PDFs / 576 pages.** The unchanged optional reference on
the same 50 questions yields **29/50 known-source hits @5**, versus 42/50 on
176 PDFs: existing 20→8/26, new 22→21/24, zero search errors. Read the
[full-corpus comparison](baseline-011-full-575.md) before interpreting scores:
several new returned sources support questions but are not labeled. No labels
or settings changed. The [import report](../docs/full-corpus-ingestion-20261108.md)
records verified repeats, source integrity, and a separate long-input token
limitation that did not cause errors in that 50-question run. The subsequent
[token-safe upgrade](../docs/token-safe-indexing-20261108.md) fixed that limitation
and rebuilt the active index; the historical scores do not measure that upgrade.

The combined [v3 dataset](faa_questions_v3.json) contains all 50 questions.
Q1–26 preserve the historical records unchanged; Q27–50 are the user-accepted
proposals. Both input files remain unchanged. The first
[v3 reference baseline](baseline-010-v3-176.md) achieves **42/50 known-source hits
@5** on the unchanged 176 PDFs: **20/26 existing, 22/24 new**, zero errors.
All historical result lists reproduce. New misses are Q36/Q41, both outside the
candidate pool. Report the existing 26, new 24 and all 50 separately from saved
per-question results; custom group summaries are not automatic in the current
evaluator. Labels remain incomplete. Review Q46's two-page conjunction separately
from the standard hit metric, and treat Q28's repeated report as one event.
The first run verified Q46's complete labeled evidence on both returned pages.

[Proposed additional 24 questions](../proposed_questions.json) are numbered
27–50; this file preserves the proposal before user acceptance. All evidence quotes match fresh extraction from
25 original PDFs (26 filename/page references); no retrieval evaluation ran.
The draft records test focus, relevance criteria, source hashes and caveats
for repeated narratives and a two-page attachment question. It is separate
from the active 26-question dataset and is not an independent holdout.

[Dense-preserving candidate union](hybrid-union-results-20261108.md), following
a [frozen design](hybrid-union-design-20261108.md): candidate hits improve
22→24/26 by adding Q20/Q25, but final hits decline 20→18/26 under MiniLM.
Dense20 yields 17/26. Q25 finishes sixth; unchanged common-candidate scores and
the same contradiction screens expose remaining ranking limits. No production
change; all vector candidates preserved.

[Dense/BM25/hybrid experiment](hybrid-176-results-20261108.md), following a
[frozen design](hybrid-176-design-20261108.md): pre-rerank hits @5 are 15/10/19
of 26; after MiniLM 20/13/16. BM25 recovers Q25 at final rank 3, but hybrid's
fused cutoff excludes it at rank 11 and loses four existing hits overall.
Saved contradiction/role screens still fail. No production changes.

[Q25 candidate-depth comparison](q25-candidate-depth-20261108.md) runs original
Q25 through API retrieval/MiniLM with pools 10, 25 and 50. Depth 50 admits the
source at candidate rank 44 but ranks it seventh; all three remain misses @5.
Common-candidate scores are unchanged; no production setting change followed.

[Q25 shape/position queries](q25-query-components-20261108.md) compares three
fixed questions against unchanged parents/sentences. Combined-mode source ranks:
shape-only 106, position-only 36, original 44. Neither component reaches ten;
no production rewrite, label changes or reranking followed.

[Q25 contiguous-window probe](q25-window-probe-20261108.md) adds two-/three-sentence
windows uniformly across 176 documents. The window containing position and shape
slightly improves cosine; source ranks are 49, 39 and 44 for two, three and both
window sizes, versus baseline 44. None reaches ten; no production change.

[Q25 parent/sentence audit](q25-representation-audit-20261108.md) finds the
supporting source at rank 42 parent-only, 21 sentence-only and 44 combined.
Position and cylindrical shape are split across sentences; the parent still
scores highest for the source. No window experiment or production change ran.

**Corpus update (2026-11-07):** the local index now contains 176 PDFs across
177 pages, following ingestion of 119 additional PDFs. The unchanged reference
configuration now achieves **20/26 known-source hits @5**, down from 25/26 on
57 PDFs, with zero search errors. See the
[expanded-corpus comparison](baseline-009-expanded-corpus.md). Earlier benchmark
scores below describe the historical 57-PDF corpus. See the
[ingestion verification](../docs/work-log/2026-11-07.md#expanded-local-corpus-ingestion).

[Q2 expanded-corpus representation diagnostic](q2-expanded-representation-20261107.md)
confirms active spacing correction, compares sentence/parent scoring, and shows
wording sensitivity and synthetic relationship-reversal failures. Diagnostic
only; no index, label or application changes.

[Q14 expanded-corpus control verification](q14-expanded-control-20261107.md)
reproduces all ten reranker scores and confirms the full supporting passage
reaches MiniLM without truncation. Source rank remains 9 before / 7 after
reranking; wording interventions have not yet been tested in this control.

[Q14 one-factor wording tests](q14-wording-conditions-20261107.md) recover the
supporting source at rank 3 with a reranker query hint or rank 4 with ACFT
expansion. Both fail synthetic contradiction screens; formatting has no effect.
No condition was promoted or evaluated across all questions.

[Q20 candidate audit](q20-expanded-candidate-audit-20261107.md) reproduces the
top-ten pool and inspects its winning representations. Nine candidates win
through full parent chunks; several military-related passages do not establish
a fighter pilot as reporter. The supporting USAF/F16 source remains rank 25.

[Q20 military hint on/off](q20-hint-comparison-20261107.md) shows the hint
improves supporting-source rank from 61 to 25, but neither condition reaches
the candidate pool. The military-range/NORAD reports remain final ranks 1–2.

[Q20 abbreviation probe](q20-abbreviation-probe-20261107.md) tests USAF/F16
expansion against fixed competitors. Best hypothetical source rank is 19,
outside ten; synthetic investigator/object cases expose reporter-role confusion.
No substitutions were promoted.

[Q20 parenthetical annotations](q20-parenthetical-probe-20261107.md) improve
the source to hypothetical rank 17 at best; investigator/object contrasts still
outrank it. No annotation passed the screen or was promoted.

[Q20 forced-pool reranking](q20-forced-pool-20261107.md) puts the unchanged
supporting source 8th of 11. All four synthetic role contrasts score higher,
although none enters five. Q20 has both retrieval and reranking limitations.

[Expanded-corpus MiniLM/BGE INT8 comparison](expanded-reranker-comparison-20261107.md)
finds BGE recovers Q14 but fails negation checks, leaves Q20/Q21 outside five,
and costs about 18–23× more warm CPU inference on these fixed pools. No
application model replacement or whole-question benchmark followed.

**Current Q21 disposition:** retain the tested optional 25/26 configuration and
the current glossary; defer further tuning of the remaining known-source miss.
Keep the explicit sensor checker experimental. Broader corpus validation and
fresh human-reviewed queries take priority. See the
[Q21 investigation summary and decision](q21-disposition-20261107.md).

The active index now uses narrative chunks and the API defaults to the
`aviation-v1` query glossary. See
[baseline-003-glossary.md](baseline-003-glossary.md) for the on/off comparison;
`uap evaluate --glossary off` reproduces the narrative-only baseline. See
[baseline-002-narrative.md](baseline-002-narrative.md) for the verified reindex and
new API-path baseline. Earlier full-document results are preserved. The question
dataset remains draft-v2; only the indexed document representation changed.

[faa_questions.json](faa_questions.json) contains 26 draft questions for the historical
57-PDF FAA batch. All 26 are retained for user review before selecting the final
25. The initial run uses all 26 without changing labels. See
[baseline-001.md](baseline-001.md) for actual results and review notes.

That historical dataset is draft-v2: five additional source labels for questions
7, 8, 11, 12, and 16 were explicitly confirmed by the user. Original question
wording and labels are unchanged. The original dataset is preserved in
[versions/faa_questions.v1.json](versions/faa_questions.v1.json). The original
saved search results were rescored without rerunning retrieval; see
[baseline-001-labels-v2.md](baseline-001-labels-v2.md). Labels remain incomplete.

JSON keeps multiple supporting documents and evidence quotes together under each
question. Each entry records its number, exact question, known supporting source
filenames, 1-based PDF pages, and evidence. Optional notes explain relevance or
source uncertainty; `paraphrase_group` identifies related question variants.

The dataset is pending user review. Evidence quotes were checked against stored
extracted page text, preserving capitalization, joined words, and line breaks.
The original PDFs remain authoritative. These labels identify known relevant
sources and are **not exhaustive** (`labels_complete: false`). Unlisted documents
are unjudged, not automatically irrelevant. Document filenames are labels; send
only the `question` text to search.

Review supporting sources and relevance notes before freezing a baseline. Apply
the same relevance criteria across paraphrases. Interpret reported observations
as report assertions, not established findings. Questions 1 and 2 have already
had a related tracking question tested in the conversation; the set is a
development baseline, not an untouched holdout.

## Run retrieval evaluation

With the database running and the collection ingested, run from the repo root:

```sh
uv run uap evaluate --questions benchmarks/faa_questions.json --limit 5
```

The runner calls the existing API search function in process, filtering by the
dataset's collection ID. No API server or LLM is required. It validates source
pages and evidence quotes, verifies all chunks have embeddings for the query
model/version, then runs each question without including filenames in query text.
It makes no database writes and leaves labels unchanged.

Outputs are `benchmarks/results/<UTC timestamp>/results.json` and `summary.md`.
Use `--output-dir` to override the parent directory. Generated results are ignored
by Git; keep selected review reports in this directory. JSON includes the full
question snapshot, file hash, Git state and implementation hashes, corpus file
hashes/counts, extraction/chunking versions, embedding model/version/dimension,
retrieval settings, full ranked passages and source references, and errors.
The runner checks that the corpus metadata/counts are unchanged at the end.

The summary reports known-source hit rates at 1, 3, and 5 (up to the requested
limit), reciprocal rank at the requested limit, and mean per-question coverage
of unique labeled filename/page pairs. A multi-page chunk matches a label when
its page range includes that page. Multiple chunks for one source/page do not
inflate coverage. Search errors are recorded separately, contribute zero to
metrics, and cause a nonzero exit code after results are saved.

These are measures of known labels, not exhaustive recall or answer quality.
Inspect unexpected results for additional relevant sources. Preserve original
runs and version any revised labels rather than overwriting the first baseline.

Keep the question set shared across future retrieval and LLM comparisons. Future
run outputs should record the dataset version/hash, corpus filenames/hashes,
embedding model and revision, extraction/chunking versions, retrieval settings,
and actual results. For future generation runs, also record the LLM, prompt,
generation settings, supplied chunks, answer, and citation review. There are no
LLM evaluations or model-specific directory hierarchies yet.

## Optional sentence representations

The index also stores sentence vectors alongside the retained narratives.
Narrative-only retrieval remains the default. Compare the two modes with:

```sh
uv run uap evaluate --retrieval narrative
uv run uap evaluate --retrieval narrative-sentences
```

Both return five unique documents. The optional mode uses each document's best
narrative or sentence score and returns parent context plus matched-sentence
provenance. See [baseline-004-sentences.md](baseline-004-sentences.md) for the
actual 26-question comparison and regressions; setup/backfill commands are in
[the README](../README.md#optional-narrative--sentence-search).

## Optional cross-encoder reranking

Use `--reranker minilm-v1 --candidate-limit 10` with either retrieval mode to
reorder the top ten candidate reports by relevance to the original question.
Reranking is off by default. The evaluator saves the model revision, original
candidate references/scores, per-source candidate ranks, final scores, and query
latencies alongside ordinary known-source metrics. See
[baseline-005-reranker.md](baseline-005-reranker.md) for the measured comparison
against narrative-plus-sentence search, including Q21's continued failure.

- [Optional follow-only policy verification](baseline-006-follow-policy.md): live
  API runs with separate spacing/policy controls; combined options recover Q2 at
  rank 5, 23/26 hits@5, defaults unchanged.

- [Optional dogfighting hint](baseline-007-dogfighting-hint.md): implementation
  and default-off control; 24/26 hits@5 with current optional settings.

- [Optional combined aviation hints](baseline-008-aviation-hints.md): includes
  experimental military expansion;25/26 hits@5, Q20 third, default off.

- [Q21 controlled glossary comparison](q21-glossary-comparison-20261107.md):
  current/off/no-bundled-RA-TA comparison; removing RA/TA improves Q21 initial
  rank from 7 to 6 but leaves all final top-five lists unchanged. Glossary-off
  loses Q22. No application changes.

- [Q21 fixed-pool reranker query preparation](q21-reranker-preparation-20261107.md):
  five preparations across forward and reversed sensor conditions, same ten
  reports; wording can recover Q21 but every tested preparation fails either
  recovery or contradiction checks. Current glossary and application unchanged.

- [Q21 explicit sensor-evidence experiment](q21-sensor-evidence-20261107.md):
  bounded source-span checks isolate Q21 support in the fixed pool; separate
  synthetic challenges expose paraphrase misses and false conjunction across
  different incidents. Diagnostic only; annotations await human review.
