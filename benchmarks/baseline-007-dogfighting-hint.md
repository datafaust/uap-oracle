# Optional dogfighting hint: live implementation verification

All26 unchanged development questions, narrative+sentence search, MiniLM top10,
reviewed-spacing-v1 and follow-flights-v1. Model/corpus/glossary fixed.

| Measure | Hint off | dogfighting-v1 |
|---|---:|---:|
| Hits @1 | 17/26 | 17/26 |
| Hits @3 | 21/26 | 22/26 |
| Hits @5 | 23/26 | 24/26 |
| MRR @5 | .741667 | .754487 |
| Mean known-source coverage @5 | 85.26% | 89.10% |
| Search errors | 0 | 0 |

Q14 absent→3 is the only known-source rank change. Q20/Q21 remain misses.
Default off control reproduces the previous best optional configuration.
The implemented hint matches the diagnostic result while adding conservative
negation blocking and an aircraft requirement. The rule is not a general parser
and remains tuned on this development set; only Q14 triggered in this benchmark.
Unlabeled reports remain unjudged. No holdout or broad paraphrase validation.

47 tests passed with database integration, including hint matching, input
preservation, negation, defaults and API validation. Audit confirms nine stored
tables,57 original PDF hashes and benchmark labels unchanged. No ingestion or
index change. Original query is preserved for reranking; only embedding input
gets the hint. Run metadata records the option/rule hash and actual preparation.

- [Hint enabled results](results/dogfighting-live/20261106T213901800566Z/results.json)
- [Hint off control](results/dogfighting-off-control/20261106T213923944452Z/results.json)
- [Integrity audit](results/dogfighting-live/integrity.json)
