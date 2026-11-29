# Blue Book visual classification experiment

Date: 2026-11-28. **20/20 classifications completed; all remain unverified.**
The separate HTML set is ready for human review; zero human judgments were
collected. Results suggest useful structure/content distinctions, with a small
sketch omission and inconsistent card labeling. Photograph recognition remains
untested by a known positive example.

## Method and provenance

Used the exact [metadata-audit inventory](bluebook-visual-classification-metadata-audit.md):
Set 2's 15 pages followed by five seeded additions, unchanged order, eight cases.
The local `qwen3.8-27b-16k:latest` digest was
`3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843`.
Twenty sequential calls used one fixed classification prompt and the existing
settings: temperature 0, seed 42, context 16,384, prediction cap 4,096,
`think=false`, `stream=false`. Ollama version: `0.40.11`.

Only images and the prompt were submitted: no OCR, prior page kinds, metadata,
or review decisions. Structure labels and visual-content labels are separate,
with multiple labels allowed. Photograph/image means a depicted enclosure, not
merely a scanned page. Confidence and uncertainty are self-reported, uncalibrated.
The prompt prohibits transcription correction and identifying depicted objects.

Rechecked all 20 original image/proof hashes and identities against saved catalog
ordinals, filenames and source URLs. Sixteen existing full-resolution PNGs matched
their JP2 originals by dimensions and decoded RGB bytes; four JPGs were submitted
directly. No originals were rewritten, resized or enhanced. Inspection thumbnails
were separate agent aids, never model inputs.

`run.json` saves the exact prompt/hash, model, settings, runtime, inventory hash
and runner hash (the exact executed source is preserved locally). Each result
preserves the complete inventory row, source URL,
separate case catalog URL, original/proof/OCR/prior-Qwen paths and hashes,
submitted-image hash/dimensions, run binding, raw response hash, classification,
observations, uncertainty and wall latency. Raw Ollama responses retain timing
and token fields. Existing source images, OCR and provenance remain separate.

## Results and limitations

All responses completed with valid JSON: no repair, repeated requests or prompt
changes. Counts overlap:

| Qwen label | Pages |
| --- | ---: |
| Text document | 8 |
| Photograph/image | 0 |
| Diagram/sketch | 3 |
| Form/questionnaire | 12 |
| Card/index card | 1 |
| Table/rubric | 0 |
| Blank/unreadable | 0 |

Three pages received both form and diagram labels: `302573595`, `302546625`,
`302546620`. Qwen labeled printed compass/scene illustrations as diagrams. It
separated questionnaires and one record card (`302531386`) from typed/handwritten
prose. These are candidate distinctions, not verified accuracy.

Request wall time totaled **219.38 s (3m 39s)**; mean **10.97 s/page**, range
**8.38–48.10 s**. First request: 48.10 s including model loading; remaining 19:
9.01 s mean. Input validation, packaging and browser checks are excluded.

Nineteen pages had high confidence, one medium. Four had uncertainty notes:
`302546625` (faint handwriting), `302531387` (address: prose versus form fields),
`302531395` (faint cursive), and `302531401` (card versus letter fragment, medium).

Agent scan inspection provides the following **review guidance**, not human
reference labels or saved decisions:

- `302581601` visibly contains a small curved sketch inside a form. Qwen omitted
  Diagram/sketch with high confidence and no uncertainty. Its result was preserved.
- `302531386` received both form and card labels; the comparable boxed record
  layout on `302573582` received only form. Review this category boundary.
- Postal/address pages `302531387` and `302531401` expose missing envelope/fragment
  categories; their form/prose assignments need review.
- Table/rubric was never assigned despite visible checkbox grids, including
  `302573596` and `302581601`. Review whether these meet the prompt's substantive
  grid definition or were underlabeled. Zero labels does not mean zero tables.
- The montage contained no clear photographic enclosure. **Photograph recognition,
  photograph-versus-sketch accuracy, and blank-page behavior are not established.**
  This sample lacks reviewed positive controls for those classes.

Some observations include literal title/field snippets despite the prompt asking
not to transcribe. These are unchecked model readings, not replacement OCR.
Small sketches, faint detail and card/fragment boundaries need closer inspection
than confidence alone suggests. The OCR-oriented sample cannot estimate Blue Book
visual-content prevalence; no classification-accuracy metric is claimed.

Suggested future review/routing categories: prose; structured form plus a separate
rubric/grid flag; record card; postal material/fragment; photograph enclosure;
diagram/sketch enclosure; and blank/unreadable/uncertain manual review. Preserve
both structure and content axes. Collect human corrections on these 20 and add
separately authorized known-photo, table and blank controls before routing design.
No routing was implemented.

