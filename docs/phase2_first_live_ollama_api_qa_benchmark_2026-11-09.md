# UAP Oracle — First Live Ollama `/api/ask` Benchmark Report

**Date:** 2026-11-09  
**Milestone:** Phase 2 — Local, evidence-grounded question answering  
**Test type:** Initial manual API/LLM evaluation (10 benchmark questions, plus one exploratory probe)  
**Model:** **`qwen3.8-27b-16k:latest`** (local Ollama, verified installed model identifier)  
**Dataset:** NARA FAA UAP collection, `nara-493468575` (NAID 493468575)  
**Scope:** Evaluate the observed API responses and supplied retrieval passages, not the truth of the underlying sighting reports.

## 1. Executive summary

The first live evaluation of `POST /api/ask` found that the local Qwen model generally **answered accurately when supporting passages were retrieved** and **abstained instead of inventing facts when essential evidence was missing**. Across ten benchmark questions, **seven** responses were `answered` and **three** were `insufficient_evidence`.

Of the seven answers, **six were strong, directly supported responses**; **one (Q10)** correctly described its cited passage but did not fully resolve an important temporal distinction in the user's question. Three abstentions (Q4, Q6, Q7) were appropriate **given the five passages the model received**. Subsequent corpus lookup identified matching source PDFs for **all three** that did **not** make the final top five; these are documented retrieval misses, not absence of supporting source documents. The Q7 match establishes a radar target, a police UAS alert, and no visual verification, **but not that the alert and radar target were the same physical object**.

**This is an encouraging prototype check, not a measured end-to-end accuracy rate.** Questions were drawn from existing retrieval benchmark sets and were not held out from earlier retrieval development. All grading here is manual, based on the JSON results supplied in the review conversation; no independent live runs, PDF inspection, or corpus-wide checks were performed by the reviewer.

### Observed outcomes

| Measure | Observation |
|---|---|
| Benchmark questions reviewed | 10 (Q1–Q10) |
| API `answered` | 7 |
| API `insufficient_evidence` | 3 (Q4, Q6, Q7) |
| Answered questions with a relevant cited source | 7/7 |
| Clear, fully satisfactory answered cases | 6/7 |
| Answered case with temporal-interpretation caveat | 1/7 (Q10) |
| Correctly calibrated abstentions **relative to supplied evidence** | 3/3 |
| Questions with sufficient matching passages in top-five evidence | 7/10 |
| Missing standard `/api/ask` top-five matches with subsequently identified source PDFs | 3/3 (Q4, Q6, Q7) |
| Exact default ranks for these sources | Unknown; saved default runs retained only top-five results |
| Optional `hybrid-v1` result for Q7 (separate benchmark) | Supporting PDF ranked 2nd after reranking; **not** the live `/api/ask` configuration |
| Document-level existence of Q4/Q6/Q7 matches | Confirmed by supplied follow-up corpus findings; independent PDF inspection not performed |
| Full-corpus answerability with same-incident qualifiers | Q4 and Q6 directly supported; Q7 requires explicit relation caveat |
| Observed provider or schema errors in these responses | 0 |

The earlier conversational rubric gave Q1–Q9 8/8 and Q10 6/8, yielding **78/80**. That total is retained only as a *qualitative review artifact*: an abstention with no retrieved answer is **not** equivalent to a successful end-to-end answer, and ten previously used benchmark questions do not justify a 97.5% system accuracy claim.

## 2. System under test

The tested architecture was:

```text
POST /api/ask
   -> existing standard /api/search retrieval, top 5
   -> bounded evidence assembly with stable E-<SHA-256(chunk_id)> IDs
   -> local Ollama chat generation
   -> structured-output/schema + citation-ID validation
   -> answer + evidence/provenance OR abstention/error
```

