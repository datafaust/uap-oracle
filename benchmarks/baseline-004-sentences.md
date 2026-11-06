# Optional narrative + sentence retrieval

Implemented additive sentence indexing and the opt-in `narrative-sentences`
retrieval mode. Narrative-only search remains the default. This implements the
measured candidate from [Q19 diagnosis](q19-diagnosis-20261106.md), without changing
questions, labels, source text, original PDFs, or existing narrative vectors.

Each sentence is a verbatim parent-chunk substring with stable identity, parent
chunk ID, end-exclusive chunk/page offsets, representation version, and the same
embedding model/revision as narrative search. The separate child table cascades
on parent deletion. Ingestion creates both representations; unchanged ingestion
repairs missing sentence vectors. `uap index-sentences` backfills stored chunks
without extraction or narrative re-embedding, commits per document, logs failures,
and supports retries. Repeated migration is idempotent.

Search scores all eligible representations before grouping by maximum score per
document and selecting five unique documents. Responses retain the parent chunk
as `passage` and expose the winning sentence/provenance in `match`. Both modes
identify their retrieval settings; the evaluator records them plus sentence
index counts/model versions. Optional search returns HTTP 409 if any required
sentence representation is missing. Its reads use a consistent database snapshot.

## Corpus upgrade and integrity

Started with the Q19 target as a six-sentence slice. The full backfill then added
231 sentences for the other 56 documents, with zero failures. Total: 237 sentence
vectors alongside 57 retained narrative vectors. A repeated backfill skipped all
57 documents and added zero rows. Model remained `BAAI/bge-small-en-v1.5`, 384
dimensions, version
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
Sentence representation: `punctuation-sentences-v1`. Extraction and narrative
chunking versions remain unchanged.

Before/after fingerprints match for all collection documents, pages, chunks,
narrative embeddings, and assets. All original PDF hashes match. Every sentence
matches its parent substring and recorded original page spans. Processing-run
records and the new sentence table are the intended additions.

## Actual API-path benchmark

Both runs called the API search function in process, with the same collection,
26 unchanged draft-v2 questions/labels, aviation-v1 glossary, top-k five, and no
threshold. Their corpus snapshots match and remained unchanged during each run.
The narrative control reproduces all 26 saved glossary-baseline filename lists.
The enabled mode reproduces all 26 diagnostic narrative-plus-sentence result
lists. Labels are incomplete, unlisted documents remain unjudged, and this is a
development set, not independent generalization evidence.

| Measure | Narrative control | Narrative + sentences |
|---|---:|---:|
| Known-source hits @1 | 12/26 | 15/26 |
| Known-source hits @3 | 16/26 | 18/26 |
| Known-source hits @5 | 18/26 | 21/26 |
| MRR @5 | 0.549 | 0.647 |
| Mean known-source coverage @5 | 64.1% | 73.7% |
| Search errors | 0 | 0 |

Q19's known source `237UAP00517.pdf`, PDF page 1, moves from rank 20
(cosine 0.641732) to rank 1 (cosine 0.820769). The returned parent narrative still
covers page-text characters [229,747); the winning sentence covers [523,611),
with chunk-relative offsets [294,382).

| Question | Control first-known rank @5 | Enabled |
|---|---:|---:|
| Q1 | absent | 1 |
| Q3 | 1 | 5 |
| Q4 | 2 | 1 |
| Q6 | 4 | 3 |
| Q7 | 2 | 1 |
| Q8 | 3 | 2 |
| Q11 | 1 | 4 |
| Q12 | 1 | 3 |
| Q15 | 5 | 1 |
| Q16 | 2 | 1 |
| Q19 | absent | 1 |
| Q24 | absent | 5 |

Other first-known ranks are unchanged. Q22 remains first, Q14 remains absent.
No existing question-level top-five hit is lost; early ranking regresses for
Q3/Q11/Q12. Full per-source ranks and result lists are in the saved runs.

## Verification and limits

`UAP_TEST_DB=1 uv run pytest -q`: 27 passed. Tests cover decimal and whitespace
boundaries, unpunctuated tails, multi-page and long-chunk provenance, ingestion
idempotence, stored-text repair without extraction, sentence selection with
parent context, unique-document grouping across multiple parent chunks, missing
index HTTP 409, invalid-mode HTTP 422, logged embedding failure/retry, and cascade
cleanup. Existing OCR and ingestion tests also passed. A dependency deprecation
warning from FastAPI/Starlette's test client remains.

Audited all 260 returned citations across both benchmark runs against stored
chunks and page spans. All 57 original-PDF routes returned HTTP 200 with matching
SHA-256 hashes. Benchmark bytes match the earlier baseline and diagnosis.

The initial evaluation attempt overlapped backfill and was correctly rejected
by corpus-change checks; those artifacts are preserved but excluded here. The
runs linked below were performed after indexing finished.

Sentence splitting uses punctuation followed by whitespace/end. Abbreviations
can split incorrectly; an existing chunk boundary can fragment a sentence. Whole
narratives retain context but maximum-score grouping does not enforce negation
or cross-sentence relationships. More sentences may give a document more chances
to score highly. Exact scoring and per-request index-completeness validation
need performance review on larger corpora. No lexical search, reranker, generated
answers, frontend, or new embedding model was added.

Artifacts (generated results are Git-ignored):

- [Narrative control](results/sentence-control/20261106T184122123930Z/results.json)
- [Enabled search](results/sentence-enabled/20261106T184123867760Z/results.json)
- [Backfill/integrity verification](results/sentence-index-implementation/verification.json)
- [Verification script](results/sentence-index-implementation/verify.py)
- [Citation and baseline audit](results/sentence-index-implementation/audit.json)
- [Audit script](results/sentence-index-implementation/audit.py)
