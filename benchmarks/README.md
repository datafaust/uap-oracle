# Benchmark questions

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


**Bounded candidate diagnostic complete:** the [frozen BM25/vector design](hybrid-candidate-design-20261109.md)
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

[faa_questions.json](faa_questions.json) contains 26 draft questions for the current
57-PDF FAA batch. All 26 are retained for user review before selecting the final
25. The initial run uses all 26 without changing labels. See
[baseline-001.md](baseline-001.md) for actual results and review notes.

The current dataset is draft-v2: five additional source labels for questions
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
