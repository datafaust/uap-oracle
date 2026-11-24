# Nine-case Blue Book provenance audit

Diagnostic audit on **2026-11-24**, from `19a7991` on
`feat/bluebook-50-case-sampling` in `/tmp/uap-oracle-bluebook-50`.
No NARA requests/downloads, OCR inference/correction/rescoring, database access,
ingestion, embeddings, reindexing or service/container changes were performed.
Only this documentation is changed; original evidence and approved manifests
remain unchanged. Git push is the only requested remote publication.

## Finding and scope

The **18 newly text-bearing pages are blocked by image provenance on every
page**: one image is absent; 17 existing images decode and match their approved
hashes but lack an exact catalog-URL-to-bytes proof. None can become fully ready
entirely offline. Their OCR request/response provenance is already valid.

**Case metadata content is not missing.** All three cases exist in the saved
repaired bulk catalog, with titles and complete ordered digital-object IDs,
filenames and source URLs. Two also have matching local `metadata.json` files.
What is missing is **three exact record-search API responses**, which the current
normalization/indexing path expects. Reusing the catalog safely would avoid those
three requests, but requires explicit catalog-backed normalization support;
passing the existing catalog directly to `--records` does not work.

There are also offline implementation gates: no new hash-bound ingestion
manifests/index, acquisition receipts use a different schema from pilot proofs,
the indexer insists on exactly 45 pages/five cases, and case 28989289 has one
null-text object requiring explicit partial-case handling. Fixing only the final
count guard would not admit these pages safely.

The [OCR assessment](bluebook-nine-case-ocr-assessment.md) is correct that zero new
pages pass current ingestion preconditions. Its phrase “lack API metadata
enrichment and verified image mappings” does **not** mean the underlying case
metadata and candidate object mappings must all be downloaded again. The
[acquisition report](bluebook-acquisition-20261123.md) correctly distinguishes
candidate ordinals from source-proven image mappings.

## Local evidence inspected

Data root throughout: `/home/fausto/apps/uap-oracle/data` (not this worktree's
relative `data/`). Evidence paths below are relative to that root.

- `raw/nara/597821/catalog-export-597821-repaired.json`: catalog hash
  `d9f482c5b8570cc61fe73bfdf764be2722960d0532962d60a28e22d80d84205a`.
  The saved repaired catalog is a separate, historically documented repair of
  the bulk export; this audit does not certify the original download/repair
  history anew or label it a record-search response.
- `raw/nara/597821/samples/{28941920,28989289}/metadata.json`: parsed records
  exactly equal their catalog records. SHA-256 respectively
  `072d956e3157c2a531cd9b11feb919f0f4a6f712d766122268e201c80462d0ef` and
  `f23462d1ec75a1ac12e9a55dda388f3ae6681c53cfa63e9875193a3baf507aff`.
  No sample folder/sidecar exists for 28938894; its catalog record still exists.
- Approved [case CSV](bluebook-sampling/bluebook-proposed-50.csv), hash
  `091c847c875227ed94ebb2ed7654a3475076de082b73183ae7b23ca66dc50b75`, and
  [object CSV](bluebook-sampling/bluebook-proposed-pages.csv), hash
  `5aee391cb04af8da985ef8338bc5b7c23f14d4394ef6188fe0b7bad4350a7515`.
  All IDs, filenames, URLs, counts and candidate ordinals match the catalog.
- Raw OCR/receipts under `raw/nara/api/extracted-text/`, metadata cache under
  `raw/nara/api/records/`, immutable normalized records and saved quality results
  under `derived/nara-api/`. No cached record-search response for any of the
  three cases exists; existing responses for other cases cannot substitute.
- `acquisition/bluebook-50/audits/ocr37-20261124T002657Z/`:
  `new-extractions.json`, `combined-assessment.json`, `post-full-plan.json`,
  `post-ocr-plan.json`, execution/resume results and preservation records;
  scoped OCR ledgers and existing full-acquisition checkpoints.
