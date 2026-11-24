# Blue Book acquisition readiness — 2026-11-23

**Verdict: Blocked as currently implemented.** Inputs are sufficient, but the
downloader needs manifest-driven JPG/JP2 support and safe resume/publication;
batch/error accounting is missing. Extend existing tools. OCR client/storage
primitives are usable; expanded ingestion has separate blockers below.

This audit preserves commit `784fdc6` and the approved selection. No NARA calls,
external downloads, image conversion, OCR runs, database access, embeddings,
source/manifest edits or service/container changes occurred. Only this report is
changed. The existing isolated worktree/branch is used; no PR was found for the
branch during this audit, and none is created.

## Verified inventory and identity

Rechecked both [case](bluebook-sampling/bluebook-proposed-50.csv) and
[object](bluebook-sampling/bluebook-proposed-pages.csv) manifests against the
complete saved catalog, local files/metadata, pilot manifests/page map/source
proofs, and raw OCR/acquisition sidecars. No catalog download is needed.

| Coverage | Cases | Objects | Existing images | Missing images | Existing API OCR | Unacquired OCR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Existing pilots | 5 | 45 | 45 | 0 | 45 | 0 |
| Downloaded nonpilots | 37 | 232 | 232 | 0 | 0 | 232 |
| New source acquisition | 8 | 104 | 0 | 104 | 0 | 104 |
| Total | **50** | **381** | **277** | **104** | **45** | **336** |

All five pilots are present: **28929106, 28930727, 28938318, 28974949, 29000814**.
All 381 object IDs are globally unique nonempty decimals, with unique case/object
pairs and URLs. No missing/ambiguous identifiers were found. Case counts, filenames,
URLs and contiguous 1-based catalog-array ordinals match both manifests. Source formats are **296 JPG / 85 JP2**; missing images are
**19 JPG / 85 JP2**. All URLs use HTTPS on `catalog.archives.gov`; filename suffixes
match their URL paths. URLs are saved references, not newly verified endpoints.

All 277 local JPG hashes match the approved object manifest and have JPEG magic
bytes; this is not a new image-decoding or visual-quality assessment. Metadata
sidecars match the catalog where present; pilot 28929106 still uses the catalog
fallback. No inventory discrepancies or selection changes were found.

**Mapping limit:** 45 pilot images have matching cached URL/hash proofs and
case-page mappings. The other **232 existing JPGs remain ordinal candidates**.
Their bytes are not independently bound to object URLs; the 104 absent images
also have catalog ordinals only. Preserve these separately from derived PDF page
indices. API `page` is not viewer, narrative or printed-page order. Historical
pilot indexing is documented in the
[sampling report](bluebook-sampling-20261123.md); no current database status was
verified here.

## Image acquisition: required fixes

The [legacy downloader](../scripts/download_bluebook_sample.py) is unsuitable
unchanged:

- `main()` resamples and rewrites its CSV; `valid_case()` rejects existing case
  folders, singleton/long cases, marked titles and JP2 URLs. It cannot consume the
  approved 50-case/object manifest. Add a manifest-driven acquisition mode that
  bypasses sampling and never rewrites approved inputs.
- `download_image()` accepts only JPEG magic; `main()` always names files
  `page-NNN.jpg`. Extend validation/naming for `.jpg` and `.jp2`, retaining original
  bytes and the original filename in metadata. Keep existing JPG paths unchanged;
  use `page-NNN.jp2` for new JP2s, with an explicit case/object/ordinal ledger.
  Validate IDs, safe basenames, containment and no symlinks.
- Existing downloads use **60-second timeout, three attempts, 2/4-second waits,
  30 MiB + one-byte bounded reads**, and same-host HTTPS redirect checks. Keep
  bounded reads and retries; do not trust catalog `objectFileSize` placeholders.
  Validate initial/redirect URLs; reject foreign hosts, credentials and nondefault
  ports. Prefer rejecting redirects pending review. No API key on image requests.
