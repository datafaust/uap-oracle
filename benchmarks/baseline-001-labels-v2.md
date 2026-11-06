# Initial baseline with confirmed additional labels

The user confirmed all five proposed supporting source labels for questions
7, 8, 11, 12, and 16. They are now included in
`faa-57-retrieval-draft-v2`, with `review_status: user_confirmed` on each addition.
Original questions and supporting sources are unchanged. Labels remain incomplete.

This is a **label-only rescore** of run `20261106T170720816107Z`, not a retrieval
improvement or a new search run. All retrieved passages, rankings, model settings,
and corpus metadata were preserved. The original run and the
[v1 dataset](versions/faa_questions.v1.json) remain available.

| Measure | Original labels | Updated labels |
|---|---:|---:|
| Known-source hit rate @1 | 2/26 (7.7%) | 5/26 (19.2%) |
| Known-source hit rate @3 | 7/26 (26.9%) | 11/26 (42.3%) |
| Known-source hit rate @5 | 10/26 (38.5%) | 15/26 (57.7%) |
| Mean reciprocal rank @5 | 0.172 | 0.310 |
| Mean known-source coverage @5 | 36.5% | 45.5% |
| Search errors | 0 | 0 |

Fifteen questions now have at least one known supporting source in the top five.
The eleven remaining known-source misses are questions 1, 3, 4, 6, 14, 17, 19,
20, 21, 24, and 25. With incomplete labels, these remain candidates for passage
review rather than automatic declarations that every returned result is irrelevant.
The tracking, kite, and dogfighting-paraphrase misses remain useful diagnostic cases.

Full local artifacts (ignored by Git):

- [Rescored results and provenance](results/20261106T170720816107Z-labels-v2/results.json)
- [Per-question summary](results/20261106T170720816107Z-labels-v2/summary.md)

The rescore records its timestamp, the revised dataset snapshot/hash, and the
original result-file hash. Every new evidence quote was checked against its
stored source page. No labels were removed and no model or database records changed.
