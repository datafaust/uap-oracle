# BM25/vector candidate diagnostic — preliminary, 2026-11-09

Complete accepted evidence improves **9→13/20** in both the final candidate pools and returned passages: **4→7/10 ordinary**, **5→6/10 harder**. Gains are Q1/Q6/Q9/Q19, with no lost known-source hit @5. These are strict source/quote-presence measurements on exposed regression data, not final passage-relevance conclusions. **55 new question/passage pairs require human confirmation**. No final comparative Precision@5, nDCG@5 or adoption recommendation is made.

Warm in-process p50/p95 increases **821.78/984.07→891.12/1114.95 ms** (median +8.4%, p95 +13.3%). Q7/Q12 regress from accepted-source rank 1→4; harder-group MRR declines .5000→.4750. Zero search, token or citation failures; no ranking/pool variability across five repetitions. Production behavior is unchanged.

## Frozen change and execution

Inspecting AGENTS.md, overview, the dirty tree, required dataset/reports/review artifacts, retrieval/preparation/view/reranking/token/citation helpers and cached models established the existing 575-document foundation. Existing dirty files were preserved. Only diagnostic additions, review artifacts and benchmark/work-log documentation were written. The broader alternative-reranker protocol was context only. Earlier 176-document hybrid work remains historical; this experiment uses the newly frozen configuration without tuning.

- [Frozen design](hybrid-candidate-design-20261109.md) and [configuration](diagnostics/hybrid_v1/config.json), frozen before comparative inference.
- Config SHA-256: `a9a81bf61e809b1ac329e6282a7a003e9327b15575b6a075276d3d625aa83f8d`; design SHA-256: `fb30d574751b55301d6891a148da0924b58b15d2e92c559a0325f0f06fad476d`.
- Dataset unchanged: `c20e54402c2f8d8795d03cbf152afa482c53e15cd966830bbba036be4c6dbb4a`; all twenty questions, criteria and accepted sources preserved, including Q20/237UAP00521.pdf. No filenames, evidence, criteria or judgments enter search.
- Control: real unchanged `api.search`, glossary=aviation-v1, retrieval=narrative-sentences, reranker=minilm-v1, candidate_limit=10, query_policy=follow-flights-v1, text_view=reviewed-spacing-v1, query_hint=aviation-v1.
- Experimental: same API, with a scoped diagnostic replacement of its candidate retrieval callback. BM25 over existing full parent chunks with existing insertion-only spacing view; lowercase `[a-z0-9]+` tokens, distinct query terms, no stop words/stemming/abbreviation expansion; k1=1.2, b=.75, IDF log(1+(N-df+.5)/(df+.5)). BM25 uses the unchanged question formulation, without embedding-only glossary/hints.
- Vector branch depth 50; lexical branch up to 50 positive-match unique documents. Equal-weight RRF k=60, absent branch contributes zero, filename/document-ID tie break. Deduplicate documents and cut to **ten** before reranking. Vector-selected parent wins when both branches select different chunks; otherwise lexical parent. BM25 statistics are over 578 parent chunks, with max chunk score per document and chunk-ID tie break.
- Existing original-first multi-formulation union and post-reranker fusion retained. No question triggers multiple formulations here: **all 40 per-question pools have ten documents; no union exceeds ten**. No changed parents among shared documents. No new query policy/hint/checker/threshold/model or alternative experimental variant.
- Reranker input remains the unchanged formulation plus the existing spaced full parent where applicable, otherwise raw full parent; raw source passages are returned. CPU/two threads, batch 16. In experimental responses `score` remains the selected branch score (cosine for vector-selected parents, BM25 for lexical-only); `candidate_fusion` explicitly records both branch scores/ranks and RRF. Do not compare these numeric scales as calibrated relevance.
- Models: BAAI/bge-small-en-v1.5, 384 dimensions, `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`; Xenova/ms-marco-MiniLM-L-6-v2 revision `a09144355adeed5f58c8ed011d209bf8ee5a1fec`. Same cached weights and revisions; no downloads.
- Diagnostic success criteria were strict overall candidate complete-evidence improvement, no subgroup decline and no lost known-source top-five hit. All three descriptive checks pass. This is not a human relevance/adoption gate. No parameters changed after results.

