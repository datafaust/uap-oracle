# Blue Book Qwen Vision recovery of the remaining 72 pages

Executed locally on `main`, 2026-11-24. All saved model text is **unverified OCR
candidate text awaiting independent human review**. This is file-only recovery;
it does not release review/ingestion holds or establish reported observations as
facts. No database connections/writes, indexing, embeddings, ingestion, NARA
requests/downloads, retrieval changes, service restarts, model-setting changes,
Docker/PostgreSQL modifications or deployment were performed.

## Inputs and preservation

Read `overview.md`, `AGENTS.md`, `PLANS.md`, the
[acquisition report](bluebook-missing-image-recovery-20261124.md), approved
50-case/381-object manifests and frozen experimental inventory. Inspected the
existing experiment/recovery runners, saved model configurations, raw responses,
review files and local source images. The separate acquisition overlay is
recomputed from the original sources before every batch and checked byte-for-byte
against its saved artifacts and committed binding. This validates all 87 null-OCR
identities, the original 15 outputs and exactly these 72 newly eligible pages:

| Case NAID | Case | Object IDs inclusive | Pages |
| --- | --- | --- | ---: |
| 302531385 | Deford, Michigan, January 1964 | 302531386–302531403 | 18 |
| 302546614 | Liberty Center, Ohio, January 1966 | 302546615–302546632 | 18 |
| 302573581 | Cincinnati, Ohio, January 1968 | 302573582–302573617 | 36 |

Every source has a verified original-image SHA-256, URL-bound acquisition proof,
case/object identity, filename, catalog ordinal and request-bound NARA null-OCR
response. Original inventory SHA-256:
`b9d82c463db1da0c2d861683ad6d95eecb6ce475273e38d696b138832a4a4777`.
Overlay SHA-256:
`2d8cb7e39c8d11061140a496541687b6f1b773d551e19412b0594b6f7792c9ac`.

The original ten-page experiment and five subsequent candidates stay in their
historical directories, with unchanged review holds and source caveats. In
particular, control `28989299` retains its unverified remote-byte provenance and
`28938026` retains its repetition/token-cap failure. The original NARA OCR,
approved manifests, raw assets, prior experimental outputs and existing review
files are protected by before/after hashes and mtimes. New output is isolated in
Git-ignored `data/experiments/vision-ocr/recovered-72-20261124/`.

## Inference and continuation

Reused the original transcription prompt verbatim and installed
`qwen3.8-27b-16k:latest`, digest
`3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843`.
Settings remain temperature 0, seed 42, context 16,384, prediction cap 4,096,
`think=false`, `stream=false`. The installed digest and vision capability are
checked before each live batch. The only permitted socket destination in the
runner is `127.0.0.1:11434`; redirects and environment proxies remain disabled.

JP2 originals remain unchanged. Pillow converts to full-resolution RGB PNG only
for model/browser compatibility, without enhancement or resizing. Saved-output
validation independently rechecks original/submitted dimensions and decoded RGB
pixel equality, response/TXT byte equality, input hash, case/object/page identity,
source mapping and run-configuration hash. Raw responses retain model timing and
token fields. Per-page wall latency includes conversion and local request time.

The new runner consumes the validated overlay explicitly, binds its SHA-256 and
the frozen inventory hash in a fresh immutable `run.json`, and reuses the existing
inference routine. A process lock and exclusive durable request-start markers
prevent duplicate requests. Completed raw responses can reconstruct a missing
TXT; failed, corrupt or ambiguous interrupted requests stop continuation for
operator investigation. Unexpected model identities, roles or completion reasons
also stop the batch. There are no automatic inference retries. Repetition and
truncation remain preserved quality warnings, not cleaned text or approvals.

From the repository root:

```bash
# Offline source/review validation, no model requests.
.venv/bin/python -B scripts/recover_qwen_vision_overlay.py \
  --output data/experiments/vision-ocr/recovered-72-20261124

# One bounded batch; repeat the same command to continue safely.
.venv/bin/python -B scripts/recover_qwen_vision_overlay.py \
  --output data/experiments/vision-ocr/recovered-72-20261124 \
  --execute --batch-size 10
```

Do not resume the historical runner/output directories to process these pages.
Changing inference code/configuration fails the new run binding and requires
explicit investigation; do not edit saved hashes to bypass that check.

## Quality and human review

All 72 source pages were inspected in contact sheets for scan/content triage.
None appeared photograph-only or blank. The pages include typed records, faint
cursive correspondence, sparse addressed envelopes, handwritten questionnaires
and printed forms with diagrams. Diagram pages also contain readable text;
transcription is limited to visible text/labels. Scan type is recorded separately
from whether the model returns readable text. Contact-sheet inspection is not a
full-page OCR accuracy assessment.

Existing quality warning thresholds are unchanged: empty/malformed output,
explicit no-readable-text response, short/long text, incomplete/token-cap output,
excessive repetition and model-marked uncertainty. Visual triage adds handwriting,
scan-quality and diagram-label warnings without modifying any transcription.
Passing diagnostics cannot establish fidelity or detect every invented reading.
No CER/WER, retrieval improvement or verified transcription accuracy is claimed.

Two token-loop failures reach the prediction cap: `302546618` repeats
`[illegible]`, and `302573617` repeats `[redacted]`. Raw text is preserved
without retry. `302573590` also triggers
the repetition heuristic because of repeated checkmarks, but completes normally:
its flattened YES/NO columns require checkbox-association review. The summary's
`repetition_failure` bucket means **diagnostic repetition flag**, not a proven
identical failure mechanism or a human Unusable decision. Thresholds were not
changed to suppress the checklist warning.

