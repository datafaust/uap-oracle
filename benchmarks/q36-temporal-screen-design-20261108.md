# Q36 REMARKS temporal/negation screen — frozen design, 2026-11-08

Use the original Q36 question and pinned MiniLM/runtime. Keep the original ten
real full-parent competitors/order from the REMARKS-layout experiment. Reproduce
the eleven-source REMARKS control, including source 00030 first, and all scores
within 1e-4. Stop on mismatch. No fresh retrieval, embeddings, query preparation,
windows, layout alternatives or model change.

Freeze ten synthetic cases before inference: two families (source-like report
context and plain narrative), each containing a positive and four unsupported
alternatives: explicit rejection of the other-flight explanation; another crew
merely witnessing the same sighting; movement-only later update; and identification
of unrelated traffic from a different incident. The last case must not contain
another qualifying UFO-to-flight reassessment: Q36 asks about any crew/report,
so merely changing the crew/event name would not make a true account negative.

Each synthetic case replaces the positive source's artificial slot 11, keeping
the ten real competitors fixed. Give synthetic text only synthetic identities
and no real filename/page/asset citations. No joint insertion or score tuning.
Retain exact input text, ranks, logits and margin over fifth real competitor.
Compare each positive's score with all four negatives in its wording family;
the pairwise comparison uses scores from independent fixed-pool calls, with
query, model and real competitor scores held constant.

Frozen pass criteria: real REMARKS control remains first; both synthetic
positives enter five; every synthetic positive strictly outranks every negative
in its family; and all eight unsupported cases stay outside five. Record each
criterion separately and any false promotion; score improvements alone do not
count. A failed semantic screen is an expected possible finding, not a failed
execution. These diagnostic labels are constructed expectations, not reviewed
source labels or exhaustive relevance judgments.

Verify current corpus against the prior layout run; original source/page spans,
PDF hashes/asset routes and derived target span/evidence; frozen script/design/
cases/label/input hashes; unchanged shared real scores within 1e-4; actual
untruncated token IDs and protected database/application/source state. Exactly
eleven scoring calls, 121 model pairs. No adaptive cases after observing results,
application/index/label/default changes, full benchmark or semantic competence
claim beyond this bounded screen. If it fails, do not proceed automatically to
candidate-generation work or promote the layout change on this evidence.