```sh
HF_HUB_OFFLINE=1 uv run python benchmarks/diagnostics/hybrid_v1/run.py
uv run python benchmarks/diagnostics/hybrid_v1/verify_saved.py \
  --run benchmarks/results/hybrid-v1/20261109T164821038655Z
```

The first command creates a new timestamped directory; it never reuses a prior run. The second verifies saved artifacts without inference or relevance scoring. Read-only database access is enforced with PGOPTIONS default_transaction_read_only=on plus read-only transactions. No ingestion, migrations, reindexing, production modifications or generated answers.

## Measured known-source and evidence coverage

One accepted filename/page record exists per question. Hits and mean source coverage therefore coincide at five here. These labels are incomplete; a filename miss is not proof of irrelevant output. Complete evidence requires every exact accepted quote together in one selected raw passage, checked separately from filename/page matching.

| Group / arm | Hits @1 | Hits @3 | Hits @5 | MRR @5 | Mean source coverage | Candidate source coverage | Complete accepted evidence candidates / returned |
|---|---:|---:|---:|---:|---:|---:|---:|
| ordinary / control | 3/10 | 4/10 | 4/10 | 0.3500 | 40% | 4/10 (40%) | 4/10 / 4/10 |
| ordinary / experimental | 3/10 | 5/10 | 7/10 | 0.4333 | 70% | 7/10 (70%) | 7/10 / 7/10 |
| harder / control | 5/10 | 5/10 | 5/10 | 0.5000 | 50% | 5/10 (50%) | 5/10 / 5/10 |
| harder / experimental | 4/10 | 5/10 | 6/10 | 0.4750 | 60% | 6/10 (60%) | 6/10 / 6/10 |
| all / control | 8/20 | 9/20 | 9/20 | 0.4250 | 45% | 9/20 (45%) | 9/20 / 9/20 |
| all / experimental | 7/20 | 10/20 | 13/20 | 0.4542 | 65% | 13/20 (65%) | 13/20 / 13/20 |

All 13 experimental matched sources contain complete accepted evidence, as do all nine control matches. None of the seven remaining experimental known-source misses is a reranker demotion: all are outside the final candidate pool. No previously covered accepted source is removed. Candidate membership changes substantially: **144 question/document additions and 144 removals across twenty ten-document pools**, with 56 shared question/chunk pairs. All 56 shared reranker logits remain exactly unchanged; rank regressions arise from new competing passages, not observed shared-score drift.

## All twenty outcomes

`—` means absent from that saved list. V/L/F are accepted-source positions in vector top 50, lexical up-to-50 and full fused union before cutoff ten; they are not human relevance ranks. Pool/returned completeness is identical for each question here. Filenames omit common `237UAP` prefix and `.pdf`; all accepted source records are PDF page 1. Added/removed counts are unique documents.

