# Bounded neighboring context results — 2026-11-08

The offline prototype restores Q38's missing identifying context by attaching
one real neighboring chunk, without changing its ranked passage, scores, model
inputs or citations. Across all 250 saved results, only Q38 receives context:
1,576 added source characters. All eight controlled tests pass.

This is a presentation experiment on saved baseline 013 results, not a fresh
retrieval run or a production API change. The known-source score stays 39/50;
the improvement is that Q38's result now exposes both required source statements.

## Frozen policy and controls

The [design](neighbor-context-design-20261108.md) was saved before scoring.
`adjacent-chunks-v1` considers only the immediately previous and next chunks
within the same document and processing version. It adds at most two complete
chunks and 4,000 characters per result, preferring previous then next. It skips
over-budget chunks without clipping text or searching farther away.

Each neighbor carries its own real chunk ID, page range, source-page character
spans and original-PDF reference. Neighbors are explicitly unranked viewing
context and have no relevance score. The primary passage and its page range
are retained; no concatenated model input or synthetic chunk is created.
No new retrieval, embedding, reranking, answer generation, index writes, label
changes, application changes or default changes occurred.

## Q38 before and after

The original result still points to `237UAP00010.pdf`, PDF page 1:

- Primary chunk `dcefb2bc9caaaaae6361be4f`: 261 characters, including the
  `2210` update stating the boy was found safe at home and never aboard.
- Added previous chunk `395dd5301eff1744863f8251`: 1,576 characters, including
  the father's initial report and the UFO-shaped-balloon description.

Both chunks cite distinct, contiguous source spans on page 1. Together they
cover its entire 1,837-character selected narrative. Neither source statement
was rewritten or corrected. The original PDF link stays available, and the
ranked match remains the safe-at-home update.

## Measured effects on the saved 50-question run

| Measure | Primary only | With neighboring context |
|---|---:|---:|
| Results | 250 | Same 250 |
| Results with added context | 0 | 1, Q38 rank 1 |
| Matched source/page labels with every recorded quote exposed | 40/41 | 41/41 |
| Questions with a fully quote-covered supporting filename | 38/50 | 39/50 |
| Standard known-source hits @5 | 39/50 | 39/50 |
| Source characters across all returned results | 85,553 | 87,129 |

Total added source text is **1.84%**. Maximum observed source payload is 1,837
characters per result and 2,723 per query's five results. Maximum added text per
query is 1,576 characters. These count source text, not JSON metadata bytes.

The evidence diagnostic checks exact accepted quotations inside exposed source
intervals. Contiguous/overlapping intervals may join on the same PDF page;
omitted gaps and different documents never join. A question receives complete
filename coverage only when all labeled pages/quotes for at least one supporting
filename are exposed. This preserves Q46's two-page conjunction, which remains
covered. It does not require all alternative supporting PDFs to be returned.

These are known-label text-coverage checks, not exhaustive semantic relevance,
precision, answer accuracy or independent witness counts. Q38 is the only
observed gain, and no previously covered evidence is lost. Remaining retrieval
misses and incomplete relevance judgments are unchanged.

## Boundary probes and verification

The three-chunk 00153 report was checked separately as a structural probe, not
an additional ranked query. Starting from its first, middle or last chunk adds
one, two or one neighbors, respectively. The middle anchor exposes all 2,672
selected characters; edge anchors expose 2,082 or 1,649 characters. The profile
therefore does not promise complete-document context for arbitrarily long
reports. Limits were not adjusted after observing these outcomes.

Eight controlled tests verify same-document/version isolation, adjacency,
previous/next ordering, stable scores/primary fields, distinct page provenance,
whole-chunk budget skips, start/middle/end behavior, mismatched-anchor rejection,
and literal quote coverage across contiguous spans without manufacturing matches
across source gaps.

All 250 primary excerpts, the added benchmark neighbor and the long-report
neighbor probes reconstruct their stored source spans and retain valid PDF
citations. All 168 unique original-PDF routes served matching hashes: 167 from
benchmark results plus 00153 from the structural probes. Protected fingerprints
of all nine database tables, source/assets, models' application configuration,
labels, baseline inputs and application/dependency files remain unchanged.
The frozen design/prototype/experiment/source-result hashes also match.
Independent checks confirm unchanged labels, reranker inputs/metadata, ranking
and scores, and both Q38 quotations present across its exposed excerpts.

## Disposition

The frozen presentation policy passes this experiment. It is suitable for a
separate opt-in API integration, with existing retrieval and reranker inputs
left intact. The production API currently still returns only the winning chunk.
No production integration or new model benchmark is implied by this result.

The corpus has only two multi-chunk documents, and only one appears in these
saved top-five results. Broader utility and output growth on longer collections
remain unmeasured. Neighbors can contain unrelated material, and adding context
does not establish relevance. No end-to-end API latency or JSON payload-size
comparison ran. An integration should test these limits and expose context as
separate cited excerpts rather than relabeling the primary passage or score.

## Reproduction and artifacts

```sh
uv run pytest -q benchmarks/diagnostics/context/test_neighbor_context.py
uv run python benchmarks/diagnostics/context/experiment.py
```

Requires the unchanged local token-safe index and saved baseline 013 results;
there are no model inference calls. The experiment is read-only against the
database and writes a fresh timestamped local artifact directory.

- [Frozen design](neighbor-context-design-20261108.md)
- [Prototype](diagnostics/context/neighbor_context.py)
- [Controlled tests](diagnostics/context/test_neighbor_context.py)
- [Experiment](diagnostics/context/experiment.py)
- [Expanded saved results](results/neighbor-context/20261108T192656098464Z/expanded-results.json)
- [Evidence checks, payload counts, probes and fingerprints](results/neighbor-context/20261108T192656098464Z/comparison.json)

Saved at `2026-11-08T19:26:56.098464+00:00`; generated artifacts are Git-ignored.
Actual experiment assertions and all eight controlled tests passed. The full
application suite was not rerun because application code was unchanged.
