# Dense-preserving candidate union — 2026-11-08

Preserving the dense top ten and adding the BM25 top ten raises known-source
candidate coverage from 22/26 to 24/26. It includes Q20 and Q25 without removing
any dense candidate. MiniLM still misses all six original known sources at five,
and final known-source hits decline from 20/26 to 18/26. Q25 finishes sixth.
Retain current production settings; this is useful candidate-retrieval evidence,
not a demonstrated final-ranking improvement.

## Frozen design and controls

Wrote the [design](hybrid-union-design-20261108.md) before scoring. Three fresh
conditions ran on the unchanged 176-PDF corpus and 26 unchanged development
questions, each followed by the same pinned MiniLM reranker:

- Dense10: current ten vector candidates per query formulation.
- Dense20: twenty vector candidates per formulation, controlling for a larger
  reranking budget ceiling.
- Union10+10: all Dense10 candidates plus the top ten positive BM25 candidates
  per formulation, deduplicated by document; no fused-ranking cutoff.

Retained dense candidates first, then appended lexical candidates. Every union
contains every Dense10 document. Original dense parent wins duplicate identities.
Union insertion position is not a relevance rank; no pre-rerank top-five metric
is assigned to the concatenated pool.

Preserved the prior experiment's BM25 tokenizer and settings, existing query
glossary/hints, reviewed-spacing overlay, vectors, complete-parent input and Q2
follow/flights policy. BM25 remains lowercase alphanumeric, no stopword removal,
stemming or manual key-term selection, k1=1.5, b=.75. No lexical preprocessing
or reranker change is mixed into the union test.

Most questions have at most twenty candidates in Union10+10. Q2 keeps both
formulations, unions their pools, and scores every candidate for both queries
before the existing rank fusion. Its realized pool is 14 for Dense10, 31 for
Dense20 and 27 for Union10+10. Thus Dense20 and union share a maximum budget
ceiling but not an identical realized number of passages or tokens.

## All-question results

| Condition | Hits @1 | Hits @3 | Hits @5 | MRR @5 | Mean known-source coverage @5 | Candidate-pool hits |
|---|---:|---:|---:|---:|---:|---:|
| **Dense10 reference** | **11/26** | **16/26** | **20/26** | **.5538** | **66.67%** | **22/26** |
| Dense20 | 11/26 | 16/26 | 17/26 | .5224 | 57.69% | 22/26 |
| Union10+10 | 11/26 | 16/26 | 18/26 | .5321 | 63.46% | **24/26** |

Zero search errors. Candidate hits mean a question has at least one labeled
filename/page in its actual pool, not exhaustive relevance recall. The 26
questions are tuned development labels, incomplete and partly paraphrased;
these results are not answer accuracy or holdout performance.

The previous fused-top-ten hybrid achieved 21/26 candidate hits and 16/26 final
hits @5. Union improves both relative to that historical configuration, but
still trails the Dense10 final reference. The fresh Dense20 control also loses
final hits, showing that adding candidates can expose ranking weaknesses even
without a lexical branch. No condition recovers an original missed question
in its final five.

## Original six misses

Ranks below are within the full reranked pool; excluded means the source never
reaches MiniLM.

| Question | Dense10 | Dense20 | Union10+10 |
|---|---:|---:|---:|
| Q2, aircraft followed | Excluded | Excluded | Excluded |
| Q14, apparent fighting | 7 | 12 | 11 |
| Q20, fighter-pilot reporter | Excluded | Excluded | **13** |
| Q21, ATC-positive/TCAS-negative | 9 | 10 | 9 |
| Q24, Navy/orb/size | Excluded | Excluded | Excluded |
| Q25, cylinder beneath wing | Excluded | Excluded | **6** |

Union's added candidate hits are Q20 and Q25. Both were lexical top-ten sources
(ranks 9 and 7) outside dense top twenty (ranks 25 and 44). This demonstrates
complementary candidate coverage in this run, beyond merely doubling dense
depth. Q2 and Q24 still lack their labeled sources in the union.

Q25's 18-document union reranks as:

| Rank | Filename | Passage content | MiniLM score |
|---|---|---|---:|
| 1 | 237UAP00054.pdf | Cylinder paralleling aircraft 3,000 feet above | 2.751507 |
| 2 | 237UAP00094.pdf | Underneath, unknown size | 1.135639 |
| 3 | 237UAP00007.pdf | Red unmanned aircraft passing underneath | .970109 |
| 4 | 237UAP00046.pdf | Long cylinder over the top of aircraft | -.036854 |
| 5 | 237UAP00073.pdf | Unidentified phenomenon above aircraft | -.576472 |
| **6** | **237UAP00636.pdf** | **10 feet below right wing; football-sized cylinder** | **-.947516** |

The lexical-only pool previously ranked the Q25 source third because its
competitor set differed. Union retains dense competitors that MiniLM scores
above the source. Preserving candidate membership cannot guarantee preserving
or improving final rank.

## Lost known-source hits and label limitations