| Q | Unchanged question | Source | Control → experimental final rank | V / L / F | Candidate complete C→E | Added / removed | Diagnosis / provisional evidence observation |
|---|---|---|---|---|---|---|---|
| 1 | Show reports of small UFOs. | 00024 | — → 1 | 13 / 1 / 1 | 0→1 | 9 / 9 | Gain; complete explicit small-size quote. Pair reuses original human confirmation. |
| 2 | Show reports of slow-moving UFOs. | 00037 | 1 → 1 | 10 / 7 / 2 | 1→1 | 9 / 9 | Retained at 1; slow-moving quote preserved; newly admitted alternatives remain unjudged. |
| 3 | Are there reports of UFOs appearing to fly in formation? | 00047 | 1 → 1 | 5 / 1 / 2 | 1→1 | 8 / 8 | Retained at 1; formation quote preserved. |
| 4 | Are there reports of pilots photographing or filming UFOs? | 00054 | — → — | — / — / — | 0→0 | 9 / 9 | Common miss, absent from both branches. New 00004 requests an ATC display picture, not pilot photography; provisional concern. |
| 5 | Show reports of diamond-shaped UFOs. | 00056 | — → — | — / 1 / 15 | 0→0 | 10 / 10 | Common miss; lexical rank 1 source loses fused cutoff (15). Returned 00099 diamond light arrangement is an existing partial, not object-shape evidence. |
| 6 | Are there reports of UFO lights changing colors? | 00148 | — → 3 | 44 / 3 / 2 | 0→1 | 7 / 7 | Gain; complete changing-colors-and-brightness quote; 00447 remains an already-judged alternative. New source still needs its own grade. |
| 7 | Were any UFO reports later traced to errors in radar data? | 00201 | 1 → 4 | 1 / 7 / 1 | 1→1 | 7 / 7 | Retained but regresses 1→4. New higher passages mention radar non-observation/debris, not erroneous-data closeout; provisional concern. |
| 8 | Show reports of UFOs described as metallic. | 00299 | 2 → 2 | 2 / 3 / 2 | 1→1 | 6 / 6 | Retained at 2; metallic quote preserved; 00298/00299 have identical narratives but different PDF assets. |
| 9 | Show reports of UFOs climbing very rapidly. | 00338 | — → 4 | 49 / 7 / 6 | 0→1 | 9 / 9 | Gain; complete explicit rapid climb quote. Previously judged alternative 00045 also returns; no new grade inferred for 00338. |
| 10 | Are there reports where pilots saw UFOs that were not observed on air traffic control radar? | 00384 | — → — | 24 / — / 48 | 0→0 | 6 / 6 | Common accepted-source miss; fused source rank 48. New 00342/00335/00331 contain aircraft accounts and explicit ATC radar non-observation; provisional alternatives, not new labels. |
| 11 | Are there UAP reports describing more than ten lights in a single sighting? | 00531 | — → — | 11 / — / 24 | 0→0 | 6 / 6 | Common miss; vector rank 11, fused 24. New 00362 says 2–3 possibly more, not explicit >10; provisional concern. |
| 12 | Are there UFO reports from local police describing a possible balloon? | 00053 | 1 → 4 | 1 / 5 / 1 | 1→1 | 8 / 8 | Retained but regresses 1→4. Higher passages concern pilot balloon speculation or law-enforcement notification, not police-origin reporting; provisional concern. |
| 13 | Did a civilian report a cylindrical UFO that neither air traffic controllers nor their radar observed? | 00323 | — → — | — / 4 / 15 | 0→0 | 7 / 7 | Common miss; lexical rank 4 source excluded at fused 15. New 00581 mentions civilian/cylinder but omits both required explicit ATC non-observations; provisional concern. |
| 14 | Are there reports where a pilot said the lights were not lasers and a nearby military range reported no activity or flares? | 00076 | 1 → 1 | 3 / 1 / 1 | 1→1 | 8 / 8 | Retained at 1; full pilot/range exclusion quote preserved. |
| 15 | Are there reports of bright white lights explicitly described as not being a drone? | 00232 | 1 → 1 | 1 / 11 / 1 | 1→1 | 4 / 4 | Retained at 1; full bright-white/not-an-UAS quote preserved. |
| 16 | Were three flashing lights reported moving above a thunderstorm? | 00252 | 1 → 1 | 2 / 1 / 1 | 1→1 | 6 / 6 | Retained at 1; three/flashing/above-thunderstorm quote preserved; 00503 remains an existing reviewed parallel passage. |
| 17 | Were there UFO reports where a later update mentioned nearby F-22s but did not establish that they explained the sightings? | 00034 | 1 → 1 | 1 / 5 / 1 | 1→1 | 5 / 5 | Retained at 1; timestamped F22 uncertainty quote preserved; paragraph order not treated as chronology. |
| 18 | Did one aircraft report orbiting lights while another aircraft, asked to check the area, reported seeing no anomalies? | 00086 | — → — | — / 3 / 13 | 0→0 | 8 / 8 | Common miss; lexical rank 3 source excluded at fused 13. New orbiting-light reports lack requested-check/negative-response sequence; provisional concern. |
| 19 | Are there reports of an unidentified radar target and a police drone alert without any visual confirmation? | 00070 | — → 2 | 42 / 1 / 1 | 0→1 | 6 / 6 | Gain at 2; complete primary-target, police UAS alert, no-visual-verification quotes. Rank-1 00117 explicitly reports a visual observation; provisional concern. |
| 20 | Are there reports where the same aircraft first described a UFO as stationary and later reported it moving? | 00521 | — → — | — / 13 / 27 | 0→0 | 6 / 6 | Common miss; lexical rank 13 source excluded at fused 27. Existing partial moving→stationary→moving 00005 remains first; accepted SAME UAP update absent. |

