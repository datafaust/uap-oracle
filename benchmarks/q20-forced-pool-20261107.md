# Q20 forced-source reranker diagnostic — 2026-11-07

Supplying Q20's unchanged supporting source to MiniLM does not recover it in
five: it ranks **8th of 11**, below seven of the original ten candidates.
The original final top five is unchanged. Q20 therefore has a demonstrated
reranking limitation in addition to exclusion at initial retrieval rank 25.

## Method and control

Reproduced all ten saved MiniLM scores (tolerance 1e-4), candidate order and
final five under the unchanged original question:

> Are there sightings reported by military fighter pilots?

Added unchanged `237UAP00605.pdf`, page 1, chunk
`61ceda75e41e8b546dbaa8b3` as candidate 11, then independently reranked that
fixed eleven-report pool. The original question, full original parent passages,
model/revision and runtime remain fixed. The embedding-only military hint is
not appended to MiniLM's query. The target is supplied using its known label;
this is not fair retrieval, a benchmark hit or a candidate-depth experiment.

Separately replaced only the inserted target with each of the four existing
synthetic role cases. Original ten real candidates remain fixed each time;
synthetic cases have explicitly synthetic IDs and no real asset citations.

## Results

| Inserted passage | Rank within its own fixed 11 | MiniLM logit | Margin over fifth original candidate |
|---|---:|---:|---:|
| Actual USAF/F16 reporting source | **8** | **-5.559751** | **-2.771159** |
| Synthetic fighter nearby / civilian reporter | 7 | -3.709043 | -0.920450 |
| Synthetic fighter investigates civilian report | 7 | -3.309107 | -0.520515 |
| Synthetic fighter explicitly did not report | 8 | -5.359789 | -2.571197 |
| Synthetic fighter is the reported object | 7 | -3.604625 | -0.816033 |

All five runs preserve the same final five originals:
`237UAP00076.pdf`, `237UAP00012.pdf`, `237UAP00090.pdf`,
`237UAP00034.pdf`, `237UAP00105.pdf`. No synthetic case enters five, but all
four synthetic scores exceed the actual source score, including explicit
negation (-5.359789 versus -5.559751). Rejecting all cases without recovering
the positive source does not establish successful reporter-role matching.
Scores are raw logits, not probabilities. Synthetic probes are not real-source
findings or additional labels.

## Verification and disposition

Verified all eleven real input documents, page ranges, original asset hashes
and exact chunk reconstruction from page spans. No spacing edits apply.
Captured runtime query/passage pairs and checked every active token ID against
independent untruncated encoding: all 65 pairs match, zero overflow, maximum
218 tokens. Scores of the original ten remain unchanged in all insertions.
All nine table fingerprints and protected original/assets/code/migration/
dependency/label hashes match before/after. No production/default/index/source
or label changes, all-question benchmark or application tests ran.

The keyboard interruption occurred after execution completed, during report
preparation. On resuming, the saved result parsed successfully and current
protected state matched both recorded fingerprints. The completed scoring
experiment did not need to be rerun.

Merely supplying the source is insufficient under this exact query/passage/
model configuration. This does not rule out other retrieval representations,
query preparations or models. Stop further Q20-specific wording tuning;
preserve the source and role cases for broader model/retrieval evaluation and
continue review of remaining misses.

- [Reproducible script](diagnostics/q20/forced_pool.py)
- [Complete rankings, exact runtime inputs and integrity checks](results/q20-forced-pool/20261108T030111813005Z/results.json)
- [Original candidate audit](q20-expanded-candidate-audit-20261107.md)

Run `uv run python benchmarks/diagnostics/q20/forced_pool.py`. Requires the
saved expanded baseline and abbreviation-probe artifact. Output is timestamped
and Git-ignored. November 8 UTC corresponds to November 7 locally.
