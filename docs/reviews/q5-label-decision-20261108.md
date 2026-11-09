# Q5 rank-three source accepted — 2026-11-08

The user accepted `237UAP00312.pdf`, PDF page 1, as an additional Q5 supporting
label in [dataset v7](../../benchmarks/faa_questions_v7.json). Original source
`237UAP00007.pdf`, page 1, is retained. All 71 previous source labels and all
question records are preserved except this one append, giving 72 source/page
labels across 50 questions. V7 has not been scored.

The accepted evidence is:

> PIC reported lights indicating the target was an aircraft.

This supports the pilot's aircraft interpretation through lights. It does not
explicitly describe the whole object's outline or independently establish its
identity. That qualification is recorded in `review_note` and `review_flags`;
the user accepted it as a positive source. In the saved token-safe run it entered
at retrieval rank 5 and finished at rank 3.

## Qualified support versus partial relevance

The existing evaluator uses binary membership: any matching filename/page in
`known_supporting_sources` can earn a full known-source hit. It does not inspect
`review_status`, `review_flags` or notes to award partial credit. Therefore:

- An accepted source that answers the question can remain in the positive list
  with qualification/provenance notes, as this rank-three source does.
- A partial or uncertain candidate should remain outside that list, in the
  separate review packet (or a future explicitly separate `review_candidates`
  field). Adding `review_status: partial` inside the positive list would still
  earn full credit with the current implementation.
- Graded judgments and partial-credit metrics would require a deliberate schema/
  evaluator change, preserving historical binary results. No such change is
  introduced by this acceptance.

Rank five, `237UAP00300.pdf`, says the lights appear similar to aircraft landing
lights. This is recorded as an **assistant partial-support proposal**, with no
human decision and no new positive label. It remains in the review packet;
there is no unimplemented graded designation in the active question records.

## Verification

Verified the accepted source's original-byte SHA-256 and exact evidence substring
against fresh native PDF text and the saved result. The full read-only dataset
validator passes, and preservation assertions verify that all previous question/
source records remain intact. The packet now records thirteen accepted sources
and 92 other candidates without a human decision. No model inference, retrieval,
rescoring, application/index/database changes or test-suite run occurred.