## Human review and reproduction

Open `data/experiments/visual-classification-20261128/human-review/index.html`.
The existing HTML harness supplies original-scan/classification panels, zoom,
navigation, explicit Save, browser persistence and CSV import/export. Viewing
never approves a page. Accept means labels/observations match; Needs correction
means record corrected **structure and visual labels** in notes; Unusable means
no reliable classification. Corrections are free text, not automatic relabeling.
Export saved decisions regularly; unsaved edits are excluded.

This separate set has its own browser namespace. CSV binds case/object identity,
original-image SHA-256 and **classification SHA-256**; stale/conflicting imports
fail without replacing decisions. Prior OCR judgments are never transferred.
The viewer uses relative paths to existing originals/PNGs and requires those local
files. Catalog page means 1-based object ordinal, not printed label. No server is
needed; manually clicked NARA links would contact NARA.

```bash
# Validate inputs only: no model/network calls or output writes.
.venv/bin/python -B scripts/classify_bluebook_visual.py \
  --manifest data/experiments/visual-classification-metadata-20261128/inventory/manifest.json \
  --output data/experiments/visual-classification-new-run

# Add --execute to explicitly classify and package a fresh experiment.
# Output must not exist and must be under ignored data/experiments/.
```

The runner refuses existing outputs, saves an exclusive started marker before each
request, and saves raw output before parsing. Timeout or malformed/incomplete output
stops execution; ambiguous requests are never retried automatically. Recorded inputs
and settings support traceability, not guaranteed bit-identical GPU inference.

Ignored artifacts under `data/experiments/visual-classification-20261128/` include
`run.json`, `summary.json`, the hash-bound `runner.executed.py`, preservation/result
verification JSON, per-object raw responses/results/classifications/started markers,
and `human-review/` containing
HTML, JSON/CSV manifests, blank `decisions.csv`, and instructions. Browser evidence
and inspection thumbnails also remain ignored. Git stores only reusable code,
tests and documentation; a checkout does not restore source data/results.

## Validation and boundaries

**24 tests passed**, covering schema errors, truncated output, source hash/catalog/
pixel mismatches, duplicate identities, model-free validation, sequential saves,
fixed settings, overwrite refusal, ambiguous timeout protection, raw-response
preservation, HTML escaping, classification CSV round-trip/stale/cross-set rejection,
and the existing eight OCR review packaging tests:

```bash
.venv/bin/python -B -m pytest -p no:cacheprovider \
  tests/test_bluebook_visual_classification.py tests/test_qwen_review_set.py -q
node tests/check_qwen_review_decisions.cjs
node scripts/check_qwen_review.mjs /usr/bin/google-chrome \
  data/experiments/visual-classification-20261128/human-review/index.html 20 \
  --decisions data/experiments/visual-classification-20261128/browser-validation-new
```

Chrome file:// checks passed for all **20** image/classification pairs, navigation,
zoom, desktop/mobile layout, explicit save/reload, actual CSV download/file-input
import, hash rejection, stale/isolated/unavailable storage, and no implicit approvals.
Runtime errors: zero; external requests blocked. Test judgments used disposable
browser profiles, not human decisions. The same checker also passed the existing
**15-page OCR Set 2**, with its evidence saved only in this experiment directory.

Saved-output validation matched all 20 raw/parsed classifications, run/submission
hashes and review bindings. All **109 protected inputs** retained their SHA-256
values. The metadata-audit generator's `--check` reproduced its manifest, CSV and
audit byte-for-byte. `results-validation.json` stores checks and artifact hashes.

No new OCR, transcription correction, NARA requests/downloads, database connections,
embeddings, indexing, ingestion, retrieval/scoring changes, Qwen configuration
changes, service restarts, infrastructure changes or new dependencies.

## Artifact bindings

| Artifact | SHA-256 |
| --- | --- |
| `run.json` | `05836b746fec2fbdd1aa1003bf17675ef05aaaf9690a43a78ffc443b1f9edbe5` |
| `summary.json` | `c15185449fb6aefe4d7b004174c4451d496e7ec7a8a7ff76fab3ebbc5cb7b4a9` |
| `human-review/review-manifest.json` | `eb74e7f6dee3df72b816f7d3090af2692f6d7761bb3b1d1844e6459e7184d040` |
| `human-review/index.html` | `8b427f967ae3b2a3f7fbcbf4f0ca11aeccf6d6b3d7185d54e1a006519070838c` |
