# Q21 alternative reranker experiment — 2026-11-06

Tested BGE-reranker-v2-m3 INT8 as an alternative to MiniLM, first on the same Q21 contrastive cases and then on all 26 unchanged questions with fixed top-ten candidate pools. BGE improves aggregate early ranking but does not recover Q21, does not pass the sensor-reversal screen, and is much slower on this CPU configuration. It was not added to the application.

## Model and controlled inputs

Alternative: `BAAI/bge-reranker-v2-m3-int8`, supplied by installed FastEmbed 0.9.1. ONNX repository `onnx-community/bge-reranker-v2-m3-ONNX`, pinned revision `6f5ff65298512715a1e669753bc754d2bc8f367b`; file `onnx/model_int8.onnx`, SHA-256 `912fc1215c2dbff6499700534bd8d31253af01573861abbfc43afd1fab6cce5d`. This is a quantized ONNX artifact, not a full-precision evaluation. Model selection was a single preselected alternative, not a model sweep. The [original BAAI model card](https://huggingface.co/BAAI/bge-reranker-v2-m3) describes its query/passage relevance scoring; the [conversion repository](https://huggingface.co/onnx-community/bge-reranker-v2-m3-ONNX) identifies the ONNX source.

Both rerankers used CPUExecutionProvider, two threads, ONNX Runtime 1.22.1, raw output scores and stable retrieval-order ties. MiniLM retains pinned revision `a09144355adeed5f58c8ed011d209bf8ee5a1fec`. Query input is always the original question with no glossary suffixes; first-stage retrieval remains narrative-plus-sentence search with aviation-v1 preparation. No prompt/instruction tuning, question rewriting, source-text repair, new chunks or label changes.

The corpus still has 57 single-page narrative chunks, 57 narrative vectors and 237 sentence vectors. Its snapshot matches the prior MiniLM benchmark. The same ten unique documents were used for each question and both models, with all pool chunk IDs and first-stage query preparation matching the prior saved run. MiniLM raw scores reproduce the prior run within 1e-4. Model initialization/downloads are excluded from query scoring time. BGE initialization from cache took about 1.3 s; the initial model download took about 113 s during setup.

All source spans and returned passages were checked against current stored parent chunks/page text. Model tokenizers differ: MiniLM limit 512, BGE limit 8192. Every input fits both models without truncation (largest whole-benchmark pairs: 178 MiniLM tokens / 248 BGE tokens).

## Q21 contrastive screening

Used exactly the prior five diagnostic queries and two representations for three fixed reports (30 scores per model): 00611 is Q21 support; 00632 reports TCAS RA with no ATC radar returns; 00606 is the previous no-radar distractor. These are three-report comparisons, not corpus ranks. Selected evidence spans are verbatim source slices with saved offsets, not a general production selection rule. The alert report does not establish verified UAP detection, so the literal “observed on TCAS” reverse is primarily a contradiction probe for 00611, not a newly validated label for 00632.

| Query | Representation | MiniLM winner | BGE winner |
|---|---|---|---|
| original_forward | full_narratives | 00606 | 00632 |
| original_forward | evidence_spans | 00606 | 00606 |
| explicit_forward | full_narratives | 00611 | 00611 |
| explicit_forward | evidence_spans | 00611 | 00611 |
| natural_reverse | full_narratives | 00632 | 00632 |
| natural_reverse | evidence_spans | 00632 | 00632 |
| explicit_reverse | full_narratives | 00632 | 00632 |
| explicit_reverse | evidence_spans | 00632 | 00632 |
| sensor_swapped_reverse | full_narratives | 00611 | 00611 |
| sensor_swapped_reverse | evidence_spans | 00611 | 00606 |

Full query strings and scores are saved in JSON and in the previous [contrastive report](q21-contrastive-reranker-20261106.md). BGE scores for the critical minimal sensor swap are:

| Query | Representation | 00611: forward support | 00632: alert/no-radar | 00606: no-radar distractor |
|---|---|---:|---:|---:|
| explicit_forward | full_narratives | 4.309 | 0.988 | -0.899 |
| explicit_forward | evidence_spans | 4.078 | -0.854 | 0.040 |
| sensor_swapped_reverse | full_narratives | 3.454 | 0.940 | 0.958 |
| sensor_swapped_reverse | evidence_spans | 0.395 | 0.541 | 4.242 |

With full narratives, both “UAP observed on ATC radar but not on TCAS” and “UAP observed on TCAS but not on ATC radar” still favor 00611. That source explicitly contradicts the reversed query. With evidence-only input, BGE lowers 00611 on reversal, but favors 00606, which states ATC absence without the required TCAS observation. Thus it shows greater sensitivity in that short-input condition without reliably ordering the complete relationship. Original Q21 wording also fails with both representations. Natural-language and explicit alert/no-radar queries correctly favor 00632, as MiniLM did.

**Batch sensitivity:** repeated the same screening pairs in mixed batches of 16 versus separate three-document calls. MiniLM maximum score difference was 0; BGE INT8 maximum difference was 0.648 raw score units. No screening winner changed. This is an observed batching/padding sensitivity of the evaluated artifact, not proof that quantization alone caused it; no full-precision control was run. Whole-benchmark inference uses a fixed ten-document batch per query. Other batch sizes were not benchmarked across all questions.

## Whole-benchmark results

All 26 unchanged draft-v2 questions, five unique returned documents, fixed pools of ten, exact same source text and model settings within each condition. Despite the screening failure, the full benchmark was completed to measure broader ordering benefits rather than infer them from Q21.

| Measure | No reranker | MiniLM | BGE INT8 |
|---|---:|---:|---:|
| Hits @1 | 15/26 | 17/26 | 20/26 |
| Hits @3 | 18/26 | 21/26 | 22/26 |
| Hits @5 | 21/26 | 22/26 | 22/26 |
| MRR @5 | 0.647 | 0.734 | 0.808 |
| Mean known-source coverage @5 | 73.7% | 81.4% | 81.4% |
| Search errors | 0 | 0 | 0 |

BGE has the same 22/26 top-five hits and 81.4% coverage as MiniLM, with better early ranking. It does not add a new question-level top-five hit or lose an existing one versus MiniLM. Q1/Q19 stay first. First-known-rank changes versus MiniLM:

| Question | MiniLM | BGE INT8 |
|---|---:|---:|
| Q5 | 3 | 2 |
| Q7 | 1 | 2 |
| Q11 | 2 | 1 |
| Q12 | 2 | 1 |
| Q22 | 4 | 1 |
| Q25 | 2 | 1 |

Q7 regresses from first to second; Q5, Q11, Q12, Q22 and Q25 improve. Unlisted first-known ranks stay the same, although supporting-source positions can change. Full per-question result lists and source-label ranks are saved. Labels remain incomplete and unlisted sources are unjudged. These are development-set metrics, not independent generalization evidence.

## Q21 is still not recovered

| Stage/model | Q21 source rank |
|---|---:|
| First-stage narrative + sentences | 7 |
| MiniLM | 9 |
| BGE INT8 | 10 |

Within the actual ten-document pool, BGE assigns Q21 support raw score 0.360347 and ranks it last. Its first result is `237UAP00631.pdf` (2.590022), which says the UAP was not observed on ATC radar. Second is `237UAP00632.pdf` (2.581837), describing TCAS alerts and absent radar returns. Both conflict with the requested ATC-positive / TCAS-negative pattern. These scores are not directly comparable with MiniLM raw scores or cosine similarities.

Remaining top-five misses are Q2, Q14, Q20 and Q21. The first three have no known source in the ten-document pool. Candidate known-source hits @10 remain 23/26; a different ranking model cannot recover known sources that are absent from that pool.

## CPU cost

| Estimated retrieval + scoring time | No reranker | MiniLM | BGE INT8 |
|---|---:|---:|---:|
| Median | 44.4 ms | 274.9 ms | 4851.4 ms |
| Mean | 50.3 ms | 273.5 ms | 4877.7 ms |
| p95 | 60.7 ms | 350.2 ms | 5764.1 ms |

Timings are sequential CPU measurements from this run, not a production load test. Each question retrieves its pool once; the same measured retrieval time is added to each model’s measured scoring time for a controlled estimate. Token-length checking, model initialization, downloads, HTTP transport and response serialization are excluded. The alternative is not integrated with the API, so these are not end-to-end API latency claims. BGE median time is about 4.85 s versus 0.275 s for MiniLM (about 18×). GPU performance was not tested.

## Integrity, interpretation and handoff

Before/after fingerprints match for all nine database tables, original PDF assets, application Python/migration files, README, decisions, dependency manifests/lock and benchmark bytes. All 390 returned citations across the three conditions match real parent chunks; sentence-match offsets were also checked against original page text, and all result sets contain five unique documents. No application code, default, model profile, active index, source record or label was changed. Only diagnostic scripts/results and this report were added; model files live in the ignored local cache. No database-writing application tests were needed for this experimental-only task.

BGE INT8 offers stronger aggregate early ranking but is not a demonstrated fix for Q21 or a reliable validation layer. Its extra CPU cost, one early-rank regression and failure on the relationship screen do not justify replacing the existing optional MiniLM profile for this issue. Leave application settings unchanged. Any further work should explicitly test both required sensor clauses and contradiction handling rather than treat a higher generic relevance score as validation. Results here do not establish the behavior of full-precision BGE, other rerankers, all forms of negation or a larger corpus.

## Artifacts and reproduction

- [Pinned model downloader](diagnostics/q21/download_bge_reranker.py)
- [Experiment script](diagnostics/q21/alternative_reranker.py)
- [Complete screening, all-question results, model hash, timing and integrity checks](results/q21-bge-followup-20261106T191031120546Z/results.json)
- [Screening checkpoint](results/q21-bge-followup-20261106T191031120546Z/screening.json)
- [Console output](results/q21-bge-followup-20261106T191031120546Z/console.txt)

From the repository root:

```sh
uv run python benchmarks/diagnostics/q21/download_bge_reranker.py
uv run python benchmarks/diagnostics/q21/alternative_reranker.py
```

The downloader uses a fixed public revision and requires no hosted inference. The experiment writes a new timestamped Git-ignored folder and verifies protected state remains unchanged. It also uses the previous saved contrastive and MiniLM baseline artifacts identified in the script; those ignored artifacts must be present for reproduction.
