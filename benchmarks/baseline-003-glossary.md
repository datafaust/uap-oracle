# Narrative retrieval with aviation query glossary

Compared the same 26 original questions and draft-v2 labels against the unchanged
57-document narrative index, top-k 5. Used the existing API search path in process,
the same BGE-small model/revision, and no threshold or model instruction. Only
query preparation changed. No PDFs, page/chunk text, indexed embeddings, or
labels were modified.

| Measure | Glossary off | aviation-v1 |
|---|---:|---:|
| Known-source hits @1 | 11/26 | 12/26 |
| Known-source hits @3 | 15/26 | 16/26 |
| Known-source hits @5 | 17/26 | 18/26 |
| MRR @5 | 0.511 | 0.549 |
| Mean known-source coverage @5 | 60.3% | 64.1% |
| Search errors | 0 | 0 |

Q22's supporting source `237UAP00632.pdf` moved from exact rank 12 to 1.
Q21's `237UAP00611.pdf` improved from 27 to 18, remaining outside five.
Only Q21 and Q22 triggered expansion. No existing top-five known-source hits
were lost. The off run reproduced the complete saved narrative-baseline result
lists for all 26 questions. Both runs had identical corpus snapshots and
confirmed that the corpus remained unchanged during evaluation.

The glossary appends TCAS/RA/TA definitions for collision-avoidance wording and
ATC for air-traffic-control wording. It also contains narrowly matched ARTCC,
ACFT, PIC, FL, IFR, and VFR entries. Additional terms have unit coverage but no
retrieval benefit is established by this dataset. See
[glossary design and FAA sources](../docs/aviation-glossary.md).

Validation: 24 tests passed with database integration enabled. Actual HTTP checks
through FastAPI's in-process client confirmed original query preservation,
verbatim database-backed passages, the default profile, off-switch behavior, and
HTTP 422 for an unsupported glossary profile. Exact source ranks were inspected
with limit 50 separately from the benchmark runs.

Limitations: the terminology hypothesis was developed using Q22, so this gain is
development-set tuning, not independent generalization evidence. Labels remain
incomplete. Appending definitions retains wording/negation but does not ensure
the embedding model respects their logical relationships. No domain-trained
model or whitespace repair was introduced.

Local artifacts (Git-ignored):

- [Glossary on](results/glossary-on/20261106T181545211300Z/results.json)
- [Glossary off](results/glossary-off/20261106T181546453143Z/results.json)
