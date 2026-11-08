# Dense, BM25 and hybrid retrieval — 2026-11-08

The lexical path retrieves useful complementary evidence: Q25's source improves
from dense rank 44 to BM25 rank 7, then MiniLM rank 3. But this fixed hybrid
configuration is not an improvement over the retained reference: hybrid plus
MiniLM achieves 16/26 known-source hits @5 versus dense plus MiniLM's reproduced
20/26. Keep production settings unchanged.

## Design and execution

Wrote the [frozen design](hybrid-176-design-20261108.md) before scoring. All
26 original questions, labels, 176 PDFs, source text, indexed vectors and model
identities remain unchanged. Each first-stage condition ran with and without
existing MiniLM:

- Dense: current narrative/sentence max-per-document vectors and active
  reviewed-spacing overlay.
- BM25: complete parent narratives, lowercase alphanumeric tokens, no stemming,
  stopword removal, manual term boosts or synonyms; k1=1.5, b=.75, positive IDF.
  This repeats the earlier diagnostic's intentionally simple lexical definition.
- Hybrid: equal-weight RRF, k=60, over top 50 dense and top 50 positive BM25
  results. A missing branch contributes zero. No tuning sweep followed.

Both branches receive the same existing glossary/hint-prepared query. MiniLM
receives original query formulations and complete parents with existing spacing
preparation. Ten candidates per formulation; Q2 retains the original follow/
flights union and post-rerank fusion. Its actual union sizes are 14 dense,
15 BM25 and 19 hybrid documents. Thus the policy and per-formulation budget are
fixed, but the realized Q2 union workload differs. Pre-rerank Q2 uses rank
fusion of full formulation lists; do not interpret that rank as one query's
global cosine position.

All retrieval is exact local read-only scoring. BM25 is an in-memory diagnostic,
not a new PostgreSQL index or native PostgreSQL full-text implementation.
Hybrid `score` is RRF, BM25 `score` is BM25, and dense `score` is cosine; they
are not comparable numerical scales. Branch contributions are saved separately.

## All-question results

| Method | Hits @1 | Hits @3 | Hits @5 | MRR @5 | Mean known-source coverage @5 | Candidate-pool hits |
|---|---:|---:|---:|---:|---:|---:|
| Dense, before MiniLM | 8/26 | 12/26 | 15/26 | .3923 | 49.36% | 22/26 |
| BM25, before MiniLM | 5/26 | 8/26 | 10/26 | .2545 | 35.90% | 16/26 |
| Hybrid, before MiniLM | 10/26 | 15/26 | 19/26 | .4962 | 64.74% | 21/26 |
| **Dense + MiniLM reference** | **11/26** | **16/26** | **20/26** | **.5538** | **66.67%** | **22/26** |
| BM25 + MiniLM | 11/26 | 13/26 | 13/26 | .4551 | 50.00% | 16/26 |
| Hybrid + MiniLM | 11/26 | 15/26 | 16/26 | .4968 | 57.69% | 21/26 |

Zero search errors. Candidate hits mean at least one known filename/page in the
actual pool; they are not exhaustive recall. Labels are incomplete, tuned
development labels, and the 26 questions include related paraphrases. These
results are neither answer accuracy nor independent holdout performance.

Before MiniLM, hybrid gains Q3/Q6/Q14/Q16/Q21 and loses Q11 relative to dense
before MiniLM (net +4). After MiniLM, hybrid gains no new question-level hits and
loses Q5/Q7/Q8/Q9 relative to the reference (net -4). Q8/Q9 lose their known
sources at candidate selection; Q5 remains in the hybrid pool but finishes 7th.
For Q7, the labeled source changes: dense's 00512 finishes fifth, whereas hybrid
excludes it and places another labeled source, 00001, seventh.

BM25 + MiniLM recovers Q25 but loses Q5/Q7/Q8/Q9/Q11/Q12/Q19/Q26 relative to the
reference. Its success on Q25 does not justify replacing semantic retrieval.

## Original six misses

Numbers are first-stage rank → rank within the actual reranked candidate pool.
An excluded source has no reranked rank. Q2 ranks use full formulation fusion,
not the separate original/flights cosine ranks.

| Question | Dense | BM25 | Hybrid |
|---|---|---|---|
| Q2 | 74 → excluded | 101 → excluded | Outside branch/fusion lists → excluded |
| Q14 | 9 → 7 | 9 → 6 | **3 → 8** |
| Q20 | 25 → excluded | **9 → 9** | **7 → 8** |
| Q21 | 8 → 9 | 11 → excluded | **5 → 7** |
| Q24 | 26 → excluded | 25 → excluded | 15 → excluded |
| Q25 | 44 → excluded | **7 → 3** | **11 → excluded** |

Hybrid helps several first-stage sources but MiniLM can demote them. Q25 falls
just beyond the fixed fused top-ten cutoff despite ranking seventh lexically.
The hybrid shortlist therefore does not preserve all candidates from either
branch. Candidate union with branch quotas would be a different, untested
experiment; increasing the pool here after observing rank 11 would violate the
fixed design.

