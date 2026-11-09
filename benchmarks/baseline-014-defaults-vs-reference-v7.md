# API defaults versus optional reference, v7 — 2026-11-08

Two fresh 50-question runs on the same token-safe FAA index find **30/50
known-source hits @5 under API defaults versus 42/50 under the optional
reference**. The reference gains thirteen questions and loses Q22. It is
substantially slower. No application defaults, labels, models or index changed.

These are development-set known-source measurements, not search precision,
exhaustive recall, answer accuracy or fresh-query generalization. Unlisted
sources remain unjudged. The reference bundles several options, so this
comparison does not isolate the effect of reranking or sentence retrieval.

## Frozen inputs and method

- Dataset: immutable [v7](faa_questions_v7.json), fifty questions and 72 source/page
  records; SHA-256 `88aad877281b4fc4f1648f463d6ee073820dc34c156953a6bf3baa1ae46b0914`.
- Corpus: 575 documents, 576 PDF pages, 578 parents, 2,248 stored sentences.
  Both runs have identical complete corpus snapshots and dataset hashes.
- Embeddings: `BAAI/bge-small-en-v1.5`, 384 dimensions,
  `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
- Representations: `page-aware-narrative-token-v3` and
  `punctuation-token-safe-v2`. MiniLM revision remains
  `a09144355adeed5f58c8ed011d209bf8ee5a1fec`.
- Five unique returned documents, collection filter `nara-493468575`, no
  similarity threshold; neighboring context off in both arms.
- Existing evaluator invokes the same API search function in process. Models
  and both paths receive three untimed warmups per arm, then defaults and
  reference each run once in dataset order. Citation checks and the token audit
  are outside timed queries. No token-capture instrumentation is installed.

| Setting | API defaults | Optional reference |
|---|---|---|
| Glossary | aviation-v1 | aviation-v1 |
| Retrieval | narrative | narrative-sentences |
| Reranker | off | minilm-v1 |
| Candidate depth | inactive | 10 per formulation |
| Query policy | off | follow-flights-v1 |
| Text view | original | reviewed-spacing-v1 |
| Query hint | off | aviation-v1 |

Defaults were read from the actual search function signature before scoring.
The reference preparation matches baseline 013; all fifty final filename
orderings reproduce that historical reference. The latest label additions
explain its 42/50 versus the earlier v4 39/50, not a retrieval change.

## Measured results

| Measure | Defaults | Reference |
|---|---:|---:|
| Known-source hits @1 | 19/50 (38%) | 39/50 (78%) |
| Known-source hits @3 | 25/50 (50%) | 42/50 (84%) |
| Known-source hits @5 | **30/50 (60%)** | **42/50 (84%)** |
| MRR @5 | .4550 | .8067 |
| Mean known-source coverage @5 | 51.67% | 67.50% |
| Existing questions Q1–26, hits @5 | 11/26 | 20/26 |
| Newer questions Q27–50, hits @5 | 19/24 | 22/24 |
| Search errors | 0 | 0 |
| Warm in-process median | 35.98 ms | 881.72 ms |
| Warm in-process mean | 36.37 ms | 921.82 ms |
| Warm in-process p95 | 40.90 ms | 1,083.54 ms |

The reference's candidate union contains a known source for 43/50 questions;
42 survive into five. Candidate positions in a multi-query union are not
relevance ranks. Defaults have no reranker candidate stage in this run.

Latency is observational: one sequential pass per arm, no HTTP transport,
concurrency, controlled load, repeated timing sample or randomized arm order.
Model/cache initialization is excluded. A short unit-test run briefly overlapped
the reference pass; timings do not establish a precise production speed ratio.

## Gains, regressions and passage support

Reference gains @5: **Q1/Q6/Q7/Q8/Q11/Q14/Q15/Q18/Q19/Q26/Q29/Q34/Q37**.
The only hit loss is **Q22**, rank three under defaults and outside five under
the reference. Common misses: **Q2/Q3/Q20/Q24/Q25/Q36/Q40**. Full fifty-question
rank comparisons and result lists are retained in the comparison artifact.

Q22's default first result, 00374, explicitly reports receiving a TCAS RA;
accepted source 00632 is third and also explicitly reports alerts. The reference
returns passages about radar absence and sightings without explicit received
alerts. This is a substantive relevance regression, not just a label mismatch.
It reproduces the previously diagnosed demotion of alert evidence by MiniLM.
00374 remains unjudged under the frozen v7 labels.

Exact accepted-quote checks pass for **31/32** matched source/page records under
defaults and **43/44** under reference. At least one complete accepted evidence
record is present for **29/50 versus 41/50 questions**. These checks supplement
filename/page matching; they are not human passage grades or Precision@5.

Both quote-check exceptions are **Q38**, document 00010 page one. Defaults
select the initial UFO-shaped-balloon account but omit the safe-at-home update.
Reference selects the safe-at-home update but omits the initial UFO-shaped
description. Both correctly identify the PDF, yet neither primary passage
contains the complete conjunction. Existing optional adjacent context addresses
this within-document gap, but was not enabled or newly scored here.

**Q46** returns document 00115 at rank one in both arms, covering pages one
and two, with the location narrative and attachment filenames intact. No new
human judgments, label amendments or visual PDF review occurred.

## Integrity and verification

- Whole-index token audit passes: 578 parents, 2,248 stored sentences, 578 derived
  parents and 2,249 derived sentences. No oversized supported input or search
  overflow error. This run does not independently capture every inference token
  sequence; that instrumentation belongs to the earlier baseline 013.
- Verified all **500 returned passages** and reference candidate citations:
  **1,006 returned/candidate references**, with chunk/document/page/source identity,
  reconstructed original-page character spans and asset hashes.
- Across arms, **268 distinct original PDF asset routes** return HTTP 200 with
  matching hashes. Fresh native extraction agrees with stored text for all
  **269 pages** of those assets. Collection and nullable document URLs match
  stored provenance separately.
- Before/after fingerprints match for all nine database tables, original assets,
  raw inputs and protected application/configuration/dependency files. Dataset
  and comparison-script hashes remain fixed. Evaluator corpus checks pass.
- Current unit suite: **86 passed, three database integration tests skipped**;
  one existing FastAPI/HTTPX deprecation warning. No database tests or ingestion
  rerun were performed for this measurement task.

## Disposition

Keep defaults unchanged. The optional reference is a strong development-set
candidate for the richer search experience, but it has a real Q22 regression,
incomplete Q38 context, higher latency and development-tuned preparation.
Neither a default promotion nor more query-specific hints follows from this run.

Next freeze twenty fresh human-authored, source-verified questions and blindly
grade top-five passages from these same two configurations. Record full,
partial and unsupported passages, with context completeness checked separately.
Use that bounded checkpoint to choose the application profile before investing
in the full alternative-reranker study.

## Artifacts and reproduction

```sh
uv run python benchmarks/diagnostics/baseline_v3/compare_defaults_v7.py
```

The wrapper reuses the existing baseline-013 state/citation helper; it requires
the current local database, original PDFs, cached models and the historical
artifacts referenced by that helper. No historical 176-document database is
needed. New runs get separate timestamped directories; generated artifacts and
bulk inputs remain Git-ignored. Source-backed real rankings and human labels
stay separate from synthetic controls.

- [Frozen manifest](results/defaults-vs-reference-v7/20261109T012444061138Z/manifest.json)
- [Defaults run](results/defaults-vs-reference-v7/20261109T012444061138Z/defaults/20261109T012450663829Z/results.json)
- [Reference run](results/defaults-vs-reference-v7/20261109T012444061138Z/reference/20261109T012452576974Z/results.json)
- [Comparison, citation checks, evidence checks and state fingerprints](results/defaults-vs-reference-v7/20261109T012444061138Z/comparison.json)
- [Whole-index token audit](results/defaults-vs-reference-v7/20261109T012444061138Z/token-audit.json)
- [Executable wrapper](diagnostics/baseline_v3/compare_defaults_v7.py)

Execution began November 9 UTC / November 8 locally. Exact run subdirectories,
model identities, raw scores, passages and grouped measurements are preserved
in `comparison.json` and each arm's `results.json` and `summary.md`.