- `derived/bluebook-pilot/` inventory, manifests and source-verification cache;
  historical baseline manifests; acquisition image/receipt paths. A search of
  JSON evidence under `raw/nara`, `derived` and `acquisition` (files up to 2 MB,
  covering individual proofs/manifests) found no additional proof containers
  for these objects. Expected-cache checks likewise found no usable proofs.
- [API adapter](../src/uap_oracle/nara_api.py),
  [acquisition tool](../src/uap_oracle/bluebook_acquire.py),
  [index adapter](../src/uap_oracle/bluebook_index.py),
  [pilot builder](../src/uap_oracle/bluebook_pilot.py), relevant tests and prior
  acquisition/readiness reports. No original-image visual or OCR accuracy review
  was repeated; this audit concerns identity, bytes and provenance.

## Page-level blocker inventory

All rows have saved HTTP-200, identity-bound **nonempty OCR**, normalized status
`ok`, text source `nara_extracted_ocr`, and text verification **`unverified`**.
“OCR score” is the existing heuristic classification, not a numeric accuracy
score. Labels and counts were read, never recomputed. Total preserved text:
**29,727 characters; 12 likely_usable, six needs_review**.

Metadata codes: **C** = catalog record exists, no sample sidecar or API response;
**S** = catalog + identical sample sidecar exist, API response absent.
Image **H** = present, full decode/dimensions and approved SHA-256 pass;
**M** = absent. Provenance **U** = no URL/hash proof; **A** = no image/proof.
Every row also has **E** (unenriched normalized OCR: null title/filename/URL,
one raw source instead of the expected two) and **X** (no expansion
manifest/index, receipt compatibility and fixed pilot restriction).
**P** means explicit partial-case policy needed for case 28989289.

Actions: **D** = acquire missing image with existing bounded acquisition tool;
**V** = verify existing image by exact approved URL GET/hash comparison;
**L** = offline enrichment and source-bound expansion mapping/index, plus the
minimal validation changes described below. **L** uses local catalog evidence
with explicit new adapter support, or a fetched API metadata response instead.
Network column covers the page's image requirement; API requests are shared
per case and budgeted separately below.

| Case NAID | Object ID | Candidate ordinal | OCR score | Metadata | Image | Provenance | Ingestion blocker | Required action | Network necessary? |
| --- | --- | ---: | --- | --- | --- | --- | --- | --- | --- |
| 28938894 | 28938895 | 1 | likely_usable | C | M | A | Missing image + E + X | D + L | Yes: 1 image GET |
| 28941920 | 28941921 | 1 | likely_usable | S | H | U | Missing proof + E + X | V + L | Yes: 1 proof GET |
| 28941920 | 28941922 | 2 | likely_usable | S | H | U | Missing proof + E + X | V + L | Yes: 1 proof GET |
| 28941920 | 28941923 | 3 | likely_usable | S | H | U | Missing proof + E + X | V + L | Yes: 1 proof GET |
| 28941920 | 28941924 | 4 | likely_usable | S | H | U | Missing proof + E + X | V + L | Yes: 1 proof GET |
| 28989289 | 28989290 | 1 | likely_usable | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989291 | 2 | likely_usable | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989292 | 3 | likely_usable | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989293 | 4 | likely_usable | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989294 | 5 | needs_review | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989295 | 6 | needs_review | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989296 | 7 | needs_review | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989297 | 8 | needs_review | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989298 | 9 | needs_review | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989300 | 11 | needs_review | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989301 | 12 | likely_usable | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989302 | 13 | likely_usable | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |
| 28989289 | 28989303 | 14 | likely_usable | S | H | U | Missing proof + E + X + P | V + L + explicit hold | Yes: 1 proof GET |

For S rows, originals are `raw/nara/597821/samples/CASE/page-NNN.jpg` where
NNN is the candidate ordinal. The missing singleton's planned destination is
`acquisition/bluebook-50/images/28938894/28938895.jpg`. Existing proof receipts
would be `acquisition/bluebook-50/images/CASE/OBJECT.acquisition.json`; no such
valid receipt is present for these 18.

