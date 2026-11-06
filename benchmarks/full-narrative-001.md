# Full-document plus narrative retrieval experiment

Run `20261106T180015Z` compared four representations/ranking methods against
`faa-57-retrieval-draft-v2`, using all 26 unchanged questions and 57 documents.
Model: `BAAI/bge-small-en-v1.5`, version
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
No query instruction, sentence windows, lexical retrieval, or reranking was used.

Narratives were verbatim spans under REMARKS/DESCRIPTION, excluding the SKYWATCH
footer. Original chunk character offsets and PDF page ranges were recorded.
Narrative vectors were computed in memory. Original assets, database records,
application code, questions, and labels were unchanged.

All methods returned five unique documents:

- Full: existing full-document vectors.
- Narrative: narrative vectors only.
- Combined max: highest cosine score from either representation per document.
- RRF: equal-weight reciprocal rank fusion of the full and narrative document
  rankings, using a fixed constant of 60 and both complete 57-document lists.

| Method | Known-source hits @1 | @3 | @5 | MRR @5 | Mean known-source coverage @5 |
|---|---:|---:|---:|---:|---:|
| Full | 5/26 | 11/26 | 15/26 | 0.310 | 45.5% |
| Narrative | 11/26 | 15/26 | 17/26 | 0.511 | 60.3% |
| Combined max | 11/26 | 15/26 | 17/26 | 0.511 | 60.3% |
| RRF | 8/26 | 12/26 | 18/26 | 0.437 | 60.3% |

Combined max selected narrative scores for 129 of 130 returned document slots.
It produced no top-five hit or MRR gain over narrative-only. RRF recovered Q22
and added Q20 relative to narrative-only, but lost Q6. Q2 remained a miss under
both combined methods. Q1 ranked 48 with full text, 11 with narrative-only, 12
with combined max, and 25 with RRF.

Relative to full-document retrieval, narrative and combined-max added top-five
hits for Q3, Q4, Q6, and Q17, losing Q2 and Q22. RRF added Q3, Q4, Q17, and Q20,
losing Q2. The higher RRF hit count came with worse early ranking than narrative.
No ranking method dominated all measured objectives.

The full-document control reproduced the saved v2 baseline top-five filenames
for every question. Corpus text and stored vectors matched before and after.
Labels remain incomplete, and this is a development set, not an independent
holdout. Results measure known filename/page relevance, not exhaustive relevance.
Complete-list fusion here does not establish truncated-candidate behavior at
archive scale. No RRF parameter search was performed.

Local artifacts (Git-ignored):

- [Full results and provenance](results/full-narrative-20261106T180015Z/results.json)
- [All per-question ranks](results/full-narrative-20261106T180015Z/summary.md)
- [Experiment script](results/full-narrative-20261106T180015Z/experiment.py)
