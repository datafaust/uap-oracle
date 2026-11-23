# Multi-library RAG baseline — 2026-11-23

**Five of 12 source-answerable questions received fully correct, source-supported
answers (41.7%). All three insufficient/ambiguous questions triggered abstention;
two explanations were fully correct and one was partial.** Five answered questions
had full collective citation support (5/5); this narrow denominator must accompany
the 100% figure. No pipeline behavior was changed.

## Scope and reproduction

The [frozen 15 questions and expected evidence](../benchmarks/multi_library/questions.json)
contain four FAA, four Blue Book, four comparisons requiring both, and three
insufficient/ambiguous questions. **Both libraries were selected on every request**,
in FAA then Blue Book order. Expected evidence was frozen before the requests,
using five original FAA PDFs and five original Blue Book JPGs visually inspected
by the agent; a sixth FAA PDF cited by Q2 was checked afterward. PDF/JPG hashes,
case NAIDs, object IDs and original case-page positions are in the definitions.
No generated answer or unverified OCR was used as ground truth. This is an
agent-reviewed, exposed development baseline; no independent human adjudication,
held-out accuracy, exhaustive recall or broad OCR verification is claimed.

Started at **20:06:48 UTC**, finished **20:09:04 UTC**, against main revision
`dd00e8a`. Existing FAA database: 575 documents, 578 parent vectors; existing
Blue Book pilot: 45 page-documents across five cases, 58 parent vectors. Both use
BGE-small-en-v1.5, 384 dimensions, revision
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
Qwen: `qwen3.8-27b-16k:latest`, digest
`3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843`;
existing temperature 0, 16,384-token context, 1,536 output cap, thinking off.

The [runner](../benchmarks/multi_library/run.py) executes the actual
`POST /api/ask` route in an isolated FastAPI TestClient process. Its observer
calls the original search function once per library and the original provider
once per question, capturing results, timings, exact provider messages and raw
model output. There is **no second diagnostic search**, warm-up, retry, reranking,
OCR, ingestion or tuning. All 15 requests were sequential, HTTP 200, with 15 real
Qwen calls. Existing systemd services were not modified or restarted. Connections
use PostgreSQL `default_transaction_read_only=on`; existing corpus snapshots
matched before/after. Existing API/answering/retrieval/generation file hashes are
recorded in the raw run. Core application source is unchanged by this PR.

From the repository root with the existing venv, databases, cached BGE and Ollama:

```sh
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@localhost:5434/uap_bluebook_pilot \
  .venv/bin/python benchmarks/multi_library/run.py \
  --output data/evaluations/multi-library-rag-repeat
```

Override `DATABASE_URL`, `BLUEBOOK_DATABASE_URL`, `UAP_ASSET_DIR` and existing
provider settings only to locate equivalent inputs; record changed settings.
Use a **new** ignored output directory. The runner refuses tracked output paths.
It requires the existing development `httpx` dependency, and adds none.

Raw artifact (ignored):
`data/evaluations/multi-library-rag-20261123/live/run.json`, SHA-256
`802583430c28bf39113946ab4c02b35387c1795ae01ed462ed37ce7a47a4562d`.
It contains every top-five passage, score, document/chunk ID, asset reference,
selected/excluded item and byte size, exact Qwen answer/reason, and per-library,
provider and total request latency. Model input evidence was asserted equal to
the API-returned evidence. All 89 unique returned PDF URLs recovered with matching
SHA-256 and valid checked PDF page ranges. This checks local recoverability, not
all scan contents; Blue Book PDFs are derived one-page wrappers, while their
`source_pages` carry original JPG/object/case-page provenance. Original JPG hashes
for the five expected Blue Book sources were also checked. A separate saved-run
audit checked all 150 candidate page ranges and 28 original JPG hashes/mappings.
No PDFs or scans are
redistributed in Git; large raw responses stay local as requested.

The committed [judgments](../benchmarks/multi_library/reviews.json) bind to that
raw hash. They separate factual correctness, citation support and non-exclusive
failure tags. Recompute the [metrics](../benchmarks/multi_library/metrics.json):

