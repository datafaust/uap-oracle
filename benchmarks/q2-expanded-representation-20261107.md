# Q2 expanded-corpus representation diagnostic — 2026-11-07

The reviewed spacing correction is active, but it does not resolve Q2's
candidate-retrieval failure. Sentence representations improve the supporting
report's rank relative to full parent text; terminology strongly affects scores,
and a relationship-reversed synthetic sentence also scores highly. These
findings do not justify automatic source rewriting or a production change.

## Controls

Read-only experiment on the 176-PDF corpus, using the current
`BAAI/bge-small-en-v1.5` model, dimension 384, version
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
Reconstructed exact cosine scores from stored narrative/sentence vectors,
with the existing reviewed-spacing overlay for matching source chunks.
Independent rankings reproduced the actual retrieval order of all 176
documents for both policy formulations (score tolerance 1e-6), and both saved
benchmark top-ten candidate lists exactly.

Compared narrative-only, sentence-only, and best-of-both document rankings for
seven diagnostic queries. Document rank is within each mode's own competing
representations, not an isolated change to the target document. Then scored
eight target-text variants against each of the two production formulations,
holding the other 175 documents' combined-mode scores fixed. The latter are
synthetic single-representation replacements, not fair benchmark retrieval
results, source evidence, or a proposed rewriting algorithm. No reranking ran.

## Sentence versus parent context

Known source: `237UAP00003.pdf`, page 1, chunk
`4a75c6a6640d6f63f7f901d0`. Its corrected observation sentence is:

> PIC observed a bright white light that is
> not moving but is following his flight.

| Query | Parent-only rank / cosine | Sentence-only rank / cosine | Combined rank / cosine |
|---|---:|---:|---:|
| return mentions of aircraft being followed. | 102 / .631090 | 53 / .657730 | 75 / .657730 |
| return mentions of flights being followed. | 90 / .585374 | 43 / .616556 | 58 / .616556 |

Parent context alone does not rescue the source. The observation sentence is
the target's winning representation in both combined searches. Combined mode
adds narrative-based competitors and ranks it below sentence-only mode.

For the original query, first-stage leaders match these sentences:

| Document | Matched sentence | Cosine |
|---|---|---:|
| 237UAP00105.pdf | Two other aircraft reported seeing same object. | .780310 |
| 237UAP00075.pdf | Multiple aircraft are also reporting the same phenomenon. | .756574 |
| 237UAP00094.pdf | Unknown color or size as it passed underneath of the aircraft. | .735481 |

For the flights formulation, the highest match is instead “Below is a list of
flights that reported the phenomenon.” (.789773). These high scores demonstrate
competition from aviation/reporting language without a stated following
relationship. Scores are similarities, not entailment or relevance probabilities.

## Target wording probes

The table uses the original unchanged Q2 query and fixed scores for the other
175 documents. All edits below are diagnostic synthetic text; the stored source
and its spacing-only evidence view remain unchanged.

| Target representation | Cosine | Hypothetical rank |
|---|---:|---:|
| Corrected observation sentence | .657730 | 75 |
| Only PIC observed → The pilot observed | .651331 | 85 |
| Only his flight → his aircraft | .701992 | 9 |
| Remove not moving but is, retaining following | .662024 | 62 |
| Change is following → is not following | .628438 | 134 |
| The aircraft is following a bright white light. | .709534 | 9 |
| A bright white light is following the aircraft. | .737813 | 3 |

Replacing “his flight” with “his aircraft” strongly improves the original-query
score. It worsens the flights-formulation score (.616556→.596177), so the effect
is query-dependent. Expanding PIC to pilot does not help; removing the
not-moving clause yields only a small gain. This does not support attributing
the miss primarily to PIC or that clause.

The two short subject/object reversal probes score .737813 and .709534 for the
original query. The reversed relationship would still enter the ten-candidate
pool in this fixed comparison. Negating following reduces similarity, but that
single probe does not establish reliable negation handling. The model's wording
sensitivity cannot safely be treated as relationship understanding.

## Query wording probes

All queries below search the unchanged corpus with the same spacing overlay.
These are selected development probes, not a robust general query rewriter.

| Query | Supporting source's combined rank |
|---|---:|
| return mentions of aircraft being followed. | 75 |
| return mentions of flights being followed. | 58 |
| aircraft being followed | 26 |
| reports of UFOs following aircraft | 90 |
| reports of lights following flights | 7 |
| reports of aircraft following UFOs | 99 |
| reports where objects were not following aircraft | 128 |

Removing the request prefix improves rank but does not recover the source in
ten. An evidence-informed lights/flights query does, while other plausible
wordings do not. No whole-benchmark gain is claimed.

Another real report, `237UAP00132.pdf` page 1, explicitly says “The unknown
phenomenon was 2 bright lights following aircraft.” It ranks 14th for the
original formulation and 90th for the flights formulation in the preceding
[Q2 review artifact](results/expanded-176/q2-review/results.json). Like the
already-first tracking report, it is a candidate for human relevance review;
no labels were added.

## Integrity and interpretation

All nine database table fingerprints, 176 original input PDF hashes, stored
asset hashes, application/migration files, dependency files and benchmark label
bytes match before/after. No application changes, index writes, label edits,
application test suite or all-question benchmark ran. Experiment controls and
protected-state assertions passed.

The miss is consistent with wording-sensitive embeddings plus generic
best-sentence competition and a ten-candidate cutoff. This is a bounded
diagnosis, not proof of a universal cause. Parent-only retrieval does not fix
this source. Corrected readability is helpful but insufficient. Do not replace
source terms just to improve one known label's rank.

Next, human-review the tracking report and the other following report as
potential labels. For a later retrieval experiment, compare candidate coverage
across the unchanged 26 questions at larger pool depths and assess realistic
relationship/reversal cases before claiming an improvement. Preserve this run
and the expanded-corpus baseline.

- [Reproducible diagnostic script](diagnostics/q2/expanded_representation_probe.py)
- [Full rankings, exact synthetic texts, scores and integrity fingerprints](results/q2-expanded-representation/20261108T022745073855Z/results.json)
- [Expanded-corpus reference benchmark](baseline-009-expanded-corpus.md)

Run `uv run python benchmarks/diagnostics/q2/expanded_representation_probe.py`.
The script requires the historical expanded-corpus result above and writes a
new timestamped Git-ignored artifact directory. November 8 UTC corresponds to
November 7 locally.
