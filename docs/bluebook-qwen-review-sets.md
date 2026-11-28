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

## Review and save decisions

Each page starts **Unreviewed**. Viewing, zooming or navigating never approves it.
Choose **Accept / Needs correction / Unusable**, optionally enter notes,
then click **Save page review**. The current saved decision is shown above the
controls. No reviewer name is requested or required. Notes are optional.
Changes in the form are not saved until you click Save. Confirmation or an error
appears directly beside the Save button. “Saved … in browser storage” means
the decision persists in this browser; it does not modify a CSV on disk. Use
**Export decisions.csv** to create a file. “In this tab only” means browser
storage is unavailable: export before closing or reloading. An Unreviewed save
remains Unreviewed; select a review decision explicitly to change that status.
After the viewer HTML is refreshed, reload an already-open tab to use the update.
Unsaved form edits are marked beside Save. Save **Unreviewed** to
remove a decision while retaining draft notes. Navigation restores that page's
saved notes and decision. Progress counts show accepted, needs
correction, unusable and unreviewed pages.

Accept means a faithful, usable transcription; Needs correction means errors or
omissions require edits; Unusable means it cannot support reliable transcription.
Keep corrections in notes and preserve the original TXT. A browser decision does
not release source-provenance holds or authorize database ingestion. Prior scan
triage and OCR warnings remain agent observations, not ground truth.

Saved reviews use `localStorage`, isolated by an embedded review-set ID derived
from the generated set's directory. They persist across navigation and reloads in
the same browser/profile. Different sets do not share reviews, even when they
contain the same page. This is browser storage, not a write to `decisions.csv`.
Private mode, browser settings, clearing site data or moving local files can make
storage unavailable. The viewer displays storage failures and preserves an
invalid/stale saved store rather than overwriting it. You can still save in the
current tab and export; do not rely on memory-only changes surviving a reload.

## Export and import

Click **Export decisions.csv** regularly and keep the downloaded file as a backup.
The export contains all pages, with blank `review_decision` for Unreviewed pages.
It includes the existing decision-template columns: `case_naid`, `object_id`,
`page_number`, `image_sha256`, `transcript_sha256`, `decision_options`,
`review_decision`, `reviewer`, and `review_notes`, plus `review_set_id`.
The legacy `reviewer` column remains optional on import and blank for new
reviews on export; existing names are preserved as compatibility metadata.
CSV is UTF-8 with quoted fields; commas, quotes, Unicode and multiline notes are
preserved. Export includes saved state, not unsaved form edits. Browsers may
rename a download if a file with the same name already exists; keep the newest
backup deliberately. The original generated `decisions.csv` is never edited.

Use **Import decisions.csv** to choose a previous export. The viewer validates
**every row before changing anything**: case NAID, object ID, original image
SHA-256, Qwen transcript SHA-256, decision value and (when present)
review-set ID must match. Unknown/duplicate pages, malformed CSV, stale hashes,
wrong sets and conflicting existing decisions reject the entire import with an
explanation. Existing state is unchanged on rejection. Identical records merge;
blank template rows never erase decisions or draft notes. A legacy decision CSV
or full review-manifest CSV without `review_set_id` is accepted only when every
page's IDs and both hashes match this set. Imports preserve notes and any legacy reviewer metadata, and
save matching decisions locally when storage is available.

To restore a backup, reopen the same viewer (or its unchanged directory tree) in
a fresh browser/profile and import it. A regenerated viewer at a different
output directory has a different set ID. Existing approvals are also checked
against current page hashes on storage reload; stale approvals are not displayed
as accepted. These bindings support later ingestion preflight checks; this tool
does not implement or run ingestion.

## Refresh an existing viewer safely

Fresh sampling still refuses any existing output directory to protect decisions.
To install the shared controls in an existing set, use the **index-only** refresh:

