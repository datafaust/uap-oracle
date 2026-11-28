# Seeded Qwen OCR human-review sets

Set 2 packages existing saved transcriptions using the same
`scripts/qwen_vision_review.html` HTML/CSS/JavaScript as the 87-page harness.
The sampler is a separate read-only tool: no inference, acquisition, database,
indexing or service operations. It never rebuilds the original review package.

From the repository root:

```bash
.venv/bin/python scripts/build_qwen_review_set.py \
  --manifest data/experiments/vision-ocr/recovered-72-20261124/human-review/review-manifest.json \
  --exclude data/experiments/vision-ocr/evaluation-20261124/live/selection.json \
  --catalog data/raw/nara/597821/catalog-export-597821-repaired.json \
  --output data/experiments/vision-ocr/recovered-72-20261124/human-review/set-02 \
  --count 15 --seed 20261128
```

Open `set-02/index.html` directly in a browser. Images and transcripts retain
relative links to existing local artifacts; keep the directory tree intact.
The HTML embeds text, CSS and JavaScript and needs no server or network.
JP2 originals display through existing full-resolution experiment PNGs with
verified decoded RGB equality; the original JP2 remains linked. JPGs, when
eligible, display their original bytes. Optional NARA links only contact NARA
when clicked. Zoom, independent scrolling, identifiers and source links are
preserved.

Edit the separate `set-02/decisions.csv` to record **Accept / Needs correction /
Unusable**, reviewer and notes. Blank means pending. Accept means a faithful,
usable transcription; Needs correction means errors or omissions need edits;
Unusable means it cannot support reliable transcription. Key decisions to the
case/object and original/transcript hashes. Preserve the original TXT and put
corrections in notes. The viewer does not save decisions. Existing scan triage
and OCR warnings remain visible as prior agent judgments, not ground truth.

Generation refuses an existing output directory, even if empty, to protect
review decisions. All generated files remain under Git-ignored `data/`;
commit only the reusable script, browser check, tests and documentation.

## Sampling method and Set 2 result

Seed: **20261128**, using Python's `random.Random`. Sort eligible pages by
object ID; group by saved `(image_format, page_kind)`; randomly choose one
page from every group; uniformly sample the remaining slots without replacement;
then shuffle review order with the same RNG. The count must cover every group
and cannot exceed the eligible pool. The selection is independent of input
manifest order. It never consults transcript text, warnings, completion status,
or perceived OCR quality. Saved scan-type labels describe document layout and
include an explicit `unreviewed` group. This diversity sample is not an unbiased
population accuracy estimate.

The source manifest contains 87 pages; exclusion of the original ten leaves
77. All 77 are JP2: both JPGs belong to the excluded evaluation. No JPG can be
included in Set 2 while respecting that exclusion. Fifteen pages span four cases
and all six available categories: 4 mixed form/text, 3 mixed diagram/text,
3 handwritten, 2 typed, 2 sparse envelope and 1 unreviewed.

| Case NAID | Object IDs in Set 2 |
| --- | --- |
| 302531385 | 302531386, 302531387, 302531395, 302531396, 302531401 |
| 302546614 | 302546620, 302546625, 302546630, 302546631 |
| 302573581 | 302573595, 302573596, 302573599, 302573613, 302573614 |
| 302581593 | 302581601 |

`selection.json` records exact review order, case/object/page IDs, criteria,
seed, exclusions, source manifest/catalog hashes and counts. CSV/JSON review
manifests preserve source/transcript/display/response/proof paths and hashes,
model and saved run provenance. `verification.json` records read-only checks:
catalog ordinal/filename/URL mappings, source-proof identity and hashes,
original/input/display hashes, exact TXT/response equality and decoded pixel
equality. Page numbers are saved catalog object ordinals, not printed labels.
No transcription accuracy has been established.

## Additional sets

Use a new output such as `human-review/set-03` and record another fixed seed.
To exclude all earlier sets, prepare a combined exclusion list in ignored data:

```bash
.venv/bin/python - <<'PY'
import json
from pathlib import Path
base = Path('data/experiments/vision-ocr')
prior = json.loads((base / 'evaluation-20261124/live/selection.json').read_text())
set2 = json.loads((base / 'recovered-72-20261124/human-review/set-02/selection.json').read_text())
output = base / 'review-exclusions-through-set-02.json'
with output.open('x') as stream:
    json.dump(prior + set2['pages'], stream, indent=2)
PY
```

Pass that file to `--exclude`, the same source manifest/catalog, and a fresh
output to the sampler. Exclusions are JSON lists of records with `object_id`;
other fields are ignored. Reproducing Set 2 uses its original exclusion file and
seed with a fresh destination; regeneration never overwrites Set 2.

## Validation

```bash
.venv/bin/python -m pytest tests/test_qwen_review_set.py tests/test_qwen_vision_overlay.py tests/test_qwen_vision_recovery.py -q
# Node 22+ with WebSocket support; supply an already installed Chrome binary.
node scripts/check_qwen_review.mjs /path/to/chrome \
  data/experiments/vision-ocr/recovered-72-20261124/human-review/set-02/index.html 15
```

The browser checker launches a temporary headless Chrome profile, sets network
offline, blocks HTTP(S), visits every page and checks image loading, exact
transcript panels, navigation, zoom and desktop/mobile width. It saves a desktop
screenshot and JSON results beside the generated viewer, then removes its
browser profile. It does not download browsers or packages.

Actual Set 2 validation: all 15 mappings, source proofs, exact transcripts and
JP2/PNG pixel comparisons passed. The same seed reproduced the same 15-page
order with normal and reversed manifests. All 22 targeted tests passed,
including mixed JPG/JP2 fixtures, quality-blind selection, mismatch rejection,
script-safe text embedding and refusal to overwrite existing decisions. Chrome
rendered all 15 pages offline and passed navigation/zoom/responsive checks;
the desktop screenshot was visually inspected. JPG/JP2 browser display was
also exercised on a two-page controlled fixture. No original scans, transcripts,
Set 1 artifacts or prior decisions were written.
