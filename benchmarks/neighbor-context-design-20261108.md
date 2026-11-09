# Bounded neighboring context experiment — frozen design, 2026-11-08

## Question and controls

Can presentation-only neighboring chunks restore the missing Q38 context
without changing retrieval, ranking, source text or model inputs?

Use the saved 50-question token-safe reference from baseline 013, scored with
v4 labels. Compare its primary passages with the same results plus deterministic
neighbors. This is offline postprocessing of saved results, not another inference
benchmark. Application code, API defaults, models, index and labels stay fixed.

## Frozen policy

- Profile: `adjacent-chunks-v1`.
- Inspect only chunk index minus one and plus one within the same document and
  chunking version. Never follow text similarity into another document.
- Attach at most two whole neighboring chunks, with at most 4,000 added source
  characters per result. Prefer previous, then next; skip a chunk that would
  exceed the budget rather than clipping it. Do not jump over skipped neighbors.
- Preserve the ranked primary passage, score, match, page range and original
  citation. Each neighbor has its own real chunk ID, PDF page range, page character
  spans and original asset reference. Label it unranked viewing context.
- Keep excerpts separate. No synthetic combined chunk, embedding, reranking or
  generated answer. One report's context is not independent corroboration.

## Measurements and acceptance

1. Check all 250 saved results. Report how many receive context, added chunks/
   characters and maximum per-result source payload.
2. For already matched filename/page labels, measure whether all recorded evidence
   quotations occur within the exposed source spans, before and after context.
   Merge contiguous/overlapping intervals only within the same PDF page. Never
   join across omitted gaps or different documents to manufacture a match.
3. Separately measure questions with at least one fully quote-covered supporting
   filename, requiring all of that filename's labeled pages/quotes. This is a
   label-evidence diagnostic, not a substitute for human relevance judgments.
4. Q38 must expose both its initial UFO-shaped-balloon account and safe-at-home
   update. Q46 must retain its two-page evidence. Inspect the three-chunk 00153
   structurally at the start/middle/end; it is not an additional scored query.
5. Test adjacency, same-document/version isolation, ordering, whole-chunk budget
   skips, and quote coverage across contiguous versus gapped spans with controlled
   fixtures. Verify every primary/context citation against stored source spans
   and original asset hashes/routes. Compare protected state before and after.

Success requires complete Q38 labeled evidence, no loss of previously covered
evidence, unchanged ranking/model inputs and valid bounded provenance. Report
negative results and remaining gaps without adjusting budgets after scoring.
Postprocessing timings, if recorded, exclude retrieval/model inference and are
not an end-to-end API latency comparison. Any production integration is separate
from this experiment.
