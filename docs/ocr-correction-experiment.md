# Phase 4B: local text-only OCR correction trial

This is an evaluation tool, separate from ingestion. It reads one to six
explicitly selected or eligible matched OCR pages, calls the installed local Ollama model, and makes
unverified proposals available for comparison with original JPGs. It does not
write to PostgreSQL, create embeddings, run OCR, or change source files.

The existing manual importer was inspected on
`feature/bluebook-manual-transcription-ingest` before implementation. Its NARA
retention/indexing permission gate remains unresolved. This experiment branches
from `main` and uses the existing pilot provenance and `OllamaProvider`; it does
not depend on, include, or change that unmerged importer.

## Run and inspect

From the repository root, with the existing environment and Ollama running:

```sh
uv run python -m uap_oracle.ocr_correction_experiment \
  --page 28929106:1:28929107 \
  --page 28929106:2:28929108 \
  --page 28930727:3:28930730
```

Each selection is `CASE_NAID:CATALOG_VIEWER_PAGE:CONFIRMED_ORIGINAL_OBJECT_ID`.
The supplied eight-page acquisition has operator-confirmed viewer/object mappings;
confirm those identities before reusing this command with another acquisition.
The program reconciles the object against the pilot manifest, local JPG SHA-256,
cached URL/byte verification proof and pilot CSV. It records PDF page separately
and never infers viewer order from PDF order. It does not contact NARA. Original
JPG paths and verified original image URLs appear in each page's review file.

Defaults: `--input data/manual-transcriptions`, `--raw data/raw/nara/597821`,
`--pilot data/derived/bluebook-pilot`. Alternate local paths are supported.
Only one to six distinct pages/objects are accepted. The matched-pair benchmark
mode and registration workflow are documented at the end of this report. Input text is limited to 16,000 UTF-8 bytes per page. Raw bytes, preambles,
and CRLF are preserved; no normalization or OCR repair precedes inference.

`UAP_OLLAMA_MODEL` defaults to `qwen3.8-27b-16k:latest` and must already be
installed. `UAP_OLLAMA_BASE_URL` defaults to `http://localhost:11434` and is limited
to loopback HTTP. No downloads or new dependencies are needed in the prepared
environment. The existing provider sends temperature 0, context 16,384, thinking
off and structured JSON. This experiment uses a 4,096-token output cap and a
240-second timeout. It does not change the application provider defaults.

The command prints a **temporary** `data/experiments/ocr-correction/trial-*`
directory, covered by the existing `data/` Git ignore. While the process waits
at its final prompt, use another terminal to inspect the printed directory:

```sh
# Replace the example suffix with the directory printed by the running command.
less data/experiments/ocr-correction/trial-EXAMPLE/run.json
less data/experiments/ocr-correction/trial-EXAMPLE/28929106-p001/review.txt
less data/experiments/ocr-correction/trial-EXAMPLE/28929106-p001/changes.diff
# Open the original local JPG path printed in review.txt with your image viewer.
```

Each page has byte-preserving `original.txt`, a raw `model-response.json` when a
response arrives, and `proposed.txt` / `changes.diff` when the response contains a
structurally valid proposal. The diff uses `-` for original lines, `+` for proposed
lines and `?` for character hints, with missing final newlines explicitly marked.
Successful schema/uncertainty validation additionally creates `result.json`.
Rejected proposals are retained only for diagnosis and are labeled **REJECTED**
in `review.txt`. A failed page does not stop the remaining selected pages;
the command exits nonzero after review if any page failed.

`run.json` records installed model digest/details, exact prompt/schema, requested
settings, provider limits, UTC starts, per-page elapsed time/outcomes, input and
mapping hashes, source paths, Python version, code hashes, Git commit and command.
Code hashes identify local edits when a trial precedes a commit. This is a
reproduction recipe, not a guarantee of identical output across Ollama/hardware
versions. Ollama runtime version and hardware are not automatically captured.