Enlarged scan/candidate spot checks covered typed cards from all three cases and
a Deford handwritten letter; a Cincinnati compass/sketch response was also
inspected for labels-only behavior. Agent observations flag likely header
misreadings on `302531388` and `302573582`, omitted marginal text/initials, and
ambiguous date/time amendments on `302546615`. These notes are derived review
observations, not accepted corrections. They demonstrate why model completion
and intact provenance are insufficient for transcription approval.

The combined side-by-side viewer references all saved candidates, their original
scans, exact unmodified TXT, raw responses, local files and original NARA URLs:

```text
data/experiments/vision-ocr/recovered-72-20261124/human-review/index.html
```

Repetition failures sort first, followed by flagged pages. The viewer displays
scan type and provenance exceptions; full-resolution pixel zoom and independent
scrolling support review. It performs no automatic NARA requests. Page numbers
mean 1-based saved catalog object order, not printed labels or separately verified
NARA viewer positions.

Copy `human-review/review-manifest.csv` to **`decisions.csv`** before entering
**Accept / Needs correction / Unusable**, reviewer and review notes. The template
binds original/submitted/transcript/response hashes, page identities, flags and
source links. Regeneration preserves operator-owned `decisions.csv`; the HTML
does not save decisions. Review decisions do not authorize production ingestion.
Raw inference, visual-triage notes, contact sheets, browser evidence and review
artifacts stay Git-ignored. `batch-*.json`, `summary.json`, `reconciliation.json`,
`protected-before.json` and `preservation.json` retain local audit evidence.

## Results and verification

| New recovery outcome | Pages |
| --- | ---: |
| Attempted | 72 |
| Saved and provenance-validated | 72 |
| Request/conversion failures | 0 |
| Ambiguous requests pending investigation | 0 |
| Remaining | 0 |
| Awaiting human review, including the preserved 15 | **87** |

Eight sequential batches contained **10, 10, 10, 10, 10, 10, 10 and 2** pages.
Batch request identities are unique and reconcile exactly to the 72 request-start
markers, raw response JSONs, exact TXTs and pixel-equivalent submitted PNGs.
Launcher interruptions during offline preflight were resumed without new request
markers or duplicate inference. No failed or ambiguous inference was retried.

All 72 responses contain nonempty candidate text: **69 without repetition flags,
one repetition-flagged checklist, and two token-loop failures**. There are zero
explicit `[NO READABLE TEXT]` responses, empty/malformed outputs, or photograph-only
or blank source pages in this new cohort. There are 70 normal stop completions
and two token-cap completions. This counts returned text, not verified recovery.
Across all 87 candidates, the original no-readable-text control and original
repetition failure remain; there are now three token-loop failures in total plus
the separate repeated-checkmark warning.

New-page quality flags overlap:

| Review flag | Pages |
| --- | ---: |
| Handwriting | 58 |
| Scan quality/faintness | 32 |
| Diagram labels only | 13 |
| Model-marked uncertainty | 10 |
| Repetition heuristic | 3 |
| Token cap | 2 |
| Suspected mistranscription (agent spot check) | 2 |
| Possible marginal-text omission (agent spot check) | 2 |
| Checkbox association risk | 1 |
| Short text under 100 characters | 1 |
| Date/time amendments | 1 |

Source triage: 15 typed-text pages, 14 handwritten-text pages, four sparse
addressed-envelope pages, 26 mixed printed/handwritten forms and 13 mixed
diagram/text pages. These are review-routing descriptions, not ground truth or
recognition-quality scores.

**Total wall conversion/request latency: 1,016.12 seconds (16m 56.12s); median
12.32 seconds/page.** Ollama's separate `total_duration` fields sum to **840.33
seconds**, median **9.93 seconds/page**. The difference includes full-resolution
JP2 conversion, encoding and request overhead. The original wall measurement
boundary is unchanged. Saved wall latency across all 87 candidates is **1,320.51
seconds**. Offline provenance checks, review rendering and browser validation are
outside these inference/conversion timings.

All **4,753 protected files** retain their hashes and mtimes. The final review
package references 86 verified-source candidates and the one preserved
unverified-source control; all 87 decision fields remain blank.

Verification performed:

- **72 focused tests passed**, including batch bounds/skipping, failed/ambiguous
  request holds, model/role/completion failures, overlay tampering, run-binding
  rejection, missing-TXT recovery, remote/database socket blocking, immutable
  historical evidence and preservation of operator-owned decisions.
- Headless Chrome opened the local HTML and verified **all 87 original-equivalent
  images load and all transcript panels match exact saved strings**. Priority
  order, source-proof exception, scan-type display, navigation, actual-pixel zoom,
  desktop/mobile width and zero JavaScript exceptions passed. External HTTP(S)
  requests were blocked; no NARA links were clicked. Browser evidence remains
  under the new `human-review/` directory.
- An actual completed `--execute` resumption with every Ollama call replaced by
  a failing stub passed: **zero Ollama calls**, all 72 saved candidates reused,
  zero candidate-file hash/mtime changes, all 87 review decisions blank, and
  protected-source preservation passed again. Evidence: `resumption.json` and
  `resumption-check.log`.

Focused test command:

```bash
.venv/bin/python -B -m pytest -q tests/test_qwen_vision_overlay.py \
  tests/test_qwen_vision_recovery.py tests/test_qwen_vision_experiment.py \
  tests/test_bluebook_recovery_overlay.py tests/test_bluebook_acquire.py
```
