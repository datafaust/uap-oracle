# Blue Book visual-classification metadata audit

Date: 2026-11-28. Scope: the approved **50 cases / 381 digital objects** in
series `597821`, using saved local evidence only.

**Finding: zero of 381 objects have explicit photographic, sketch, diagram,
drawing, illustration, or mixed-media indicators in the inspected metadata.**
Neither the saved catalog nor the cached API case records can reliably identify
photographs or classify page content in this sample. This is a metadata finding,
not a claim that the scans contain no photographs or diagrams.

The proposed experiment contains the exact 15 Set 2 pages, in their existing
order, followed by five reproducibly sampled additional objects. No classification
experiment was run. No images were visually classified for this audit.

## Inspected evidence and useful fields

Inputs were the approved case/object CSVs under `docs/bluebook-sampling/`,
`data/raw/nara/597821/catalog-export-597821-repaired.json`, all 50 matching
request-bound cached `records/search` responses and acquisition receipts under
`data/raw/nara/api/records/`, and existing review manifests. The repaired catalog
was read without alteration; this task did not recreate its historical repair.
The API envelope is `body.hits.hits[]._source.record`. Case-level fields and
individual `digitalObjects[]` were examined separately, including nested strings.

| Actual field / location | Saved evidence | Utility and limitation |
| --- | --- | --- |
| `typeOfMaterials` | Absent from all 50 case records and all 381 objects, in both sources | No usable classification signal; not an empty populated field |
| `title` | Present for all 50 cases; place/date/incident titles | Case identity/context; no explicit visual-content indicators and no individual-page description |
| `generalRecordsTypes` | `['Textual Records']` in all 50 cases, both sources | Archival category for the file unit; does not rule out visual enclosures |
| `physicalOccurrences[].mediaOccurrences[].generalMediaTypes` / `specificMediaType` | `['Loose Sheets']` / `Paper` in all 50 cases, both sources | Physical carrier, not page content |
| `audiovisual` | API string `"false"` in 44 cases; absent in six; absent in catalog | Case-level flag, not a Boolean page classifier or evidence that every page is text |
| `digitalObjects[].objectDescription` | `Image provided by Fold3.` on **381/381**, both sources | Generic provider attribution; zero content-specific descriptions |
| `digitalObjects[].objectType` | **296** `Image (JPG)`, **85** `Image (JP2)`, both sources | Digital scan format; neither value proves photographic content |
| `objectFilename`, `objectId`, `objectUrl` | Present on all 381 objects | Essential identity, catalog ordering and original-source mapping; not semantic classification |
| `objectDesignator` | Present on 296 JPG objects as `Fold3 File #…`; absent on 85 JP2 objects | External identifier; no visual category |
| `objectFileSize` | Present on all 381; value `12345678` on 296 JPG objects | Not a trustworthy substitute for local byte size or content type |
| `objectCreatedDate`, `ocrCompletedDate` | API-only, on 296 and 294 objects respectively | Processing timestamps; not visual-content evidence or recognition-quality judgments |
| `onlineResources`, `microformPublications`, `ancestors` | Fold3/scanning context, microfilm and archival hierarchy | Case/series context; no page-specific visual labels |

No case-level `description` or `scopeAndContentNote` field occurs in these records.
All actual case/object field-presence counts and relevant value distributions are
saved in `inventory/audit.json`. The case title and full original digital-object
metadata from **both** sources accompany each selected page in the manifest.

The audit recursively checked all string values in the 50 selected catalog
records and 50 matched API records, including each of their 381 objects, with
the case-insensitive pattern
`photo|sketch|diagram|drawing|illustrat|mixed.media|still.picture`.
There were **zero matches**, at both case and object levels. Inspection of the
actual keys and repeated values above supplements that lexical check; it is not
a universal ontology or a guarantee about metadata outside this sample.
All 381 objects therefore have **missing content-specific classification**, even
though they have populated generic scan descriptions. Zero photographs can be
positively identified from this metadata alone; the number actually depicted is
unknown. The separate still-picture series `542184` and other visual seed records
were outside this approved sample and were not substituted.

Existing local review `page_kind` labels, including `mixed diagram/text`, are
prior scan-triage observations, **not NARA metadata or classification ground
truth**. They are retained as separately attributed context where available and
were not used to select the five additions. Transcription contents, OCR warnings,
and prior accept/reject judgments were not selection criteria.

## Five proposed additions

With no explicit indicators to prioritize, use Python `random.Random(20261128)`
to sample five objects uniformly without replacement from the **366** approved
objects outside Set 2, sorted by **integer object ID**. Keep the RNG's resulting
order and append to the saved Set 2 order. No stratification, quality filter,
resampling after inspection, or exclusion of other historical experiment sets
was applied. The requested exclusion is Set 2 only.