Press Enter to delete all trial artifacts. EOF and Ctrl-C also clean up. Do not
copy NARA text or derivatives into persistent reports, Git or a reference corpus
while reuse clarification remains pending. Abrupt termination such as SIGKILL
cannot guarantee cleanup; remove any abandoned `trial-*` directory before further
work. Temporary output follows the task's permitted fallback and does not resolve
NARA retention rights. Original files remain untouched.

## Conservative review and optional reference scoring

The prompt requests only obvious recognition repairs, preserving historical
wording, spelling, names, dates, numbers, negations, conclusions and formatting.
Uncertain passages must remain verbatim and be listed separately. The validator
rejects a response that lists an uncertain original passage but changes/removes it.
These mechanical checks cannot establish factual correctness. Uncertainty notes
can themselves contain guesses; treat them as model output, never source evidence.

Every changed line block is flagged as potentially risky, including possible
names, dates, measurements, negations and conclusions. There is no automatic
semantic safety classifier. Compare the entire original and proposal against the
JPG, including unchanged OCR errors, and record review decisions in the temporary
review form. `human_review_status=pending`, `verified=false` and
`indexing_eligible=false` remain explicit. There is no command to approve,
promote, index or export proposals into the manual importer.

CER/WER are calculated only if `--references PATH/registry.json` supplies an
independently authored, image-verified reference for a selected page. Example
registry structure (all values below are synthetic placeholders):

```json
{
  "123-p001": {
    "path": "reference-123-p001.txt",
    "source": "independent_image_transcription",
    "image_verified": true,
    "reviewer": "Reference author",
    "note": "Written independently from the JPG, then checked line by line",
    "jpg_sha256": "actual original JPG SHA-256",
    "text_sha256": "actual reference file SHA-256"
  }
}
```

Reference paths are relative to the registry directory. Missing page references
produce no metrics; stale/missing hashes or incomplete attestations fail before
inference. The registry is an operator attestation, not proof of independence.
Never relabel copied NARA OCR or a model proposal as an independent reference.
References are not sent to Qwen. Both original and proposed text are scored
against the same reference: CER uses exact characters including whitespace; WER
uses case/punctuation-sensitive whitespace-separated tokens. Empty references
are rejected. Model confidence and edit counts are not accuracy measurements.

## Executed findings — 2026-11-10

Inspected eight local OCR inputs (641, 697, 712, 719, 443, 415, 1,638 and 1,068
bytes), existing manual importer/review contracts, pilot mappings and installed
Ollama models. Selected three pages to cover a noisy summary form, investigative
narrative and detailed incoming message. No other OCR pages were sent to Qwen.

Two live passes used the same prompt, settings, model and three selected pages.
The second pass added temporary raw-response diagnostics after the first pass
rejected a proposal. Installed model: `qwen3.8-27b-16k:latest`, digest
`3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843`.
The second pass took approximately 10.58, 12.24 and 26.19 seconds per page.

| Case / viewer page | Original object | Observed proposal in both passes | Risk / human review |
| --- | --- | --- | --- |
| 28929106 / 1 | 28929107 | Rejected. Second-pass diagnosis: a form heading was changed while also listed as uncertain. | Violates uncertainty preservation; source heading is damaged. Human review pending. |
| 28929106 / 2 | 28929108 | Byte-identical to input; zero changed blocks. | Existing recognition errors remain. Model uncertainty notes speculate about proper names and terminology. Human review pending. |
| 28930727 / 3 | 28930730 | Only the final newline was removed; one changed block. | No substantive correction; speculative notes are not source evidence. Human review pending. |

Original/proposed text and diffs were inspected locally and deliberately excluded
from this report. All three original JPGs were visually spot-checked by the coding
assistant; this was not an independent human reference transcription or complete
accuracy review. No genuine reference was available, so **no CER/WER or factual
accuracy score is reported**. No improvement in transcription accuracy was
demonstrated. A conservative prompt can leave obvious errors untouched, and
structured JSON plus thinking disabled did not prevent speculative commentary.
Do not promote this approach into ingestion based on these results.

