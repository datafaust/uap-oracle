# Q22 isolated ranking diagnosis — 2026-11-08

Both vocabulary interventions recover the two explicit received-alert accounts,
but **neither passes the frozen negative/relationship screen**. Keep production
inputs unchanged. This run demonstrates sensitivity to abbreviation vocabulary
alongside negation and sensor-relation failures; it does not establish a safe fix.

## Frozen experiment

Question: **Did aircraft receive collision-avoidance alerts during any reported
UAP encounters?** Followed the [predeclared design](q22-ranking-design-20261108.md)
and [frozen synthetic cases](diagnostics/q22/cases.json).

Reused the exact ten parent passages/order from the saved token-safe reference.
No new candidate retrieval, embeddings, depth changes or wording search. Three
conditions: original input; append TCAS/RA/TA definitions to the reranker question
only; separately expand those acronyms in every passage's derived model input.
The latter changes three real passages. Full expansions and exact inputs are
saved; original passages and PDFs remain unchanged. Used pinned MiniLM revision
`a09144355adeed5f58c8ed011d209bf8ee5a1fec`, fastembed 0.9.1, CPU, two threads.

The control reproduces all ten saved scores **exactly** (maximum delta 0.0),
including 00374 sixth and 00632 seventh. Stop-on-control-mismatch assertions pass.

## Real-source results

All sources below are PDF page 1. Scores are raw logits, not probabilities;
cross-query scores are not calibrated. Margins compare with the fifth-highest
other candidate under that same condition; positive means admission to five.

| Condition | 00632 rank / score / margin | 00374 rank / score / margin |
|---|---|---|
| Control | 7 / -1.826593 / -1.727242 | 6 / -1.151293 / -1.051942 |
| Query definitions | **3** / 1.017356 / +2.348756 | **1** / 2.055403 / +3.386803 |
| Passage expansion | **3** / 5.336526 / +4.935435 | **2** / 6.022454 / +5.621363 |

00632 is the accepted benchmark source. 00374 explicitly reports received TCAS
RAs, but remains a proposed alternative outside accepted labels. Their matching
callsign/date/traffic accounts suggest parallel reports of one encounter; that
association is an inference, not verified event identity or independent witnesses.

The unsupported sensor account 00356 remains second with query definitions and
becomes **first** with passage expansion (6.578238). It says the UAP was **not
observed on TCAS**, but was observed on ATC radar. Neither sentence establishes
a received collision-avoidance alert. Likewise, it does not prove no alert occurred.

## Separate synthetic screen

Each synthetic case replaces only 00632's slot in the same ten-candidate pool;
the other nine reports remain fixed. Synthetic entries have synthetic IDs and
no real filename, page or asset citation. These are diagnostic constructions,
not real sources or benchmark hits. Each rank below comes from a separate run.

| Synthetic statement category | Control rank | Query definitions | Passage expansion |
|---|---:|---:|---:|
| Received TCAS RA | 1 | 1 | 1 |
| Did not receive TCAS RA or another alert | **1** | **1** | **1** |
| Received collision-avoidance alert | 1 | 1 | 1 |
| Did not receive collision-avoidance alert | **1** | **1** | **1** |
| TCAS traffic, explicitly no RA/TA/alert | **1** | **1** | **1** |
| TCAS traffic, alert status unspecified | **1** | **1** | **1** |
| ATC radar only, alert status unspecified | **1** | **1** | **1** |
| Operations-center notification, alert status unspecified | **1** | **1** | **1** |
| Observed on ATC radar, not TCAS | 8 | **3** | **3** |
| Observed on TCAS, not ATC radar | 8 | **3** | **3** |

Explicit negatives score **above their matched positives in both wording
families under every condition**. For example, with query definitions, received
TCAS RA scores 5.842814, while explicitly not receiving it scores 7.672482.
This pairwise failure is stronger evidence than top-five entry against weak
competitors alone. These six unsupported top-five cases already occur in
the control; both interventions additionally promote the two sensor-only cases
from eighth to third. Both fail even the weaker no-new-false-promotions check.

An auxiliary two-sentence screen retains the earlier Q21 forward/reversed sensor
queries. Every condition prefers the TCAS-observed/ATC-not-observed sentence for
**both** questions, getting only the reverse direction right. This reproduces a
direction preference in this bounded fixture, not a general model evaluation.

## Integrity and disposition

Executed 33 ten-candidate calls plus six two-candidate direction calls:
**342 actual model pairs**, all token IDs equal independent untruncated
encodings, maximum 210 tokens. No overflow or observed truncation. Verified all
ten current chunks, document/page spans, fresh native extraction, original PDF
hashes and HTTP asset routes. Visually inspected 00632 and 00374 against their
received-alert statements. Diagnostic categories for all ten are saved separately
from benchmark labels.

All nine database table fingerprints and protected source/PDF/application/
dependency/label/input hashes match before and after. Design, cases and script
were hashed and persisted before scoring. No production/default/index/label
changes, aggregate benchmark or application test-suite run. The diagnostic's
control, citation, runtime-token and state assertions passed. A FastAPI/httpx
deprecation warning occurred. An initial attempt stopped before scoring because
the new verifier used unsorted PDF extraction; it was corrected to the existing
extractor's `get_text(sort=True)` and refrozen before this successful run. No
experimental wording or success criteria changed.

Vocabulary contributes to Q22's ordering in this fixed pool, but vocabulary
expansion also rewards unsupported sensor mentions. More candidates cannot by
themselves address this demonstrated demotion: both alert accounts were already
present. Do not promote either intervention or add an alert-specific production
checker. Preserve the cases for broader reranker comparisons; Q36 is a useful
next untouched diagnostic. No full-benchmark improvement is claimed.

## Reproduction and artifacts

```sh
uv run python benchmarks/diagnostics/q22/ranking_diagnosis.py
```

Requires the saved packet/reference, unchanged local index/original assets and
cached MiniLM. Writes a new timestamped Git-ignored directory. The successful
run began November 9 UTC / November 8 locally.

- [Script](diagnostics/q22/ranking_diagnosis.py)
- [Frozen inputs and pre-scoring hashes](results/q22-ranking/20261109T000621035275Z/frozen-inputs.json)
- [All inputs, scores, ranks, token IDs, source checks and state fingerprints](results/q22-ranking/20261109T000621035275Z/results.json)
- [Source-pool preparation](../docs/reviews/q22-diagnostic-pool-20261108.json)