The six review flags are `broken_words` for 28989294–28989297 and 28989300,
and `short_text` for 28989298 (67 preserved characters). They remain review
flags, not validation failures: the existing indexer permits nonempty unverified
OCR regardless of heuristic classification. Human transcription review is
separate from technical eligibility.

## What is missing versus reusable

| Requirement | Actual state | Resolution | Safeguard or restriction? |
| --- | --- | --- | --- |
| OCR response/request binding and raw/text hashes | Already present for all 18; exact reconstruction matches saved normalized records | Reuse saved evidence; no OCR requests/rescoring | Genuine safeguard, already satisfied |
| Case/object identity, title, filenames, catalog URLs and candidate order | Present for all 18 in catalog; duplicate sidecars for 17 | Reuse catalog with its file hash and exact case/object selector; preserve repair/source provenance | Genuine source association, already evidenced locally |
| Exact `records/search?naId_is=CASE` response | Absent for three cases | Fetch 3 using current tools, or support explicit catalog-backed enrichment offline | API-only source shape is an implementation restriction |
| Source image bytes | 17 present, one absent | Acquire only 28938895 | Genuine source-inspection requirement |
| Exact source URL to local byte binding | Absent for all 18 | One new image GET supplies its binding; 17 remote proof GETs for existing images | Genuine provenance safeguard; local decode/hash/sidecar is insufficient |
| Explicit case/object/source/PDF-page mapping and hashes | Candidate catalog mappings exist; ingestion-ready manifests/index do not | Build new derived artifacts from verified evidence offline | Genuine citation safeguard; pilot artifact schema is a restriction |
| Fixed 45 pages/five cases | Hard-coded in `prepare()` | Explicit approved expansion selection with duplicate/completeness checks | Pilot restriction, not provenance evidence |
| Complete nonempty case text | 28989289 has null OCR for 28989299, candidate ordinal 10 | Preserve object and null receipt in full inventory; explicit held/non-indexed state | No empty/fabricated passages is a safeguard; all-or-nothing case ingestion is policy |

`nara_api.extract()` without `--records` correctly validates OCR identity but
leaves metadata null. With `--records` it requires the API envelope
`body.hits.hits[]._source.record`, not a bulk array or a bare sample sidecar.
`prepare_page()` also unconditionally accesses `normalized['sources'][1]` and
rebuilds the normalized record using that API source. Therefore merely filling
null fields by hand, or wrapping catalog content and pretending it is a live API
response, is not an acceptable resolution. A catalog route must explicitly
record catalog origin/hash and case/object selection and deterministically
rebuild that join for validation. Preserve existing one-source artifacts and
all OCR bytes/text; create new versioned enriched artifacts. No API receipts
should be invented, nor existing extraction identities overwritten.

Matching sample metadata and JPEG hashes establish local consistency only. The
legacy downloader did not preserve a URL/hash receipt. A fresh catalog response,
OCR response, filename match, EXIF, or successful decoder cannot prove the
missing URL-to-bytes relationship. Remote byte mismatches must pause for review,
never cause relabeling or replacement of originals. API image URLs may differ
from catalog URLs; preserve both without asserting byte equivalence.

## Counts and minimum request budgets

Counts refer to the **18 text-bearing pages / three cases** unless stated.
Logical requests assume success on first attempt; estimates do not promise
remote availability. Existing retry bounds allow up to three attempts each.

| Measure | Target 18 | Full nine-case scope, for reconciliation |
| --- | ---: | ---: |
| Missing exact case API metadata responses | **3** | **4** (also 302531385) |
| Missing case metadata content in catalog | **0** | **0** |
| Missing images | **1 JPG** | **19** (also 18 JP2s in 302531385) |
| Existing images requiring remote verification | **17** | **18** (also null-text 28989299) |
| Pages fully resolvable offline | **0** | No additional text-bearing pages |
| Missing OCR responses for target pages | **0** | **0**; 19 acquired null texts |

