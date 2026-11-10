# Phase 4B: local text-only OCR correction trial

This is an evaluation tool, separate from ingestion. It reads exactly three
explicitly selected OCR pages, calls the installed local Ollama model, and makes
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
Only exactly three distinct pages/objects are accepted; no directory-wide mode
exists. Input text is limited to 16,000 UTF-8 bytes per page. Raw bytes, preambles,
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