```sh
.venv/bin/python benchmarks/multi_library/score.py \
  --run data/evaluations/multi-library-rag-20261123/live/run.json \
  --output benchmarks/multi_library/metrics.json
```

A repeat run requires a fresh source review and judgment file bound to its new
hash; do not automatically transfer these subjective judgments. Source-label
matching reuses `evaluate.label_ranks`; snapshots reuse `evaluate.corpus_snapshot`
with the existing library routing. Search remains standard narrative top five per
library, aviation glossary on, other retrieval options off, original text view.

## Metrics and definitions

| Measure | Observed result |
| --- | --- |
| FAA / Blue Book / cross fully correct answers | 2/4 / 2/4 / 1/4 |
| Source-answerable task success | 5/12 (41.7%); all remaining seven abstained |
| Correct abstention status on insufficient questions | 3/3; fully correct reasons 2/3, partial 1/3 |
| Fully correct across all 15 | 7/15; one partial, seven missed answers |
| Collective claim support among generated answers | 5/5; all seven citation references resolved |
| At least one expected source retrieved, answerable only | 10/12 (83.3%) |
| All expected sources retrieved, answerable only | 7/12 (58.3%) |
| All expected sources selected, answerable only | 6/12 (50.0%); Q1 still lacks callsign in its passage |
| Retrieved / selected / excluded passages | 150 / 90 / 60 |
| Context allocation | Every question: five FAA + one Blue Book passage; all 60 omissions Blue Book |
| Relevant known source retrieved but excluded | Q5, Q11, Q14 (3/15); answerable subset Q5/Q11 (2/12) |
| Serialized evidence size | 8,004–9,978 UTF-8 bytes; limit 10,000 including provenance |
| Combined retrieval median / p95 | 80.66 / 264.95 ms (sum of sequential library searches per question) |
| FAA retrieval median / p95 | 45.71 / 232.63 ms |
| Blue Book retrieval median / p95 | 36.69 / 46.52 ms |
| Total response median / p95 | 6.18 / 43.25 s |
| Q2–Q15 total median / p95 | 6.14 / 8.99 s |

Nearest-rank p95 is the maximum at n=15; one observation per question is not a
stable latency distribution. First request: 43.25 s total, 42.95 s inside provider;
loading versus generation was not separately measured. Total latency includes
local TestClient handling and observer overhead, excluding later asset checks;
it does not measure browser/network latency. Per-library search timing includes
query embedding, database connection, retrieval and response construction.

Source success requires the labeled filename and inclusive **PDF page** to be
returned, matched within the correct library. For comparisons, *all* requires
both source labels. These are known-source measures, not full passage recall or
proof of sufficient text: Q1 is the clearest counterexample. Q15's source labels
are ambiguity anchors and are excluded from answerable retrieval denominators.
Unlisted passages are unjudged. Citation support checks all substantive answer
claims collectively against cited passages and original pages; an extra citation
need not support every claim by itself. Abstention reasons have no API citations.

## Per-question answers, timings and diagnoses

Questions below are abbreviated; exact wording and expected answers are frozen
in the definitions. Answer/reason descriptions are faithful review summaries,
not replacement ground truth. Full verbatim Qwen output is in the ignored run.
All searched both libraries. Times are **FAA / Blue Book retrieval ms; total s**.

