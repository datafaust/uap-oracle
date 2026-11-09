# Next actions after full FAA ingestion — 2026-11-08

> Historical review snapshot. Token-safe indexing, later label reviews, the
> twenty-question passage review and opt-in hybrid integration are now complete.
> See [the current documentation map](README.md) for supported paths and remaining
> handoff gaps. The original findings and ordered backlog below are preserved;
> they are not a current instruction to run further experiments.

Prioritize token-safe indexing and human relevance review, then measure retrieval
again before changing candidate generation or ranking. The supplied corpus is
imported and audited; another ingestion expansion is no longer the next step.

## Review findings

- **Ingestion has strong local evidence.** The [ingestion report](full-corpus-ingestion-20261108.md)
  and saved audit record 575 documents/assets, 576 pages/chunks/parent vectors,
  2,246 sentence vectors, no failures, unchanged-data repeatability and preserved
  original 176-document records. Matching the series count does not establish
  completeness against an authoritative item manifest; none was supplied.
- **A real correctness defect remains.** Report 00153 has a 732-token parent
  and 599-token sentence, both clipped to 512 during embedding. A focused search
  succeeds without reranking but returns HTTP 422 with MiniLM. In
  [embeddings.py](../src/uap_oracle/embeddings.py), `embed()` validates dimensions
  only; [chunk.py](../src/uap_oracle/chunk.py) splits by characters and
  [sentences.py](../src/uap_oracle/sentences.py) by punctuation. The reranker
  explicitly rejects oversized query/passage pairs.
- **The benchmark decline needs relevance judgments.** The [frozen comparison](../benchmarks/baseline-011-full-575.md)
  records 42→29/50 known-source hits @5, with existing questions 20→8/26 and new
  questions 22→21/24. Saved results confirm 21 final misses: 18 without a labeled
  candidate, three with labeled candidates demoted below five (Q5/Q22/Q26).
  Unjudged alternative sources prevent treating this as a 26-point drop in
  relevance or answer accuracy. None of these 50 searches errored; token overflow
  does not explain this measured decline.
- **More candidates and another tested reranker are not demonstrated fixes.**
  On 176 PDFs, [dense-preserving union](../benchmarks/hybrid-union-results-20261108.md)
  increased candidate hits 22→24/26 but decreased final hits 20→18/26. Dense20
  reached 17/26. The [tested BGE INT8 alternative](../benchmarks/expanded-reranker-comparison-20261107.md)
  retained relationship failures and had much higher measured CPU latency.
  These experiments do not establish their performance on 575 PDFs.

## Ordered backlog

### 1. P0 — Make parent and sentence representations token-safe

**Implemented and verified:** see the [token-safe upgrade report](token-safe-indexing-20261108.md).
The live 575-document index was rebuilt, audited and repeated successfully.
The backlog below records the original acceptance criteria.

**Deliverable:** a versioned representation change and a corpus-wide token audit.

- Count with each actual model tokenizer, with truncation disabled for auditing
  and special tokens included. Use deterministic, source-preserving boundaries;
  split overlong sentences as necessary and retain exact page/character spans.
- Budget separately for BGE document input and MiniLM query/passage pairs.
  A 512-token embedding chunk does not leave room for a reranker query. Define
  the supported query budget and overflow behavior explicitly; validate prepared
  queries after glossary/hints/formulations, plus derived spacing inputs.
- Add an explicit embedding overflow check so a dimension-valid vector cannot
  silently certify full input coverage. Retain the reranker's no-truncation guard.
- Version affected chunk/sentence settings and record tokenizer/model identities
  and budgets. Preserve PDFs, page text and document/asset identities. Snapshot
  the current database and artifacts before rebuilding: the current importer
  replaces old chunks and cascades sentence deletion.

**Done when:** every indexed parent/sentence input fits its tokenizer budget;
00153's complete selected narrative is represented through traceable spans;
the recorded balloon/basket query succeeds with reranking and valid citations;
boundary, long unpunctuated, multi-page and derived-input fixtures pass; an
unchanged rerun leaves data unchanged. Audit actual runtime inputs, not only
configured limits. Keep model selection and query rules fixed for this change.

### 2. P1 — Prepare a human relevance review pool before retrieval tuning

**Deliverable:** a review packet and separately versioned judgments.

- Start with the 13 lost hits and all 21 current misses. Pool saved 176- and
  575-corpus top results and candidate sources, including the ten plausible
  alternatives listed in baseline 011. Review the complete top five across
  all 50 questions before reporting precision @5.
- For each query/source, capture filename, PDF page, exact supporting span,
  relevance criteria, judgment (full/partial/nonrelevant/unjudged), reviewer
  and rationale. Check conjunctions, observer roles, negation and sensor direction
  against PDFs. Assistant suggestions remain proposals until reviewed.
- Retain archival identities for repeated narratives. Flag repeated reports for
  review rather than counting separate assets as independent witnesses or
  automatically merging them into events.
