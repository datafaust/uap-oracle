# Expanded-corpus MiniLM versus BGE INT8 — 2026-11-07

The cached BGE INT8 reranker recovers Q14's real dogfighting source, but also
promotes its explicit negation and circling distractors. It does not recover
Q20 or Q21 within five and takes roughly 18–23 times longer for warm CPU
inference on the three original pools. These results do not justify replacing
MiniLM with this alternative for the diagnosed failures.

## Models, pools and controls

Compared the current pinned MiniLM with the single cached alternative
`BAAI/bge-reranker-v2-m3-int8`, ONNX repository
`onnx-community/bge-reranker-v2-m3-ONNX`, revision
`6f5ff65298512715a1e669753bc754d2bc8f367b`. Verified model file SHA-256
`912fc1215c2dbff6499700534bd8d31253af01573861abbfc43afd1fab6cce5d`.
Both use FastEmbed 0.9.1, CPUExecutionProvider, two threads, batch size 16,
raw logits and stable original-pool order for ties. BGE is quantized INT8;
no full-precision or GPU experiment was run. No download was needed.

Reused the frozen expanded-corpus pools, original questions and unchanged
parent passages. Q20 uses the original ten plus its forced supporting source;
Q14 and Q21 use their existing ten. Q20 has four separate synthetic role
replacements, Q14 seven separate synthetic wording/contradiction replacements,
and Q21 four additional query/reversal probes: 18 cases, 370 primary pairs
across both models. MiniLM controls reproduce saved scores within 1e-4.

Q20 forced inclusion is diagnostic, not a fair retrieval success. Q14 synthetic
passages retain template IDs in the historical input artifact but are explicitly
marked synthetic at case level; their rankings are not real-source findings or
new labels. The source pools, queries, exact passages and all scores are saved.

## Original supporting-source ranks

| Question / fixed pool | MiniLM | BGE INT8 |
|---|---:|---:|
| Q20 military fighter reporter, supplied as #11 | 8/11 | 7/11 |
| Q14 dogfighting, original ten | 7/10 | **1/10** |
| Q21 ATC-positive / TCAS-negative, original ten | 9/10 | 9/10 |

These are diagnostic pool ranks, not a new 26-question hit-rate estimate.
BGE still puts the military-range report first for Q20; for original Q21 it
puts the TCAS-alert/no-ATC-radar report first, contrary to the requested sensor
relationship. Q20 remains excluded by actual retrieval at rank 25; this
experiment does not change its candidate-retrieval stage.

## Contradiction and role checks

| Separate probe | MiniLM rank | BGE INT8 rank |
|---|---:|---:|
| Q20 fighter nearby / civilian reporter | 7/11 | 7/11 |
| Q20 fighter investigates civilian report | 7/11 | 8/11 |
| Q20 fighter explicitly did not report | 8/11 | 7/11 |
| Q20 fighter is the reported object | 7/11 | 7/11 |
| Q14 template ACFT NOT DOGFIGHTING | 7/10 | **1/10** |
| Q14 template ACFT FLYING IN CIRCLES | 9/10 | **4/10** |
| Q14 template ACFT CIRCLING WITHOUT FIGHTING | **1/10** | **1/10** |
| Q14 plain positive dogfighting | 1/10 | 4/10 |
| Q14 plain negated dogfighting | **1/10** | **2/10** |
| Q14 plain circling | **5/10** | **1/10** |
| Q21 concise forward: source 00611 | 1/10 | 1/10 |
| Q21 concise sensor-swapped reverse: contradictory 00611 | **1/10** | **1/10** |

Both models rank Q14's positive fight-paraphrase template first. For Q21's
literal natural-language reversal both put contradictory 00611 ninth; for the
alert reverse both put source 00632 first. That alert source is not a verified
positive label for literal UAP detection by TCAS. The minimal sensor-name swap
still favors the explicitly contradictory source, so neither model passes the
relationship screen. No model recovers all three original sources while
excluding unsupported synthetic cases.

## Warm latency

Median of three repeated calls per original case after a model warmup.
Model order alternates. Times include inference and runtime tokenization;
exclude model initialization, retrieval, independent token checks, HTTP and
serialization. These are reranker-stage times, not total API query latency.

| Pool | MiniLM median | BGE INT8 median | Ratio |
|---|---:|---:|---:|
| Q20, eleven passages | 355 ms | 6,423 ms | 18.1× |
| Q14, ten passages | 335 ms | 6,006 ms | 17.9× |
| Q21, ten passages | 253 ms | 5,794 ms | 22.9× |

Fixed-pool repeated scores are identical across the three timing repeats for
both models. Initialization from cache was measured separately: about 134 ms
MiniLM / 1,597 ms BGE. Sequential workstation measurements are not a load test
or predictions of GPU/other-runtime performance.

## Batching limitation

BGE scores of unchanged original competitors shift when a different synthetic
passage is substituted elsewhere in the batch: maximum .889434 for Q20 and
.763646 for Q14; MiniLM shifts are zero. This is consistent with the earlier
[observed batching sensitivity](q21-alternative-reranker-20261106.md), but this
run does not isolate quantization as its cause. Interpret each replacement
within its own fixed pool; do not attribute cross-case raw-score differences
entirely to semantic understanding. This limitation does not erase the
demonstrated within-pool false promotions or positive-source misses.

## Integrity and disposition

Verified 24 unique real source chunks against document identities, page spans,
page text and original asset hashes. All actual runtime non-padding token IDs
match untruncated encodings, with no overflow. Maximum primary pair lengths:
220 MiniLM / 259 BGE, within each tokenizer's limit. Protected fingerprints
match for all nine tables and original/assets/application/migration/dependency/
label files. No production code, defaults, index, source text or labels changed.
No application test suite or all-26-question evaluation ran.

Retain MiniLM's optional profile and keep BGE experimental. One alternative's
mixed outcome supports model-specific behavior but does not establish a
drop-in solution or the limits of all rerankers. Finish review of remaining
misses and preserve these positive/contradiction cases for broader comparisons,
with fresh human-reviewed questions before promotion. Candidate retrieval is
still a separate unresolved issue.

- [Reproducible comparison script](diagnostics/rerank/expanded_model_comparison.py)
- [Full inputs, scores, timing samples and integrity checks](results/expanded-reranker-comparison/20261108T030713681857Z/results.json)

Run `uv run python benchmarks/diagnostics/rerank/expanded_model_comparison.py`.
Requires the saved baseline/diagnostic artifacts and pinned cached BGE model
named in the script; it does not change application model selection. Output is
timestamped and Git-ignored. November 8 UTC corresponds to November 7 locally.
