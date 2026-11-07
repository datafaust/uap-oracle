# Q21 fixed-pool reranker query preparation — 2026-11-07

Query preparation improves Q21's source rank, but no tested preparation both
recovers the source and reliably excludes it when the sensor relationship is
reversed. Retain the current glossary and application query preparation.

## Controls

Retrieve Q21 once using the unchanged `aviation-v1` glossary, narrative-plus-
sentence mode, MiniLM, ten candidates, `reviewed-spacing-v1`,
`follow-flights-v1`, and `aviation-v1` query hints. The follow policy and hints do
not trigger for Q21. The live candidate order, cosine scores and MiniLM control
scores reproduce the saved best-configuration benchmark. Freeze those ten
documents in original retrieval order, with identical full parent passages, for
every subsequent scoring call. No probe query runs first-stage retrieval.

Five query preparations, three intents each, ten fixed reports: 150 query/passage
scores. Model: `Xenova/ms-marco-MiniLM-L-6-v2`, pinned revision
`a09144355adeed5f58c8ed011d209bf8ee5a1fec`, FastEmbed 0.9.1,
CPUExecutionProvider, two threads. Maximum pair length: 201 tokens, below 512.
Only reranker query text varies. Appended definitions in this experiment are
supplied to MiniLM; this differs from the preceding glossary experiment, which
changed embedding inputs only.

## Queries and source meaning

- **Forward:** unchanged Q21, “Are there reports where air traffic control radar
  detected a UAP, but the aircraft’s collision-avoidance system did not?”
- **Literal reverse:** “Are there reports where the aircraft’s collision-avoidance
  system detected a UAP, but air traffic control radar did not?”
- **Alert reverse:** “Are there reports where aircraft received collision-avoidance
  alerts, but air traffic control radar did not detect the reported traffic?”

`237UAP00611.pdf`, page 1, supports the forward relationship: “UAP NOT OBSERVED ON
TCAS. HOWEVER, UAP WAS OBSERVED ON ATC FACILITY RADAR.”

`237UAP00632.pdf`, page 1, supports the alert reverse: TCAS RA received, with no
primary or secondary ATC radar returns. It is not a confirmed positive label for
literal UAP detection on TCAS. For the literal reverse, the essential check is
whether the explicitly contradictory 00611 is demoted. Preference for 00632 over
00611 is a supplementary comparison, not an assertion that 00632 fully answers
that query. No benchmark labels were added.

Preparations:

1. **Original:** query unchanged.
2. **Append current glossary:** append the existing glossary's TCAS/RA/TA and,
   when matched, ATC definitions to the reranker input.
3. **Append sensor definitions:** same, removing bundled RA/TA definitions.
4. **Inline acronyms:** replace `air traffic control` with `ATC` and
   `collision-avoidance system` / `collision-avoidance` with `TCAS`.
5. **Concise source terminology:** diagnostic query rewrites shown below.

The concise forward/reverse queries differ only by swapped sensor names:

> UAP observed on ATC radar but not on TCAS.
>
> UAP observed on TCAS but not on ATC radar.

The concise alert reverse is `TCAS RA received but no returns on ATC radar.`
These are evidence-informed diagnostic strings, not a general rewriting
algorithm or a proposed automatic production rule.

## Fixed-pool results

All ranks are within the same ten reports after reranking. Lower is better.

| Preparation | Forward: 00611 rank | Literal reverse: contradictory 00611 rank | Alert reverse: 00632 rank |
|---|---:|---:|---:|
| Original | 9 | 10 | 1 |
| Append current glossary | 4 | 2 | 1 |
| Append sensor definitions | 6 | 6 | 1 |
| Inline acronyms | 3 | 3 | 1 |
| Concise source terminology | 1 | 1 | 1 |

Appending the full glossary recovers 00611 within five but promotes the
contradictory 00632 first for the forward query. For literal reverse, it retains
00611 second. Inline acronyms also recover 00611 within five, but leave the
no-radar report 00606 first for the forward query and keep contradictory 00611
third for literal reverse. Sensor definitions alone leave 00611 sixth and do
not recover it within five.

The concise query ranks 00611 first in both sensor directions. Its raw MiniLM
score changes from 8.184102 forward to 8.220844 reversed. The reversed query
therefore scores this explicitly contradictory source slightly higher. This
reproduces the earlier three-report contradiction finding within the actual
ten-report pool. Scores are raw logits, not probabilities.

All five preparations correctly rank 00632 first for the alert reverse. The
model distinguishes that differently worded request more successfully than the
minimal sensor-name swap; this does not demonstrate general sensor/negation
understanding.

The script checks forward rank 1, contradictory-source exclusion from the
literal-reverse top five, preference for 00632 over 00611 on literal reverse,
and alert-reverse rank 1. No preparation passes all checks. Even relaxing forward
recovery to top five would not produce a passing preparation: full glossary,
inline acronyms and concise wording recover the forward source but retain it in
the reverse top five; the other two fail forward recovery.

## Integrity and implications

All nine database table fingerprints, application/migration/dependency files,
README/decisions, benchmark question/label bytes and all 57 original PDF hashes
are identical before/after. Each of the ten fixed passages matches its stored
chunk, PDF page range and original page substring; source asset hashes match.
The pool text/identity hash is asserted unchanged after every scoring call.
There were no scoring errors or truncated inputs. No ingestion, reindexing,
application/default changes or database-writing tests ran.

This experiment does not justify enabling any of these preparations. A
question-level hit alone would hide contradictory ranking behavior. The next
useful experiment is to score explicit evidence for each required sensor clause
and test all four positive/negative combinations, including missing statements.
Such a diagnostic should preserve exact source spans and keep “not mentioned”
separate from “not observed.” Alternative rerankers should pass the same
contradiction tests before a broader benchmark comparison.

No all-26-question benchmark was run in this experiment because no preparation
passed the focused screen. These are development diagnostics using known
sources, not holdout results or proof of generalization.

## Artifacts

- [Reproducible script](diagnostics/q21/reranker_query_preparation.py)
- [All queries, complete ten-report rankings/scores, exact source passages and state checks](results/q21-reranker-preparation-20261107T130408022748Z/results.json)
- [Previous embedding-glossary comparison](q21-glossary-comparison-20261107.md)

Run `uv run python benchmarks/diagnostics/q21/reranker_query_preparation.py` from
the repository root. It writes a new timestamped ignored result directory and
requires the historical baseline artifact referenced in the script.