Final code was replayed against the second pass's saved responses without further
inference. Diagnostics and diff handling were also tested with independent
synthetic fixtures. All temporary trial outputs were deleted after inspection.

Verification: `uv run pytest -q` — **270 passed, 4 skipped** (opt-in database tests;
not run for this no-database experiment), with the existing Starlette/httpx
warning. The new experiment suite has **34 passing tests** using independently
created synthetic material. `uvx ruff check src/uap_oracle/ocr_correction_experiment.py
tests/test_ocr_correction_experiment.py` and `git diff --check` passed. A hash
snapshot during the repeat trial matched after final replay/cleanup for all
309 original JPGs, five derived PDFs and eight supplied OCR text files (322 files).
The experiment directory was empty after cleanup, and `git check-ignore` confirmed
both experimental and original text paths are excluded from Git.

## Human-reference evaluation follow-up — 2026-11-10

**Status: evaluation blocked by missing reference attestations and inputs.** Six
reference files were discovered, across three cases. There is no reference
registry or saved reviewer/completeness attestation in the supplied directories.
The user's statement that these were prepared independently from JPGs establishes
intended origin; it does not supply the existing registry's reviewer, hash-bound
image review or confirmed viewer/object identity. No attestations were invented.
No references or source text were modified. No live Qwen call was made in this
follow-up: there were zero eligible reference/input pairs. This is **not** a new
negative result about Qwen's recognition ability.

| Page (case / viewer) | Document type | NARA accuracy | Conservative Qwen | Permissive Qwen | Improvement |
| --- | --- | --- | --- | --- | --- |
| 28929106 / 1 | Summary form / table | Not scored | Not run | Not run | Unknown |
| 28929106 / 2 | Narrative assessment | Not scored | Not run | Not run | Unknown |
| 28930727 / 2 | Narrative assessment | Not scored | Not run | Not run | Unknown |
| 28930727 / 3 | Incoming message | Not scored | Not run | Not run | Unknown |
| 28930727 / 5 | Narrative | Not scored | Not run | Not run | Unknown |
| 28938318 / 1 | Summary form / table | Not scored | Not run | Not run | Unknown |

Both **strict CER/WER and order-independent counts are unavailable** for every
row; case-insensitive supplemental metrics are likewise unavailable. All six
lack required reference attestations. Additionally:

- 28929106 / 1 and / 2 contain unresolved transcription markers.
- 28930727 / 3 contains an illegibility annotation; complete-page reference
  scoring must not silently count that editorial annotation as recognized text.
- 28930727 / 5 and 28938318 / 1 have no corresponding NARA OCR input under
  `data/manual-transcriptions/`. No pilot Tesseract output was substituted.
- New viewer mappings for 28930727 / 2 and / 5 and 28938318 / 1 still need
  operator confirmation. The previous trial documented confirmations for
  28929106 / 1 and / 2 and 28930727 / 3.

For all six candidate original objects, local JPG SHA-256, existing cached
catalog URL/byte proofs, manifest membership and pilot CSV agreed. Candidate
objects in the order above: `28929107`, `28929108`, `28930729`, `28930730`,
`28930732`, `28938319`. These checks establish original-image identity, **not**
viewer order or transcription correctness. Hashing a reference cannot establish
its completeness. No new Catalog access or source acquisition was performed.

The two table pages must be assessed with reading-order-sensitive and
order-independent results reported separately. A table's different traversal
order is not evidence of failed character recognition. The order-independent
metric ignores token position, so it cannot measure row/column relationships,
association of values with labels, or full transcription quality.