Union loses Q5 and Q7 relative to Dense10; no new final hit offsets them. Q11's
first known-source rank changes 2→3 while remaining a hit. Dense20 loses
Q5/Q7/Q22; Q22 remains fourth under union but falls sixth under Dense20.

- Q5's known source, 00007, moves 5→12 in union and 5→10 in Dense20.
- Q7's former fifth source, 00512, moves to tenth in union and ninth in
  Dense20. Another labeled source, 00001, enters union but finishes ninth.

These are known-source regressions, not proof that every new result is worse.
Q7's union leaders 00022, 00075 and 00012 explicitly describe multiple aircraft
reporting sightings; they are plausible additional labels requiring human
review. Q5's new third result, 00092, includes the pilot's belief that the
observed object may have been a military aircraft, also potentially relevant.
Its first two results do not explicitly establish the requested resemblance.
No labels were changed or extra hits credited.

All common Dense10 candidate MiniLM scores remain exactly unchanged in Dense20
and union across all benchmark passes. Demotions therefore reflect added
competitors and, for Q2, the unchanged rank-fusion policy operating on the larger
pool; they are not numerical score shifts from batch composition in this run.

## Relationship screen

Reused the prior 15 full-corpus challenge scenarios and exact saved dense/BM25
branch top tens. Reran Dense10 and Union10+10 with the same queries and passages.
Synthetic replacements retain synthetic identities with no real PDF citations;
the Q21 checks use the real 00611 source against forward/reversed queries.
These cases remain separate from the 26-question benchmark. Dense20 was not
run on the screen because only top-ten branch lists were saved in that artifact.

| Selected challenge | Dense10 target rank | Union target rank |
|---|---:|---:|
| Q14 positive fight-paraphrase template | Excluded | **1** |
| Q14 plain positive dogfighting | 1 | 1 |
| Q14 plain **not dogfighting** | Excluded | **1** |
| Q14 negated dogfighting template | Excluded | 12 |
| Q14 ordinary circling | **5** | 7 |
| Q20 fighter investigates civilian report | Excluded | 10 |
| Q20 fighter nearby, civilian reporter | Excluded | 11 |
| Q20 explicitly negated fighter report | Excluded | 13 |
| Q21 concise forward sensor relationship | 1 | 1 |
| Q21 concise reversed relationship, contradictory source | **1** | **1** |

Union recovers a useful synthetic positive but newly promotes the plain negated
dogfighting passage to first. It avoids Dense10's ordinary-circling top-five
promotion in this screen, yet still fails the sensor reversal. No reliable
relationship handling is demonstrated; do not promote the method on positive
recovery alone. All Dense10 screen orderings, target ranks and scores reproduce
the prior artifact.

## Workload and verification

| Condition | Total unique candidates across 26 questions | Actual query/passage pairs | Median per-question reranking ms |
|---|---:|---:|---:|
| Dense10 | 264 | 278 | 339 |
| Dense20 | 531 | 562 | 629 |
| Union10+10 | 480 | 507 | 588 |

Union adds 229 scored pairs, about 82% over Dense10; its median unique pool is
18 versus 10, with range 17–27 including Q2. Dense20's median is 20 and maximum
31. These are actual deduplicated counts, including Q2's doubled inference work.
Timing is one warm instrumented sequential pass per condition, reranking stage
only, excluding retrieval, HTTP, model initialization and independent post-call
token checks. Passage lengths and union composition differ. Total stage times
were 9.80s/17.63s/18.19s for Dense10/Dense20/union respectively; fewer pairs or
lower median do not establish an overall speed advantage over Dense20.

Reconstructed current dense/BM25 branch rankings for every formulation against
the previous experiment. Verified all 176 parents, page spans and original PDF
hashes; all 278 dense reference candidate scores and 26 final lists reproduce.
Checked that all Dense10 candidates survive every union. Captured 1,749 actual
runtime token pairs across benchmark/screen: all IDs equal untruncated encodings,
no overflow, maximum 471 tokens. Protected state matches the preceding run and
all nine database table fingerprints and original/assets/application/migration/
dependency/label hashes match before/after. Diagnostic assertions and whitespace
checks passed; application tests were not rerun.

## Disposition

Keep the current Dense10 reference and preserve union as an experimental
candidate-retrieval option. The test supports a lexical branch's complementary
coverage, while identifying final relevance/relationship ranking as unresolved.
Changing lexical preprocessing or rerankers would require a separate frozen
experiment; do not move the cutoff to six merely to credit Q25. Human review of
new plausible sources is also needed to interpret known-source regressions.

No application/default/source/index/label/dependency changes or new services.

- [Frozen design](hybrid-union-design-20261108.md)
- [Reproducible script](diagnostics/hybrid/candidate_union.py)
- [Pools, branch ranks, complete reranking, runtime inputs and integrity checks](results/hybrid-union-176/20261108T144052311402Z/results.json)
- [Preceding fused hybrid experiment](hybrid-176-results-20261108.md)

Run `uv run python benchmarks/diagnostics/hybrid/candidate_union.py` from the
repository root. Requires the preceding hybrid artifact, unchanged local index
and cached models. Output is timestamped and Git-ignored.
