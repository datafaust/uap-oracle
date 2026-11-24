# Blue Book acquisition compatibility and resumption — 2026-11-23

**Follow-up:** the [nine-case OCR assessment](bluebook-nine-case-ocr-assessment.md)
records the later authorized OCR-only acquisition. The original full-acquisition
readiness/dry-run findings below remain historical.

## OCR-only execution

Use `--ocr-only` with an explicit approved case selection when authorization
covers object OCR but excludes metadata/images:

```bash
PYTHONPATH=src /home/fausto/apps/uap-oracle/.venv/bin/python \
  -m uap_oracle.bluebook_acquire \
  --data-root /home/fausto/apps/uap-oracle/data --cases 28938894 --ocr-only
# Append --execute only for authorized live acquisition; otherwise this is read-only.
```

This scope queues only object OCR, reuses validated response/receipt pairs,
and never acquires metadata, images or image proofs. Cached API metadata is
validated/enriched if present; absent metadata is not fabricated or fetched.
Without it, the existing extractor still validates response/request case/object
identity, but leaves filenames, URLs and titles unenriched. A separate
`request_scope: ocr_only` ledger identity preserves full-acquisition checkpoints;
shared per-operation failures still require review. Existing pacing, bounded
retries, byte limits, immutable raw publication and locks apply unchanged.
`--verify-existing` conflicts with `--ocr-only` and is rejected.

OCR-only case completion describes **OCR operations only**, not image/metadata
or ingestion readiness. Image/metadata counts of zero in that scoped dry run
mean those operations are outside the queue, not that the sources exist.
Use an ordinary offline plan to inspect full acquisition completeness. A saved
null-text response remains `unavailable / missing_text` and is skipped on resume.

## Original full-acquisition readiness record (before live acquisition)

Acquisition code is ready for an **explicitly authorized** first batch. No live
NARA acquisition or ingestion was performed. This completes the acquisition
fixes identified in the [readiness audit](bluebook-acquisition-readiness-20261123.md),
not the separate JP2/PDF/ingestion work described there.

Work remains in `/tmp/uap-oracle-bluebook-50` on
`feat/bluebook-50-case-sampling`; commits `784fdc6` and `0fbcc28` are ancestors.
The approved case/object manifests and original sampling CSV remain byte-identical.
No database, embedding, retrieval, Qwen, evidence-selection, persistent-service,
Docker or Ollama changes were made. No dependency was added.

## Entry point and storage

Use `python -m uap_oracle.bluebook_acquire`. It requires either `--first-batch`
or an explicit `--cases NAID ...` subset of the approved manifest. The default is
read-only planning; only `--execute` enables acquisition. `--cases` is ordered by
the approved case CSV, independent of argument order. `--first-batch` fixes the
recommended canary-first order below. All objects in each chosen case are included.
No resampling occurs; both manifests are checked against the saved full catalog.

From the isolated worktree, use its source with the existing local environment:

```bash
cd /tmp/uap-oracle-bluebook-50
export PYTHONPATH="$PWD/src"
UAP_PYTHON=/home/fausto/apps/uap-oracle/.venv/bin/python
UAP_DATA=/home/fausto/apps/uap-oracle/data

# Safe now: reads files only; no directory/checkpoint writes, credentials or network.
"$UAP_PYTHON" -m uap_oracle.bluebook_acquire \
  --data-root "$UAP_DATA" --first-batch --verify-existing
```

New originals go to
`data/acquisition/bluebook-50/images/<CASE>/<OBJECT>.jpg` or `.jp2`, with adjacent
`.acquisition.json` receipts. Receipts retain the original filename, format via
suffix, exact approved URL, object/case IDs, **candidate catalog ordinal**, hash,
actual byte length, dimensions, UTC acquisition time and verification method.
An ordinal is never promoted to a Catalog viewer, printed or PDF page index.
No image conversion occurs. Original filenames remain in metadata; object IDs in
local paths avoid ordinal ambiguity and collisions with pilot files.

Existing source images stay at their current paths. Additional verification
receipts are saved in the new acquisition tree, never in pilot manifests/proofs.
Raw OCR and exact case-metadata responses use the existing
`nara_api.fetch()` storage, `data/raw/nara/api/{records,extracted-text}/`, with
normal acquisition sidecars and request/content identities. No second API client
or alternate endpoint contract was added. Normalized OCR may later be inspected
with the existing `uap nara extract` command; batch acquisition does not reprocess
or overwrite pilot OCR or normalized artifacts.

Per-object operations are keyed by case/object/operation in
`data/acquisition/bluebook-50/batches/<input-and-selection-hash>.json`, with
per-case summaries. Input CSV/catalog hashes pin each queue. Keep the same data
root/output for subsequent subsets so receipts and API caches can be reused.
The optional `--output` must stay under `data-root/acquisition`.

## Integrity and verification policy

