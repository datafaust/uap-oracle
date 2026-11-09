# Q14 alternative source accepted — 2026-11-08

The user accepted `237UAP00347.pdf`, PDF page 1, as additional support for Q14
in [dataset v6](../../benchmarks/faa_questions_v6.json). Original source
`237UAP00604.pdf`, page 1, remains unchanged. All 70 prior source labels and
all question records are preserved except this one appended source.

The new source's complete REMARKS section says:

> Aircraft reported an unidentified aerial phenomenon off the 12 o'clock while E bound at FL370, 450 NM W of SFO. The unknown
> phenomenon appeared to be dogfighting at approximately FL500. The UAP was not observed on ATC facility radar system.

Acceptance preserves that the observed subject is called a phenomenon, without
explicitly identifying multiple aircraft. It does not establish actual combat.
The saved token-safe reference already ranks this PDF first; no new score is
claimed from the label addition.

Both source forms identify EVA008, RCTP–SFO, January 27, 2024, FL370, 450 NM
west of SFO, apparent dogfighting at FL500 and absent ATC radar observation.
These matching details suggest parallel records of one reported encounter,
an assistant inference rather than confirmed event identity or independent
corroboration. The forms disagree on travel direction (eastbound versus
westbound); neither source text or date was corrected or merged.

Verified exact source quotes and original PDF SHA-256 against the saved result
and fresh native text. The full 50-question read-only dataset validator passes,
and preservation checks confirm only Q14's source append. Q13's related question
and labels remain unchanged; any corresponding addition needs its own review.
No new retrieval, inference, rescoring, application/index/database changes or
test-suite run occurred. V6 remains unscored; historical results keep their own
label versions. The review packet now records twelve accepted alternatives and
93 other unreviewed candidates.
