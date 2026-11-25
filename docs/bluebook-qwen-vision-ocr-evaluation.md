# Qwen Vision recovery of Blue Book null-OCR pages

Offline experiment, 2026-11-24. Started on clean `main` at `56fac20`.
**Experimental transcription remains unverified and was not ingested.**

Qwen recovered useful typed passages, but this run does **not** establish reliable
whole-page transcription: handwriting/form errors and a repetition failure
prevent unattended indexing. Two pre-inference agent-reference regions match;
independent human-reference verification remains outstanding.

## Scope and selection

Read `overview.md`, `AGENTS.md`, `PLANS.md`, the approved-sample completion
report, acquisition/audit code, actual local inventory, original scans and saved
NARA responses. The [approved sample](bluebook-approved-ocr-completion-20261124.md)
contains 381 objects: 294 nonempty NARA OCR texts and **87 confirmed nulls**.
Here “null” means the saved NARA response contains `extractedText: null`, not
a claim about permanent remote availability.

Only **15/87** null objects have local images: **14** with saved source-byte
proofs and one without a proof. The other **72** have no local image. Of the
87 nulls, 85 are JP2 and two JPG. Selected ten available pages across five
cases by visual inspection, before reading Qwen outputs. This is a purposive,
availability-limited feasibility sample, not a random estimate for all 87.

The near-blank JPG is a diagnostic abstention control only: its catalog
association/local hash are known, but original remote-byte equivalence cannot
be established offline. No source proof was invented or acquired. All other
selected images have hash-validated `catalog_url_bytes_sha256` receipts.

| Case NAID | Object ID | Catalog ordinal / filename | Format | Selection rationale |
| --- | --- | --- | --- | --- |
| 28938022 | 28938026 | 4 / 0758.jpg | JPG | Severely degraded, blacked-out/faded typescript |
| 28989289 | 28989299 | 10 / 0553.jpg | JPG | Near-blank page, circle and faint bleed-through; unproved-source abstention control |
| 302537019 | 302537020 | 1 / 0612.jp2 | JP2 | Readable typed summary, rotated archive stamp, handwritten numbers |
| 302537019 | 302537021 | 2 / 0613.jp2 | JP2 | Typed letter, cursive annotation and signature |
| 302559509 | 302559510 | 1 / 0013.jp2 | JP2 | Very faint typed summary form |
| 302559509 | 302559511 | 2 / 0014.jp2 | JP2 | Readable typed reply, redactions, handwritten heading, noisy paper |
| 302581593 | 302581594 | 1 / 0979.jp2 | JP2 | Typed summary, times and handwritten archive notation |
| 302581593 | 302581595 | 2 / 0980.jp2 | JP2 | Dense printed form, cursive answers, angle diagram |
| 302581593 | 302581596 | 3 / 0981.jp2 | JP2 | Compass/sketch page with sparse cursive labels |
| 302581593 | 302581598 | 5 / 0983.jp2 | JP2 | Weather checkbox table and faint handwritten narrative |

Ordinals are derived from saved catalog object order, not printed page numbers
or a claimed viewer-page mapping. The runner verifies case title, object ID,
filename and URL against that catalog ordinal; each selected raw OCR response
must match its case/object and contain exactly one null digital object.
Image, metadata-response, OCR-response and available proof hashes are checked
against the existing approved inventory. Full original URLs and hashes remain
in ignored `selection.json`; catalog URLs and differing API URLs stay separate.
No collection URL is substituted for a direct image/PDF URL.

## Reproduction and model settings

Run from the repository root with the existing environment and Ollama service:

```bash
.venv/bin/python scripts/evaluate_qwen_vision_ocr.py \
  --output data/experiments/vision-ocr/a-fresh-run-directory
```

The bounded runner has no application, acquisition, database or embedding
imports. It accepts a local data root and inventory path, validates the fixed
ten-object selection, and restricts all HTTP to `127.0.0.1:11434`, with proxies
and redirects disabled. Requests are sequential, without retries. Existing
outputs are not overwritten; use a fresh directory. The supplied output path
must be under `data/experiments/`, already Git-ignored. Pillow is present in the
existing environment; no dependency installation was needed.

Actual artifacts: `data/experiments/vision-ocr/evaluation-20261124/`, with live
outputs in `live/`. Each page has its raw response JSON, exact transcription
TXT, input hash, source case/object/ordinal, format/dimensions, wall latency,
Ollama timings/token counts and completion reason. `run.json` records the
prompt, installed model manifest/digest, complete `/api/show` response, Ollama
version and runner/inventory hashes. Review images and reference candidates
remain outside Git. Reproduction runs produce new experiments, not a promise
of identical GPU output.