```bash
.venv/bin/python -B scripts/qwen_review_viewer.py \
  --refresh data/experiments/vision-ocr/recovered-72-20261124/human-review/set-02 \
  --catalog data/raw/nara/597821/catalog-export-597821-repaired.json
```

Refresh validates source/response/transcript hashes, catalog mappings and decoded
image pixels, then atomically replaces only `index.html`. It never resamples,
rewrites manifests or changes any decision CSV, source scan or transcription.
The shared renderer is used by the existing sampler and recovery review generator;
refresh also reads the original Set 1 manifest envelope in memory without changing
it. Original Set 1 artifacts were left untouched in this update. Older generated
`README.txt` files are historical package instructions; use this document and
the refreshed viewer for the new controls. New sets receive updated instructions.
All generated artifacts remain Git-ignored under `data/`.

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
seed with a fresh destination; sampling never overwrites Set 2. Index-only refresh
preserves its selection and decision files.

## Validation

```bash
.venv/bin/python -m pytest tests/test_qwen_review_set.py tests/test_qwen_vision_overlay.py tests/test_qwen_vision_recovery.py tests/test_qwen_vision_experiment.py -q
node tests/check_qwen_review_decisions.cjs
# Node 22+ with WebSocket support; supply an already installed Chrome binary.
node scripts/check_qwen_review.mjs /path/to/chrome \
  data/experiments/vision-ocr/recovered-72-20261124/human-review/set-02/index.html 15 --decisions \
  data/audits/qwen-review-controls-NEW/chrome
# Optional second installed engine; audit destination must be fresh.
node scripts/check_qwen_review_firefox.mjs /usr/bin/firefox \
  data/experiments/vision-ocr/recovered-72-20261124/human-review/set-02/index.html \
  data/audits/qwen-review-controls-NEW/firefox
```

Create the audit parent directory first; each browser audit directory must be
fresh. The browser checker launches a temporary headless Chrome profile, sets network
offline, blocks HTTP(S), visits every page and checks image loading, exact
transcript panels, navigation, zoom and desktop/mobile width. With `--decisions`, it saves a desktop screenshot and JSON
results in the fresh audit directory, leaving prior viewer evidence intact, then removes its browser
profile. It exercises explicit saving, navigation/reload persistence, actual CSV
download and file import, hash/set mismatch rejection, stale stored approvals,
set isolation, no implicit approval and unavailable storage. Firefox separately
checks all images, save/navigation/reload persistence and File API CSV import. Neither checker downloads browsers or packages.

Initial sampler validation (before the review controls): all 15 mappings, source proofs, exact transcripts and
JP2/PNG pixel comparisons passed. The same seed reproduced the same 15-page
order with normal and reversed manifests. All 22 targeted tests passed,
including mixed JPG/JP2 fixtures, quality-blind selection, mismatch rejection,
script-safe text embedding and refusal to overwrite existing decisions. Chrome
rendered all 15 pages offline and passed navigation/zoom/responsive checks;
the desktop screenshot was visually inspected. JPG/JP2 browser display was
also exercised on a two-page controlled fixture. No original scans, transcripts,
Set 1 artifacts or prior decisions were written.

Review-control validation (2026-11-28): Set 2's 15-page selection and original
decision CSV were preserved; only its HTML was refreshed. Chrome 156 passed the
full offline control suite. Firefox 159 passed file:// images, explicit saving,
navigation/reload persistence and CSV import with reviewer/Unicode/multiline
notes intact. Both used temporary profiles, so test approvals never entered the
operator's browser state. **32 focused Python tests passed**, along with pure Node CSV/state checks.
Chrome explicitly saved all 15 test-page decisions and restored them through the
actual CSV download/import controls; these test decisions stayed in its temporary
profile. A hash/mtime audit of **1,190 existing files** found only the authorized Set 2
`index.html` change; original decision files, manifests, scans, transcriptions and
Set 1 artifacts were unchanged. Detailed audit evidence stays under ignored
`data/audits/qwen-review-controls-20261128/`.