Gains @5: **Q1/Q6/Q9/Q19**; losses @5: **none**; common accepted-source misses: **Q4/Q5/Q10/Q11/Q13/Q18/Q20**. Q7/Q12 cause a net @1 decline 8→7 despite improved @5 coverage. The frozen fused cutoff excludes lexical evidence-bearing sources Q5/Q13/Q18; branch recall is not final candidate coverage. Retaining the exact cutoff is part of this experiment, not an invitation to tune it after inspection.

Newly admitted evidence is not merely a vocabulary overlap for the four accepted gains: their original raw passages contain every frozen required quote. In particular, Q19 preserves alert versus visual-confirmation distinctions. That exact-evidence observation does not automatically assign a human full-support grade. Other admissions illustrate unresolved relationship failures (pilot versus police, radar silence versus erroneous data, conjunctions and temporal sequence), as noted provisionally above. No assistant grades were entered in the packet.

## Timing, reproducibility and failures

| Group | Samples per arm | Control p50 / p95 ms | Experimental p50 / p95 ms |
|---|---:|---:|---:|
| ordinary | 50 | 788.55 / 852.40 | 835.39 / 1100.07 |
| harder | 50 | 846.66 / 993.60 | 910.11 / 1326.56 |
| all | 100 | 821.78 / 984.07 | 891.12 / 1114.95 |

Three untimed Q1 warmups per arm; five timed fixed twenty-question sequences, order C/E, E/C, C/E, E/C, C/E. Median p50 and nearest-rank ceil(.95*n) p95 pool individual query latencies, not repetition averages. `perf_counter` encloses search only, including normal production validation and experimental candidate generation. Persistence, instrumentation, audits, source serving and report generation occur outside timing. No concurrent tests or other inference jobs were run; the desktop and idle Ollama service remained present. This measures warm in-process search, not HTTP latency or load capacity. Repetitions are not independent questions.

Initialization: models **225.57 ms**, in-memory lexical loading/statistics **53.44 ms**, token audit **3209.27 ms**, reported separately. Warmups are saved with complete responses. Both ONNX sessions use CPU; reranker intra/inter-op threads 2, embedding runtime-default thread settings 0. Python 3.11.17 / FastEmbed 0.9.1 / ONNX Runtime 1.22.1; complete dependency/hardware/session identities and process snapshot are in the manifest.

All five repetitions have **one distinct ranking and one distinct candidate pool for every question in each arm**. Zero errors across 100 timed searches per arm, six warmups, preflight and trace replay. No failed/partial inference runs occurred. The shell initially lacked bare `python`; inspection switched to `uv run python` before inference. The only validation warning is the existing Starlette/httpx deprecation.

## Integrity and verification