| Case NAID | Object ID | Catalog page | Case title | Rationale |
| --- | --- | --- | --- | --- |
| 28992969 | 28992971 | 2 | Detroit, Michigan, June 1961 | Fixed-seed draw 1; no explicit visual metadata |
| 28934119 | 28934125 | 6 | Toledo, Ohio, April 1949 - Incident Number: 281 | Fixed-seed draw 2; no explicit visual metadata |
| 28933484 | 28933487 | 3 | Window Rock, Arizona, March 1949 | Fixed-seed draw 3; no explicit visual metadata |
| 28929257 | 28929260 | 3 | 30 Miles NW Lake Meade, Nevada, June 1947 | Fixed-seed draw 4; no explicit visual metadata |
| 302573581 | 302573582 | 1 | Cincinnati, Ohio, January 1968 | Fixed-seed draw 5; no explicit visual metadata |

The fifth addition already has a saved Qwen transcription outside Set 2. It is
still an additional page relative to the requested 15. These are exploratory
classification candidates, not five verified photographs. The combined sample
is anchored to a preselected OCR review set and cannot estimate population
visual-content prevalence or model accuracy.

## Final 20-page experiment inventory

Page numbers below are **1-based catalog digital-object ordinals**, not printed
labels or page 1 of the individual derived PDFs. Rows 1–15 preserve Set 2 exactly;
rows 16–20 are the new draws. The original filenames are preserved verbatim.

| Order | Group | Case NAID | Object ID | Catalog page | Original filename | Saved NARA OCR | Saved Qwen transcription |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Set 2 | 302573581 | 302573595 | 14 | 0272.jp2 | null | available |
| 2 | Set 2 | 302573581 | 302573614 | 33 | 0291.jp2 | null | available |
| 3 | Set 2 | 302573581 | 302573613 | 32 | 0290.jp2 | null | available |
| 4 | Set 2 | 302546614 | 302546631 | 17 | 0835.jp2 | null | available |
| 5 | Set 2 | 302573581 | 302573599 | 18 | 0276.jp2 | null | available |
| 6 | Set 2 | 302573581 | 302573596 | 15 | 0273.jp2 | null | available |
| 7 | Set 2 | 302546614 | 302546625 | 11 | 0829.jp2 | null | available |
| 8 | Set 2 | 302531385 | 302531387 | 2 | 1142.jp2 | null | available |
| 9 | Set 2 | 302546614 | 302546620 | 6 | 0824.jp2 | null | available |
| 10 | Set 2 | 302531385 | 302531395 | 10 | 1150.jp2 | null | available |
| 11 | Set 2 | 302531385 | 302531396 | 11 | 1151.jp2 | null | available |
| 12 | Set 2 | 302546614 | 302546630 | 16 | 0834.jp2 | null | available |
| 13 | Set 2 | 302531385 | 302531401 | 16 | 1156.jp2 | null | available |
| 14 | Set 2 | 302581593 | 302581601 | 8 | 0986.jp2 | null | available |
| 15 | Set 2 | 302531385 | 302531386 | 1 | 1141.jp2 | null | available |
| 16 | additional | 28992969 | 28992971 | 2 | 0980.jpg | available | not found in existing experiment manifests |
| 17 | additional | 28934119 | 28934125 | 6 | 0013.jpg | available | not found in existing experiment manifests |
| 18 | additional | 28933484 | 28933487 | 3 | 0830.jpg | available | not found in existing experiment manifests |
| 19 | additional | 28929257 | 28929260 | 3 | 0641.jpg | available | not found in existing experiment manifests |
| 20 | additional | 302573581 | 302573582 | 1 | 0259.jp2 | null | available |

Totals: **20 unique objects / eight cases**, 16 JP2 and four JPG. Saved
transcriptions are derived text, not verified visual labels. Availability is
file evidence only, not a database coverage check or a new review decision.

Full machine-readable inventories are Git-ignored local artifacts:

- `data/experiments/visual-classification-metadata-20261128/inventory/manifest.json`
- `data/experiments/visual-classification-metadata-20261128/inventory/manifest.csv`
- `data/experiments/visual-classification-metadata-20261128/inventory/audit.json`
- Generator: `data/experiments/visual-classification-metadata-20261128/build.py`

Both manifest formats contain every page's case/object/ordinal, repository-relative
original image path and SHA-256, source-proof path and hash, original NARA image
URL, separate case catalog URL, API image URL and URL-difference flag, metadata
indicators, selection rationale, NARA OCR response/receipt hashes and status,
and saved Qwen TXT/response/display paths and hashes where available. Nested
values are JSON-encoded in CSV cells. No original image is copied or rewritten.
Every `classification_status` is `not_run`; no OCR review decisions are created
or transferred into classification judgments.

## Provenance and offline checks

