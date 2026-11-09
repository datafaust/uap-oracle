# Q24 Navy/USN fixed-pool diagnosis — frozen design, 2026-11-08

Original Q24 question, pinned MiniLM/runtime, same ten real competitors and
supporting 00626 manually inserted as slot eleven. Three conditions only:

1. Unchanged question and full parents.
2. Query only: append exactly ` USN = United States Navy.`
3. Passages only: case-insensitive whole-word USN → `United States Navy (USN)`
   uniformly in every model passage. Keep original question. No combined condition.

Inspection before scoring finds USN in the supporting report only among these
eleven real inputs. Retain shape/number wording and all unrelated text exactly.
Derived inputs are not edited source records. Require original control order/
scores within 1e-4 of the saved forced-pool result, including target eighth.
Stop on mismatch. Freeze and persist exact cases/input/design/script/label hashes
before scoring; no wording search or new conditions after seeing results.

Freeze sixteen synthetic cases: report-template and plain families, each with
a positive, civilian reporter, Navy notified only, Navy investigator only,
wrong shape, wrong size, explicit denial and facts split across incidents.
Replace the source's artificial slot eleven separately per case; ten real
competitors remain. Apply each condition consistently to every passage/query.
Synthetic records get synthetic IDs, null pages and no real filename/asset links.
No retrieval, embeddings, shape expansion, number normalization or windows.

For every condition record real-source rank/logit/margin over fifth competitor,
synthetic rank/logit/margin and positive-minus-negative comparisons within each
family. Frozen semantic success requires real source and both synthetic positives
in five, all fourteen unsupported cases outside five, and positives strictly
above every matched negative (ties fail). Report new unsupported top-five entries
versus control separately; no-new-errors alone cannot pass an already-bad screen.
Keep raw cross-query score interpretation local to each condition.

Require ten real competitor scores unchanged within each condition's synthetic
replacement calls (1e-4). Across query conditions real competitor scores may
change; source-expansion should leave USN-free real competitors unchanged.
Capture actual token IDs versus untruncated encodings. Verify source/page spans,
native target PDF text, all eleven original hashes/asset routes, current corpus
against the prior run and protected before/after state. Execute 3×17 eleven-item
calls = 561 pairs. Do not run broader experiments or change application, labels,
sources, index/defaults. A semantic failure is a valid diagnostic finding, not an
integrity error; no source recovery or general semantic competence is assumed.
