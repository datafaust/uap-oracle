# Benchmark questions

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
