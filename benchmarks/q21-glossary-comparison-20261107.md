# Q21 controlled glossary comparison — 2026-11-07

Removing bundled RA/TA definitions slightly improves Q21's supporting-source
position, but does not recover it in the top five. Disabling the glossary makes
its position worse and loses Q22's known-source hit. Keep application settings
unchanged: this experiment does not establish a retrieval benefit from changing
the glossary.

## Controls and method

Three complete runs of all 26 unchanged draft-v2 questions through the actual
in-process API search function. Fixed configuration: narrative-plus-sentence
retrieval, MiniLM reranking with ten candidates per formulation,
`follow-flights-v1`, `reviewed-spacing-v1`, and the `aviation-v1` query hint.
The hint is a separate setting from the glossary and remains enabled in all
three conditions. The original question always feeds MiniLM.

- **Current:** unmodified `aviation-v1` glossary.
- **Off:** no glossary definitions; all other settings remain fixed.
- **No bundled RA/TA:** retain the glossary but replace its TCAS definition bundle
  with `TCAS = Traffic Alert and Collision Avoidance System`. Other entries and
  matching rules remain unchanged. This removes the automatically bundled RA/TA
  definitions for every matching question, without selecting by question number.
  Only Q21 and Q22 have changed embedding inputs in this dataset. Neither
  question explicitly requests resolution/traffic advisory terminology.

The reduced condition is a temporary in-process query-preparation override in
the diagnostic script. It is not an application profile. Persisted runs identify
the override, its exact rule/hash, script hash, and actual prepared query text;
the evaluator's base profile field remains `aviation-v1`.

Corpus: 57 original PDFs, 57 narrative chunks/vectors and 237 sentence vectors.
Embedding model: `BAAI/bge-small-en-v1.5`, dimension 384, revision
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
MiniLM revision: `a09144355adeed5f58c8ed011d209bf8ee5a1fec`.
The fresh control reproduces all 26 saved best-configuration top-five chunk
lists and all candidate cosine/MiniLM scores within 1e-6/1e-4 respectively.

## Q21 results

Question: “Are there reports where air traffic control radar detected a UAP, but
the aircraft’s collision-avoidance system did not?”

Supporting source: `237UAP00611.pdf`, PDF page 1, chunk
`26cbd19ff4abdd81510f655e`. Evidence: “UAP NOT OBSERVED ON TCAS. HOWEVER, UAP WAS
OBSERVED ON ATC FACILITY RADAR.”

| Condition | Initial rank | Cosine | Rank after reranking within pool | Returned in top five? |
|---|---:|---:|---:|---|
| Current | 7 | 0.752491 | 9 | No |
| Off | 10 | 0.782991 | 10 | No |
| No bundled RA/TA | 6 | 0.761020 | 8 | No |

Cosine values from different prepared queries should not be treated as a common
confidence scale: glossary-off has a higher target cosine but a worse relative
rank. Every Q21 top-five list is identical:

1. `237UAP00606.pdf`
2. `237UAP00612.pdf`
3. `237UAP00618.pdf`
4. `237UAP00628.pdf`
5. `237UAP00609.pdf`

All five state absent radar observation. The glossary variants do not correct
the ATC-positive/TCAS-negative relationship failure in these results.

The supporting source's MiniLM score is exactly unchanged at -0.494358 in all
conditions. Every candidate shared with the control also has an exactly
unchanged Q21 MiniLM score. The reranker still receives the same original
question and source text. Rank movement after reranking comes from pool
membership changes, not improved understanding by MiniLM. Removing RA/TA
replaces `237UAP00604.pdf` (score 0.660963, above support) with
`237UAP00636.pdf` (-2.183179, below support), which explains the 9-to-8 change.

## Whole-benchmark results

| Measure | Current | Off | No bundled RA/TA |
|---|---:|---:|---:|
| Known-source hits @1 | 17/26 | 17/26 | 17/26 |
| Known-source hits @3 | 23/26 | 23/26 | 23/26 |
| Known-source hits @5 | 25/26 | 24/26 | 25/26 |
| MRR @5 | 0.767308 | 0.757692 | 0.767308 |
| Mean known-source coverage @5 | 92.95% | 89.10% | 92.95% |
| Questions with known source in candidate pool | 26/26 | 25/26 | 26/26 |
| Search errors | 0 | 0 | 0 |

Without the glossary, Q22 loses `237UAP00632.pdf`: its candidate position changes
from first to absent, and its final position from fourth to absent. Q22 is the
only changed final top-five list and the only changed final known-source rank.
The reduced condition reproduces every current final top-five chunk list and
all known-source ranks, including Q22's fourth-place hit.

## Interpretation and verification

The current glossary helps Q21 relative to glossary-off and is needed to retain
Q22's hit in this configuration. The automatically bundled advisory vocabulary
has a small adverse effect on Q21's initial rank relative to the reduced
condition, but removing it supplies no measured final retrieval gain. These
results narrow the explanation: glossary preparation is a contributing input
choice, while this ablation leaves the reranker relationship failure unresolved.
It does not test supplying definitions to MiniLM or a different embedding model.

Before/after fingerprints match for all nine database tables, application code,
migrations, dependency files, README/decisions, question/label bytes and all 57
original PDF hashes. All 390 returned citations match current stored parent
chunks, page ranges, document IDs and original-PDF asset references. Every stored
chunk was checked against its original page substring. Each result list contains
five unique documents. No ingestion, reindexing, source changes or application
changes were made. The experiment uses real read-only searches and assertions;
no database-writing application tests were run.

Labels are incomplete and the questions are a development set. These findings
do not establish performance on unseen questions or a larger archive. A useful
next experiment would hold the Q21 candidate pool fixed and compare reranker
query preparation, including sensor-reversal checks before accepting any gain.

## Artifacts

- [Reproducible script](diagnostics/q21/glossary_comparison.py)
- [Complete comparison, Q21 pools, integrity checks and per-condition run paths](results/q21-glossary-20261107T125613133527Z/results.json)

Run `uv run python benchmarks/diagnostics/q21/glossary_comparison.py` from the
repository root. Each run creates a new Git-ignored timestamped result directory.
The historical control artifact referenced in the script must be present.