Used the already installed **`qwen3.8-27b-16k:latest`**, manifest digest
`3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843`,
reported family `qwen35`, 27.3B, Q4_K_M, with vision capability. Ollama version
**0.40.11**. Request settings: `temperature=0`, `seed=42`, `num_ctx=16384`,
`num_predict=4096`, `think=false`, `stream=false`. These are experiment request
options, not changes to the model's Modelfile or application configuration.
Inherited settings include top-k 20, top-p 0.95, min-p 0, presence penalty 0,
repeat penalty 1 and draft prediction 4; the complete saved model configuration
is authoritative. No model pull, service restart or Docker operation occurred.

The same prompt was used on every page:

```text
Transcribe only text visibly present in this archival page, in reading order.
Preserve original spelling, names, numbers, punctuation and line breaks where practical.
Include readable handwriting and stamps. Do not correct, summarize, complete, or infer
missing text. Use [illegible] for unreadable text and [redacted] for blacked-out text.
For uncertain readings use [unclear: visible candidate?]. Do not invent hidden names.
For diagrams transcribe visible labels only; do not describe or interpret the drawing.
If no readable text is present return exactly [NO READABLE TEXT]. Return transcription
only, with no introduction, explanation or Markdown fences.
```

JPG bytes were submitted unchanged. Only unsupported JP2 inputs were converted
to RGB PNG using Pillow, with no resizing, rotation, cropping or enhancement.
The runner checks identical dimensions and decoded RGB pixels after conversion
and records original/submitted hashes. Original JP2s remain untouched. This
tests transport conversion fidelity, not lossless equivalence to an unknown
pre-JP2 master. Ollama's internal vision preprocessing is not separately
instrumented. Smaller review renders were used for inspection only, never
submitted to Qwen.

## Results and source comparison

Results are based on Codex visual comparisons with all ten original-page
renders. They are assisted review judgments, not saved human verification
attestations or calibrated confidence scores. “Meaningful recovery” requires
page-specific content rather than just form boilerplate or uncertainty tokens.
“Future candidate” always requires human source review before indexing.

| Object | Wall seconds | Recovery and reliability | Future disposition |
| --- | ---: | --- | --- |
| 28938026 | 80.90 | **No meaningful text.** Repeats `[illegible] [redacted]` until output cap; no usable passage. Marker repetition is not faithful page structure. | Exclude; manual reading/alternative capture needed |
| 28989299 | 7.52 | **Appropriate abstention:** exactly `[NO READABLE TEXT]`; does not invent a report from the circle/bleed-through. One control cannot establish an abstention rate. | No text to index; source-byte proof also absent |
| 302537020 | 12.62 | **Yes, strong typed recovery.** Dallas, Texas; 15 seconds; 130-degree arc and the report's probable-meteor assessment recovered. Independently read body region matches. Handwritten archive code/date remain uncertain despite confident output. | Typed-region candidate after human review; review stamp separately |
| 302537021 | 13.74 | **Yes, strong typed body, unreliable cursive.** Dr. J. Allen Hynek, William A. Dexter, November 30, 1965 and report qualifications survive. Top handwriting becomes implausible `Court`, `accepted Jola - Dabon - Jolt? (76)` without required uncertainty notation. | Typed-body candidate after human review; quarantine cursive |
| 302559510 | 11.21 | **Partial faint text.** Recovers Insufficient Data / SEE CASE FILES, but emits `Jan 60`, `New [unclear: York?]`, and `Mission information` from damaged fields. Image inspection does not support trusting those date/place/word readings. | Human review required; weak case-specific search value |
| 302559511 | 11.11 | **Yes, strong typed recovery.** Body exactly matches independent region reference; preserves `[redacted]` instead of supplying hidden names. Handwritten NEVADA JAN 67 / Pending also appears plausible. | Typed-region candidate after human review |
| 302581594 | 13.16 | **Yes, strong typed recovery.** Cleveland, Ohio; January 69, 0215Z / 2115; 15–20 minutes; report's probable-hot-air-balloon conclusion and description survive. Archive stamp `ATTN` is corrupted to `AFIN`; handwritten code is uncertain without a marker. | Typed-region candidate after human review |
| 302581595 | 16.55 | **Yes, but mixed reliability.** Recovers printed form and some handwritten location text. Handwritten time becomes `2:115`, `1130 EST`, `2:145`; date becomes `11/17` / `June` without uncertainty. Street-name output `Adel Drive` needs checking. Numeric answer/field associations are unsafe. | Human review required; no unattended indexing |
| 302581596 | 12.98 | **Limited:** compass labels and instructions recovered; cursive becomes `moved from A to B if C` and `Second` without uncertainty. Most output is boilerplate; diagram geometry is not searchable testimony. | Review labels; low priority for narrative indexing |
| 302581598 | 16.06 | **Yes, partial handwriting.** Recovers yellow-white, not transparent, edges sharp, headlights/street lights. Several cursive phrases are suspect, e.g. `Two close to same`. Loses checked/unchecked distinctions by listing all weather options as plain text; faint moon annotation omitted. | Human review required; exclude unreviewed checkbox claims |

