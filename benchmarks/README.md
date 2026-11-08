# Benchmark questions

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