Counts of genuine corrections, introduced errors, unchanged pages and
formatting-only changes are **not measured**, rather than zero: no proposals were
generated. There are no new model failure examples to report. Reference
completeness and missing baseline inputs are the important evaluation failures.
Source passages and derivatives are deliberately absent from this report.
**Whether Qwen measurably improves OCR accuracy remains unanswered.** Do not
start vision OCR or promote correction into ingestion from this follow-up.

### Minimal evaluation support

The same standalone module now accepts **one to six** explicit selections so
unverifiable pages can be excluded without padding a three-page batch. There is
still no directory-wide model execution. The conservative prompt is unchanged;
`--prompt permissive` appends permission for unambiguous character repairs while
prohibiting guesses, table interpretation, reordering and restructuring. Both
variants use the existing local provider and settings. References are used only
for scoring and never enter model messages.

Generate a hash-bound **unverified draft** for explicitly confirmed selections:

```sh
uv run python -m uap_oracle.ocr_correction_experiment \
  --page 28929106:1:28929107 \
  --page 28929106:2:28929108 \
  --page 28930727:3:28930730 \
  --references data/reference-transcriptions \
  --draft-registry data/reference-transcriptions/registry-draft.json
```

This helper checks existing OCR/JPG provenance, hashes the reference and OCR,
and creates registry structure under ignored `data/`. It never overwrites an
existing file. It leaves `source`, `reviewer` and `note` empty and both
`image_verified` and `complete` false. It makes no independence claim. Registry
metadata contains no source passages and is separate from temporary model
artifacts. Do not create hashes manually or copy another page's attestation.

A human must verify the complete reference against its original JPG, confirm
case/viewer/object mapping, and set `source=independent_image_transcription`,
`image_verified=true`, `complete=true`, `reviewer` and `note` truthfully. Exclude
incomplete pages; do not mark them complete merely to run the command. Keep
original supplied references unchanged. Evaluation refuses unresolved bracketed
`unclear`/`illegible` annotations, incomplete attestations, mismatched identity or
stale hashes. Drafting for the two missing-input pages must wait for their actual
NARA OCR inputs and confirmed mappings.

For an eligible selection, run twice with identical page/reference arguments,
once per prompt (the following is a pattern, not a claim this page is eligible):

```sh
uv run python -m uap_oracle.ocr_correction_experiment \
  --page CASE:VIEWER_PAGE:CONFIRMED_OBJECT_ID \
  --references data/reference-transcriptions/registry-draft.json \
  --evaluate --prompt conservative
# Repeat with --prompt permissive after inspecting and deleting the first trial.
```

`--evaluate` requires complete verified references for every selected page before
contacting Ollama. Each temporary page folder saves `baseline.json` even if
inference subsequently fails. Accepted proposals include the following in
`result.json` and `review.txt`:

- Strict CER: character Levenshtein distance / reference characters, including
  whitespace. Strict WER: token Levenshtein distance / reference token count,
  using whitespace tokenization and preserving case/punctuation.
- Supplemental case-insensitive CER/WER using Unicode `casefold()` on both sides.
- Order-independent missing/extra token counts using multisets (`Counter`),
  preserving frequencies and punctuation. Error count is `max(missing, extra)`,
  pairing missing/extra tokens as substitutions once; rate is that count divided
  by reference tokens. Also calculated case-insensitively. This is not standard
  sequence WER or full transcription accuracy.
- Signed baseline-minus-proposal deltas; positive means fewer measured errors.
  Error rates can exceed 100%; do not clamp them or equate them with factual safety.
- Character edit spans and a review field for every modification: genuine OCR
  correction, introduced error, formatting-only, names, dates, numbers, negations
  and conclusions. All semantic judgments remain `human_review_required`, even
  when similarity improves. Whitespace-only candidates are mechanically marked
  but still need review. Compare each edit with the reference and JPG, recording
  ambiguous cases explicitly before counting corrections or errors.

Rejected proposals remain unverified diagnostic outputs with existing diffs and
cleanup; their metrics are not presented as accepted correction results. The
final inspection prompt, EOF/Ctrl-C cleanup, retention restrictions and lack of
any ingestion/promotion path are preserved. No dependencies, database schema,
production retrieval, or provider defaults changed.