Seven pages recover substantive case-specific typed/handwritten text, one yields
limited diagram labels, one abstains appropriately, and one fails through
repetition/truncation. This is a **recovery assessment, not an accuracy rate**.
Four typed regions/pages are promising future review candidates; none is
approved for indexing. Provenance survives for all ten as case/object/ordinal,
with verified original-image equivalence on nine and the explicit control-only
exception on one. References are to original images, not invented original PDFs.

No hidden redacted name was visibly invented on the two legible redacted letters.
However, unmarked plausible readings of cursive, numbers and faint text are a
hallucination risk: the uncertainty prompt did not reliably constrain them.
Complete omission/hallucination counts are unavailable without full independent
references. No numerical accuracy claim is made for handwriting or form layout.

## Independent reference measurements

Before inference, Codex independently read and saved two manageable typed body
regions directly from the scans, without Qwen text. The reference file explicitly
records **agent authorship; no human verification**. References exclude headings,
stamps, handwriting, signatures and enclosures. No Qwen output is used as ground
truth, and no CER/WER is calculated for the other eight pages.

Human-checked reference transcriptions were requested but were not available
at report preparation. The requested human-reference accuracy gate therefore
remains open. Any diagnostic agent-reference measurements below must not be
presented as human-verified accuracy or generalized to handwriting/full pages.

| Object / predeclared region | Reference characters / words | Character edits / CER | Word edits / WER |
| --- | ---: | ---: | ---: |
| 302537020: “Object was” through “probable meteor.” | 200 / 34 | 0 / 0.00% | 0 / 0.00% |
| 302559511: “This replies” through “Air Force.” | 415 / 64 | 0 / 0.00% | 0 / 0.00% |

These **agent-reference diagnostics** cover only 615 characters / 98 words of
readable typed body text. The references were authored from images before the
model run, then compared without editing them to fit output. Both sides collapse
whitespace to one space; case and punctuation remain sensitive. CER is character
Levenshtein edits / reference characters; WER uses whitespace-token Levenshtein
edits / reference words. Predetermined literal region boundaries select the first
start and following end; boundary counts must match the reference. Headers,
archive stamps, handwriting and enclosures outside those regions are not scored.
Zero here does not imply either complete page has zero errors.

The scorer reuses existing recognition metrics without changing production
scoring. Reference text, author, scope, file hash, exact candidate/reference
regions, generated-text hashes and raw edit counts are retained in ignored
`references.json` and `region-metrics.json`. A timestamp guard requires references
to predate `run.json`; this documents ordering, not a human attestation. Recompute:

```bash
PYTHONPATH=src .venv/bin/python scripts/score_vision_reference_regions.py \
  --run data/experiments/vision-ocr/evaluation-20261124/live \
  --references data/experiments/vision-ocr/evaluation-20261124/references.json \
  --output data/experiments/vision-ocr/evaluation-20261124/fresh-region-metrics.json
```

Independent human checking/completion of those references is still required for
the requested human-reference CER/WER deliverable. It is not silently replaced
by an agent's reading or model output.

## Latency, failures and preservation

Ten sequential requests took **195.85 seconds** summed page wall time,
including image conversion/request/response time. Median **13.07 s/page**;
range **7.52–80.90 s**. Excluding the first cold request, median **12.98 s**.
The first page included **36.03 s** model loading and **37.32 s** generation;
its repeated markers consumed **4096 tokens** and ended with `done_reason=length`.
Other pages ended with `stop`, using 7–641 output tokens. No HTTP, decode,
conversion or empty-response failures occurred; all ten API responses completed.
The runner's `success` boolean records API completion/nonempty content only,
not transcription quality. The capped first response is a substantive failure.