The generator reuses `bluebook_acquire.load_selection`, `cached_api`,
`metadata_check`, `image_state`, `nara_api.extract`, and the existing
`build_qwen_review_set.validate_page` read-only validator. It does not call
acquisition, OCR, inference, or ingestion entry points.

- All **381** approved case/object/filename/catalog URL/ordinal mappings validated
  against the saved catalog; all **50** cached API records passed request receipt,
  content hash, case identity, and ordered object-ID/filename checks.
- The API and historical catalog have **296 URL differences**, all on JPG
  objects. API `medialz/partners/…` URLs are retained alongside the catalog's
  `medialive/…` URLs. The original URL tied to each saved image proof is preserved;
  no fresh remote URL or byte-equivalence verification is claimed.
- All **20 selected original images** passed local signature/completeness,
  identity, SHA-256 and existing `catalog_url_bytes_sha256` source-proof checks.
  Provenance relies on historical acquisition evidence, not new network requests.
- All **20** selected NARA OCR responses and acquisition receipts passed identity
  and hash checks: four nonempty texts and 16 explicit nulls. Reading saved OCR
  is not running OCR.
- All **16** available Qwen artifacts passed existing TXT/response equality,
  original/submitted/display hashes, case/object/page identity and source-proof
  checks. Their existing JP2/PNG pairs have identical decoded RGB pixels and
  dimensions. No image conversion or fresh transcription was performed.
- Set 2 membership/order, no overlap with the five additions, 20 unique objects,
  and random selection invariant to reversed input order passed.
- Before/after SHA-256, size and nanosecond-mtime snapshots matched for **3,190
  existing files** under `raw/nara/597821`, `raw/nara/api`,
  `acquisition/bluebook-50`, `experiments/vision-ocr`, and
  `derived/bluebook-pilot`. This includes the source/review evidence; it is not a
  whole-filesystem or database audit.
- The generator disables Python socket connections. It opens no database
  connection, model client, service endpoint, or subprocess. `--check` recomputes
  and compares all three generated artifacts byte-for-byte without rewriting.
- Existing offline review-tool regression checks:
  `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -p no:cacheprovider tests/test_qwen_review_set.py -q`
  — **8 passed**. No application code was changed.

## Reproduction and artifact bindings

From the repository root, with the existing ignored local evidence and generator:

```bash
# Recheck the saved inventory without writes.
.venv/bin/python -B data/experiments/visual-classification-metadata-20261128/build.py --check
# Reproduce into a fresh ignored destination (refuses existing output).
.venv/bin/python -B data/experiments/visual-classification-metadata-20261128/build.py \
  --output data/experiments/visual-classification-metadata-20261128/reproduced
```

The selection itself can also be reproduced independently of the generator:

```python
import csv, json, random
from pathlib import Path
root = Path('.')
rows = list(csv.DictReader((root / 'docs/bluebook-sampling/bluebook-proposed-pages.csv').open()))
set2 = json.loads((root / 'data/experiments/vision-ocr/recovered-72-20261124/human-review/set-02/review-manifest.json').read_bytes())
excluded = {r['object_id'] for r in set2}
eligible = sorted((r for r in rows if r['object_id'] not in excluded), key=lambda r: int(r['object_id']))
assert len(eligible) == 366
print([r['object_id'] for r in random.Random(20261128).sample(eligible, 5)])
# ['28992971', '28934125', '28933487', '28929260', '302573582']
```

Execution used Python **3.11.17**. The manifests bind approved CSVs, catalog,
Set 2 and combined Qwen review manifests, generator and reused validation source
files by SHA-256. The audit binds the 50 cached metadata responses and receipts.
The generator and all experimental inventories remain ignored; documentation
alone does not restore source data on another checkout.

| Artifact | SHA-256 |
| --- | --- |
| `manifest.json` | `2cf823219425935549a064b64cc77c3263bb6fa76086f505fc0d74acfcdc7ae0` |
| `manifest.csv` | `2328f2d2c6583ee22119182a6a69a4b4abe43ffa0b4c4d4ff75ff00b1616b18a` |
| `audit.json` | `305da28fd8cf01f1d595ca0a733248ded53f465e0780d8c246da4e60b5779f15` |
| `build.py` | `3642b438ba96534a4f302817f83b6ef1fdec7cc1e9eda92f1cb8f401459cf992` |

Image inspection is required to establish photographs, sketches, diagrams,
mixed-content regions or pages containing only text. It is also required for
human reference labels against which future Qwen classification could be
evaluated. This inventory is ready as a provenance-validated input list for a
**separately authorized** experiment; it does not establish any classification
accuracy or guarantee photographic coverage. No API requests, downloads,
inference, OCR, database writes, indexing, service restarts, infrastructure
changes, image/transcript edits or review-decision edits were made.