- Frozen source evidence, hashes and page spans verified before inference. Corpus remains 575 PDFs / 576 pages / 578 parent embeddings / 2,248 sentence embeddings. Existing model/revision/dimension coverage and exact sentence representation completeness pass.
- Full read-only token audit: 578 parents, 2,248 stored sentences, 578 derived parents and 2,249 derived sentences. Max representation embedding 382 tokens, empty-query reranker pair 383. Actual untimed runtime-token capture checks equality to untruncated IDs: twenty query inputs/arm (max 27 tokens), 200 reranker pairs/arm (max control 231, experimental 395), all ≤512. Saved pair counts cover timed candidates too. No truncation/overflow/extraction failures.
- All twenty control questions reproduce the historical optional reference exactly, including query preparation, candidates, logits and final lists. Instrumented passthrough equals the unmodified API. Untimed trace responses reproduce every timed response after excluding elapsed-time fields. Model input strings and token IDs are preserved in traces.
- Verified all **1,000 returned passages and 2,000 reranker-candidate references** across ten timed runs. Also verified 600 control and 4,187 experimental branch/fusion/input references. Each resolves to real chunk/page spans and reconstructs from source page offsets, with valid match spans, document/asset identities and local PDF route.
- **403 unique original-PDF routes** return HTTP 200 and correct hashes; fresh native extraction matches **404 pages** from those assets. Document, asset and PDF-byte hashes agree. Additional accepted-source checks are separate. All inspected pages have native extraction status ok. Visual source/layout checks on Q6/00148, Q9/00338 and Q19/00070 agree with the extracted quotations; these are assistant source checks, not human relevance grades.
- Before/after fingerprints agree for nine database tables, original/source PDFs and metadata, embeddings/sentence index, models/tokenizers, application/retrieval implementation, diagnostic code used by the run, dependency/configuration/dataset files and all prior review/judgment artifacts. Corpus snapshots agree. A later offline saved-artifact verification utility adds no inference and is separately bundled/checksummed.
- Focused validation: **34 passed** before inference, covering BM25, unique-document selection/ties, fixed fusion budget, exact judgment reuse boundaries, callback restoration after failure, and existing evidence/page/masking/evaluation/query-policy/token/reranking tests. See [validation record](diagnostics/hybrid_v1/validation.txt).
- Saved-artifact verification reconstructs fusion, enforces every per-formulation cutoff ten, checks exact model passage preparation, packet masking and all **1,000 mapping appearances**. No unresolved source/citation/integrity issue is identified.

## Human-review checkpoint and second-session handoff

The original 164 user-confirmed judgments remain unchanged. They were **assistant-assisted, configuration-masked confirmation**, after the user saw the initial report, not independent unaided blinded adjudication. Reuse requires identical unchanged question, chunk, passage, page spans and full source provenance; rationale/identity/confirmation records remain linked to the original judgment file. No neighboring passage or parallel document inherits a grade.

Current paired outputs contain **166 distinct question/passage pairs**: **111 reuse prior judgments**, **55 are new and unjudged**. One paired pass has 200 ranked slots: control **100/100 judged**, experimental **45/100 judged**; ordinary experimental 24/50, harder 21/50. Across five repetitions, 725/1,000 appearances reuse grades; 275 appearances require the 55 new pair judgments. No experimental question has all five judged. Unjudged is not unsupported, and no favorable judged subset is presented as a full comparison.

| Q | Control judged / 5 | Experimental judged / 5 | New cards |
|---|---:|---:|---:|
| 1 | 5/5 | 4/5 | 1 |
| 2 | 5/5 | 2/5 | 3 |
| 3 | 5/5 | 3/5 | 2 |
| 4 | 5/5 | 3/5 | 2 |
| 5 | 5/5 | 1/5 | 4 |
| 6 | 5/5 | 2/5 | 3 |
| 7 | 5/5 | 2/5 | 3 |
| 8 | 5/5 | 4/5 | 1 |
| 9 | 5/5 | 2/5 | 3 |
| 10 | 5/5 | 1/5 | 4 |
| 11 | 5/5 | 4/5 | 1 |
| 12 | 5/5 | 1/5 | 4 |
| 13 | 5/5 | 1/5 | 4 |
| 14 | 5/5 | 2/5 | 3 |
| 15 | 5/5 | 3/5 | 2 |
| 16 | 5/5 | 3/5 | 2 |
| 17 | 5/5 | 3/5 | 2 |
| 18 | 5/5 | 1/5 | 4 |
| 19 | 5/5 | 1/5 | 4 |
| 20 | 5/5 | 2/5 | 3 |

