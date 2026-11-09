# Q3 candidate depth 10 versus 20 — frozen design, 2026-11-08

Two actual local /api/search requests, original Q3 question, final limit five.
Keep baseline-013 corpus, embedding/reranker models/revisions, narrative-sentence
retrieval, glossary/hint/policy/spacing settings fixed; context off. Only change
candidate depth 10 to 20. No source/query/label/default/index modifications.

Reconstruct all 575 first-stage ranks once; reproduce Q3 initial-audit ordering
and saved top-ten IDs/cosines, including source 00005 at rank 19. Require depth-ten
control scores/order/final five to match the saved reference (score tolerance
1e-4); stop on mismatch. Both pools must be exact prefixes of the same ranking.
Keep the full original narrative, including the subsequent tentative planet
account. No selected-sentence substitution, forced inclusion or rewriting.

Measure source pool membership, reranked position/logit, margin over fifth other
candidate and final five at each depth. Shared scores must agree within 1e-4;
record exact differences. Recovery means the source genuinely enters the final
five at depth twenty. Report failure if it remains below five. No third depth,
semantic synthetic scoring or adaptive condition after viewing results.

Freeze/persist exact design, script, reference, initial-audit and v7 hashes before
scoring. Verify actual untruncated MiniLM token IDs for all 30 pairs, all twenty
candidate source/page spans, fresh native PDF text, asset hashes/routes and
unchanged protected database/source/application/label state. Single-request
times are observational, not a performance benchmark. A recovery would be a
single-question result, pending temporal controls/broader fixed-label evaluation;
it does not authorize a global candidate-depth change.
