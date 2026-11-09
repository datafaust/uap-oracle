# Q5 controlled semantic-role screen — 2026-11-08

The embedding model prefers affirmative resemblance over observer-only wording
in **3/4** paired comparisons, and over explicitly negated resemblance in **4/4**.
One observer-only sentence outranks its affirmative counterpart, so the frozen
screen does not pass. Every synthetic case, including the negative controls,
scores above the highest real-document match for this query.

These results show some sensitivity to the requested relation, but insufficient
role discrimination in this small wording-dependent screen. They do not prove
the model equates space junk with aircraft or explain every cause of the real
source's rank 7. No production change is demonstrated or adopted.

## Frozen method and actual scores

The [design](q5-semantic-role-design-20261108.md) and [twelve cases](diagnostics/q5/semantic_role_cases.json)
were saved before scoring. Used the original Q5 question unchanged, the pinned
BGE-small model/revision/dimension and standard passage embedding path. Four
wording families contain one positive resemblance statement, one observer-only
statement and one explicitly negated resemblance statement each. Observer-only
controls omit the required relation; they are not asserted contradictions.

| Wording family | Positive | Observer only | Negated | Positive beats both? |
|---|---:|---:|---:|---|
| resembled | .929545 | .900862 | .916085 | Yes |
| looking like | .908100 | .891436 | .895008 | Yes |
| appeared to be | .901857 | **.909858** | .854493 | **No** |
| similar shape | .875644 | .866937 | .859354 | Yes |

Scores are cosine similarities to the same question, not probabilities or
entailment judgments. Ties would not pass. The failed pair is:

**Positive — .901857:**

> An unidentified object appeared to be an aircraft, according to the pilot.

**Observer only — .909858:**

> An unidentified object was reported by the pilot of an aircraft.

The latter does not say the object resembled an aircraft. That reversal is a
concrete ranking failure under this query, despite the model selecting the
positive correctly for the other three wordings.

For the `resembled` family, positive .929545 exceeds negated .916085 by .013459.
Thus the model is not wholly insensitive to negation in these examples. But the
explicit negative remains highly similar to the query; topical similarity should
not be interpreted as support for the requested assertion.

## Relation to the real 575-document ranking

The original real evidence sentence scores .776464; the highest real-document
match scores .832940 and is a generic aircraft-reporting sentence. All twelve
synthetic scores lie above .832940. Each would hypothetically occupy rank 1 if
inserted alone into the frozen real-document score list, with ties placed after
real documents. None was inserted into the database or given a PDF citation.

This is a synthetic single-entry score comparison, not actual retrieval success,
a twelve-document ranking, a revised benchmark or a fair generalization claim.
The short diagnostic statements deliberately reuse the query's concepts and
omit report-specific material. Their uniformly high scores are consistent with
strong topic/wording similarity, but do not isolate whether length, boilerplate,
specific terminology or another model effect drives the real-document ranking.

The preceding [representation audit](q5-representation-audit-20261108.md) remains
the evidence for actual source rank 7. This probe adds a controlled role-ranking
counterexample and shows why similarity alone cannot certify the evidence relation.

## Verification and scope

Reproduced all 575 current first-stage filenames/scores and saved top-ten chunk
IDs/scores within 1e-6. Re-embedded six unchanged real-source controls: the target
parent/evidence sentence, three leading generic observer sentences and the
space-junk parent. All reproduce their saved scores within 1e-5. Their source
chunk/page reconstruction and original asset hashes verify.

Captured actual runtime token IDs for the unchanged query, spacing-overlay
representations and all eighteen controlled passage embeddings. Every input
matches its untruncated encoding; maximum length is 154 tokens. Frozen design,
cases, script, previous audit and v7 label hashes are unchanged. All nine database
table and protected application/source/asset/input fingerprints match before/after.
The diagnostic assertions passed; the semantic acceptance screen failed as reported.

No reranking, query rewriting, source repair, source/index/default/model/label
changes, partial-credit work or all-question benchmark ran. No application tests
were rerun for this read-only diagnostic. Synthetic text has no real source
identities, page references or asset links.

## Disposition

Keep the present production configuration. The model can distinguish these
roles under some phrasings but not consistently, and all negative controls are
highly similar enough to overwhelm this real-document competition. The result
does not justify a new phrase hint, a similarity cutoff or disabling sentence
retrieval for all queries.

The next separate diagnostic can test equivalent query wording on unchanged
real sources, retaining these role/negation cases as controls. Any reranker
investigation should separately examine its real fixed candidate pool, since
the original source already reaches MiniLM and its final rank 6 is not explained
by this embedding-only screen. Neither follow-up was run here.

## Reproduction and artifacts

```sh
uv run python benchmarks/diagnostics/q5/semantic_role_probe.py
```

Requires the unchanged local token-safe index, source assets, cached embedding
model and previous representation audit. Output is a new local timestamped
directory; bulk inputs and generated artifacts stay Git-ignored.

- [Frozen design](q5-semantic-role-design-20261108.md)
- [Synthetic cases](diagnostics/q5/semantic_role_cases.json)
- [Script](diagnostics/q5/semantic_role_probe.py)
- [All scores, controls, token IDs and fingerprints](results/q5-semantic-role/20261108T233854419996Z/results.json)

Saved at `2026-11-08T23:38:54.419996+00:00`.