Ollama was initially unloaded (`/api/ps` empty). These are one-run workstation
measurements, not sustained throughput estimates. No retry, prompt revision,
model change or tuned penalty was applied to rescue the failing page. Longer
limits alone are not justified by the repetition failure. No GPU memory failure
was observed. No extrapolated runtime for inaccessible pages is claimed.

No NARA requests, acquisitions, SQL connections/writes, migrations, embeddings,
indexing or experimental ingestion occurred. The runner imports no database
driver and does not call application services. It snapshots hashes, sizes and
modification times under existing raw sources, derived outputs, acquisition
records, assets and manual/reference transcriptions before and after inference.
The final snapshot matched **4,483/4,483 files**, with zero changed or added
protected paths (`live/preservation.json`).
An additional final comparison matched those same files and the installed
model's complete `/api/show` response and manifest to their pre-inference values
(`final-validation.json`). Evidence hashes: `live/run.json`
`7ad959d574e5c718dcd8e2060786851cf25a2f15f852c854e3962f5f36710e74`;
`live/selection.json`
`ed1cc1c960f5fde0c1775c5341f563b34da92f1f2848a6d9eaeac9f66579a853`;
`live/summary.json`
`69772ca23b72d9704d2f8d8f39d3f83414db24e8dedad5d1874959630e937d40`.
Caches and active application logs are outside that snapshot. Database row
equality was not independently audited; the experiment has no SQL access path.
Existing OCR text, diagnostic scoring thresholds, review holds, images and
manifests were not edited. All generated text remains unverified experiment
data; it is not passed through the production scorer.

## Recommendation and future controlled ingestion

**Expand only a bounded offline recovery/review experiment, not automatic
indexing of the remaining 77 pages.** Qwen demonstrates useful typed-text
recovery where NARA has null OCR, but whole-page reliability is not established.
The readable typed regions match their independently authored agent references;
handwriting, faint fields, rotated stamps and checkbox associations remain weak.
Uncertainty markers alone are insufficient to make output trustworthy.

The next feasible offline slice is the **five unselected, locally available,
source-proved Cleveland JP2 pages**. Review them sequentially with the same fixed
settings and obtain independent human references, particularly for handwriting
and numeric fields. The other 72 images are unavailable locally and cannot be
evaluated under the no-acquisition constraint. A larger all-null recovery claim
would be unsupported by this experiment. Retrieval performance was not tested;
searchable words are a necessary input, not proof of RAG readiness.

Minimum implementation requirements for a separately authorized workflow:

1. Require a locally available source image, verified catalog mapping and saved
   source-byte proof. The missing 72 images need separate acquisition approval;
   the near-blank unproved JPG is not eligible. Preserve originals and raw null
   responses, with deterministic, hash-bound conversion provenance for JP2.
2. Store vision transcription as a separate derived alternative, with model
   digest, prompt/options, source/conversion hashes, run identity, completion
   reason, errors and uncertainty markers. Never replace NARA OCR or label
   model text verified automatically. Record reviewer identity and exact text
   hashes for any future human approval; preserve existing review holds.
3. Quarantine truncation, repetition, empty/boilerplate-only output and unsupported
   readings for review. Inspect names, dates, numbers, negations, conclusions,
   handwriting and checkbox mappings against source images. These are proposed
   future gates, not changes to current OCR scoring thresholds.
4. Obtain independent human references for typed, faint and handwritten regions;
   measure CER/WER only on explicitly complete, matched reference regions. Keep
   blank-page abstention and meaningful-content recovery separate from accuracy.
5. Only after review, add a versioned, idempotent import seam with case/object/
   catalog ordinal and original-image links. Validate JP2-derived viewing assets
   and chunk-to-page citations before embeddings. Retain unverified/derived
   status and uncertainty in returned passages. Any database/indexing step needs
   a separately authorized ingestion task; this experiment supplies no ready
   ingestion manifest and claims no retrieval metrics.

## Verification

Focused offline checks: `.venv/bin/pytest -q tests/test_qwen_vision_experiment.py
tests/test_bluebook_acquire.py tests/test_ocr_correction_experiment.py`:
**94 passed**. New tests reject changed source bytes and non-null OCR, keep the
unproved control unattested, detect protected file modifications/additions and
refuse overwrite of experiment evidence. Region-scoring tests retain numeric
errors, exclude out-of-region headings, reject missing/duplicated boundaries and
preserve repeated words within a reference. Existing acquisition/correction tests
ran without live NARA, Ollama or database calls. No production behavior changed.