- [Reviewer-facing Markdown packet](reviews/hybrid-v1-20261109T164821038655Z/packet.md) and [structured packet](reviews/hybrid-v1-20261109T164821038655Z/packet.json): 55 shuffled cards, stable IDs, unchanged questions/criteria and accepted evidence, exact raw passages, filename/original-PDF hash, PDF page ranges/end-exclusive character spans, local PDF links and empty grade/rationale/identity/timestamp/contradiction fields. No configuration/model/rank/score/fusion fields or assistant proposed grades.
- [Private mapping](reviews/hybrid-v1-20261109T164821038655Z/mapping-private.json) includes all 166 pairs, old/new IDs, exact pair hashes and every saved response path/configuration/repetition/question/rank/chunk/score/fusion appearance. Keep this and the report away from review until grading is complete. The reviewer may already know the aggregate report, so masking does not imply independence.
- [Reuse links](reviews/hybrid-v1-20261109T164821038655Z/reuse-links.json) identify all 111 reused pairs and fingerprint the unchanged original packet, mapping, judgments and judged results. [Structured handoff](reviews/hybrid-v1-20261109T164821038655Z/handoff.json) defines the join and pending work.
- Common reviewed pool for later graded scoring: per-question **union of all original 164 cards plus 55 new cards = 219 exact pairs**, retaining distinct archival assets. The original 53 pairs absent from current top fives remain in that common pool. This is not the full candidate pool or corpus-wide ideal. Validate exact pair keys and input checksums before joining grades.
- Original reviewed pools had all-zero ideals for Q4/Q11 and partial-only pools for Q5/Q13/Q18/Q19/Q20. Those are historical pool properties; new judgments may change them. The second session must re-evaluate zero-ideal and partial-only cases on the common completed pool, keep all-zero nDCG undefined with common eligible questions, and distinguish graded ordering from complete support.
- No byte-identical PDF assets were found. **Eleven exact parent-narrative duplicate groups (24 distinct PDFs)** are recorded in preliminary-audit.json. For example 00298/00299 both occupy Q8 slots and 00095/00096/00097 occur in control Q16; separate PDFs remain separate results, not independent corroboration. Parallel-event associations beyond exact text are unverified.
- Incorporate subsequent **human-confirmed** new judgments, preserving assisted-review provenance where applicable, before final comparative relevance conclusions or an adoption discussion. This session stops here.

## Artifact locations and checksums

- [Raw run directory](results/hybrid-v1/20261109T164821038655Z/): complete incremental responses, initialization/warmups, manifests/design/config, dataset, corpus/state fingerprints, source/token audits, control equivalence, branch/model-input traces, citations, preliminary audit, comparison and completion records.
- [Complete per-question source analysis](results/hybrid-v1/20261109T164821038655Z/comparison.json); [branch/source/token/duplicate audit](results/hybrid-v1/20261109T164821038655Z/preliminary-audit.json); [saved-artifact verification](results/hybrid-v1/20261109T164821038655Z/saved-artifact-verification.json).
- [Durable raw/source-code/review bundle outside ignored results](artifacts/hybrid-v1-20261109T164821038655Z.tar.gz); [SHA-256 manifest](artifacts/hybrid-v1-20261109T164821038655Z.sha256). Original PDFs and model weights are excluded. Internal checksums cover every bundled file; external manifest includes the archive and key handoff files.
- [Artifact index with exact paths/checksums](reviews/hybrid-v1-20261109T164821038655Z/artifact-index.json). Extract the bundle at a repository root to recover ignored results; verify internal SHA256SUMS. Re-running inference requires the unchanged local corpus and cached models.

The source-derived twenty-question set is exposed regression data, with one assisted reviewer and incomplete accepted sources. Better accepted-source coverage is a diagnostic finding, not general search accuracy, exhaustive recall, final comparative full-support precision, or readiness for promotion.