- JPEG prefix checking does not prove a complete image. Require format signature
  plus successful decoder/dimension validation, exact source URL, SHA-256, actual
  byte length and acquisition timestamp before marking complete. Verify a JP2
  signature/decoder result rather than accepting an HTTP error page or renaming
  a JPG. Over-limit/invalid data must remain failed, not partially published.
- `main()` skips any nonempty destination, including corrupt files/symlinks;
  `temp.replace(destination)` can overwrite. Replace that rule with validated
  hash/provenance checks and atomic no-overwrite publication, reusing
  `nara_api.immutable_write` or its publication approach. Use unique temporary
  files and reconcile image/sidecar publication crashes. Resume at object
  boundaries; range resume/concurrency is unnecessary.

`bluebook_pilot.verify_page()` uses plain `urlopen`, a 90-second timeout, default
redirects and no byte cap/retries. Route future proof checks through the hardened
image transport; reuse the 45 pilot proofs offline.

**JP2 conversion:** acquisition and object-ID OCR retrieval need none. The local
PyMuPDF **1.28.2** build reports `JM_fitz_config()['jpx'] == True`; its image/PDF
interfaces are available, but no actual JP2 source was decoded or embedded here.
First try native JP2 in the existing derived-PDF bridge later. If conversion is
necessary, create a separately hashed derived asset with settings/provenance;
never replace or relabel the original JP2. No new dependency is justified yet.

## OCR acquisition and failure semantics

The [existing API client](../src/uap_oracle/nara_api.py), `endpoint()`, constructs
`extractedText/{case_naid}?objectId={original_object_id}`. All **336** unacquired
objects have sufficient valid identifiers. The [CLI](../src/uap_oracle/cli.py)
exposes `uap nara fetch --kind extracted-text --case-naid CASE --object-id OBJECT`,
with explicit `--data-root`/`UAP_DATA_ROOT`; no database/model call is needed.

`request_json()` reads environment `NARA_API_KEY` (does not load `.env`), supplies
`x-api-key`, JSON/Accept headers, rejects redirects, uses a **30-second timeout**
and at most **three attempts**. It retries network/timeouts and HTTP
429/500/502/503/504 with 1/2-second waits; auth/404/redirect failures stop
immediately. It does not honor `Retry-After`, pace a batch, or bound response
bytes. Add pacing/error checkpoints around existing calls and honor `Retry-After`
inside the existing retry path before scaling. A response-size cap and overall
job deadline are useful optional hardening; no new client is needed.

`fetch()` preserves successful JSON bytes with request/content hashes and sidecars
(IDs, route, parameters, mode, timestamp, HTTP status, hash, path; no credentials).
Atomic hard links prevent overwrite; identical responses retain first metadata,
changed bytes create versions. **Every invocation still makes a request.** Batch
control must validate both files, identity and hashes before skipping all intact
acquisitions, especially pilots. Reconcile orphaned raw files after publication
crashes; raw JSON and sidecar are not published in one transaction.

Use separate checkpoint states:

| Evidence | State/action |
| --- | --- |
| No saved response (the current 336) | Unacquired; OCR availability unknown |
| Matching requested object with null/empty/whitespace text | `missing_text`; retain raw response; no usable OCR in this response |
| Requested object absent, including an empty `digitalObjects` list | Current parser returns `identity_mismatch`; quarantine, do not guess unavailable |
| Unknown envelope/types | `unsupported_schema`; retain acquired JSON and review adapter contract |
| HTTP 404/403/429, timeout, malformed JSON or wrapped unsuccessful `statusCode` | Fetch fails without an acquired raw artifact; record a redacted failure separately; not proof OCR is unavailable |
| Explicit NARA no-OCR signal in a verified schema | Record confirmed-unavailable with evidence; this contract remains unverified |

`extract()` validates acquisition hashes/exact IDs and optional metadata joins,
retains verbatim `nara_extracted_ocr` and **`unverified`** status. Its legacy
`original_jpg_*` fields need accurate format-neutral provenance for JP2 while
retaining pilot compatibility. `nara extract` exits 1 for missing/unsupported/
mismatched text; `score` requires successful extraction. Record these outcomes
separately from transient fetch failures. Heuristic scores never verify OCR.

