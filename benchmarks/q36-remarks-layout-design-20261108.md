# Q36 REMARKS-only layout hypothesis — frozen design, 2026-11-08

Inventory before scoring finds one exported-SKYWATCH page in the 575-document
collection: 237UAP00030.pdf page 1. Match by layout, not filename:
`\ASKYWATCH INCIDENT[ \t]*\|[ \t]*EXPORTED BY:[^\r\n]*` after leading whitespace.
Require a standalone REMARKS heading and later standalone SKYWATCH INCIDENT
REPORT footer. Keep the exact non-whitespace-bounded source span between them;
fail on missing/ambiguous markers rather than guessing. Retain offsets and raw
source text. Apply this rule to every matching page; leave other layouts unchanged.

Two independent comparisons, no combined candidate/ranking intervention:

1. **Embedding representation:** retain the original Q36 query/model and all
   unaffected stored vectors. Replace each affected parent with its verbatim
   REMARKS span and regenerate sentences with the existing versioned splitter.
   No windows or paraphrase. Replay parent-only, sentence-only and combined
   document rankings, using the same max score and tie order. Reproduce all
   baseline first-stage ranks/scores and the affected original representation
   scores before interpreting changed ranks. Report top-ten cutoff/margin, all
   changed ranks and new target sentence scores. Source remaining outside ten
   is a failure to recover candidate membership even if its rank improves.
2. **Reranker input:** fixed original ten candidates plus manually inserted
   unchanged target in slot 11. Reproduce the previous forced-pool order/scores
   within 1e-4; stop on mismatch. Apply the same layout selector to all eleven
   inputs, retaining candidate IDs/order, original query and pinned MiniLM.
   Measure target rank/score/fifth-competitor margin and shared unaffected scores.
   Recovery requires target in five; better scores alone do not count. This is
   conditional ranking after artificial insertion, not end-to-end retrieval.

Capture actual embedding and reranking token IDs and compare untruncated
encodings. Require original embedding-score control agreement within 1e-5 and
shared reranker scores within 1e-4. Verify exact page/character spans, complete
initial and later evidence, removed header/footer material, native PDF text,
asset hashes/routes and unchanged corpus/protected files. Persist input/design/
script/label hashes before scoring. Include basic selector fixtures for whitespace,
nonmatching layouts and malformed/missing/duplicate headings/footers, and ensure
full-page replacement is unambiguous for actual affected chunks.

No source/index/database/default/model/label changes, query rewrites, synthetic
semantic scoring, extra window sizes or all-question benchmark. One affected
example cannot establish general layout performance. Even positive-source
recovery needs later negation/temporal controls and broader evaluation before
promotion. Do not choose additional conditions after seeing scores.