### Verification and branch scope

PR #1 (manual ingestion) and PR #2 (initial OCR experiment) were both open and
unmerged at inspection. This follow-up branches from PR #2's fetched head
`b7fcaf7` and targets its branch, avoiding duplication of either unmerged change.
The existing PR #1 provenance and permission documentation/code were inspected
read-only; none of its ingestion code was imported or invoked.

`uv run pytest -q`: **278 passed, 4 skipped** (opt-in database tests), with the
existing Starlette/httpx warning. The experiment suite has **42 synthetic tests**,
covering six-page execution, frequency preservation, table reordering, prompt
selection, reference isolation, signed deltas, unresolved references, completeness
and identity/hash gates. Tests do not claim real-source recognition accuracy.

`uvx ruff check` on the experiment and tests and `git diff --check` passed.
A before/after SHA-256 snapshot matched all **498 existing files** across raw
inputs, OCR, references and pilot artifacts. Zero temporary trial directories
remained. `git check-ignore` confirmed source, registry and proposal paths stay
ignored. Only code, synthetic tests and documentation are included in this PR.

## Recovered-input matched-pair benchmark — 2026-11-10

This inventory supersedes the missing-input and annotation counts in the earlier
follow-up. Inspected the existing PR #3 implementation, registry helper, tests,
pilot manifests/CSV/cached source proofs, ten NARA OCR files and six references.
The branch remains stacked on PR #2; no ingestion code was changed.

**Actual result: six matched pairs, four unmatched OCR files skipped, zero
unmatched references, six pairs excluded, zero evaluated.** No local registry
existed. A hash-bound, unverified `data/reference-transcriptions/registry-draft.json`
was prepared for all six pairs. All six candidate original objects passed the
existing local JPG hash, manifest, cached Catalog URL/bytes and pilot CSV checks.
Those checks do not establish Catalog viewer order or human transcription accuracy.
No human image-verification/completeness attestation was available at execution;
none was invented. The benchmark stopped before any model call. This is a
verification blocker, not a measured failure or improvement of Qwen.

| Case | Viewer page | Candidate object | NARA CER/WER | Conservative | Permissive | Best result / exclusion |
| --- | ---: | --- | --- | --- | --- | --- |
| 28929106 | 1 (table) | 28929107 | Not scored | Not run | Not run | Unknown; human verification/mapping pending |
| 28929106 | 2 | 28929108 | Not scored | Not run | Not run | Unknown; human verification/mapping pending |
| 28930727 | 2 | 28930729 | Not scored | Not run | Not run | Unknown; human verification/mapping pending |
| 28930727 | 3 | 28930730 | Not scored | Not run | Not run | Unknown; also unresolved illegibility annotation |
| 28930727 | 5 | 28930732 | Not scored | Not run | Not run | Unknown; human verification/mapping pending |
| 28938318 | 1 (table) | 28938319 | Not scored | Not run | Not run | Unknown; human verification/mapping pending |

Skipped OCR files are 28929106 pages 3–4 and 28930727 pages 1 and 4. References
are matched by both case NAID and page number; missing references are expected.
The earlier unresolved markers in 28929106 pages 1–2 are no longer present. The
remaining annotation in 28930727 page 3 prevents complete-page scoring even if
its registry is attested. Original reference files were left unchanged.

Strict and case-insensitive CER/WER, order-independent missing/extra/error counts,
aggregate rates, correction/regression counts and both table-page results remain
**unmeasured**, not zero. Names, dates, numbers, negations, conclusions and
formatting changes cannot be assessed without eligible references and proposals.
Whether Qwen improves recognition accuracy remains unanswered.

### Registration and execution

Inventory without inference (a directory needs no registry):

```sh
uv run python -m uap_oracle.ocr_correction_experiment \
  --discover --references data/reference-transcriptions
```

