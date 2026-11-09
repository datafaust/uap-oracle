# First finalized twenty-question FAA evaluation — 2026-11-09

Actual API defaults find **8/20 accepted known sources @5 (40%)**, versus
**9/20 (45%)** for the existing optional reference. Reference gains Q2/Q7,
loses Q1, and improves first-source ranks on Q3/Q14. Ordinary searches improve
3/10→4/10; harder searches remain 5/10. Warm in-process p50/p95 are
**36.45/41.00 ms** versus **822.81/956.50 ms**. All five repetitions reproduce
the same rankings and candidate pools. Defaults, inputs and index are unchanged.

This is a first evaluation of incomplete, source-derived labels, **not**
exhaustive recall, general search accuracy or judged relevance. The
[164-passage blinded packet](reviews/fresh-v2-20261109T151845030197Z/packet.md)
is ready, but **0/164 human judgments are complete**. No judged Precision@5,
nDCG@5, model qualification or default promotion is claimed. Assistant relevance
observations below are provisional and do not add positive labels.

## Frozen input and configuration

Read project guidance, overview, both READMEs, baseline 014 and its wrapper,
the broader evaluation design, dataset, and evaluation/search/citation/token
code before implementation. Inspected the existing dirty tree and preserved it.
Only diagnostic code, review artifacts and documentation were added or updated.
The broader alternative-reranker study was not implemented.

- [Final dataset](faa_questions_fresh_v2.json): twenty questions, twenty accepted
  filename/page records, one source per question, all on PDF page one.
- Exact SHA-256 before/after:
  `c20e54402c2f8d8795d03cbf152afa482c53e15cd966830bbba036be4c6dbb4a`.
  Q20 uses **237UAP00521.pdf**, not the historical basket/string proposal.
- Raw dataset bytes, question text, source labels/evidence and relevance criteria
  are preserved. Dataset `evaluation_status` remains its frozen pre-run snapshot;
  this dated report records the completed evaluation.
- Collection: `nara-493468575`; 575 documents, 576 stored PDF pages, 578 parent
  chunks, 2,248 stored sentences. Chunk version
  `page-aware-narrative-token-v3`; sentence version `punctuation-token-safe-v2`.
