# Q25 candidate pools of 10, 25 and 50 — 2026-11-08

Increasing the candidate pool to 50 includes the unchanged supporting source at
retrieval rank 44, but MiniLM ranks it seventh. Q25 remains a known-source miss
at five under every tested depth. This demonstrates a ranking limitation in
addition to exclusion by the original ten-candidate pool.

## Controls and scope

Original Q25: “Are there reports of a small cylindrical object passing very
close beneath an aircraft’s wing?” Called the actual API search function with
limit five, collection `nara-493468575`, glossary `aviation-v1`, retrieval
`narrative-sentences`, reranker `minilm-v1`, policy `follow-flights-v1`, view
`reviewed-spacing-v1` and hint `aviation-v1`. Only candidate_limit changed:
10, 25, 50. No policy/hint/glossary expansion matches this question.

Used the unchanged 176-document index with pinned
`BAAI/bge-small-en-v1.5` 384-dimensional embeddings and pinned
`Xenova/ms-marco-MiniLM-L-6-v2` through FastEmbed 0.9.1, CPU, two threads,
batch size 16. No temporary windows or component queries participate. Reranker
input is the original question plus complete parent text, retaining existing
reviewed-spacing preparation where applicable. Returned passages retain source
text. Saved artifact records exact runtime inputs and full pool ordering.

## Results

| Candidate depth | Source candidate rank | Source reranked rank | Source in final five | API-function ms | Reranker-stage ms |
|---|---:|---:|---|---:|---:|
| 10 | Absent | — | No | 414 | 345 |
| 25 | Absent | — | No | 804 | 737 |
| 50 | 44 | 7 | No | 1,303 | 1,235 |

Source: `237UAP00636.pdf`, PDF page 1. Its cosine remains .739375 and its
MiniLM raw score is -.947516. Raw scores are not relevance probabilities.
Maximum score change for common candidates across 10→25 and 25→50 is zero.
The depth-10 final five and raw scores reproduce the saved expanded baseline.

Timings are one warm sequential call per depth, after an unmeasured ten-passage
reranker warmup. API times include retrieval, validation and token-capture
overhead; exclude HTTP, model initialization and post-call independent token
checks. Reranker timing is its instrumented internal stage. These are single-run
observations, not repeated latency estimates, load tests or GPU results.

## Final rankings

| Final rank | Pool 10 | Pool 25 | Pool 50 |
|---|---|---|---|
| 1 | 237UAP00054.pdf | 237UAP00054.pdf | 237UAP00056.pdf |
| 2 | 237UAP00094.pdf | 237UAP00094.pdf | 237UAP00054.pdf |
| 3 | 237UAP00007.pdf | 237UAP00007.pdf | 237UAP00094.pdf |
| 4 | 237UAP00073.pdf | 237UAP00073.pdf | 237UAP00007.pdf |
| 5 | 237UAP00077.pdf | 237UAP00077.pdf | 237UAP00046.pdf |

Depth-50 candidates above the supporting source:

| Reranked rank | Filename | Original candidate rank | MiniLM score | Source passage content |
|---|---|---:|---:|---|
| 1 | 237UAP00056.pdf | 39 | 3.057908 | White diamond-shaped object passing underneath; reported FL195 versus aircraft FL200 |
| 2 | 237UAP00054.pdf | 3 | 2.751507 | Glowing white cylinder paralleling the aircraft 3,000 feet above |
| 3 | 237UAP00094.pdf | 1 | 1.135639 | Object passing underneath; unknown color or size |
| 4 | 237UAP00007.pdf | 5 | .970109 | Red unmanned aircraft passing underneath; later described as not round or elliptical |
| 5 | 237UAP00046.pdf | 35 | -.036854 | Long cylindrical object passing over the top of the aircraft |
| 6 | 237UAP00073.pdf | 8 | -.576472 | Unidentified phenomenon above the aircraft |
| 7 | **237UAP00636.pdf** | **44** | **-.947516** | **10 feet below right wing; football-sized cylindrical shape** |

The two newly admitted top-five sources are partial matches to the original
question. This is a passage review, not a new exhaustive relevance label set or
proof about every reranker. No labels were changed. No contradiction fixtures
or alternative models were tested in this run.

## Integrity and disposition

Protected state matches the step-one audit. Reproduced all 176 first-stage ranks
and scores; all three candidate pools are exact prefixes of that ordering.
Verified all 50 unique source chunks against document/file identities, page
spans, parent reconstruction and original PDF hashes. Captured all 85 actual
scored query/passage pairs and verified active token IDs against untruncated
encodings; no overflow, maximum 226 tokens. Nine database table fingerprints
and original/assets/application/migration/dependency/label hashes match
before/after. Diagnostic assertions and whitespace checks passed.

No production/default/index/source/label changes or all-question benchmark;
no application tests rerun. Do not promote candidate depth 50 as a Q25 fix.
Preserve this case as both a candidate-retrieval and ranking limitation. Any
broader depth recommendation requires all-question evaluation and reviewed
relevance judgments; it cannot follow from this single question.

- [Reproducible script](diagnostics/q25/candidate_depth.py)
- [All candidate lists, model inputs, scores, timing and integrity checks](results/q25-candidate-depth/20261108T141949742946Z/results.json)
- [Expanded baseline](baseline-009-expanded-corpus.md)
- [Prior component-query diagnostic](q25-query-components-20261108.md)

Run `uv run python benchmarks/diagnostics/q25/candidate_depth.py` from the
repository root. Requires the saved baseline/step-one artifacts, unchanged local
index and cached embedding/reranker models. Output is timestamped and Git-ignored.
