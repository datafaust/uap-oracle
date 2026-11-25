# Blue Book Qwen Vision OCR recovery

Executed locally on 2026-11-24 (America/New_York), on `main`.
All model text remains **experimental and awaiting human approval**. No database,
embedding, indexing, ingestion, correction or automatic accuracy verification was
performed. No NARA requests/downloads, service restarts, Docker/PostgreSQL changes,
retrieval changes, model configuration changes or production scoring changes.

## Reconciliation before inference

Inspected `overview.md`, `AGENTS.md`, `PLANS.md`, the approved 381-object inventory,
repaired catalog, original experiment runner/results/viewer, saved null responses,
local image files and source-byte receipts. Revalidated all 87 null response
hashes, case/object identities and catalog order/filenames/URLs. Available images
also passed metadata/image/proof hash checks and decoding. The ten previous
outputs passed source/input hashes, submitted-image RGB equality, response/TXT
byte equality and case/object/page identity checks. A valid saved output means
intact experimental evidence, not an accurate or accepted transcription.

**87 = 10 previously processed + 5 remaining eligible + 72 missing local images.**
All five eligible images have source-byte proofs. The prior ten comprise nine
proved images and the explicitly unproved near-blank JPG control `28989299`.
The control is retained with its provenance warning; no proof was invented.

The 72 blocked pages are JP2 objects in cases `302531385` (18), `302546614` (18),
and `302573581` (36). No additional inference is possible for these without new
local source inputs. Their saved null responses remain preserved. The complete
87-row reconciliation, including source paths/URLs/hashes and individual states,
is in ignored `reconciliation.json`; no approved manifest was modified.

## Execution and results

Reused the installed `qwen3.8-27b-16k:latest`, digest
`3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843`,
checked against the original experiment. The exact original transcription prompt
and options were reused: temperature 0, seed 42, context 16384, prediction cap
4096, `think=false`, `stream=false`. No prompt revisions, retries or model pulls.
Requests were sequential to local Ollama only, with redirects/proxies disabled.

| Case NAID | Catalog page | Object ID | Wall seconds | Characters | Scan review flags |
| --- | ---: | --- | ---: | ---: | --- |
| 302581593 | 4 | 302581597 | 57.65 | 1,546 | Faint handwritten form; selected checkbox marks |
| 302581593 | 6 | 302581599 | 12.63 | 789 | Faint handwriting; checklist column associations |
| 302581593 | 7 | 302581600 | 11.70 | 719 | Diagram-heavy; sparse labels; no geometry interpretation |
| 302581593 | 8 | 302581601 | 13.88 | 1,340 | Faint handwritten form and small sketch |
| 302581593 | 9 | 302581602 | 12.68 | 779 | Sparse handwriting and heavy redaction |

Catalog page means 1-based saved `digitalObjects` order, not a printed or verified
viewer page label. All five originals are JP2. Pillow decoded them to RGB PNG
only for model/browser compatibility, without resizing or enhancement; original
and converted RGB pixels matched exactly. Originals remain unchanged. No new
JPG inference was needed; the previous run supplies two original JPGs and eight
JP2-derived PNGs. The full viewer therefore contains two JPGs and thirteen JP2s.

New run: **5 attempted, 5 completed, 0 request/conversion failures, 0 eligible
pages remaining**. Total wall inference/conversion time **108.53 seconds**,
mean **21.71 seconds/page**, range **11.70–57.65 seconds**. Raw responses retain
Ollama timing/token fields; wall latency includes conversion and request time.
These timings are observations, not throughput guarantees.

All five produced candidate text, including printed form boilerplate. None
returned `[NO READABLE TEXT]`, empty content, malformed/fenced content, a token
cap completion, excessive repetition or the short/long length warnings. Object
`302581602` includes model-marked uncertainty. All five require handwriting and
scan-quality review; `302581600` additionally has a diagram-label-only warning.
No text was corrected or automatically compared with a reference transcription.