- JPG: JPEG signature, terminal marker, sane dimensions and successful full decode.
- JP2: JP2 signature, complete required boxes/codestream, sane dimensions and
  successful native PyMuPDF decode. Synthetic JP2 decoding works with the existing
  installed build; no real new NARA JP2 has been acquired in this task.
- Images are bounded to **30 MiB**, 100 million pixels, 60-second transport timeout
  and three attempts. Initial URLs require exact HTTPS `catalog.archives.gov`,
  safe JPG/JP2 paths, no credentials, explicit ports, query strings or fragments.
  Redirects are rejected, including same-host redirects. API keys never accompany
  image requests. Invalid/oversized data is not published.
- New complete files use unique temporary files and atomic no-overwrite hard-link
  publication through `nara_api.immutable_write`. Symlinks are rejected. A competing
  or corrupt existing file blocks acquisition rather than being overwritten.
- Receipts precede raw publication. A process interruption leaving a receipt but
  no file is pending; a restart can reacquire the missing bytes while retaining
  the first receipt. Complete raw/receipt pairs are revalidated and reused even
  if the ledger update was interrupted. An old raw artifact without a receipt is
  blocked for provenance review; timestamps/status cannot safely be reconstructed.
  Do not delete or invent a receipt to force adoption.
- A batch lock prevents concurrent workers using the same output. This is serial
  object-boundary resumption, not byte-range resume. Completed files are preserved;
  interrupted unpublished bytes may need another bounded request.

**Existing evidence does not justify eliminating the 232 proof GETs.** The frozen
catalog, matching sidecars and manifest hashes establish the claimed object order
and current byte integrity, but the legacy downloader did not record a URL-to-hash
binding. A valid JPEG cannot supply it. Reuse the **45 actual cached pilot proofs**
offline; keep the other 232 images `pending / source_verification` until an exact
URL/hash match is obtained. Metadata/OCR alone does not prove image correspondence.

By default, existing unproven images cause **no verification traffic** and remain
pending. `--verify-existing` explicitly allows bounded GET-and-hash comparisons;
matching remote bytes produce a new receipt without saving duplicate images.
A mismatch pauses the batch and leaves original bytes untouched. Existing valid
acquisition receipts avoid repeat proof requests on later runs.

## OCR, metadata and request policy

- Validate cached raw JSON **and** its receipt: exact endpoint/parameters,
  case/object IDs, live HTTP-200 provenance, artifact path and SHA-256. Skip intact
  responses, including the 45 pilots. Ambiguous versions, corrupt pairs and orphan
  raw files require review; no blind refetch is used to hide those conflicts.
- Fetch missing case metadata before that case's images/OCR. Check object IDs,
  order and filenames against the approved manifest. Preserve API/catalog URL
  differences in the ledger, continuing to use the approved catalog URL; never
  silently replace it. Identity/schema conflicts pause work.
- Fetch object-level OCR through existing `extractedText/{case}?objectId=...`.
  Preserve raw bytes, sidecars and verbatim text. New text remains **unverified**.
  JP2-enriched extraction uses format-neutral `original_image_*` fields; existing
  JPG extraction fields and saved pilot files stay unchanged.
- `completed` means successful acquisition/validation, not text accuracy.
  `unavailable / missing_text` means this identity-matched saved response has
  null/empty/whitespace/absent text; it is not a permanent NARA-wide absence claim.
  An absent requested object or unknown schema is `failed`, with raw evidence
  preserved. No response yet is `pending`; an HTTP 404/auth/timeout is `failed`,
  never proof OCR is unavailable. No inference or automatic OCR correction is
  part of the acquisition workflow.
- One request start per second across image/API operations and retries. API
  responses are capped at **16 MiB**, 30 seconds and three attempts. Numeric/date
  `Retry-After` is honored; holds above 120 seconds pause rather than retry early.
  This pacing is a conservative local policy, not a verified NARA quota.
- Failures pause and checkpoint the batch with redacted type/status metadata;
  other operations remain pending. Failure markers are shared across subset queues,
  so choosing another subset cannot bypass the review gate. Ordinary restart skips completed/unavailable
  responses and retains failures. After reviewing a failed request without saved
  response evidence, explicitly use `--retry-failed`. Cached schema/identity
  conflicts are not refetched by that flag. Read the preserved raw response and
  reconcile the contract/identity instead.

## First ten cases — actual offline dry run

[Machine-readable result](bluebook-sampling/first-batch-dry-run-20261123.json).
All OCR counts below mean responses still to acquire, not confirmed availability.

| Case NAID | Objects | Images present | Images to acquire | OCR to acquire | Additional image proof GETs |
| --- | ---: | ---: | ---: | ---: | ---: |
| 28929106 | 5 | 5 | 0 | 0 | 0 |
| 28930727 | 14 | 14 | 0 | 0 | 0 |
| 28938318 | 2 | 2 | 0 | 0 | 0 |
| 28974949 | 14 | 14 | 0 | 0 | 0 |
| 29000814 | 10 | 10 | 0 | 0 | 0 |
| 28938894 | 1 | 0 | 1 JPG | 1 | 0 |
| 302537019 | 2 | 0 | 2 JP2 | 2 | 0 |
| 302531385 | 18 | 0 | 18 JP2 | 18 | 0 |
| 28941920 | 4 | 4 | 0 | 4 | 4 |
| 28989289 | 14 | 14 | 0 | 14 | 14 |
| **Total** | **84** | **63** | **21** | **39** | **18** |