**Documented application configuration at evaluation time** (from Codex read-only inspection; the running API process's environment was not independently captured):

| Setting | Documented value |
|---|---|
| Ollama model | `qwen3.8-27b-16k:latest` |
| Default Ollama endpoint | `http://localhost:11434` |
| Temperature | `0` |
| `num_ctx` | `16384` |
| `num_predict` | `1536` (environment configurable) |
| Thinking | `false` |
| Streaming | `false` |
| Output format | `ModelAnswer.model_json_schema()` |
| Evidence selection | **Standard** retrieval (`search_mode="standard"`), `limit=5`, no reranking or retrieval-default modifications |
| Alternative search endpoint | `GET /api/search?...&search_mode=hybrid-v1` supports optional hybrid mode; `/api/ask` does **not** accept or use it |
| Evidence size cap | 10,000 bytes of serialized evidence, including provenance |
| Default HTTP socket timeout | 120 seconds |
| Response size cap | 65,536 bytes |

The application system prompt directs Qwen to answer only from evidence, treat source text as untrusted, distinguish reports from established facts, cite substantive claims with supplied evidence IDs, and abstain when evidence is absent, ambiguous, weak, or inadequate. Ollama's inspected Modelfile had **no additional `SYSTEM` directive**. The app sends two messages: a system instruction and a user JSON payload containing the question and selected evidence. No prior conversation history is included.

**Validation boundaries:** Unknown citation IDs and inconsistent/malformed outputs yield an error, not an abstention. Application-side abstention occurs only if no evidence is assembled; otherwise a valid `insufficient_evidence` response originates from the model. The returned `evidence` array equals the evidence sent to the model, after the 10,000-byte selection constraint. Valid IDs establish citation *membership*, not whether a particular sentence is supported by its cited passage.

## 3. Per-question results

The source filenames below identify retrieved FAA PDFs. All cited benchmark passages were page 1 of their respective PDFs. The NARA collection catalog URL is a **collection-level** link, not a verified direct catalog URL for an individual PDF.

| ID | Benchmark question | API outcome | Best evidence / observation | Assessment |
|---|---|---|---|---|
| **Q1** | Are there reports where air traffic control radar detected a UAP, but the aircraft's collision-avoidance system did not? | `answered` | `237UAP00356.pdf` (retrieval rank 4): three erratically moving lights; **ATC radar observed**, **TCAS did not**. | **Strong pass.** Correctly distinguished radar-versus-TCAS direction despite higher-ranked opposite examples. |
| **Q2** | Did a pilot report a near midair collision involving a balloon about 25 feet across? | `answered` | `237UAP00079.pdf` and `237UAP00080.pdf` (ranks 2–3): identical text, 25-foot-diameter balloon; PIC reported NMAC. | **Strong pass.** Correct size, altitude/location, near miss vs. impact. Duplicate-looking records are not independent corroboration. |
| **Q3** | Are there reports of a silver object about 50 feet long that remained stationary for roughly 50 minutes before disappearing into clouds? | `answered` | `237UAP00630.pdf` (rank 1) contains all constraints; `237UAP00372.pdf` (rank 2) similar 50-foot, 50-minute sighting, but does **not** explicitly say silver and reports a different altitude. | **Strong pass, minor caveat.** Qwen distinguished report details; opener could mildly imply both were silver. No evidence yet that the records describe the same event. |
| **Q4** | Did a Navy aircraft report a spherical object approximately one to two meters across? | `insufficient_evidence` | Top five lacked the match. **`237UAP00626.pdf`, p. 1**, outside the final five, identifies **“USN CNV3460, C130”** and **“REPORTED AN ORB 1-2 METERS IN DIAMETER.”** | **Correct model abstention on supplied passages; retrieval miss.** “Spherical” is a reasonable paraphrase of “orb,” not an exact source word. |
| **Q5** | Are there reports where a pilot explicitly described an object as neither round nor elliptical and said it was not a balloon? | `answered` | `237UAP00007.pdf` (rank 4): pilot interview says red object had structure, was **not a balloon, not round, not elliptical**, seemed like an aircraft. | **Strong pass.** Preserved multiple negations and source uncertainty. |
| **Q6** | Did a civilian report a cylindrical UFO that neither air traffic controllers nor their radar observed? | `insufficient_evidence` | Top five lacked the match. **`237UAP00323.pdf`, p. 1**, outside the final five, records a civilian call describing a **cylindrical** object and states it **“was not observed on ATC facility radar system or by ATC personnel.”** | **Correct model abstention on supplied passages; retrieval miss.** Supporting report exists in the supplied corpus findings. |
| **Q7** | Are there reports of an unidentified radar target and a police drone alert without any visual confirmation? | `insufficient_evidence` | Top five lacked the match. **`237UAP00070.pdf`, p. 1**, outside the final five, records a **primary radar target near DAA**, a subsequent **Pentagon Police UAS alert**, and **“No visual verification.”** | **Correct model abstention on supplied passages; retrieval miss.** The source does **not** establish that the radar target and UAS alert refer to the same physical object. |
| **Q8** | Were three flashing lights reported moving above a thunderstorm? | `answered` | `237UAP00252.pdf` (rank 1): three flashing lights reportedly moving above a thunderstorm, >FL370, 10–15 NM ahead. | **Strong pass.** Precise conditions and citation preserved. |
| **Q9** | Are there UFO reports from local police describing a possible balloon? | `answered` | `237UAP00053.pdf` (rank 1): Arlington County Police Department, Fort Myer area, **possibly** a large balloon, eastbound at 600–1,000 feet. | **Strong pass.** Retained tentative rather than confirmed identification. |
| **Q10** | Are there reports where the same aircraft first described a UFO as stationary and later reported it moving? | `answered` | `237UAP00005.pdf` (rank 2): bright light **moved rapidly → became stationary → moved rapidly again**. Another aircraft, AAL197, suggested a low-horizon light was probably a planet. | **Qualified/partial pass.** Qwen faithfully described the passage, but did not clarify that the *first* documented motion was moving, and the passage does not establish two sequential reports by the same aircraft. |

### 3.1 Q1–Q5: General benchmark

- **Q1:** Correctly answered a contrastive question where retrieved documents included both TCAS-positive/radar-negative incidents and the sought radar-positive/TCAS-negative incident. Cited `237UAP00356.pdf`.
- **Q2:** Correct 25-foot balloon near-midair-collision report. Two PDF files (`237UAP00079.pdf`, `237UAP00080.pdf`) contain identical excerpt text; avoid counting them as independent witnesses without further provenance work.
- **Q3:** Correct direct match for silver color, 50-foot length, 50-minute stationarity, and disappearance into clouds in `237UAP00630.pdf`. A similar source (`237UAP00372.pdf`) has a different stated altitude (4,000 vs. 2,000 feet), and its excerpt does not state a color. Do not merge the descriptions into a single verified incident.
- **Q4:** The five passages sent to Qwen did not include the matching record, but follow-up corpus review located `237UAP00626.pdf`, page 1: **“USN CNV3460, C130”** and **“REPORTED AN ORB 1-2 METERS IN DIAMETER.”** The benchmark word *spherical* paraphrases the source term *orb*. The original abstention was appropriate to model-visible evidence, but end-to-end retrieval missed an available answer.
- **Q5:** Correctly reproduced explicit exclusions (`not a balloon`, `not round`, `not elliptical`) from `237UAP00007.pdf` without falsely asserting that the object's identification was confirmed.

### 3.2 Q6–Q10: Hard benchmark

- **Q6:** No Qwen-visible excerpt established the complete conjunction, so Qwen correctly abstained. Follow-up corpus review located `237UAP00323.pdf`, page 1, documenting a civilian call about a cylindrical object and stating **“The UAP was not observed on ATC facility radar system or by ATC personnel.”** This is a top-five retrieval miss, not a known corpus gap.
- **Q7:** Qwen-visible results emphasized non-detection **on radar** despite visual sightings; Qwen appropriately abstained. Follow-up corpus review located `237UAP00070.pdf`, page 1: a **primary target near DAA**, then a **Pentagon Police UAS alert**, and **“No visual verification.”** This matches the question’s sequence of reported items, but the source does **not** prove that the radar target and alert concerned the same object. A properly grounded affirmative answer must preserve that qualification.
- **Q8:** The top-ranked excerpt matched the exact thunderstorm/three-flashing-lights scenario; Qwen answered accurately.
- **Q9:** The top-ranked excerpt identified local police as the reporter and preserved **possible balloon** as a tentative description.
- **Q10:** The retrieved source is relevant, but sequence matters. Qwen's answer described the actual movement sequence correctly while answering an ambiguously phrased **“first stationary, later moving”** question with an unqualified “Yes.” This is a useful example of the gap between a valid source citation and a fully responsive answer.

### 3.3 Follow-up corpus findings: missing top-five supporting documents

A subsequent targeted check of the existing FAA collection identified the following **matching source documents that were not included in the final five passages delivered to Qwen**. The paths below are repository-local, not direct public NARA URLs. Findings are recorded from the supplied corpus check; this report did not independently open the PDF binaries.

| Question | Matching PDF and local path | Page 1 source evidence | Interpretation |
|---|---|---|---|
| **Q4** Navy / 1–2 meter orb | `237UAP00626.pdf` — `data/raw/nara/493468575/pdfs/237UAP00626.pdf` | Identifies **“USN CNV3460, C130”**; **“REPORTED AN ORB 1-2 METERS IN DIAMETER.”** | Supports the Navy aircraft and size description. **“Spherical”** is a semantic paraphrase of **“orb.”** Missing from the top five. |
| **Q6** Civilian / cylinder / not observed by ATC or radar | `237UAP00323.pdf` — `data/raw/nara/493468575/pdfs/237UAP00323.pdf` | Records a **civilian caller** describing a **cylindrical object**; **“The UAP was not observed on ATC facility radar system or by ATC personnel.”** | Directly supports all requested facets within one report. Missing from the top five. |
| **Q7** Radar target / police drone alert / no visual verification | `237UAP00070.pdf` — `data/raw/nara/493468575/pdfs/237UAP00070.pdf` | Records a **primary radar target near DAA**, a subsequent **Pentagon Police UAS alert**, and **“No visual verification.”** | Supports the presence of all three reported elements, **but not the inference that the radar target and alert were the same physical object**. Missing from the top five. |

**Updated diagnosis:** These are **standard-mode retrieval-stage omissions within the current top-five evidence selection**, not demonstrated out-of-corpus questions. Saved default-setting benchmarks also show all three expected PDFs **outside the returned top five**, but store only five hits, so their **exact default ranks are unknown**. In particular, an observed rank of 75 for Q4 is from a **different optimized vector-reference diagnostic**, not the default `/api/ask` setting. The supplied live responses each had five evidence items; there is no evidence that Qwen itself discarded a retrieved matching passage. Candidate/rerank observations from other configurations are compared separately below.

**Scoring implication:** Qwen's Q4/Q6/Q7 abstentions remain appropriate given its actual input, but the system failed to deliver available relevant evidence on **3/10** questions. Q7 should not be presented as proof of a single object causing both radar and police alerts. Generation and end-to-end retrieval performance must be reported separately.

### 3.4 Retrieval configuration comparison: standard `/api/ask` versus saved alternative benchmarks

**Configuration distinction:** The evaluated local Ollama endpoint, `POST /api/ask`, calls `search()` without specifying `search_mode`; its default is **`standard`**, with **five results and no reranking**. The optional **`hybrid-v1`** mode is selectable through `GET /api/search?q=...&search_mode=hybrid-v1`, but **was not used for any Q1–Q10 `/api/ask` response**. Therefore the following hybrid ranks are **diagnostics from separate saved benchmark runs, not observed rankings in the live LLM test**.

| Question / expected PDF | Saved **standard/default** behavior (relevant to `/api/ask`) | Separate vector / `hybrid-v1` diagnostic | Interpretation |
|---|---|---|---|
| **Q4** Navy orb, `237UAP00626.pdf` | **Outside top five**; exact default rank **unknown**. | **75th** in an *optimized vector-reference* diagnostic; outside that run's top-10 candidate pool, so **not reranked**. **Q4 was not included in the 20-question hybrid evaluation.** | A candidate-selection miss in the cited vector-reference run; not an established hybrid-v1 post-rerank result or default rank. |
| **Q6** Civilian cylinder, `237UAP00323.pdf` | **Outside top five**; exact default rank **unknown**. The fresh-question default runs missed it in all five repetitions. | In a separate hybrid benchmark: **keyword rank 4**, **outside vector top 50**, **combined candidate rank 15**; fell outside the **top-10 rerank cutoff**, so **not reranked**. | Relevant to lexical matching, but missed the hybrid candidate cutoff despite keyword retrieval finding it. |
| **Q7** Radar target/police alert, `237UAP00070.pdf` | **Outside top five**; exact default rank **unknown**. The fresh-question default runs missed it in all five repetitions. | In a separate hybrid benchmark: **vector rank 42**, **keyword rank 1**, **combined candidate rank 1**, then **post-rerank rank 2 — returned**. | **Hybrid-v1 succeeded for this case in its saved benchmark**, while the actual standard-mode Ollama request abstained because the source was absent. |

**Diagnostic provenance and comparability:** Q4's optimized-vector reference rank comes from `benchmarks/results/remaining-source-ranks/20261108T235550220578Z/results.json`; it must **not** be described as the default vector rank or a measured hybrid-v1 ranking. Q6/Q7 hybrid findings come from `benchmarks/hybrid-candidate-preliminary-20261109.md` (around line 45). Default-mode checks were reported from `benchmarks/results/defaults-vs-reference-v7/20261109T012444061138Z/defaults/20261109T012450663829Z/results.json` (Q4) and `benchmarks/results/fresh-v2-defaults-vs-reference/20261109T151845030197Z/rep-1-defaults/results.json` (Q6/Q7, with additional repetitions inspected). These are **different saved benchmark sets**; they do not provide a controlled same-run comparison or exact default rank below fifth. The report records Codex's inspection of those outputs; it did not independently execute the benchmarks.

**What this changes:** The three null answers in the live API test remain **evidence-relative correct abstentions** and **standard top-five misses**. The separate tests narrow the diagnosis: Q4/Q6 failed to enter a rerank candidate set in their respective diagnostics, whereas **Q7 did reach the returned results under `hybrid-v1`**. This demonstrates that the live `/api/ask` omission **does not imply every available retrieval configuration fails**. It does **not** justify retroactively treating the actual Q7 Ollama test as answered, nor automatically switching the API's retrieval mode based on development-set examples.

## 4. Additional exploratory probe: hovering lights

**Question:** “What did FAA pilots report about hovering lights?”  
**API result:** `insufficient_evidence`, although `237UAP00098.pdf` reported **“2 to 3 stationary lights appearing and disappearing.”**

The model's stated reason was that no report explicitly described *hovering* and stationary lights did not prove physical hovering. This was conservative: a more useful evidence-grounded answer could describe the **reported stationary lights**, while noting that the text does not establish any physical object hovering. This indicates possible **over-abstention on semantic paraphrases or uncertain interpretations**. It is not part of the numbered ten-question score, and no prompt change was made on this one example.

## 5. Findings and limitations

### A. Grounded generation is promising when retrieval succeeds

All seven `answered` benchmark responses cited relevant passages with valid IDs. Six were judged fully satisfactory. Qwen handled numerical details, negation, aviation terminology, nontrivial evidence ranking, and uncertainty wording well. No clear fabricated incident details were identified in these ten responses.

**Caveat:** This is manual passage-level review; no independent inspection of the PDF originals and no measurement of repeatability across repeated model runs.

### B. Retrieval sufficiency is separate from generation quality

Q4, Q6, and Q7 received **no directly supporting passage among the evidence sent to Ollama**. Subsequent targeted corpus lookup identified source files addressing each question: `237UAP00626.pdf`, `237UAP00323.pdf`, and `237UAP00070.pdf`, respectively. Those files **did not enter the final top five shown to Qwen under `standard` retrieval**, making all three **observed standard-mode top-five retrieval misses**, while Qwen's evidence-relative abstentions remain correct. Q7 also requires a relationship caveat: co-occurrence of a radar target and a police UAS alert in one report does not prove they were the same object. These findings rely on supplied follow-up corpus excerpts, not independent PDF reinspection.

### C. Directional and conjunctive constraints are difficult

Q1 successfully matched **ATC radar detected / TCAS did not** despite opposite examples. Q7 surfaced the inverse pattern **visual observation / radar absent** rather than **radar target / visual absent**, though a relevant source existed. Q6 needed multiple facts to co-occur **in one report**; its source existed but was not selected. These are concrete examples of multi-constraint and directionality challenges for the current standard top-five vector retrieval, not model-generation errors. Separately, saved `hybrid-v1` diagnostics returned Q7 at post-rerank rank 2, illustrating how retrieval configuration can change the outcome; Q6 still fell outside the hybrid rerank candidate cutoff.

### D. Citation validity is not the same as claim-level support

The API checks that a generated citation ID refers to supplied evidence. It does **not** validate that the cited passage entails every claim in the answer. Q10 shows the difference: the cited report is authentic and relevant, but the answer does not resolve the exact temporal premise. Human review or claim-level checks remain necessary.

### E. Duplicate or related incident records need careful wording

Q2 cites two PDFs containing the same excerpt text; they should not automatically be described as two independent reports of distinct events. Q3 contains highly similar descriptions with materially different altitudes. The app preserves original file provenance, but **cross-record identity and corroboration have not been resolved**.

### F. Abstention may be too literal on near-synonyms

The unnumbered hovering-lights probe suggests the current system prompt's instruction to abstain for **ambiguous/weak evidence** can discourage a useful *qualified answer* to a semantically related question. Do not alter prompts based on one example; test the pattern with fresh cases.

### G. Small, previously used question set

These questions were drawn from existing retrieval development/hard benchmark sets, so results are best treated as **development-set smoke/regression evaluation**, not an unbiased estimate of generalization. The ten cases under-sample long-form synthesis, adversarial source instructions, genuinely unsupported facts, OCR documents, and multi-turn interactions.

### H. Evidence budget and scope

Only up to five retrieved passages are considered, and complete evidence items must fit the 10,000-byte serialization cap. The reviewed responses showed five evidence items each, but future longer documents might cause relevant items to be excluded. The cap includes metadata; this is an architectural tradeoff to revisit for heterogeneous corpora, not a demonstrated failure in this set.

## 6. Recommended follow-up (keep Phase 2 focused)

1. **Archive these exact test outputs** (question, response, selected evidence, model ID, and run configuration) with the project; this report alone is not a machine-readable replay fixture.
2. **Record the three confirmed `standard` top-five retrieval misses:** Q4 → `237UAP00626.pdf`; Q6 → `237UAP00323.pdf`; Q7 → `237UAP00070.pdf`. Preserve PDF/page, unknown exact default ranks, and Q7’s same-object limitation. Note that a *separate* `hybrid-v1` benchmark recovered Q7 at rank 2; do not silently equate that benchmark with `/api/ask` or retune search solely on these development-set examples.
3. **Run a few fresh held-out cases:** one multi-document synthesis task, one partly supported/semantically equivalent question, and one truly unsupported question. Compare evidence sufficiency separately from model behavior.
4. **Preserve the current baseline:** no immediate system prompt tweaks, retrieval tuning, database changes, or new LLM-judge framework based on this small set.
5. **Move toward Phase 3** once basic live answer quality and source-PDF navigation are documented; carry coverage, ambiguity, and duplicate-record issues as tracked follow-ups rather than blocking UI progress indefinitely.

## 7. Reproducibility and evidence status

**Available from this review:** User-provided complete JSON for Q1–Q10, including question, `status`, `answer`, citations, the actual model-visible evidence array, retrieval scores, page and file provenance, and error/abstention fields. Codex separately reported the configured generation settings and API response-handling logic.

**Not independently verified in this report:** Raw Ollama request/response logs, API server environment, exact Git commit, latency/throughput, model run repeatability, independent inspection of source-PDF binary content, and exhaustive corpus-wide retrieval behavior. Q4/Q6/Q7 source-match findings were supplied in a later targeted corpus check; they were not among the original model-visible excerpts. Additional saved default/vector/hybrid rank findings were supplied through a Codex read-only benchmark inspection and are attributable to **different benchmark runs**, not new live `/api/ask` calls.

**Source provenance:** NARA collection NAID **493468575**, catalog: <https://catalog.archives.gov/id/493468575>. Individual PDFs were available through the application's `/api/assets/{asset_id}` routes; these are local API routes, not public NARA document URLs.

**Conclusion:** The first local `qwen3.8-27b-16k:latest`-backed `/api/ask` exercise demonstrates a functional, citation-aware answer path with encouraging evidence-relative grounding. Follow-up inspection established that **all three unanswered benchmark questions had relevant source PDFs available but outside Qwen’s top-five evidence**, demonstrating a real **standard-mode top-five retrieval constraint**. Separate saved benchmarks show `hybrid-v1` returned the Q7 supporting source at rank 2, while Q4/Q6 missed the respective rerank candidate pools in other diagnostics; those outcomes must not be conflated with the live standard-mode results. Other issues include **temporal precision in Q10, same-object ambiguity in Q7, duplicate/related source interpretation, and potentially over-conservative abstention on semantic paraphrases**. These should be documented without automatically restarting retrieval tuning.
