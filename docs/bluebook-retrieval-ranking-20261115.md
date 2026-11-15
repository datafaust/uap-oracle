# Blue Book retrieval ranking baseline — 2026-11-15

**Page Hit@1: 10/15 (66.7%); Hit@5: 12/15 (80.0%); MRR@5: 0.7222.**
Case Hit@1: 13/15 (86.7%); Hit@5: 15/15 (100%); MRR@5: 0.9133.

## Scope and labels

Fifteen new questions: five direct factual, five semantic/paraphrased, five
difficult or ambiguous. All 45 original JPGs were inspected in derived contact
sheets; selected faint text and handwriting were enlarged. Questions and expected
pages were frozen **before the first retrieval run**, based on the JPGs, not the
NARA OCR. The [dataset](../benchmarks/bluebook_ranking_15.json) records exact
questions, expected case NAID/object ID/case-page position, JPG path/SHA-256 and
visual evidence notes. Review was by the agent; **no human verification is claimed**.
Existing human references were not used or modified. The indexed OCR remains
`unverified`; visual question-label review does not promote its status.

Labels accept any listed supporting page. Delaware near-duplicate analyses and
both copies of the Hynek index are accepted. Questions explicitly requesting a
card, checklist, sketch, order or memorandum require that source type. Unlisted
pages remain unjudged, so these are known-source measures, not exhaustive recall.
Related topics occur in the earlier five-query smoke set; this is a small exposed
development baseline, not an independent or held-out test. Q11 deliberately accepts
index pages in two different cases, making its case-level hit less discriminating.

All searches used the existing API function behind the CLI, **standard defaults**,
limit 5, collection `nara-597821-ocr-pilot`, database port 5434. Narrative cosine
retrieval; `aviation-v1` glossary; reranking, hints, query policy and context off;
original text view. No glossary expansions matched these questions. No indexing,
OCR, scoring, chunking or runtime changes. Corpus before/after snapshots matched:
45 page-documents, 58 parent chunks/vectors, 966 unused sentence vectors.
BGE: `BAAI/bge-small-en-v1.5`, 384 dimensions,
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.

## Metrics

Hit@k is the proportion of questions with at least one accepted page in the first
k results. MRR@5 averages the reciprocal of the first accepted rank; a miss in
the five results contributes zero. **This is truncated MRR, not full-ranking MRR.**
Case metrics credit any returned page in an accepted catalog case, using the
**original page-result positions**, without collapsing duplicate cases or reranking.
A case hit does not imply that the retrieved page supports the question.

| Group | Page Hit@1 | Page Hit@5 | Page MRR@5 | Case Hit@1 | Case Hit@5 | Case MRR@5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| all (n=15) | 66.7% | 80.0% | 0.7222 | 86.7% | 100.0% | 0.9133 |
| direct (n=5) | 60.0% | 100.0% | 0.7667 | 80.0% | 100.0% | 0.9000 |
| semantic (n=5) | 80.0% | 80.0% | 0.8000 | 100.0% | 100.0% | 1.0000 |
| difficult (n=5) | 60.0% | 60.0% | 0.6000 | 80.0% | 100.0% | 0.8400 |

## Questions and expected sources

Page aliases: **A = 28929106** (Delaware), **B = 28930727** (Fairbanks),
**C = 28938318** (Ernest Harmon/Newfoundland), **D = 28974949** (Oregon City
folder, also containing Dayton material), **E = 29000814** (Evanston).
`A2/28929108` means case A, original case page 2, object 28929108. All served
pilot PDFs have one page; these positions refer to the original case map.

