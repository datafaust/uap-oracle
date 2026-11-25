# Blue Book missing source image recovery — 2026-11-24

Recovered all **72 missing original JP2 images and three case metadata responses**
using the existing unrestricted `bluebook_acquire` orchestrator on `main`.
No downloader or pipeline behavior changed. No OCR requests or inference ran.

| Case NAID | Case | Object IDs inclusive | Original images |
| --- | --- | --- | ---: |
| 302531385 | Deford, Michigan, January 1964 | 302531386–302531403 | 18 JP2 |
| 302546614 | Liberty Center, Ohio, January 1966 | 302546615–302546632 | 18 JP2 |
| 302573581 | Cincinnati, Ohio, January 1968 | 302573582–302573617 | 36 JP2 |

## Scope and acquisition

Read `overview.md`, `AGENTS.md`, `PLANS.md`, the approved 50-case/381-object
manifests, acquisition code/checkpoints, frozen experimental inventory and saved
recovery runs. Reconciled the exact object set with the investigation at
`/home/fausto/Documents/bluebook-missing-images-investigation-20261124/findings.md`
and its 72-row `missing-images.csv`. These were never-queued images, rather than
recorded failed transfers. All 72 request-bound OCR responses remain null.

The initial full-scope plan required 72 images + three metadata responses + zero
OCR responses = **75 logical requests, maximum 225 HTTP attempts**. Execution used
`bluebook_acquire.execute()` with those same manifests, selected cases and existing
`data/acquisition/bluebook-50` output root, with neither restricted scope flag.
A local audit wrapper restricted HTTP URLs to precisely those 75 dependencies,
counted/logged every HTTP attempt, enforced the three-attempt bound and checked
request-start pacing. It used the existing credential without recording it.

**Actual: 75 HTTP attempts, 75 HTTP 200 responses, zero retries, zero OCR GETs.**
Minimum observed request-start interval: **1.000037846 seconds**. No failures or
identity discrepancies occurred. New files retain their original JP2 bytes,
object-ID filenames, SHA-256 hashes, dimensions and URL-bound acquisition receipts.
The 72 original images total **72,284,818 bytes**. All three metadata responses
match the approved catalog URLs without deltas. Raw metadata and its request-bound receipts remain under `data/raw/nara/api/records`.
Raw artifacts, audit helpers, logs and previews remain Git-ignored.

Every acquired image passed JP2 box/signature/codestream-completeness checks and
full native decoding, dimension validation, hash and receipt-identity checks.
Case metadata passed approved object order/filename/identity validation. The
first page of each recovered case was visually inspected: case names/dates match
the expected records. This is source/integrity review, not OCR accuracy review.

## Separate overlay and readiness

The original `docs/bluebook-sampling/bluebook-50-progress.csv` remains frozen; it
is the inventory pinned by the original experiment and recovery run. Historical
reports retain their original scope and counts. The new file-only script
`scripts/bluebook_image_recovery_overlay.py` creates and independently rechecks:

- `overlay.json`: all **87 null-OCR identities**, with acquisition fields updated
  only for the recovered 72; binds original inventory/manifests/catalog, prior run
  hashes, image proofs, null responses and API receipts.
- `source-readiness.csv`: current source readiness for **all 381 approved pages**,
  separate from historical database/quality/reviewer state.
- `binding.json`: overlay/readiness hashes, frozen-input bindings and counts.

These artifacts live in ignored
`data/acquisition/bluebook-50/audits/image-recovery-overlay-20261124/`.
Reviewable copies of the [381-page readiness CSV](bluebook-sampling/bluebook-source-readiness-20261124.csv)
and [hash binding](bluebook-sampling/bluebook-image-recovery-binding-20261124.json)
are committed alongside the sampling manifests. The full overlay contains source paths/hashes rather than
new transcriptions. The validator blocks all network connections and checks
original bytes and saved outputs anew; `--check` must reproduce exact artifacts.

**72 pages are newly eligible for separately authorized Qwen Vision OCR**, exactly
the three inclusive object ranges above. The other null pages retain their ten
original and five subsequent saved outputs and review holds. The unproved JPG
control `28989299` stays a previously saved, unverified-source review hold;
no extra verification GET was made. Across all 381 approved objects, source
images are now locally available: 380 verified and one available/unverified.
All 50 cases have acquired metadata. This does not change any text-quality or
ingestion hold, and does not establish the truth of reported observations.

The legacy recovery runner still uses its frozen inventory directly. **Do not
resume that historical output directory or substitute the readiness CSV for its
inventory.** A future authorized inference run must explicitly consume the
validated overlay, preserve the frozen inventory binding and record both inventory
and overlay SHA-256 hashes in a fresh run configuration. No inference configuration
or historical run hashes were edited here.

## Reproduction and verification

Run from the repository root with the existing environment:

```bash
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/src"
# Run twice: both plans must schedule zero requests.
.venv/bin/python -B -m uap_oracle.bluebook_acquire \
  --data-root "$PWD/data" --cases 302531385 302546614 302573581

# Rebuild only into a fresh audit directory, or validate the published artifacts:
.venv/bin/python -B scripts/bluebook_image_recovery_overlay.py \
  --output data/acquisition/bluebook-50/audits/image-recovery-overlay-20261124 --check

.venv/bin/python -B -m pytest -q tests/test_bluebook_acquire.py \
  tests/test_qwen_vision_experiment.py tests/test_qwen_vision_recovery.py \
  tests/test_bluebook_recovery_overlay.py
```

Final unrestricted operation states: **75 completed, 72 unavailable OCR**. Two
independent dry runs scheduled zero requests. An actual `execute()` resumption
with network and both request functions replaced by failing stubs also scheduled
zero requests. Scoped completion is not used as the source-completeness gate.

Focused suite: **61 passed**. The added regression covers cached null OCR followed
by ordinary acquisition of a missing JP2 and repeat execution without requests;
overlay tests reject mismatched case/object/filename/URL/page identities and missing
provenance while preserving frozen OCR and ingestion fields.

Preservation hashes and mtimes cover **5,150 existing files**, including raw OCR
and receipts, original images, derived artifacts, experimental outputs/review
files, prior acquisition evidence and frozen sampling documentation: **zero
unexpected changes**. Acquisition lock/current batch checkpoint are operational
state; existing unrelated checkpoints remain protected. No database connections,
ingestion, embeddings, scoring, OCR correction, model/service changes, restarts
or deployment were performed.

Local detailed evidence is under
`data/acquisition/bluebook-50/audits/image-recovery-20261124/`:
`before-plan.json`, `protected-before.json`, `requests.jsonl`, `execution.json`,
`preservation.json`, `resumption.json`, `contact.png`, and the acquisition/resumption
helpers. Source evidence remains local; this commit does not redistribute scans.
