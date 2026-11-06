# Optional combined aviation hint profile

2026-11-06 actual API evaluation of all26 unchanged development questions.
`query_hint=aviation-v1` includes existing dogfighting plus a military hint.
All other settings fixed: narrative+sentence, MiniLM top10, aviation-v1 glossary,
follow-flights-v1, reviewed-spacing-v1, same model/corpus/labels.

Military trigger: whole-word military and phrase fighter pilots, ignoring case;
recognized negation conservatively skips expansion. Appended embedding-only text:
` Related wording: military fighter aircraft; Air Force; USAF; Navy; USN.`
Original question feeds MiniLM. No extra model or query pass. Hints default off;
legacy dogfighting-v1 stays available with unchanged behavior and rule hash.

| Measure | Previous dogfighting-only run | Combined profile |
|---|---:|---:|
| Hits @1 | 17/26 | 17/26 |
| Hits @3 | 22/26 | 23/26 |
| Hits @5 | 24/26 | 25/26 |
| MRR @5 | .754487 | .767308 |
| Mean known-source coverage @5 | 89.10% | 92.95% |
| Errors | 0 | 0 |

Q20 alone gains a known-source hit, finishing third after initial rank10.
Q14 remains3. Q21 remains absent. Every final top-five list exactly reproduces
the saved military expansion diagnostic. This does not resolve MiniLM's
unsupported first/second results for Q20, and recovery sits at the candidate
cutoff. This is development tuning, not independent holdout validation.
Negation/contrasting-category unit checks are bounded safeguards, not evidence
of broad natural-language understanding or general military recall.

52 tests pass including DB integration and tests of legacy behavior, combined
hints, civilian/transport/base contrasts, negation and preserved input. Integrity
audit matches all9 stored tables to the preimplementation diagnostic, verifies
57 PDF hashes and unchanged labels. No ingestion/index/source-text changes.

- [Live results](results/aviation-hints-live/20261106T214949914829Z/results.json)
- [Integrity audit](results/aviation-hints-live/integrity.json)
- [Previous diagnostic and script](q20-expansion-20261106.md)
- [Previous dogfighting-only results](baseline-007-dogfighting-hint.md)