| Q | Group | Question | Accepted case-page/object | Page rank | Case rank |
| --- | --- | --- | --- | ---: | ---: |
| 1 | direct | Which laboratory did the Delaware incident analysis recommend contacting for a possible identification? | A2/28929108, A3/28929109, A4/28929110 | 3 | 1 |
| 2 | direct | What altitude range is entered on the Fairbanks flying-object checklist? | B4/28930731 | 1 | 1 |
| 3 | direct | What conclusion is entered on the Ernest Harmon AFB record card dated 2 September 1950? | C1/28938319 | 2 | 2 |
| 4 | direct | How long does the Oregon City record card say the observation lasted on 18 November 1957? | D1/28974950 | 1 | 1 |
| 5 | direct | What course is entered on the Evanston record card for the 15 May 1963 sighting? | E1/29000815 | 1 | 1 |
| 6 | semantic | Find the Delaware analysis that considers a weapons-test explanation but says missing observation times prevent a firm identification. | A2/28929108, A3/28929109, A4/28929110 | miss | 1 |
| 7 | semantic | Which Fairbanks assessment questions the claimed clear sky because the weather record shows some cloud cover? | B2/28930729 | 1 | 1 |
| 8 | semantic | Which report describes someone approaching a person-like outline near a beach and then experiencing a flash and an injured hand? | C1/28938319 | 1 | 1 |
| 9 | semantic | Find the Oregon City summary that treats the story as unreliable despite a round object moving with the wind. | D1/28974950 | 1 | 1 |
| 10 | semantic | Where is the Evanston sketch page that describes a dark body with window-like lights that seemed to revolve? | E4/29000818 | 1 | 1 |
| 11 | difficult | In the Hynek incident index, under which explanatory category is incident 66 listed? | A5/28929111, B14/28930741 | 1 | 1 |
| 12 | difficult | Which 28 May 1948 special order releases a first lieutenant from active duty and routes him via Seattle and rail to Fort Worth, Texas? | B11/28930738 | 1 | 1 |
| 13 | difficult | Find the Newfoundland memorandum from Captain A. G. Love that quotes a priority message received on 7 September 1950 about radar contacts. | C2/28938320 | miss | 5 |
| 14 | difficult | Which record card in the Oregon City case folder actually gives Dayton, Ohio as the location and suggests Venus despite a possible direction error? | D6/28974955 | 1 | 1 |
| 15 | difficult | What was the Evanston witness doing just before noticing the object, and which constellation was he looking for? | E6/29000820 | miss | 1 |

## All top-five retrieved pages

Each cell is **case-page/object, cosine score** (rounded to six decimal places).
Column position is the retrieval rank. Full precision and winning chunk IDs are
in the local result JSON. These are ranking similarities, not confidence values.

| Q | Rank 1 | Rank 2 | Rank 3 | Rank 4 | Rank 5 |
| --- | --- | --- | --- | --- | --- |
| 1 | A1/28929107, 0.643228 | C1/28938319, 0.643216 | A2/28929108, 0.628905 | A4/28929110, 0.626729 | A3/28929109, 0.622833 |
| 2 | B4/28930731, 0.781502 | B3/28930730, 0.742305 | E2/29000816, 0.712083 | B8/28930735, 0.711568 | D7/28974956, 0.683796 |
| 3 | E10/29000824, 0.657384 | C1/28938319, 0.649996 | B3/28930730, 0.647810 | B9/28930736, 0.641738 | B11/28930738, 0.639663 |
| 4 | D1/28974950, 0.771594 | D6/28974955, 0.689119 | E1/29000815, 0.665401 | B4/28930731, 0.645837 | A1/28929107, 0.638664 |
| 5 | E1/29000815, 0.677457 | D6/28974955, 0.595709 | D1/28974950, 0.584460 | E2/29000816, 0.574257 | B8/28930735, 0.571900 |
| 6 | A1/28929107, 0.653738 | C1/28938319, 0.651192 | E2/29000816, 0.632803 | B4/28930731, 0.629080 | E10/29000824, 0.628257 |
| 7 | B2/28930729, 0.736718 | E8/29000822, 0.678516 | B3/28930730, 0.657131 | B4/28930731, 0.655867 | D13/28974962, 0.652465 |
| 8 | C1/28938319, 0.690877 | A1/28929107, 0.622406 | D1/28974950, 0.596044 | E2/29000816, 0.589512 | D5/28974954, 0.582461 |
| 9 | D1/28974950, 0.658915 | D3/28974952, 0.644448 | E8/29000822, 0.632499 | D8/28974957, 0.630422 | D5/28974954, 0.618703 |
| 10 | E4/29000818, 0.637489 | D8/28974957, 0.627628 | E1/29000815, 0.623179 | E3/29000817, 0.603062 | E10/29000824, 0.572458 |
| 11 | B14/28930741, 0.642253 | A5/28929111, 0.634010 | A3/28929109, 0.620041 | D5/28974954, 0.608670 | A4/28929110, 0.601516 |
| 12 | B11/28930738, 0.696473 | B8/28930735, 0.571301 | B12/28930739, 0.560977 | B7/28930734, 0.559924 | C2/28938320, 0.551424 |
| 13 | E10/29000824, 0.626770 | B11/28930738, 0.607715 | B10/28930737, 0.604716 | B3/28930730, 0.604448 | C1/28938319, 0.603025 |
| 14 | D6/28974955, 0.745880 | D1/28974950, 0.707240 | D7/28974956, 0.651427 | D3/28974952, 0.648985 | D5/28974954, 0.648376 |
| 15 | E1/29000815, 0.694032 | E3/29000817, 0.658141 | D6/28974955, 0.655772 | D8/28974957, 0.647435 | E2/29000816, 0.638842 |

