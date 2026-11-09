# Q22 isolated ranking diagnostic — frozen design, 2026-11-08

Freeze before inference. Use the ten verbatim parent passages and retrieval
order in `docs/reviews/q22-diagnostic-pool-20261108.json`. No new retrieval,
embedding, candidate-depth change, label addition or production change.

Question: Did aircraft receive collision-avoidance alerts during any reported
UAP encounters?

Three conditions only:

1. Original question and verbatim passages (control).
2. Append exactly ` TCAS = Traffic Alert and Collision Avoidance System; RA = resolution advisory; TA = traffic advisory.` to the reranker question only.
3. Original question; expand case-insensitive whole-word TCAS, RA and TA in
   every passage to `Traffic Alert and Collision Avoidance System (TCAS)`,
   `resolution advisory (RA)` and `traffic advisory (TA)`, respectively.
   Transform derived model inputs only, in a single regex pass.

Use the pinned production MiniLM/runtime. Require all ten control scores and
order to match the saved reference within 1e-4, including 00374 sixth and 00632
seventh. Capture actual inference token IDs, compare with untruncated encodings,
and verify source text, page spans, PDF hashes and asset routes. Stop if the
control fails. Freeze design/script/cases/labels/input hashes before scoring;
verify database and protected source/application files before and after.

Review categories are assistant diagnostic annotations, not accepted labels:
00374 and 00632 explicitly report received alerts; 00356 describes TCAS
non-observation plus ATC radar observation; 00318, 00591, 00342 and 00366
describe radar non-observation; 00031, 00399 and 00509 have no relevant alert
statement. Lack of an alert statement does not establish that no alert occurred.
00374 remains unjudged for benchmark labels; parallel event identity is inferred.

The fixed synthetic cases file covers two positive formulations, two explicit
no-alert formulations, TCAS traffic with and without explicit absence of alerts,
ATC radar alone, generic notifications and both sensor directions. Replace only
00632's slot, leaving the other nine reports fixed; apply each condition uniformly.
Synthetic records receive synthetic IDs and no real source/page/asset citations.
Report rank, score, margin over fifth competitor and new top-five entries versus
control. Preserve the earlier Q21 forward/reverse distinction in a separate
two-sentence direction screen; neither sensor observation alone proves an alert.

Predeclared success: both real alert accounts in five; both synthetic positives
in five; no unsupported synthetic case in five; positive scores above their
matched explicit negatives; correct preferences in the auxiliary sensor-direction
screen. Also report the weaker no-new-false-promotion check, but do not treat it
as success if the control already promotes unsupported statements. Raw score
gains alone do not count. No wording search, combined condition, new model or
aggregate benchmark. This bounded development screen cannot establish general
relevance or justify a production change.