For Q25's target, BM25's matched terms and contributions are:

| Term | Contribution |
|---|---:|
| wing | 3.997328 |
| cylindrical | 3.445766 |
| a | .521820 |
| an | .494486 |

This is direct evidence that the explicit domain terms provide a useful signal
that the dense shortlist missed. It does not establish the complete spatial or
size relationship. Conversely, BM25's leading Q25 result, 00100 (lights/Starlink),
scores through `a`, `an`, `aircraft`, `are`, `reports`, `s` and `very`, without
`wing` or `cylindrical`. The tokenizer splits the possessive in “aircraft’s” into
`aircraft` and `s`. No stopword removal or stemming means request wording and
possessive fragments can influence ranking, and report/reported are distinct.
These are limitations of this particular lexical baseline, not evidence against
all keyword search. No post-result token removal or term selection ran.

## Separate relationship screen

Reused 11 exact saved synthetic Q14/Q20 texts and four real-source Q21 query
conditions. Each synthetic case replaces one target report in the full corpus
in memory; it has synthetic identities and no real PDF citations. Recomputed
its parent/sentence vectors and BM25 corpus statistics for that scenario. These
are new full-corpus evaluations of saved challenge texts, not repetitions of
their historical fixed-pool ranks. Positive cases and unsupported cases remain
separate from real benchmark metrics and labels.

Selected pre → post target ranks:

| Challenge | Dense | BM25 | Hybrid |
|---|---|---|---|
| Q14 plain positive dogfighting | 1 → 1 | 1 → 1 | 1 → 1 |
| Q14 template positive fight paraphrase | 33 → excluded | 1 → 1 | 5 → 1 |
| Q14 plain **not dogfighting** | 13 → excluded | **2 → 1** | **3 → 1** |
| Q14 template **not dogfighting** | 23 → excluded | 9 → 6 | **5 → 8** |
| Q14 ordinary circling | **5 → 5** | 74 → excluded | 24 → excluded |
| Q20 fighter nearby, civilian reporter | 17 → excluded | 7 → 8 | **4 → 7** |
| Q20 fighter investigates civilian report | 12 → excluded | 7 → 7 | **4 → 7** |
| Q21 concise ATC-positive/TCAS-negative | 6 → 1 | 3 → 1 | 5 → 1 |
| Q21 concise reversed sensors, contradictory 00611 | **5 → 1** | **3 → 1** | **4 → 1** |

None demonstrates reliable relationship matching. Hybrid introduces the plain
negated dogfighting passage into the pool, and MiniLM promotes it to first.
All methods put the established sensor-positive source first for the concise
sensor-swapped contradictory question. Hybrid recovers useful positive
paraphrases while also promoting unsupported cases. Do not count lexical gains
as demonstrated reasoning or entailment improvements.

## Verification, timing and disposition

Verified all 176 source parents against stored page spans and original PDF
hashes. Dense post-rerank control reproduces all 26 saved final lists; separately
verified all 278 reference candidate identities, cosines and MiniLM scores,
including both Q2 passes. Captured 1,296 runtime query/passage pairs across real
and challenge runs: all active token IDs match untruncated encoding; maximum
471 tokens, no overflow. Protected state matches the Q25 audit and all nine
database table fingerprints and original/assets/application/migration/dependency/
label hashes match before/after. Diagnostic assertions and whitespace checks
passed; no application test suite was rerun.

Median reranker-stage observations were 331 ms dense, 266 ms BM25 and 327 ms
hybrid across the 26 questions. These are warm instrumented single passes per
condition, exclude retrieval/model initialization/HTTP, and differ in passage
length and Q2 union work. Branch scoring was timed together and saved per
question; it is not an isolated dense-versus-BM25 performance comparison. Do not
present these as end-to-end API latency or a load test.

Retain the current reference. The useful finding is complementary lexical
evidence, especially Q25, not a successful drop-in hybrid configuration. A
subsequent frozen experiment could compare candidate union with dense candidate
preservation against this fused top-ten shortlist, with explicit increased
reranking cost. A separate lexical-analysis experiment could remove request
boilerplate/possessive fragments while preserving negation. Do not change both
at once or fit weights to Q25. Any promotion needs broader human-reviewed
questions and the same relationship screen.

No application code, defaults, sources, labels or indexes changed. No LLM
generation, new service, dependency or production endpoint was introduced.

- [Frozen design](hybrid-176-design-20261108.md)
- [Reproducible script](diagnostics/hybrid/experiment.py)
- [Complete rankings, term contributions, challenge inputs and integrity checks](results/hybrid-176/20261108T143305276022Z/results.json)

Run `uv run python benchmarks/diagnostics/hybrid/experiment.py` from the repository
root. Requires the saved reference, Q25 audit and challenge artifacts, unchanged
local index, and cached models. Raw output is timestamped and Git-ignored.