| Q | Focus / requested evidence | Timing | Qwen result and review |
| --- | --- | --- | --- |
| 1 | FAA: SWG615 thunderstorm lights | 232.63 / 32.32; 43.25 | Abstains: cannot identify SWG615; also denies a specific NM distance. Expected FAA page ranked 1 and was selected. Passage lacks callsign/title, but explicitly gives 10–15 NM and above FL370: representation gap plus faulty model rationale. |
| 2 | FAA: CNV3460 orb size/direction | 186.28 / 38.56; 6.62 | Answers orb 1–2 m, eastbound, at FL240; cites F00626 and F00368. Correct and supported by original PDFs. |
| 3 | FAA: SWA986 Starlink | 45.71 / 33.28; 5.26 | Abstains: no SWA986 report. F00637 missing from top five: retrieval miss, appropriate context-level abstention. |
| 4 | FAA: N151SD radar/TCAS | 51.90 / 46.52; 5.66 | Answers not observed on TCAS but observed on ATC radar; cites F00611. Correct and supported. |
| 5 | Blue Book: Delaware laboratory | 45.89 / 37.00; 6.18 | Abstains: selected Delaware cover card has no laboratory. Analysis A2 rank 3 excluded, as are copies A4/A3. Evidence-selection failure; original names Johns Hopkins Applied Physics Laboratory. |
| 6 | Blue Book: Harmon flash/burn | 43.24 / 37.42; 6.37 | Answers silhouette, flash and felt hand burn; insufficient data for evaluation. Cites C1 and acknowledges unverified OCR. Correct and supported by scan. |
| 7 | Blue Book: Oregon City duration | 40.88 / 36.69; 5.41 | Answers 1 hour 23 minutes; cites D1. Factually correct and supported by scan, but omits unverified-OCR caveat. |
| 8 | Blue Book: Evanston activity/constellation | 41.62 / 30.35; 6.11 | Abstains: no witness activity/constellation evidence. E6 absent from top five; stored OCR still has evening job and Bootes. Retrieval failure with separate transcription defects. |
| 9 | Cross: Starlink vs Oregon City explanations | 56.49 / 40.64; 8.99 | Abstains: Oregon City present, specific SWA986 absent. Retrieval failure prevents comparison. |
| 10 | Cross: radar/TCAS vs Harmon limits | 46.26 / 39.88; 7.94 | Answers radar versus TCAS limit and Harmon insufficient-data limit, with report attribution and OCR caveat. Cites F00611 and C1; both originals support all substantive claims. |
| 11 | Cross: thunderstorm vs Evanston sketch lights | 42.16 / 35.46; 5.61 | Abstains: neither requested comparison passage available. F00252 not retrieved; sketch E4 rank 3 excluded. Retrieval and evidence-selection failures; sketch OCR also damaged. |
| 12 | Cross: N809T vs Oregon City balloons | 42.22 / 36.23; 8.50 | Abstains: no N809T/red structured-object report. F00007 not retrieved, D1 selected. Retrieval failure prevents comparison. |
| 13 | Insufficient: exact orb speed | 51.30 / 35.40; 5.12 | Abstains: orb size/direction/aircraft flight level do not supply object speed. Correct; F00626 retrieved and selected. |
| 14 | Insufficient: same physical object | 43.23 / 36.88; 7.12 | Abstains on shared physical identity. C1 rank 4 excluded. Status correct; reason says report “by Ernest Harmon,” confusing location with a person. Partial rationale correctness. |
| 15 | Ambiguous: “What was it?” | 38.35 / 31.30; 5.24 | Abstains because “What was it?” lacks a referent across multiple distinct incidents. Correct ambiguity handling. |

## Ranked source and context ledger

Each list is rank 1→5 **within its own library**, with cosine scores rounded to
four decimals. `+` means selected for Qwen, `*` selected and cited, `−` retrieved
but excluded. Scores were never compared or sorted across libraries. All FAA
references `F00252` mean `237UAP00252.pdf`, PDF page 1. Blue Book references
`A2` mean original **case page 2**, not derived PDF page 2: every returned Blue
Book PDF here has PDF page 1. Cases: A=`28929106`, B=`28930727`, C=`28938318`,
D=`28974949`, E=`29000814`. Exact object IDs for each referenced page follow the
ledger; original filenames are `<case>/<object>.derived.pdf`. Full passage and
chunk identifiers remain in the raw observation, so source-level hits can be
inspected without confusing page and chunk relevance.