The following exact command prepared the local draft. Candidate object IDs come
from the inspected provenance mappings; preparing this draft does **not** confirm
viewer order. The helper never overwrites an existing draft; use the existing
file if already prepared, or choose a fresh draft filename.

```sh
uv run python -m uap_oracle.ocr_correction_experiment \
  --page 28929106:1:28929107 --page 28929106:2:28929108 \
  --page 28930727:2:28930729 --page 28930727:3:28930730 \
  --page 28930727:5:28930732 --page 28938318:1:28938319 \
  --references data/reference-transcriptions \
  --draft-registry data/reference-transcriptions/registry-draft.json
```

A human must check each complete reference against the original JPG and confirm
the Catalog viewer page/object mapping, independently of derived PDF order.
Then edit only the registry metadata, truthfully setting
`source=independent_image_transcription`, `image_verified=true`, `complete=true`,
`viewer_mapping_confirmed=true`, and their `reviewer` name and `note`. Do not alter
the helper's hashes or attest incomplete/ambiguous references. Leave excluded
entries unverified. This edit requires actual human verification, not model review.

```sh
"${EDITOR:-nano}" data/reference-transcriptions/registry-draft.json
uv run python -m uap_oracle.ocr_correction_experiment \
  --discover --references data/reference-transcriptions/registry-draft.json
uv run python -m uap_oracle.ocr_correction_experiment \
  --benchmark --references data/reference-transcriptions/registry-draft.json
```

`--benchmark` evaluates only eligible matched pairs (one to six), runs the existing
conservative and permissive prompts, and keeps all outputs temporary under ignored
`data/experiments/ocr-correction/trial-*`. References never enter model messages.
An all-excluded benchmark exits nonzero before contacting Ollama. Partially
eligible inventories proceed and retain the exclusions in `summary.json`.
A stale hash or invalid mapping excludes that pair. Neither registry editing nor
benchmark execution approves retention/indexing or changes the NARA reuse gate.

While the final review prompt is open, inspect `summary.json` and the
`conservative/` and `permissive/` page folders. The summary contains per-page
baseline/proposal scores and signed deltas, page improvement/regression counts,
and aggregate strict/case-insensitive CER/WER and frequency-preserving
order-independent counts/rates. Aggregates sum per-page distances and reference
lengths, rather than averaging percentages or concatenating pages. Each prompt's
aggregate baseline uses the same pages as its accepted proposals; failed/rejected
outputs are counted separately, never silently scored as successful corrections.
The baseline over all eligible pages is also retained.

For the two tables, interpret order-independent recognition counts separately
from reading-order-sensitive CER/WER. Duplicate words retain their frequencies;
bag errors are summed per page so mistakes cannot cancel between cases. These
counts cannot assess table associations or complete transcription quality. Review
every edit against the reference and JPG in the existing audit before reporting
semantic corrections, introduced errors or sensitive changes; ambiguous edits
remain pending human review. Press Enter to delete trial artifacts; EOF and
Ctrl-C preserve the existing cleanup behavior. Do not commit source or model text.

Verification for this update: `uv run pytest -q` — **283 passed, 4 skipped**
(opt-in database tests), with the existing Starlette/httpx warning; **47** tests in
the experiment suite. Synthetic checks cover cross-case matching, unmatched files,
human mapping/hash gates, annotation exclusions, weighted aggregates, Unicode
case-fold denominators, both prompts, reference isolation and partial model
failures. Ruff and `git diff --check` passed. Live execution verified discovery,
six-page draft preparation and the all-excluded pre-inference gate; there was no
live inference or recognition-accuracy measurement.
A post-draft SHA-256 snapshot of **501 files** across raw inputs, OCR, references
and pilot artifacts matched after validation. No temporary trial directories
remained. `git check-ignore` confirmed the registry, source OCR and experimental
proposal paths remain excluded. Only code, synthetic tests and documentation are
included in this update.