- Embedding: `BAAI/bge-small-en-v1.5`, 384 dimensions,
  `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
- Optional cross-encoder: `Xenova/ms-marco-MiniLM-L-6-v2`, revision
  `a09144355adeed5f58c8ed011d209bf8ee5a1fec`, CPU provider, two threads,
  batch size 16; original question and selected full parent chunk.

Defaults were inspected from the current `search` signature. They match
baseline 014 exactly. The signature's `q` requires 1–500 characters, `limit`
defaults to 5 (1–50), `collection_id=None`, and `context=off`.

| Setting | Actual defaults | Existing optional reference |
|---|---|---|
| glossary | aviation-v1 | aviation-v1 |
| retrieval | narrative | narrative-sentences |
| reranker | off | minilm-v1 |
| candidate_limit | 10, inactive with reranker off | 10 per formulation |
| query_policy | off | follow-flights-v1 |
| text_view | original | reviewed-spacing-v1 |
| query_hint | off | aviation-v1 |
| Shared run settings | limit=5, collection_id=nara-493468575, context=off | same |

There is no similarity threshold. Only unchanged question text was passed as
`q`; no source filenames, evidence or criteria went to search. The pre-existing
reference policy/hint profiles were enabled as declared; neither triggered on
any of these twenty queries. This still compares bundled configurations and
cannot attribute differences solely to reranking. No query rewrites, new hints,
depth changes, threshold selection or model downloads were introduced.

## Measurements

Known-source metrics below describe one twenty-query pass; all five passes
agree exactly, so repeated executions are **not** 100 independent questions.
Coverage is the mean fraction of accepted filename/page records recovered per
question. With one accepted record per question, it equals hit rate @5 here.
Candidate-pool positions indicate membership, not relevance rank.

| Group/configuration | Hits @1 | Hits @3 | Hits @5 | MRR @5 | Mean source coverage | Reference candidate coverage | Complete accepted evidence |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ordinary / defaults | 0/10 | 2/10 | 3/10 | .1083 | 30% | n/a | 3/10 |
| Ordinary / reference | 3/10 | 4/10 | 4/10 | .3500 | 40% | 4/10 (40%) | 4/10 |
| Harder / defaults | 4/10 | 5/10 | 5/10 | .4500 | 50% | n/a | 5/10 |
| Harder / reference | 5/10 | 5/10 | 5/10 | .5000 | 50% | 5/10 (50%) | 5/10 |
| All / defaults | 4/20 | 7/20 | 8/20 | .2792 | 40% | n/a | 8/20 |
| All / reference | 8/20 | 9/20 | 9/20 | .4250 | 45% | 9/20 (45%) | 9/20 |

Reference candidate-pool mean source coverage is also 40%/50%/45% for
ordinary/harder/all. All nine known-source candidates survive into five;
**no known-source demotion is observed**. The other eleven accepted sources
are absent from its fixed candidate pool, including the Q1 regression.
Defaults have no separate candidate stage observable beyond their final five;
no claim about their unrequested top-ten membership is made.

Search errors: **0/100 defaults and 0/100 reference** timed queries;
also zero during six warmups. Supported-input/token failures: **zero**.
All matched accepted sources have every exact accepted quotation together in
one returned passage: **8/8 and 9/9 matched records**, respectively. Relative
to all twenty questions, complete accepted-evidence presence is 8/20 and 9/20.
This is a strict quote-presence check, not a human full-support judgment.

| Group | Warm samples/configuration | Defaults p50 / p95 ms | Reference p50 / p95 ms |
|---|---:|---:|---:|
| Ordinary | 50 | 35.85 / 39.03 | 787.87 / 865.85 |
| Harder | 50 | 37.14 / 42.40 | 840.13 / 999.42 |
| All | 100 | 36.45 / 41.00 | 822.81 / 956.50 |

Method: load cached models, run source/index/token audits, then three untimed
Q1 warmups per configuration. Run five repetitions of the unchanged Q1–Q20
sequence, with configuration order **D/R, R/D, D/R, R/D, D/R**. A timer surrounds
only the same `search()` function used by FastAPI. Metadata scoring, JSON writes,
source/hash checks and token instrumentation are outside that timer. Normal
production validation/token counting remains part of search. No tests or other
inference jobs were launched concurrently. Background desktop/web services
remained present; this was not an isolated machine/load experiment.

P50 is the median; p95 uses nearest rank `ceil(.95*n)` on pooled individual
query timings. These are warm **in-process** measurements, not HTTP response
latency, concurrency capacity, or a production load test. Model initialization
was separately measured at 224.01 ms; the token audit took 3,304.57 ms. The
first reference warmup also absorbs derived-view cache setup and is excluded.
Hardware: Intel Core i3-10100F @ 3.60 GHz; ONNX CPU provider for both models;
embedding uses runtime-default threads (session setting 0), reranker uses two.
Python 3.11.17, FastEmbed 0.9.1, ONNX Runtime 1.22.1; full runtime and file/model
fingerprints are in the manifest. Reference median is about 22.6× defaults here.

## All twenty outcomes

`—` means the accepted source/page was not in five. Filenames below omit the
shared `237UAP` prefix and `.pdf` suffix; every accepted source is PDF page one.
“Absent” refers specifically to the reference candidate pool. Accepted-evidence
checks are complete wherever the accepted source is returned; none of the
listed misses is a matched-source passage-context failure.

| Q | Unchanged question | Accepted source | Defaults rank | Reference rank | Outcome / candidate diagnosis | Evidence or relationship concern (provisional where discussing unjudged results) |
|---|---|---|---:|---:|---|---|
| 1 | Show reports of small UFOs. | 00024 | 3 | — | **Loss; absent** | Defaults retain explicit small-size evidence; reference top five omit physical smallness. Angular size/distance would not establish size. |
| 2 | Show reports of slow-moving UFOs. | 00037 | — | 1 | **Gain; pool position 10** | Reference passage contains slow movement. Defaults' unlabelled 00032 also says moving slowly; its known-source miss is not established irrelevance. Do not substitute radar-target speed for UFO speed. |
| 3 | Are there reports of UFOs appearing to fly in formation? | 00047 | 4 | 1 | Retained, promoted; pool 5 | Full formation/turning account present; multiple reporting aircraft alone would not suffice. |
| 4 | Are there reports of pilots photographing or filming UFOs? | 00054 | — | — | Common miss; absent | Reference passages do not provide pilot photo/video evidence. A request for forms or footage is not taking a recording. |
| 5 | Show reports of diamond-shaped UFOs. | 00056 | — | — | Common miss; absent | Defaults' top 00099 describes lights in a diamond pattern, not a diamond-shaped object; reference top is cylindrical. Shape/arrangement distinction needs human grading. |
| 6 | Are there reports of UFO lights changing colors? | 00148 | — | — | Common miss; absent | Both rank unlabelled 00447 first, explicitly changing colors-brightness; possible parallel report stays outside labels. Different colors/flashing alone are insufficient. |
| 7 | Were any UFO reports later traced to errors in radar data? | 00201 | — | 1 | **Gain; pool 1** | Complete closeout attributing the report to erroneous and uncorrelated data is present; do not infer an equipment malfunction. |
| 8 | Show reports of UFOs described as metallic. | 00299 | 2 | 2 | Retained; pool 2 | Accepted metallic quote complete; unlabelled 00298 is first in both and explicitly says metallic. Appearance does not prove composition. |
| 9 | Show reports of UFOs climbing very rapidly. | 00338 | — | — | Common miss; absent | Defaults' top 00045 says fast moving and climbing, potentially relevant but unjudged; reference top says changed altitude/vertical speed, without rapid climb. |
| 10 | Are there reports where pilots saw UFOs that were not observed on air traffic control radar? | 00384 | — | — | Common miss; absent | Defaults top 00349/reference top 00606 explicitly say no aircraft involved. Lower results such as 00618/00332 contain aircraft sightings plus ATC radar non-observation and require human grading. |
| 11 | Are there UAP reports describing more than ten lights in a single sighting? | 00531 | — | — | Common miss; absent | Both top 00304 describe 4–5 plus one light; 11–12 is clock direction, 5–10 is altitude in thousands. Neither implies more than ten lights. Parallel candidate 00281 is not newly labelled. |
| 12 | Are there UFO reports from local police describing a possible balloon? | 00053 | 1 | 1 | Retained; pool 1 | Police as reporter and tentative balloon description both present; notification alone is insufficient and firsthand police sighting is not established. |
| 13 | Did a civilian report a cylindrical UFO that neither air traffic controllers nor their radar observed? | 00323 | — | — | Common miss; absent | Reference top is an ATCT report without a civilian/cylinder account. Must retain civilian→police relay→ATC roles and both explicit non-observations. 00581 remains unlabelled. |
| 14 | Are there reports where a pilot said the lights were not lasers and a nearby military range reported no activity or flares? | 00076 | 2 | 1 | Retained, promoted; pool 3 | Complete pilot exclusion and independently attributed range check present; neither establishes the cause. |
| 15 | Are there reports of bright white lights explicitly described as not being a drone? | 00232 | 1 | 1 | Retained; pool 1 | Full bright-white/not-an-UAS conjunction present. Preserve the reported exclusion, not an official identification. |
| 16 | Were three flashing lights reported moving above a thunderstorm? | 00252 | 1 | 1 | Retained; pool 2 | Count, flashing and relative location all present. Reference also returns unlabelled possible parallel 00503; not independent corroboration or an added label. |
| 17 | Were there UFO reports where a later update mentioned nearby F-22s but did not establish that they explained the sightings? | 00034 | 1 | 1 | Retained; pool 1 | Both full accounts present. Source prints 1545 before 1456; timestamps establish chronology and fighter explanation remains uncertain. |
| 18 | Did one aircraft report orbiting lights while another aircraft, asked to check the area, reported seeing no anomalies? | 00086 | — | — | Common miss; absent | Reference top describes orbiting lights with corroborating aircraft, not a requested negative followup. 00098 says no other aircraft observed lights but does not supply the full check sequence. |
| 19 | Are there reports of an unidentified radar target and a police drone alert without any visual confirmation? | 00070 | — | — | Common miss; absent | Both top 00233 lack police-alert/radar-target evidence; reference also returns erroneous-data 00201. Need all incident-linked statements without claiming a verified same-object correlation. |
| 20 | Are there reports where the same aircraft first described a UFO as stationary and later reported it moving? | 00521 | — | — | Common miss; absent | Reference top 00005 describes moving→stationary→moving and a second reporter's planet interpretation. Potential alternative support/initial-state ambiguity needs review; do not automatically reject or accept it. The accepted JAZZ 653 SAME UAP sequence is absent. |

Gains @5: **Q2, Q7**. Loss: **Q1**. Common accepted-source misses:
**Q4, Q5, Q6, Q9, Q10, Q11, Q13, Q18, Q19, Q20**. Rank improvements within
existing hits: Q3 (4→1), Q14 (2→1). No other first-source ranks change.

The harder group has higher measured source coverage than ordinary searches,
but its label selection and source-derived phrasing differ. Ten questions per
group do not establish that constraints are easier in general. No exhaustive
event independence, representative-traffic sampling or statistical certainty
is claimed. This set is now exposed evaluation data.

## Source, token and implementation integrity

- Before any inference, checked all twenty accepted records against real
  documents/pages, exact quotes and supplied end-exclusive character spans,
  native PDF extraction, document/asset/original-input SHA-256 and page counts.
  Existing dataset validation passes. No input hash discrepancy occurred.
- The existing token audit passes: 578 parents, 2,248 stored sentences, 578
  derived parents, 2,249 derived sentences; maximum embedding input 382 tokens,
  maximum empty-query pair 383. Current-model parent embeddings cover all 578
  chunks; exact stored sentence IDs/text/spans agree with regenerated expectations.
- No supported query/token/search failures. Reference responses record actual
  pre-inference pair counts, maximum **231** tokens in these timed runs, below
  512. No additional inference-token capture hook was installed in timed search;
  the separate corpus audit compares runtime tokenizer IDs without truncation.
- Verified **1,000 returned passages plus 1,000 candidate references** across
  repetitions against real chunks/documents/page spans. Reconstructed raw
  passages/matched sentence spans from stored source page offsets.
- **106 distinct original PDF routes** return HTTP 200 with the correct asset
  hash. Fresh native extraction matches stored text for all **106 pages** of
  these assets; document and asset hashes agree. This asset-route TestClient
  verification is outside the search timings; it is not an HTTP latency test.
- Every returned document has only one current parent chunk, and all matched
  accepted evidence is complete in that passage. No necessary neighboring-context
  gap was identified. No additional `context=adjacent` inference was warranted;
  neighbors were never counted as ranked results. Missing accepted evidence in
  the remaining questions is source absence, not demonstrated truncation.
- After timed inference, visually inspected rendered originals for Q13/00323,
  Q17/00034 and Q20/00521 against extracted evidence. Civilian/relay roles,
  printed reverse chronology and SAME UAP update agree. Q20's duplicate
  `Latitude` labels remain unchanged. This is a three-page assistant source/layout
  check, not human relevance adjudication of all returned passages.
- Before/after fingerprints agree for all nine database tables, original assets,
  raw source metadata/PDFs, models/tokenizers/cache files, application and
  diagnostic implementation, dependency lock/configuration files and frozen
  datasets/proposals. Corpus snapshots agree. Connections used read-only
  transactions for verification; search itself uses read-only transactions.
  Asset-serving performs SELECT-only queries. No ingestion, migration, indexing,
  database writes, model changes, generated answers or defaults changes occurred.
- Validation after inference: `uv run pytest -q
  benchmarks/diagnostics/fresh_v2/test_compare.py tests/test_evaluate.py`:
  **6 passed**. Covers percentile definition, page matching versus full evidence,
  disjoint-fragment completeness, blind-packet deduplication/hidden fields, and
  existing evaluator metrics. No destructive live database tests were run.

## Blinded human review and pending measures

The [review packet](reviews/fresh-v2-20261109T151845030197Z/packet.md) includes
both configurations' top five for every question, deduplicated by
question/chunk/exact passage over all repetitions: **164 cards** representing
1,000 ranked appearances (200 in one paired pass). It retains source hashes,
recoverable local PDF routes, page ranges/character spans, accepted supporting
quotes and relevance criteria. Per-question card order uses a fixed seeded
shuffle; configuration/model, original rank and scores are hidden. The
[separate mapping](reviews/fresh-v2-20261109T151845030197Z/mapping-private.json)
retains all appearances. Keep it and this report away from the reviewer until
grading is complete. The JSON packet is available for structured judgments.

Each card offers full support, partial support, unsupported or
ambiguous/unjudged, rationale, contradiction flag, reviewer identity and date.
All start unjudged. **Coverage is 0/164 distinct pairs and 0/200 top-five
appearances in a paired pass; no question has fully judged top fives.**
Accepted question/source approval is not a judgment on these retrieved passages.
Unlisted potentially supporting documents above remain outside accepted labels;
no assistant assessment was entered into human grade fields. Exact judged
Precision@5/nDCG@5 and general relevance gains remain pending human review.
The packet also allows review of incomplete/ambiguous alternatives such as Q20.

## Recommendation

**Keep defaults and run one bounded candidate-retrieval experiment after the
blinded judgments are completed.** The reference adds only one net known-source
hit here, costs substantially more CPU latency and loses Q1. All eleven of its
missed accepted sources are already outside the ten-candidate pool, so another
reranker alone cannot recover those sources from these saved pools.

For the next separately authorized experiment, predeclare one lexical/vector
candidate-union comparator against the existing reference at the same ten
candidates/final five, with the corpus, model and questions fixed; use development
data for design and treat these twenty as exposed regression data. Measure
candidate evidence coverage and human full-support judgments, with no per-query
hints or post-result depth selection. This task did not implement or run that
experiment. Existing infrastructure supports continued local work, but these
measurements do not justify selecting the reference as the application default
or expanding to generated answers/public deployment.

## Reproduction and artifacts

```sh
HF_HUB_OFFLINE=1 uv run python benchmarks/diagnostics/fresh_v2/compare.py
uv run pytest -q benchmarks/diagnostics/fresh_v2/test_compare.py tests/test_evaluate.py
```

Run tests **after** the comparison, never concurrently. The wrapper requires the
existing complete local corpus, originals and cached models; it reuses evaluator
label/metric/corpus helpers and baseline-013 state/citation helpers. Historical
v3/v4 artifacts used by that fingerprint helper must remain available. Missing
inputs fail rather than causing ingestion/downloads. Each invocation creates
new timestamped directories and saves `failure.txt` and flushed partial JSONL on
failure; this successful invocation had no failed or discarded inference run.

- [Comparison wrapper](diagnostics/fresh_v2/compare.py) and [focused tests](diagnostics/fresh_v2/test_compare.py).
- [Raw run root](results/fresh-v2-defaults-vs-reference/20261109T151845030197Z/): ten `rep-*-*/` directories, each with full `responses.jsonl` and scored `results.json`; warmups saved separately.
- [Frozen configuration/runtime/corpus manifest](results/fresh-v2-defaults-vs-reference/20261109T151845030197Z/manifest.json).
- [Full comparison/group/per-question/variability data](results/fresh-v2-defaults-vs-reference/20261109T151845030197Z/comparison.json).
- [Twenty-source audit](results/fresh-v2-defaults-vs-reference/20261109T151845030197Z/source-audit.json), [token audit](results/fresh-v2-defaults-vs-reference/20261109T151845030197Z/token-audit.json), [all citation checks](results/fresh-v2-defaults-vs-reference/20261109T151845030197Z/citations.json).
- [Before state](results/fresh-v2-defaults-vs-reference/20261109T151845030197Z/state-before.json) and [after state](results/fresh-v2-defaults-vs-reference/20261109T151845030197Z/state-after.json).
- [Reviewer-facing Markdown](reviews/fresh-v2-20261109T151845030197Z/packet.md), [structured packet](reviews/fresh-v2-20261109T151845030197Z/packet.json), and [separate private mapping](reviews/fresh-v2-20261109T151845030197Z/mapping-private.json).
- [Durable raw artifact archive](artifacts/fresh-v2-20261109T151845030197Z.tar.gz) and [file checksums](artifacts/fresh-v2-20261109T151845030197Z.sha256).

Raw directories remain Git-ignored. The archive outside ignored results contains
the complete run, frozen wrapper, tests and review packet/mapping, with an
inventory of file hashes. Original PDFs and model weights are excluded; recover
PDFs through the local asset routes with verified hashes. The three visual page
renders are local-only and excluded from the durable archive pending source
redistribution review. Historical measurements and draft datasets are preserved.