## Ingestion compatibility: separate gate

[bluebook_index.py](../src/uap_oracle/bluebook_index.py) already validates raw,
normalized/text/JPG hashes, proofs and exact case/object identities; supplies
`PreparedPdfInput` to existing chunking/ingestion; and preserves unverified text.
It serves one derived PDF document per object, PDF page **1**, while preserving
`case_page_number`. Names `CASE/OBJECT.derived.pdf` plus collection identity
support repeat skips/vector repair and changed-text replacement. Keep existing token-safe chunking and
384-dimensional BGE model/version; no schema change is indicated. Idempotency is
code/historical evidence here, not a newly executed database test.

Required before expansion:

- `bluebook_pilot.inventory()` assumes `.jpg` paths and `original_nara_jpg` labels;
  `run()` requires five cases and automatically runs Tesseract. Separate/extend
  its inventory/manifest/PDF functions for source formats without invoking OCR.
  Preserve pilot manifests; write new expansion artifacts elsewhere.
- `bluebook_index.prepare()` requires complete case page sets and **45 pages /
  five cases**; it creates derived outputs before its final count guard. Add
  manifest-driven preflight before writing outputs, accurate JP2 provenance, and
  configurable expected counts. Unavailable OCR must be explicitly accounted for:
  hold that case, or add an explicit reviewed partial-case policy. Never fabricate
  empty text to satisfy counts or silently omit objects.
- Retain `nara-597821-ocr-pilot` collection and case/object document identities for
  compatibility with `db.BLUEBOOK_COLLECTION`/current library routing; no collection
  migration or retrieval change is required for adding only new objects. Exclude
  all pilot objects from the new ingestion input and preserve existing collection
  metadata. A renamed/canonical collection would be separate scope.
- Import uses `db.connect()` / **`DATABASE_URL`**, not read-side
  `BLUEBOOK_DATABASE_URL`. A later operator must explicitly target the existing
  Blue Book database and verify it before writes; default settings point to FAA.
  Asset/source paths and absolute recorded acquisition references must resolve.

## Minimal execution plan after fixes and authorization

1. Freeze selection/input hashes; dry-run a manifest-derived queue with no
   requests. Add a ledger keyed by `(case_naid, object_id, operation)` with pending,
   validated, missing-text, schema/identity conflict and retryable/permanent failure
   states; store artifact/proof hashes and sanitized errors. No secrets. Validate
   on restart, checkpoint each object and each case, and skip intact pilots.
2. Fetch exact metadata for **45 nonpilots**, reusing five cached pilot responses.
   Compare object sets/order, filenames, formats and URLs with the fixed sample;
   stop a case on conflicts. Save API-vs-earlier catalog URL differences separately
   (already observed in pilot metadata), not as automatic source replacements.
3. Acquire **104 missing images** and prove the **232 existing candidate JPGs**
   against exact catalog URLs. The latter may require **232 additional image GETs
   reading full bytes to hash**, without saving duplicate images. The original
   104-file estimate excludes this verification traffic. Reuse 45 cached proofs.
4. Fetch **336 object-level OCR responses** through the existing client; extract
   against the exact case metadata, preserve statuses, score successful text and
   retain failures. No automatic fallback OCR or ingestion. A case may finish
   acquisition with missing-text evidence yet remain ineligible for ingestion.
5. Use one worker, at most one request start per second across operations/retries,
   and at most three attempts per operation. This is a conservative proposal,
   **not a verified NARA quota**. Honor server `Retry-After`; pause the batch on
   authentication failures, persistent 429/5xx, size limits or identity conflicts.
   Start with the batch below and review before queuing remaining cases.

Budget: **45 metadata + 104 new images + 336 OCR = 485 logical requests**;
including 232 proof GETs, **717**. Under a uniform three-attempt cap that is at
most **2,151 HTTP attempts** (current API core alone: 381 × 3 = 1,143).
Transfer size/runtime and remote success are unknown. Do not automatically retry
unavailable/conflicting outcomes. New OCR, community transcriptions, concurrency
and range resume are optional later work.

