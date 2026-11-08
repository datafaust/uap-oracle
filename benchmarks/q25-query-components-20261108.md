# Q25 shape and position query comparison — 2026-11-08

Neither component query recovers the known source within ten. The shape query
places it 106th under combined retrieval, position 36th, and the original
combined question 44th. The miss is not isolated to combining the two requested
properties: these selected component formulations also struggle on unchanged
source representations.

## Fixed queries and controls

Specified exactly three queries before scoring, without a paraphrase sweep:

- Shape-only: “Are there reports of a small cylindrical object?”
- Position-only: “Are there reports of an object passing very close beneath an aircraft’s wing?”
- Combined, original Q25: “Are there reports of a small cylindrical object passing very close beneath an aircraft’s wing?”

The shape query retains size; the position query retains closeness and wing
location. Neither is a single-word test. They share the request frame, and no
new source terminology was inserted. Embedded each exact query directly using
the current dedicated query encoder. No glossary/hint expansion applies to
original Q25; no new expansion was introduced for the diagnostic queries.

Used unchanged stored parent/sentence vectors from 176 documents and the same
active reviewed-spacing overlay for applicable competitors. The target is
unchanged original text with no spacing overlay. Model:
`BAAI/bge-small-en-v1.5`, 384 dimensions, version
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
No temporary window vectors from the preceding experiment participate.

## Source ranks

Known supporting source: `237UAP00636.pdf`, PDF page 1. All ranks are first-stage
document ranks against the full eligible corpus for that mode.

| Query | Parent-only rank | Sentence-only rank | Combined rank | Combined winning cosine | Combined tenth-document cutoff |
|---|---:|---:|---:|---:|---:|
| Shape-only | 102 | 58 | 106 | .647654 | .705974 |
| Position-only | 37 | 16 | 36 | .748254 | .769836 |
| Original combined | 42 | 21 | 44 | .739375 | .763074 |

The parent wins for shape-only and original Q25. The position sentence wins for
position-only. Different query scores are not calibrated measures of relevance;
compare each source score to that query's competitors and cutoff.

## Target representation scores

Sentence text below has source line breaks joined for readability. Exact text
and original offsets are preserved in the artifact.

| Representation | Shape-only | Position-only | Original combined |
|---|---:|---:|---:|
| Full parent | .647654 | .743522 | .739375 |
| Operational context and “TRAVEL 10 FEET BELOW RIGHT WING…” | .624699 | .748254 | .731738 |
| “NO EVASIVE ACTION REPORTED.” | .572444 | .598012 | .573330 |
| “THE UAP WAS DESCRIBED AS A FOOTBALL SIZED, CYLINDRICAL SHAPE.” | .645963 | .562235 | .627031 |
| “LEO NOTIFICATION NOT REPORTED.” | .606636 | .567196 | .560041 |
| WOC contact text | .509230 | .505910 | .496222 |

The shape sentence responds more strongly to the selected shape-only query than
to position-only, but remains below the shape-query cutoff. The position sentence
likewise favors position-only. This is some sensitivity to the components, not
evidence of reliable conjunction or precise spatial understanding.

## Leading combined-retrieval competitors

| Query | Rank | Filename | Cosine | Winning representation |
|---|---:|---|---:|---|
| Shape-only | 1 | 237UAP00516.pdf | .739162 | Sentence reporting a white cylindrical phenomenon the size of three bowling balls |
| Shape-only | 2 | 237UAP00011.pdf | .729041 | “Received a report from CHS of a possible UFO 25 E of CHS from a Mr.” |
| Shape-only | 3 | 237UAP00630.pdf | .723184 | Parent describing a silver object approximately 50 feet long |
| Position-only | 1 | 237UAP00105.pdf | .818286 | “Two other aircraft reported seeing same object.” |
| Position-only | 2 | 237UAP00094.pdf | .797680 | “Unknown color or size as it passed underneath of the aircraft.” |
| Position-only | 3 | 237UAP00007.pdf | .796645 | Parent describing a red unmanned aircraft passing underneath an aircraft |
| Original combined | 1 | 237UAP00094.pdf | .802497 | Unknown color/size underneath sentence |
| Original combined | 2 | 237UAP00105.pdf | .798200 | Other-aircraft reporting sentence |
| Original combined | 3 | 237UAP00054.pdf | .786089 | Parent describing a cylinder paralleling the aircraft 3,000 feet above |

These are observations about winning representations, not exhaustive relevance
judgments of the documents. The abbreviation-ended Mr. fragment illustrates a
splitter limitation in a competitor; this run does not isolate its contribution.
Shape-only's first result is a plausible source for that broader query; its
ranking is not itself a retrieval failure. No labels were changed.

## Verification and interpretation

Protected state matches step one. Original-query parent-only, sentence-only and
combined full rankings/scores reproduce. Independent combined rankings for all
three queries match runtime retrieval across all 176 documents, tolerance 1e-6.
Every parent reconstructed from stored source page spans, every stored sentence
matched its parent substring, and the target original asset hash verified.
Nine database table fingerprints and original/assets/application/migration/
dependency/label hashes match before/after. Diagnostic assertions and whitespace
checks passed; no application test suite was rerun.

No source rewrites, new index/window vectors, defaults, labels, reranking,
all-question benchmark or generated answers. Component-query results are not
recoveries of the original question and do not establish a production rewriter.

Together with the window test, this weakens the hypothesis that separation of
shape and position is the primary, sufficient explanation for this miss. It
does not isolate exact wording effects, size interpretation, preamble dilution,
or limits of other models. Preserve the three conditions without further
query fitting. The previously planned larger-candidate-pool comparison remains
separate: Q25 ranks 44 under the original question, so a pool of 50 would include
it, but its final reranker placement on that pool remains untested.

- [Reproducible script](diagnostics/q25/query_components.py)
- [Exact texts, full rankings, runtime results and fingerprints](results/q25-query-components/20261108T141219780950Z/results.json)
- [Representation audit](q25-representation-audit-20261108.md)
- [Contiguous-window probe](q25-window-probe-20261108.md)

Run `uv run python benchmarks/diagnostics/q25/query_components.py` from the
repository root. Requires the saved step-one artifact, unchanged local index
and cached embedding model; output is timestamped and Git-ignored.
