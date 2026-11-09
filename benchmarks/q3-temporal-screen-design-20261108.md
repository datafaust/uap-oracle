# Q3 temporal/conjunction screen — frozen design, 2026-11-08

Keep original Q3 question, pinned MiniLM/runtime, complete original parent
passages and exact depth-twenty retrieval order from the saved API comparison.
Reproduce all twenty real scores/order within 1e-4, including supporting 00005
first (4.921652793884277); stop on mismatch. Preserve the source's subsequent
tentative planet account. No retrieval/embedding, rewrites or extra depths.

Freeze sixteen synthetic cases, source-template and plain wording families,
each containing one positive and seven unsupported alternatives: stationary
only, rapid motion only, brightness alternation while stationary, direction
changes without stopping, different objects supplying separate behaviors,
different incidents supplying separate behaviors, and explicit denial of the
alternating movement. Positive expresses one bright light moving rapidly,
remaining stationary, then moving rapidly again. Negatives explicitly lack
alternation, rather than treating a different but valid alternating sequence as
irrelevant. The template keeps the source's later account unchanged; all entire
case records have synthetic identities, including the copied template positive.

Replace only source slot nineteen once per case, preserving the other nineteen
real competitors and their order. Synthetic entries have synthetic IDs, null
pages and no original filename/asset citations. No joint insertion or iterative
wording search. Store rank/logit/margin over fifth other candidate for each case,
and positive-minus-negative scores within each family. All shared real scores
must remain within 1e-4 of control; report exact differences.

Frozen pass criteria: real positive remains first; both synthetic positives
enter five; positives strictly outrank all fourteen matched negatives (ties
fail); every unsupported synthetic case stays outside five. Report each check
independently. Unsupported entry against weak competitors alone is not the same
as outranking a matched positive, so show both. Counts are diagnostic, not
real-world precision or exhaustive relevance judgments. Semantic failure is a
valid result, not an execution/integrity error.

Persist exact cases/script/design/label/prior hashes and inputs before inference.
Verify current corpus against prior run, twenty original native PDFs/chunks/page
spans/hashes/asset routes, retained target evidence, actual untruncated token IDs
for 17×20 = 340 model pairs, and unchanged protected state. No source/index/
label/default/model/application changes, broad benchmark, additional conditions
or subsequent candidate experiment. Do not promote depth twenty from this case
alone, regardless of semantic-screen outcome.