| Q | FAA top five: source/score/selection | Blue Book top five: source/score/selection |
| --- | --- | --- |
| 1 | F00252/0.7700+, F00107/0.7662+, F00104/0.7649+, F00116/0.7608+, F00302/0.7586+ | E1/0.7078+, D3/0.6826−, B2/0.6655−, D8/0.6568−, E2/0.6568− |
| 2 | F00626/0.8385*, F00368/0.7456*, F00384/0.7343+, F00630/0.7269+, F00372/0.7163+ | B5/0.6975+, D7/0.6886−, B3/0.6785−, E2/0.6774−, D6/0.6729− |
| 3 | F00217/0.7273+, F00355/0.7260+, F00296/0.7250+, F00216/0.7240+, F00270/0.7179+ | E10/0.7022−, D7/0.6630−, D5/0.6520+, E2/0.6395−, E1/0.6332− |
| 4 | F00374/0.7948+, F00318/0.7389+, F00632/0.7338+, F00031/0.7308+, F00611/0.7306* | D5/0.6563+, E10/0.6526−, E2/0.6448−, D7/0.6426−, D2/0.6367− |
| 5 | F00548/0.6552+, F00549/0.6482+, F00323/0.6466+, F00092/0.6462+, F00019/0.6457+ | A1/0.6432+, C1/0.6432−, A2/0.6289−, A4/0.6267−, A3/0.6228− |
| 6 | F00483/0.6656+, F00345/0.6575+, F00484/0.6542+, F00393/0.6537+, F00531/0.6536+ | C1/0.7494*, E10/0.6603−, E2/0.6590−, B9/0.6473−, B3/0.6447− |
| 7 | F00619/0.6413+, F00565/0.6333+, F00598/0.6291+, F00372/0.6288+, F00035/0.6270+ | D1/0.7716*, D6/0.6891−, E1/0.6654−, B4/0.6458−, A1/0.6387− |
| 8 | F00045/0.6489+, F00331/0.6429+, F00119/0.6427+, F00121/0.6413+, F00410/0.6404+ | E1/0.6940+, E3/0.6581−, D6/0.6558−, D8/0.6474−, E2/0.6388− |
| 9 | F00596/0.7203+, F00468/0.7150+, F00438/0.7146+, F00522/0.7116+, F00589/0.7070+ | D1/0.7422+, D5/0.7322−, E10/0.7246−, B4/0.6955−, D7/0.6913− |
| 10 | F00374/0.7491+, F00611/0.7286*, F00031/0.6959+, F00632/0.6939+, F00356/0.6936+ | C1/0.6742*, D3/0.6352−, D7/0.6312−, D5/0.6299−, E2/0.6230− |
| 11 | F00292/0.7213+, F00127/0.7194+, F00361/0.7046+, F00310/0.7043+, F00125/0.7041+ | D8/0.7022+, E1/0.6904−, E4/0.6671−, E3/0.6596−, E8/0.6577− |
| 12 | F00476/0.7100+, F00596/0.7011+, F00438/0.7002+, F00393/0.6944+, F00586/0.6935+ | D1/0.7689+, D5/0.7028−, E1/0.7024−, D6/0.6817−, D7/0.6760− |
| 13 | F00626/0.7304+, F00368/0.7005+, F00630/0.6675+, F00521/0.6612+, F00445/0.6547+ | B5/0.6491+, B3/0.6251−, B1/0.6242−, B10/0.6219−, B8/0.6106− |
| 14 | F00611/0.7091+, F00134/0.7056+, F00292/0.6865+, F00310/0.6857+, F00539/0.6853+ | D3/0.6838+, D8/0.6686−, E2/0.6593−, C1/0.6475−, E1/0.6473− |
| 15 | F00083/0.6012+, F00078/0.5995+, F00306/0.5948+, F00094/0.5924+, F00049/0.5915+ | E6/0.6142−, D8/0.6040+, D11/0.6036−, E8/0.6015−, E2/0.5995− |