## First batch: ten cases, staged

Reuse the five pilots above as **offline controls only**, then these five cases:

| Additional case | Objects | Existing images | New images | Reason |
| --- | ---: | ---: | ---: | --- |
| 28938894 | 1 | 0 | 1 JPG | Singleton; multi-place title |
| 302537019 | 2 | 0 | 2 JP2 | Small JP2 canary; `[Blank]` month |
| 302531385 | 18 | 0 | 18 JP2 | Longer file after JP2 canary passes |
| 28941920 | 4 | 4 JPG | 0 | International title; downloaded/unproven mapping |
| 28989289 | 14 | 14 JPG | 0 | Longer existing case; downloaded/unproven mapping |

Ten cases total **84 objects**, 63 existing images, **21 new images**,
**39 unacquired OCR responses**, and five new metadata responses. Include 18
proof GETs: **83 logical requests**, at most 249 attempts with the proposed cap.
Start the new singleton/short JP2 cases before the 18-page JP2; independently
verify the two existing cases. Review decoder results, missing-text/error states,
source hashes and mappings before any subsequent acquisition batch.

Proceed to a separately authorized ingestion rehearsal only after required fixes
pass offline tests, target database/collection is verified, each admitted object
has a validated original/hash/source proof and unambiguous page mapping, derived
PDF handling is proven for an actual JP2, exact normalized unverified OCR is
traceable to immutable acquisitions, unavailable objects have an explicit policy,
and repeat/changed-input/citation tests pass. No ingestion is authorized by this
report.

## Offline checks and remaining live questions

**Checks passed:** independent catalog/manifest/identity/count audit; all selected
local JPG hashes and pilot output/proof/page-map hashes; raw OCR acquisition hash,
request identity and nonempty text checks. Reproducing the existing selector into
a temporary directory matched all three approved artifacts byte-for-byte. The
61 existing `tests/test_nara_api.py` tests passed with socket connections disabled
and `UAP_TEST_DB=0`; fixtures/mock requests wrote only temporary files. In-memory
probes confirmed `missing_text` for null/empty OCR and `IdentityMismatch` for empty/
wrong-object arrays. No actual image decoder/conversion or OCR was run. A final
hash/mtime comparison of 494 protected local evidence files checks preservation.

Reproduce the main checks from this worktree (Python dependencies already exist):

```bash
PYTHONPATH=src UAP_TEST_DB=0 /home/fausto/apps/uap-oracle/.venv/bin/python - <<'PY'
import socket, pytest
socket.socket.connect = lambda *a, **k: (_ for _ in ()).throw(AssertionError('network disabled'))
socket.socket.connect_ex = socket.socket.connect
raise SystemExit(pytest.main(['-q', '-p', 'no:cacheprovider', 'tests/test_nara_api.py']))
PY
# Existing selector: use a fresh temporary output; never replace approved artifacts.
audit_dir=$(mktemp -d)
python3 scripts/plan_bluebook_sample.py \
  --data-root /home/fausto/apps/uap-oracle/data \
  --atlas /home/fausto/apps/uap-oracle/scripts/encounter-atlas-bluebook.csv \
  --original-catalog /home/fausto/apps/uap-oracle/scripts/catalog-export-597821.json \
  --output "$audit_dir"
diff -r docs/bluebook-sampling "$audit_dir"
```

Unresolved until a later bounded live pass: exact metadata/object/URL drift for
45 cases; availability/redirects/actual sizes of 104 image URLs; source-byte
agreement for 232 existing JPGs; actual JP2 decode/PDF fidelity; OCR availability
and schema for 336 objects (especially JP2-associated ones); no-OCR/404/pagination
semantics; current rate limits and `Retry-After` behavior. A metadata-only pass for
the five nonpilot first-batch cases is the smallest proposed live starting point.