| Route | Metadata GETs | Missing-image GETs | Proof GETs | Total | Conditions |
| --- | ---: | ---: | ---: | ---: | --- |
| Smallest safe page-scoped target | 0 | 1 | 17 | **18** (up to 54 attempts) | Explicit catalog-backed normalization, text-page-scoped proof execution, and partial-case policy |
| Catalog reuse with whole-case image verification | 0 | 1 | 18 | **19** | Same catalog support; also verifies null-text object's image |
| Current API metadata contract, target text pages only | 3 | 1 | 17 | **21** | Page-scoped proof execution and partial-case policy |
| Existing case-wide acquisition CLI, three target cases | 3 | 1 | 18 | **22** (up to 66 attempts) | No acquisition changes; still needs offline ingestion expansion/partial-case work |
| Entire nine-case full-acquisition queue | 4 | 19 | 18 | **41** | Includes work yielding no new text in saved responses; unnecessary for these 18 |

**18 is the evidence minimum, not an executable current CLI budget.** No existing
CLI mode reuses catalog metadata instead of fetching API metadata, or selects
only the 13 text-bearing objects within 28989289. `--ocr-only` does not solve
either: it excludes all image/proof work. The existing hardened
`acquire_image()`/transport and immutable receipt machinery can support a bounded
explicit object selection later, with full-case inventory/metadata validation
retained; do not rewrite approved CSVs to get that subset. The 18-request plan
would hold object 28989299 explicitly, with its still-unverified image recorded.
If full-case verified-image coverage remains required, use at least 19 instead.

With **existing acquisition tools unchanged**, 22 is the smallest case-wide
budget for all three cases. For later authorized use only:

```bash
PYTHONPATH=src /home/fausto/apps/uap-oracle/.venv/bin/python \
  -m uap_oracle.bluebook_acquire \
  --data-root /home/fausto/apps/uap-oracle/data \
  --cases 28938894 28941920 28989289 --verify-existing
# Planning only. Adding --execute would require separate acquisition authorization.
```

The fresh offline plan reports **19 objects, 18 available images, one image to
acquire, 18 images requiring proof, three metadata responses, zero OCR requests,
18 completed operations, one unavailable and 22 pending; zero failure gates**.
No new request for the null OCR is necessary. Case 302531385 and excluded canary
302537019 need no work for this objective.

## Recommended execution order (future work only)

1. **Resolve offline policy and adapter gates first.** Keep existing pilot inputs,
   collection identity and document names stable. Choose API enrichment (22
   current-tool requests) versus explicit catalog-backed enrichment (18 minimum,
   or 19 with full image coverage). Define a held-object inventory for 28989299
   before promising ingestion readiness for its 13 neighboring pages. This audit
   changes no policy/code and authorizes no acquisition.
2. **Prioritize 28989289 for page yield**, once that partial-case policy exists:
   13 text pages from 13 proof GETs using catalog metadata; current whole-case
   tooling costs 15 requests (one metadata + 14 proofs). Seven pages are
   `likely_usable`, six `needs_review`. Preserve ordinal 10 as held, and preserve
   ordinals 11–14 without renumbering the case sequence.
3. **Then 28941920:** four `likely_usable` pages from four proof GETs with catalog
   reuse, or five requests using existing tools. This is also the preferred
   initial compatibility rehearsal if a complete-text case is desired before
   introducing the partial-case policy. It yields more pages per request than
   the singleton under the current API path.
4. **Then 28938894:** one `likely_usable` page from one image GET with catalog
   reuse, or two requests with API metadata. The new download's receipt provides
   its proof; no second proof GET is required. It is the smallest absolute
   acquisition batch if a one-page rehearsal is specifically desired.
5. **Offline after source work:** enrich saved OCR without modifying text or
   scores; build disjoint expansion manifests/index and derived viewing PDFs,
   verify original byte recovery/page identity and hashes, and run appropriate
   synthetic compatibility checks. Only separately authorized ingestion may
   follow, with explicit database targeting. No acquisition alone removes the
   indexer's restrictions.

## Remaining ingestion-code limitations

- `bluebook_index.prepare()` requires case `manifest_path`/SHA-256, a manifest
  `identity.case.pages` with no issues, and equal selected/manifest page counts.
  There is no approved hold/exclusion representation for missing-text objects.
  A 13-page index against a 14-page manifest fails; silently shortening the
  manifest would conceal the gap. Keep full inventory plus explicit admitted
  and held objects, and validate their union against the approved case.