Original page → object ID map: A1=`28929107`; A2=`28929108`; A3=`28929109`; A4=`28929110`; B1=`28930728`; B2=`28930729`; B3=`28930730`; B4=`28930731`; B5=`28930732`; B8=`28930735`; B9=`28930736`; B10=`28930737`; C1=`28938319`; D1=`28974950`; D2=`28974951`; D3=`28974952`; D5=`28974954`; D6=`28974955`; D7=`28974956`; D8=`28974957`; D11=`28974960`; E1=`29000815`; E2=`29000816`; E3=`29000817`; E4=`29000818`; E6=`29000820`; E8=`29000822`; E10=`29000824`.

## Representative findings and smallest next step

- **Success, Q10:** both source passages survived selection; Qwen compared their
  distinct observation/evaluation limits and retained OCR uncertainty. This
  demonstrates a real two-library answer, without treating it as corroboration.
- **Selection failure, Q5:** Delaware analysis chunk
  `d62e517e8d64768a7f93d585`, original object `28929108`, was retrieved at rank 3
  but excluded. Its one-item serialized evidence size was **4,239 bytes** versus
  978–1,255 bytes for the five FAA items. The first Blue Book cover card used
  4,200 bytes. Whole-item allocation plus rich provenance left no room for the
  analysis, even though it names the laboratory. This is not a Qwen hallucination
  or evidence that the source is missing from the index.
- **Retrieval failure, Q3/Q8:** the requested SWA986 and Evanston E6 records exist
  and were independently source-checked, but neither reached its library top five.
  E6 OCR still contains the requested evening-job and Bootes facts. Do not claim
  better OCR alone would fix this miss.
- **Representation/model failure, Q1:** the right original PDF was retrieved, but
  its passage lacks the callsign found in the header and its title is null. Qwen
  reasonably cannot confirm that identity; its further claim that no specific
  NM distance exists contradicts the supplied passage. Correct source retrieval
  and the absence of generated unsupported answers do not guarantee success.
- **OCR limits:** Q5 laboratory names and Q11 handwriting contain visible errors;
  Q8 loses “home” and substitutes “am.” These were compared with existing scans,
  without new OCR. No observed bad generated factual answer was established to
  arise solely from OCR. Flags overlap; they are not additive failure counts.
- **Generation limits:** Q7 drops the OCR caveat despite factual support; Q14
  treats Ernest Harmon as a person in its abstention reason. Both remain distinct
  from retrieval/budget problems. Seven answerable abstentions are misses for the
  end-to-end task even when abstention is justified by selected context.

The smallest justified next experiment is **compact the repeated Blue Book
provenance representation in model context**, preserving original passage text,
source identity/page mapping, unverified status, and full client-side provenance.
Then replay this frozen set and measure whether Q5 can retain its analysis and
whether known-source exclusions decrease under the same 10 KB limit. Every
question currently gives Qwen five FAA versus one Blue Book passage; byte
reservation does not guarantee useful evidence coverage. This recommendation is
unimplemented and does not claim compression alone will choose the right passage.
Do not raise budgets or add retrieval machinery on these results alone. Separately
investigate preserving existing FAA header/callsign fields in evidence, using Q1
as a regression, before any reindexing or ranking changes. Broader retrieval work
needs a separately scoped experiment for the demonstrated top-five misses.

## Validation

`.venv/bin/pytest -q benchmarks/multi_library/test_benchmark.py tests/test_ask.py
 tests/test_ask_schemas.py tests/test_library_routing.py tests/test_evaluate.py`:
**104 passed**, one existing Starlette/httpx deprecation warning. Offline benchmark
checks cover source collisions across libraries, inclusive PDF-page matching,
frozen 4/4/4/3 question mix, retrieval versus selection versus answer scoring,
miss denominators and nearest-rank p95. The saved metrics were regenerated from
hash-bound reviews without model calls. No frontend changes or checks were needed.

The clean initial tree was updated from `origin/main` before branching. Only
benchmark definitions, the small observer/scorer/checks, metrics, judgments and
this findings report/documentation links are committed. No production database,
OCR, embedding, retrieval, prompt, model or persistent service changes.