- Preserve v3 bytes and historical runs. Publish reviewed labels as a new dataset
  version and score the same saved rankings under both label versions where
  possible. Separate label changes from effects of the token-safe index.

**Done when:** the priority pool has recorded human judgments and disputed cases;
remaining unjudged results are explicit; revised scores are reproducible without
overwriting the original 29/50 measurement. Review can proceed while action 1 is
implemented using saved results and original PDFs.

### 3. P1 — Measure the corrected index and the actual API defaults

**Deliverable:** a new full-corpus comparison with fixed labels and settings.

- Re-run frozen v3 on the token-safe index using the exact optional reference
  settings from baseline 011. Compare all 50 plus the existing/new groups.
- Also measure the actual default configuration. The current reference enables
  optional sentence retrieval, MiniLM, query policy, spacing and hints; its 58%
  known-source hit rate is not a measurement of default API behavior.
- Report search errors, candidate membership, final known-source hits/MRR,
  token coverage and citation integrity. Add judged relevance metrics only after
  action 2, retaining unjudged coverage and the original-label results.
- Review passage support as well as filename/page hits. The evaluator's
  `label_ranks()` accepts any result covering a labeled page, which cannot prove
  that a returned fragment contains the evidence after finer splitting. Check
  Q46's two-page conjunction and 00153's multiple chunks explicitly.

**Done when:** both configurations have saved runs with source/model/version
fingerprints, explained per-question changes, no silent truncation and verified
returned citations. Assess any relevance regressions; no target score is assumed.

### 4. P1 — Establish fresh human-reviewed evaluation before more experiments

**Deliverable:** approximately 15–20 realistic new queries with supporting pages,
answerability and explicit relevance criteria, frozen before tuning.

Cover ordinary information needs plus roles, sensor relationships, negative
statements, multi-page evidence and long reports. Include unsupported requests
as a separate diagnostic set; the current evaluator requires a supporting label
and does not support no-positive-label questions. Do not infer an abstention
threshold from raw cosine or reranker scores.

**Done when:** the first untouched run is saved, development and holdout results
are separated, and paraphrases/repeated reports are identified. Q27–50 were
source-derived and already evaluated; they are no longer an untouched holdout.

### 5. P2 — Close reproducibility and index-completeness gaps

**Deliverable:** a portable evidence bundle and a clean-setup verification record.

- Export essential saved runs, review judgments, token audits and input/model
  manifests to a documented durable location with hashes. `benchmarks/results/`
  is Git-ignored, and several scripts require prior local artifacts or the old
  176-document database. A clean checkout cannot reproduce those historical
  states from the report links alone. Keep bulk assets/caches out of Git.
- Promote the needed ingestion/citation/token checks from one-off diagnostic
  scripts into a reusable audit command. Reproduce setup, migrations, ingestion,
  repeat ingestion and HTTP search/asset recovery against a separate database.
- Fix partial parent-vector recovery: `import_one()` currently skips rebuilding
  parents when **any** current-model parent embedding exists. A multi-chunk
  document missing one vector can remain incomplete while ingestion skips it.
  Require complete expected coverage or repair missing vectors, with an isolated
  regression test and repeat check.
- Refresh stale README references to the 57-report corpus and historical maximum
  pair length; distinguish history from current limits. Mark the overview's
  pre-implementation status as historical while preserving its project intent.

**Done when:** an operator can recreate the current state from documented inputs,
run audits without undocumented historical files, and repair a deliberately
incomplete multi-chunk index. Run database integration checks in isolation and
map evidence to the overview's Phase 1 acceptance checklist.

### 6. P2 — Revisit retrieval only after the evaluation is trustworthy

Use reviewed misses to choose one bounded experiment at a time: candidate
generation if relevant evidence is absent, ranking if it is present but demoted,
or context selection if the returned chunk omits necessary support. Compare a
dense control and explicit workload budget on the same corpus and judgments.
Retain role/negation/sensor reversal probes; synthetic cases stay separately
reported. Predeclare promotion criteria and assess both relevance and latency.

Keep wider pools, hybrid retrieval and alternate rerankers experimental until
they demonstrate a final-result benefit. Continue to defer generated answers,
frontend/cloud work, GraphRAG and MCP under Phase 1 scope.

## Verification performed for this review

Read the overview, repository guidance, both requested reports, README,
decisions/work log, relevant retrieval experiments, ingestion/chunking/embedding/
sentence/reranking/evaluation/API code and tests. Cross-checked headline counts,
overflow evidence and miss classifications against saved local JSON artifacts.
Ran `uv run pytest -q`: **50 passed, 2 skipped**; the skipped tests require
`UAP_TEST_DB=1`. The real Tesseract fixture passed. One FastAPI/HTTPX deprecation
warning was reported. This review did not rerun ingestion, benchmark inference,
database integration checks, full asset audits or visual PDF comparisons; those
remain evidence from the referenced earlier runs. No application behavior,
labels, source files or database state changed for this review.