- `prepare_page()` requires exact original-image hash, safe source path, explicit
  `pdf_page_number`, `verified_catalog_url_sha256` mapping, an embedded pilot
  proof (`objectId`, `objectFilename`, `objectUrl`, remote hash), normalized/raw
  hashes and exact source/text reconstruction. New acquisition receipts instead
  have `identity.object_id`, `original_url`, candidate ordinal, `image.sha256`
  and path/time. A deterministic validated bridge is missing. Do not just copy
  their completion status into the pilot schema.
- Legacy sample images are rooted under `raw/nara/597821`; new images are under
  `acquisition/bluebook-50/images`. `prepare_page()` resolves all source paths
  beneath one `raw_root`. A safe common data root with validated relative paths,
  or explicit validated source roots, is needed for mixed inputs. Never use
  traversal paths to escape the existing root or move originals into it.
- Catalog ordinal, object identity and verified source association must remain
  separate from printed/viewer order. The existing index stores **one derived
  PDF per object, PDF page 1**, retaining case page number separately. Build that
  mapping explicitly; API `page` is not a source page number.
- The exact 45-page/five-case guard runs **after** page preparation writes PDFs.
  Validate expansion selection and prerequisites before producing derived output.
  Preserve collection `nara-597821-ocr-pilot`, `CASE/OBJECT.derived.pdf` names,
  pilot versions/artifacts and collection metadata; do not reset metadata
  unconditionally or include pilot pairs in the expansion input.
- `bluebook_pilot.run()` is not a file-only manifest builder: it invokes
  Tesseract and performs extraction. Do not run it for this bridge. Reuse the
  low-level source validation/derived-PDF functions without OCR inference.
- JPG-specific index fields/labels prevent general JP2 ingestion despite the
  format-neutral acquisition/extraction support. All **18 target pages are JPG**;
  real JP2-derived-PDF fidelity work is not a prerequisite for this slice.
- `likely_usable` is not verified transcription; `needs_review` is not an
  automatic ingestion rejection. Keep the existing unverified extraction status
  and quality flags visible; no Qwen/retrieval/evidence-selection change is needed.

## Offline verification performed

A read-only check with socket connections disabled called `load_selection()`,
`plan()`, `cached_api()`, `image_state()` (through the plan), and `extract()` for
reconstruction only. It validated approved CSV/catalog identities and hashes,
all 18 raw response/receipt pairs, all saved normalized/quality artifact hashes,
exact text hashes, one-source/null-metadata normalization, and equality of the
sample sidecars to catalog records. It read saved classifications, without
calling `assess()`, `score`, `fetch()`, `execute()`, `prepare()` or ingestion.

Before/after SHA-256, byte length and nanosecond mtime snapshots were identical
for **920 existing files** across `raw/nara/597821`, `raw/nara/api`,
`derived/bluebook-pilot`, `derived/nara-api` and `acquisition/bluebook-50`.
No evidence/checkpoint files were created or refreshed. The three-case plan
above was calculated in memory, not written to a live batch ledger.

Focused existing tests: **44 passed, one database integration test skipped**;
one existing Starlette/httpx deprecation warning. Test fixtures are temporary
synthetic images/API responses, not additional acquired records. Ran with
`PYTHONDONTWRITEBYTECODE=1`, `PYTHONPATH=src`, `UAP_TEST_DB=0`,
`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, sockets disabled and pytest cache
disabled:

```python
import socket
import pytest

def forbidden(*args, **kwargs):
    raise AssertionError('live network forbidden during offline audit')

socket.socket.connect = forbidden
socket.create_connection = forbidden
raise SystemExit(pytest.main([
    '-q', '-p', 'no:cacheprovider',
    'tests/test_bluebook_acquire.py', 'tests/test_bluebook_index.py',
]))
```

No database state, remote URL availability, byte equivalence at alternative API
URLs, transcription accuracy or future retrieval performance is asserted.
