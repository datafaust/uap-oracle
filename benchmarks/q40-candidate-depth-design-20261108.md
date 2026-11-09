# Q40 candidate-depth comparison — frozen design, 2026-11-08

Compare depths 10 and 15 through the actual local API, keeping final limit 5,
original question, embedding/reranker model/revisions, collection, narrative-plus-
sentence retrieval, glossary, spacing view, follow policy and aviation hint fixed
to baseline 013. Context stays off. No source/label/default/index changes.

Reconstruct the complete first-stage ranking once and require its top ten to
match the saved benchmark, including scores. Confirm original 00108 at rank 12.
The depth-10 call must reproduce its prior candidate scores and final five.
Both candidate pools must be exact prefixes of the same first-stage ordering.

Report original source membership and full-pool reranked position at each depth,
all final-five citations, score differences for shared candidates, actual input
token coverage, and observational query times. Capture runtime MiniLM inputs
and compare active tokens to untruncated encodings. Verify candidate source spans
and original asset hashes/routes; protected state must remain unchanged.

If rank-12 evidence reaches the final five at depth 15, this demonstrates a
Q40 candidate-cutoff recovery only. It does not justify a global depth change or
establish better aggregate ranking. If the source remains below five, report the
additional ranking limitation. Do not add more depths or tune after scoring.