Across both runs: **15 requests completed**, comprising **13 candidate-text pages,
one model-reported no-readable-text control, and one repetition failure**. The
prior repetition failure `28938026` reached the token cap and remains unchanged,
first in review order. No new repetition failure occurred. Aggregate saved wall
time for both runs is **304.38 seconds**. There are **72 unattempted pages blocked
by missing images**, and **15 saved candidates awaiting human decisions**. A
model abstention does not prove a scan is blank; diagram pages can still contain
labels and printed text. No whole-page accuracy, CER/WER or retrieval improvement
is claimed.

## Local artifacts and human review

All generated outputs are Git-ignored under:

```text
data/experiments/vision-ocr/recovery-20261124/
```

Each new page has original source mapping, raw response JSON, exact TXT,
submitted PNG, hashes, completion metadata and wall latency. `run.json` preserves
parameters, prompt, installed model digest, Ollama/Pillow versions, inventory,
previous-run and inference-script hashes. The subsequent code addition supplies
visual-triage notes only; the saved script hash identifies the code used during
inference. `protected-files.json` and `preservation.json` record unchanged
protected inputs (4,554 checked files, including source trees, previous evidence,
configuration and approved sample manifests). Old outputs stay in the original
`evaluation-20261124/live/` directory and are referenced rather than copied.

Open this file directly in a local browser:

```text
data/experiments/vision-ocr/recovery-20261124/human-review/index.html
```

The viewer extends the existing offline side-by-side layout: all 15 original
scans/browser-equivalent PNGs, exact transcriptions, identifiers, source links,
proof links, review warnings, full-resolution zoom and independent scrolling.
Repetition failures and diagnostic warnings sort first. Previous visual-review
notes remain attributed review observations, not ground truth. External source
links are optional; the viewer never automatically contacts NARA.

Copy `human-review/review-manifest.csv` to **`decisions.csv` before editing**.
Record `review_decision` as **Accept / Needs correction / Unusable**, plus
`reviewer` and `review_notes`. All decision cells start empty. The CSV binds
original/transcript/response/display hashes and source mappings to each row.
Regeneration overwrites the candidate manifest but never touches `decisions.csv`.
The HTML does not save notes or grant approval. Decisions here do not release
existing ingestion holds or authorize production use.

## Reproduction and interruption safety

From the repository root, with the existing environment:

```bash
# Reconcile and rebuild review artifacts; no model requests.
.venv/bin/python scripts/recover_qwen_vision_ocr.py \
  --output data/experiments/vision-ocr/recovery-20261124

# Explicitly infer eligible pages only; saved pages are skipped.
.venv/bin/python scripts/recover_qwen_vision_ocr.py \
  --output data/experiments/vision-ocr/recovery-20261124 --execute
```

A process lock prevents simultaneous runs. An exclusive per-object request-start
marker is saved before calling Ollama. Completed responses are reused; missing
TXT can be recovered from intact raw JSON. Failed or ambiguous interrupted
requests are **never retried automatically**. Inspect raw evidence manually
before deciding whether another request is warranted; do not delete markers
casually. A partial/corrupt saved JSON fails closed. Same-run continuation checks
saved inference configuration. Output paths are restricted to `data/experiments`.

Review diagnostics are separate from production scores: empty content, fences or
wrong role, incomplete/token-cap response, fewer than 100 or more than 12,000
characters, six-token sequences repeated at least eight times or identical lines
at least twelve times, model uncertainty and explicit abstention. These signals
route review; passing them does not establish fidelity or absence of invention.
Handwriting, faintness and diagrams use explicit visual-triage notes.

## Verification

- Focused experiment, recovery, acquisition and expansion tests: **74 passed**.
  They cover source/null identity and hash rejection, immutable saved evidence,
  malformed/repeated/empty/capped outputs, missing-TXT recovery, and request-start
  marker ordering with duplicate/timeout protection.
- An actual `--execute` resumption with every Ollama call replaced by a failing
  stub reused all 15 saved outputs without inference; zero eligible pages.
- Browser verification: all 15 scans load and match displayed saved transcription
  strings; source-proof exception, navigation, actual-pixel zoom and mobile width
  checks pass, with external HTTP blocked and no browser runtime errors.
- Preservation check: 4,554 protected files unchanged. No database connection was
  opened by the recovery workflow. Git ignores all experimental artifacts.

Source review remains the essential next step. The missing 72 local images and
unproved original JPG control are explicit limitations, not recovered evidence.
