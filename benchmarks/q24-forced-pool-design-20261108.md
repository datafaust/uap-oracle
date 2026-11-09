# Q24 forced-pool ranking check — frozen design, 2026-11-08

Two calls only, original Q24 question, pinned production MiniLM/runtime and
verbatim current full parents. Reuse the ten saved baseline-013 candidates in
original retrieval order. First require all ten control scores/order and final
five to reproduce within 1e-4; stop on mismatch. Then append the unchanged
237UAP00626.pdf parent as slot 11, preserving every original candidate.

The target remains measured first-stage rank 75; insertion slot 11 is artificial
and must not be reported as a retrieval gain. Score all eleven and inspect only
the first five as the hypothetical final output. Report target rank, raw logit,
margin over fifth original competitor and score differences for all ten shared
candidates. Require shared scores within 1e-4; record actual differences. Recovery
means rank at most five and positive fifth-competitor margin (report any tie).
A failure is a valid diagnostic result, not an execution error.

Freeze script/design/input/label hashes and exact pools before inference. Verify
current corpus table fingerprints against the initial Q24 audit, original source
page spans/PDF hashes/asset routes for all eleven, actual untruncated model token
IDs and unchanged protected state. No first-stage retrieval, embeddings, query
rewrites, layout changes, synthetic probes, model selection, label/default/index
changes or aggregate benchmark. This test measures ranking conditional on manual
inclusion; it cannot establish general reporter-role/shape/size conjunction competence.