## Failures and likely causes

**Q6 — semantic/OCR mismatch, page miss but case rank 1.** All three accepted
analysis pages discuss missiles and missing timing information. Their OCR mangles
Delaware as `belaware`/`beleware`, ram-jet as `rai-jot`/`ran-jet`, and identification
phrasing. The paraphrase “weapons-test explanation” is absent verbatim. The record
card wins, but does not supply the timing rationale. Semantic mismatch and OCR
damage are plausible contributors; this run cannot isolate their causal effects.

**Q13 — severe OCR damage, page miss and case only at rank 5.** The original
memorandum header/introduction visibly identifies Newfoundland, Captain A. G.
Love, a priority message and 7 September 1950. OCR has `Lovo`, `Redar Contacts`
and `The following pricuity receivod 7 1950`, omitting key location/date words.
It is largely fragmented afterward. The returned C1 card belongs to the same
folder but is not this memorandum. Recognition loss is the strongest observed
explanation; no corrected-text counterfactual was indexed or tested.

**Q15 — semantic mismatch/boilerplate dilution, page miss but case rank 1.**
The relevant answer survives OCR as `Returning from am evening job. was looking
for constella-` followed by `tion Bootes.` It occupies two lines among a long
questionnaire template. The expected chunk has no Evanston location word; the
query asks about Evanston, and the overview card wins. This favors a semantic
localization failure over wholesale OCR loss, with minor OCR/hyphenation effects
possible. The title exists in metadata but is not prepended to chunk embeddings.

**Q1/Q3 — top-one ranking failures, not top-five misses.** Q1 finds the correct
laboratory analysis at rank 3; damaged laboratory/place names plausibly weaken
its match, while generic record cards outrank it. Q3 retains the requested
conclusion exactly in OCR, yet an Evanston summary page outranks the Harmon card
by about 0.0074 cosine similarity. A semantic ranking mismatch is more evident
here than missing evidence. Similarity alone does not establish passage support.

**Chunking:** the expected pages for Q1, Q3, Q6, Q13 and Q15 each have one chunk,
and the surviving relevant OCR is inside it. No boundary split or missing vector
was found to explain these failures. Long boilerplate can dilute a single vector;
that is a hypothesis, not a measured chunking intervention.

**Ambiguity and successes:** Q11 retrieves the two duplicate Hynek index pages
at ranks 1–2; accepting both avoids an arbitrary copy penalty. Q14 retrieves the
Dayton card at rank 1 despite its Oregon City catalog case identity; folder
identity is not event location. Q10 finds the handwritten sketch at rank 1.
Q2 retrieves the specifically requested checklist, while other pages also give
altitude estimates. These examples show why page labels, requested document type
and case identities need separate judgments. Labels are not exhaustively judged
over all question/page pairs and may need later human adjudication.

## Reproduce

Run from the repository root using the existing pilot database and local inputs:

```bash
export DATABASE_URL=postgresql://uap:uap_local@localhost:5434/uap_bluebook_pilot
.venv/bin/python benchmarks/diagnostics/bluebook_ranking/run.py \
  --questions benchmarks/bluebook_ranking_15.json \
  --output data/evaluations/bluebook-ranking/reproduced.json
.venv/bin/uap search 'What altitude range is entered on the Fairbanks flying-object checklist?' \
  --collection nara-597821-ocr-pilot --limit 5
.venv/bin/pytest -q benchmarks/diagnostics/bluebook_ranking/test_run.py tests/test_evaluate.py
```

The runner reuses existing `search` and `corpus_snapshot`, checks labeled JPG
hashes and database page identities, then records all top-five pages/scores,
page/case ranks, grouped metrics, model identity and implementation hashes. It
never writes to the database or source files. Five focused tests passed, including
miss denominators, multiple acceptable pages and case rank in original page slots.
The CLI reproduction of Q6 matched all five result identities and full scores.
Two complete runs returned identical ranks and scores; the second only adds
implementation hashes to its audit metadata. No questions or labels were revised
after looking at retrieval results.

Recorded run: `2026-11-15T18:49:05.818820+00:00`; base implementation commit `930262c`.
Dataset SHA-256: `be19fb00287de64250e1743759a9f5eefdc5a3f2e39c6713517f396014a7c1d7`.
Local full result: `data/evaluations/bluebook-ranking/baseline-recorded.json`
(SHA-256 `f8484acead4a7df8862cd3b45c2a4eb731a74d60cb6a7011b18966c40933cf67`).
Contact sheets/enlargements and full JSON are ignored local evaluation artifacts.
The committed dataset and tables preserve labels and all 75 ranked results;
no original image, transcription, reference or production retrieval code changed.
