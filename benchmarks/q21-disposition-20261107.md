# Q21: remaining benchmark miss and decision to defer — 2026-11-07

**Decision:** retain the current glossary and tested optional retrieval
configuration, preserve Q21 as a known failure, and defer further question-specific
tuning. The 25/26 development result is sufficient to move to broader corpus and
question validation for the local retrieval milestone. It is not a claim of
96.2% retrieval precision, answer accuracy, or completion of all Phase 1 criteria.
Application defaults and production behavior remain unchanged.

## Question and source

> Are there reports where air traffic control radar detected a UAP, but the
> aircraft’s collision-avoidance system did not?

Known supporting source: `237UAP00611.pdf`, PDF page 1, chunk
`26cbd19ff4abdd81510f655e`:

> UAP NOT OBSERVED ON TCAS. HOWEVER, UAP WAS OBSERVED ON ATC FACILITY RADAR.

These are statements in a report, not independently established observations.
The source enters retrieval at rank 7 and falls to rank 9 under MiniLM, outside
the five returned results. The five returned chunks state absent radar
observation. Retrieval supplies the known source to the reranker; the remaining
miss concerns ordering and the requested sensor relationship.

Original PDF SHA-256:
`5adbdddd9ce7ad7add745b88262df4777152b194e86f53f07a0b84e0cf2d3699`.
Local asset route: `/api/assets/f2b5fb4cfaa1fa554cd805d0`. No verified direct
document URL exists in the stored source metadata. Exact candidate passages and
scores are preserved in the
[saved baseline](results/aviation-hints-live/20261106T214949914829Z/results.json).

## Experiments and findings

| Experiment | Result | Disposition |
|---|---|---|
| Current embedding glossary | Q21 retrieval 7; reranked 9; hits @5 25/26 | Retain |
| Glossary off | Q21 retrieval 10; reranked 10; loses Q22; hits @5 24/26 | Reject as improvement |
| Remove bundled RA/TA | Q21 retrieval 6; reranked 8; all final top-five lists unchanged | No demonstrated final gain |
| Append glossary to MiniLM query | Q21 source 4th; remains 2nd for reversed sensors | Do not enable |
| Inline ATC/TCAS acronyms | Q21 source 3rd; remains 3rd for reversed sensors | Do not enable |
| Concise sensor wording | Q21 source 1st in both forward and contradictory reversed query | Do not enable |
| Explicit sensor-evidence rules | Isolates Q21 support; separates alerts from detection; fails wording and cross-incident fixtures | Diagnostic only |

The glossary comparison ran all 26 unchanged questions in three conditions.
Query-preparation tests used five preparations across three intents on the same
ten parent chunks. The evidence experiment scanned 57 narratives, evaluated 17
assistant-annotated real reports and 17 synthetic cases, and scored five intents
over the fixed ten-report pool. State annotations matched 17/17 real reports;
these are source-template development cases, not human-reviewed holdout labels.

Earlier experiments found adjacent sentence pairs recover Q21 but worsen
aggregate ranking quality; the tested BGE INT8 reranker leaves Q21 tenth and
fails the sensor-reversal screen. None justifies a production change for this
question alone.

- [Embedding glossary comparison](q21-glossary-comparison-20261107.md)
- [Fixed-pool reranker query preparation](q21-reranker-preparation-20261107.md)
- [Explicit evidence experiment and failures](q21-sensor-evidence-20261107.md)
- [Earlier sentence-pair diagnosis](q21-pairs-diagnosis-20261106.md)
- [Earlier alternative reranker](q21-alternative-reranker-20261106.md)

## Actual limitation versus synthetic checker failure

The actual retrieval limitation is demonstrated: MiniLM can rank a report highly
for either direction of a sensor relationship despite opposite source evidence.

The cross-incident failure occurred in a **synthetic fixture passed to the
experimental checker**. It combined an ATC-positive statement from one incident
with a TCAS-negative statement from another. This investigation did not
demonstrate that failure in current production retrieval or reviewed FAA reports.
The checker is disconnected from the application. Its failures justify keeping
it experimental; they do not create a new Phase 1 blocker.

This supersedes the earlier recommendation to prioritize encounter grouping
before moving on. Grouping is a prerequisite to promoting that checker, not to
continuing the retrieval project.

## Benchmark interpretation and retained configuration

The best saved optional configuration places at least one labeled supporting
source within five results for 25/26 questions, with first-place hits for 17/26
and zero search errors across 57 PDFs. Labels are incomplete, some questions are
paraphrases, and settings were repeatedly tuned against this set. The result
does not establish exhaustive recall, precision of all returned passages, or
performance on unseen questions.

Use this reference configuration for subsequent comparisons:

```sh
uv run uap evaluate --questions benchmarks/faa_questions.json --limit 5 \
  --glossary aviation-v1 --retrieval narrative-sentences \
  --reranker minilm-v1 --candidate-limit 10 \
  --query-policy follow-flights-v1 --text-view reviewed-spacing-v1 \
  --query-hint aviation-v1
```

These are explicit optional settings, not the API defaults. Preserve the saved
baseline rather than changing defaults or overwriting historical results.

## Research review and engineering judgment

The decision is to stop optimizing one known query and invest in representative
data and independent evaluation. No cited source provides a universal passing
threshold for this project:

- [NevIR](https://aclanthology.org/2024.eacl-long.139/) documents negation
  weaknesses in neural retrieval, including limitations of cross-encoders.
  It supports recognizing Q21 as a credible model limitation; it does not
  require implementing a sensor-specific checker.
- [Assessing relevance](https://www-nlp.stanford.edu/IR-book/html/htmledition/assessing-relevance-1.html)
  emphasizes information needs representative of expected use and assessed
  document relevance. This supports prioritizing realistic archive questions.
- [NIST's TREC process](https://trec.nist.gov/howto.html) separates development
  from final evaluation data. Our tuned 26 questions remain development data.

For a local search tool returning inspectable passages and original PDFs,
25/26 is sufficient to stop this particular tuning effort. It does not declare
the complete archive or all Phase 1 acceptance criteria finished.

## Next work and revisit conditions

1. Expand ingestion through a representative larger batch; verify extraction,
   idempotence, hashes and page citations. Actual full-archive inputs/counts
   still require verification.
2. Collect fresh, human-reviewed queries and supporting pages. Evaluate the
   reference configuration before tuning against those results. Keep Q21 and
   reversal probes as regression cases.
3. Revisit sensor-specific logic if similar failures recur on realistic new
   questions, strict sensor filtering becomes a user requirement, or the checker
   is proposed for production. Promotion requires encounter attribution and
   broader wording coverage.

Q21 remains a miss with unchanged labels; no 26/26 claim is made. Investigation
integrity checks found source PDFs, database tables, index, application code and
existing benchmark labels unchanged. Reproduction scripts and detailed checks
are linked from the individual experiment reports.