Five new metadata responses are needed. Without source verification: **65 logical
requests**, up to 195 HTTP attempts. With the 18 proof GETs: **83 requests**, up to
**249 attempts**. Failures stop early; remote availability, transfer size and
runtime remain unknown. Initially there are 95 completed and 83 pending
operations, zero failed/unavailable operations, and **zero live requests made**.

All 50 selected cases were also planned offline: **381 objects**, 277 present
images, 104 missing images (19 JPG / 85 JP2), 336 missing OCR responses, 45 missing
metadata responses and 232 pending image proofs. That is 485 acquisition requests,
or 717 including proofs, at most 2,151 attempts. This is an inventory/request
budget, not authorization to run all 50.

## Future commands — NOT executed in this task

After explicit live-batch authorization, set `NARA_API_KEY` in the shell without
printing it. The client does not automatically load `.env`:

```bash
read -r -s -p 'NARA API key: ' NARA_API_KEY
export NARA_API_KEY

# Stage 1: existing five pilots as controls; no requests if evidence is intact.
"$UAP_PYTHON" -m uap_oracle.bluebook_acquire --data-root "$UAP_DATA" \
  --cases 28929106 28930727 28938318 28974949 29000814 --execute

# Stage 2: new singleton and small JP2 canary. Review results before proceeding.
"$UAP_PYTHON" -m uap_oracle.bluebook_acquire --data-root "$UAP_DATA" \
  --cases 28938894 302537019 --execute

# Stage 3: longer JP2, after the canary's decoder/acquisition review.
"$UAP_PYTHON" -m uap_oracle.bluebook_acquire --data-root "$UAP_DATA" \
  --cases 302531385 --execute

# Stage 4: existing candidate images need explicit URL/hash proof; acquire missing OCR.
"$UAP_PYTHON" -m uap_oracle.bluebook_acquire --data-root "$UAP_DATA" \
  --cases 28941920 28989289 --verify-existing --execute

# Reconcile/finish the ten-case queue; prior complete pairs are reused.
"$UAP_PYTHON" -m uap_oracle.bluebook_acquire --data-root "$UAP_DATA" \
  --first-batch --verify-existing --execute
```

The same execution command resumes after interruption. For a checkpointed request
failure, review the status/cause, wait out any server hold, then append
`--retry-failed`. Never use that option as automatic unattended retry of a conflict.
These commands acquire files only; no database target or ingestion command is
included. Do not run the original resampling script's `main()` for this selection.
Its downloader entry now delegates to the same hardened image transport, while
its historical sampling eligibility/seed behavior is retained.

## Offline verification and limits

Executed using the existing interpreter with `PYTHONPATH=src`:

- Focused: `python -m pytest -q tests/test_bluebook_acquire.py tests/test_nara_api.py`:
  **94 passed**. Transport is mocked and new tests prohibit socket connections.
- Application regression: `python -m pytest -q tests --ignore=tests/test_ocr_engine.py`,
  with socket connections prohibited and Hugging Face offline: **426 passed,
  six database tests skipped**. No database integration verification is claimed.
- Undefined/unused-variable checks passed on all five changed/new Python files.
- Before/after SHA-256 comparison: **586 existing source/pilot/API evidence files
  unchanged**; no acquisition directory was created by dry runs. Case manifest
  SHA-256 remains `091c847c875227ed94ebb2ed7654a3475076de082b73183ae7b23ca66dc50b75`;
  object manifest remains `5aee391cb04af8da985ef8338bc5b7c23f14d4394ef6188fe0b7bad4350a7515`.
- Covered JPG/JP2 signatures/decoding/truncation, byte limits, unsafe URLs/symlinks,
  retries/redirects/pacing, interrupted publication/checkpoints, duplicate
  prevention, partial completion, failure retry gating, wrong mappings, missing
  OCR versus HTTP/schema failures, immutable originals and deterministic subsets.

An initial broad repository test collection encountered an existing duplicate
`test_evaluate` module under benchmark diagnostics; the supported application
suite above was run directly. An earlier application regression run accidentally
included the existing **synthetic** Tesseract fixture (423 passed, six skipped at
that stage); that was outside the requested no-inference scope. No source-image
OCR was performed, and the final run excluded that fixture. No Tesseract behavior
or persistent service was changed.

Remaining gates are explicit live authorization, credentials/remote access and
review of real JP2 canary results. Existing unproven images still require the
stated proof GETs. API changes, unavailable text or byte mismatches may pause a
live batch. Actual JP2-derived PDF assembly, unavailable-text ingestion policy,
expanded Blue Book indexing and database targeting remain separate work; no
claim of new ingestion readiness is made here.
