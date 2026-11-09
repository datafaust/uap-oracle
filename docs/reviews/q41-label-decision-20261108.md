# Q41 additional source accepted — 2026-11-08

Accepted `237UAP00259.pdf`, PDF page 1, as additional Q41 support in
[dataset v5](../../benchmarks/faa_questions_v5.json). The original supporting
`237UAP00510.pdf`, page 1, remains unchanged. V4 bytes, all 69 prior source
labels and all 50 question records are preserved except this one appended label.

Question: “Are there reports of a white oval object directly ahead of an aircraft?”
The additional source says “off the front” and describes the phenomenon as
white and oval, traveling toward the aircraft. Its direction wording is less
precise than the original source's explicit 12-o'clock description. Acceptance
retains that qualification; the question and original relevance criteria are
not rewritten to assert an exact bearing absent from the supplemental report.

Both PDFs share the date, N899SC/G280, SNA–HOU route, FL430 and location details.
They appear to be parallel records of the same reported encounter, an assistant
inference rather than verified event identity or independent corroboration.
Neither source document is merged or discarded.

The source was already first in the saved token-safe final ranking, following
initial retrieval rank 3. A read-only exact first-stage check reproduced the
saved top ten and placed the original 00510 source at rank 85 of 575. The latter
is outside the ten-candidate pool and was not reranked. Those measured ranks
are in the [local diagnostic artifact](../../benchmarks/results/q41-source-ranks/20261108T194443423299Z/results.json).

Verified both original PDF hashes/text and visually inspected both pages during
review. On acceptance, rechecked the new source's hash, exact evidence quotes
and the existing read-only dataset validator for all 50 questions. No new search,
inference, rescoring, application/index/database changes or tests were needed.
V5 scores have not been measured; previous 39/50 results remain v4 results.

The strategy is to finish relevance review, then freeze the revised labels before
further ranking experiments. Later measure both finding at least one valid
source and coverage of the broader accepted source set. Do not assume every
parallel report belongs in a five-result list or count them as separate encounters.
Preserve reviewed failures so label additions do not hide unsupported results.
