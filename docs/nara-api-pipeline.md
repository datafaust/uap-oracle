# NARA API OCR scaffold

Three independent, file-only commands; no database, indexing, model calls, source
image downloads or automatic OCR backfills. Continue development on
`feature/nara-api-ocr-pipeline`. Authenticated record-search requests have now
been validated for the five existing pilot cases; 45 object-level OCR responses
are collected and extracted. All normalized transcriptions are explicitly
`unverified`; extraction success does not establish OCR accuracy.

## Offline use

Use the existing installation (`pip install -e '.[dev]'`, or `.venv/bin/uap`).
The default root is the repository's existing `data/`. `--data-root PATH` (or
`UAP_DATA_ROOT`) selects that same layout elsewhere; no second data tree is
required. Earlier commands retain their existing path options. Keep a custom
root outside Git or explicitly ignore it. Directories are created on demand.

```bash
uap nara fetch --case-naid 28929106 \
  --fixture tests/fixtures/nara-api/records.json
uap nara fetch --kind extracted-text --case-naid 28929106 --object-id 28929107 \
  --fixture tests/fixtures/nara-api/ocr-synthetic.json
```

Each fetch prints `artifact_path` and `metadata_path`. Substitute those paths:

```bash
uap nara extract --input OCR_ARTIFACT_PATH --records RECORDS_ARTIFACT_PATH
uap nara score --input EXTRACTION_OUTPUT_PATH
```

Extraction also accepts fixtures directly, without fetching:

```bash
uap nara extract --input tests/fixtures/nara-api/ocr-synthetic.json \
  --records tests/fixtures/nara-api/records.json
```

`extract` prints the derived `output` path. `score --text-file --input PATH`
assesses an existing text file in place without copying the text. Its origin is
labeled `local_text_unverified`, not assumed to be independently authored.
Pass `--thresholds PATH` to score with JSON overrides, for example
`{"min_characters": 100, "symbol_ratio": 0.25}`. Defaults and diagnostic counts
are recorded in each assessment. Signals include short/empty text, unusual
symbols, mixed letter/digit combinations, line-break hyphenation, and repeated
punctuation artifacts. Empty or symbol-dominated text is `likely_failure`;
other triggered rules yield `needs_review`; otherwise `likely_usable`.
These are heuristic labels, not probabilities or evidence of transcription
correctness. Short forms, tables and legitimate punctuation may trigger review;
fluent but incorrect text can pass. No Qwen execution is triggered.

## Storage and reproducibility

- `raw/nara/api/{records,extracted-text,contributions}/`: unchanged JSON bytes
  and one `.acquisition.json` sidecar per response version.
- `derived/nara-api/`: content-addressed normalized extraction JSON.
- `derived/nara-api/quality/`: content-addressed quality results.

All paths are beneath the chosen root. Existing `data/` Git-ignore rules cover
the default location. Earlier catalog exports and pilots remain in place.
Raw filenames include case NAID, original object ID when supplied, a request
identity hash, and the full response SHA-256. The request identity includes live
versus fixture mode. Byte-identical repeated requests reuse files; changed bytes
(including whitespace) produce a new version. First retrieval metadata is kept;
repeated checks are not a polling history. Sidecars record endpoint, parameters,
identifiers, UTC timestamp, HTTP status, content hash and local path. Fixtures
have `mode: fixture`, an input hash and null HTTP status, never a fabricated 200.
No credentials or request headers are stored. Failed requests are not acquired.

Writes use temporary files, fsync and atomic hard-link publication on the same
filesystem, preventing partial final files and overwrites. This requires a local
filesystem supporting hard links. Raw and derived artifacts are immutable by
command behavior, not OS access controls. Extraction verifies any accompanying
acquisition hash and retains input paths/hashes; raw provenance is never rewritten.
Derived content hashes include settings, version and source hashes. Paths are
local provenance, not portable archive identifiers. Keep sources and sidecars
together. Original digital-object fields are available in the retained raw JSON.
No Catalog viewer order or PDF page mapping is inferred from object list order.

## Confirmed and provisional contracts

NARA's [getting-started guide](https://www.archives.gov/research/catalog/help/api-getting-started)
documents the v2 base, `GET records/search`, `x-api-key`,
`body.hits.hits[]._source.record`, and digital-object fields. The fixture is a
reduced **synthetic** record using that structure, not a captured Blue Book API
response. Search extraction returns metadata-only rows with null text/source.
Missing optional fields remain null; malformed structures are unsupported.

`GET extractedText/{naId}?objectId=...` is isolated in `endpoint()` and has now
returned an authentic OCR response for case `28929106`, object `28929107`
(see the verification below). Other objects and pagination remain untested.
The guide illustrates `contributions/?targetNaId=...` for finding
contributions; object filtering and community transcription retrieval/selection
remain provisional. The contribution route/schema has not been validated live.
Record search and the single-object extracted-text response have been inspected;
the extracted-text adapter now supports the inspected real schema.
Requests are single responses, without pagination or bulk acquisition.

The synthetic adapter `parse_transcription()` accepts only the project-owned
`uap-synthetic-transcription-v1` discriminator. Its `text_source` is explicitly
one of `nara_extracted_ocr`, `nara_community_transcription`, or
`local_reference_transcription`, matching existing Blue Book source labels.
These labels on synthetic fixtures do not attest that NARA supplied the text.
The result is marked `synthetic_unverified`. No correction, stripping, preamble
removal, or image-review attestation is applied. Optional record enrichment joins
only by exact case and original object IDs; ambiguous/missing matches fail.
The real extracted-OCR adapter is described below. Unrecognized text schemas
yield a persisted `unsupported_schema` result and
CLI exit status 1, with no guessed text. Scoring rejects unsupported extraction.

## First authenticated test and adapter update

Set `NARA_API_KEY` securely in the invoking environment
(do not commit it or pass it as a CLI argument), then:

```bash
uap nara fetch --case-naid 28929106
uap nara fetch --kind extracted-text --case-naid 28929106 --object-id 28929107
```

Search uses `naId_is=28929106` for an exact identifier match. The earlier
`q=naId:28929106` returned zero hits. The CLI reads the process environment;
it does not automatically load `.env`. The live checks loaded only the key from
that file without displaying it or executing shell content. Live
fetch uses a 30-second per-attempt timeout and at most three attempts, with
bounded exponential delays for network failures, 429 and selected 5xx errors.
Authentication, missing routes and redirects fail immediately; redirects are
blocked so the API key cannot be forwarded to another host. Error bodies and
credentials are not logged. There is no scheduler or rate-limit negotiation.

Inspect the acquired JSON locally (e.g. `python -m json.tool PATH`) and compare
its case/object identity and text to the original JPG. Preserve that acquisition.
Add a small sanitized real-response fixture labeled with its origin/hash and
write an isolated parser for its verified structure in `nara_api.py`; update
`parse_transcription()` dispatch and tests. Do not relabel a real payload as the
synthetic contract. Retain unknown-schema rejection, source distinctions and
verbatim text. Route fixes belong in `endpoint()` and require no storage changes.

## Authorization and limits

The user reports that NARA approved the API key and authorized storage of API
responses; the key has since been received and tested. This scaffold relies on that
reported authorization for local NARA response retention. No approval letter or
additional terms were inspected. It does not imply permission for unrelated
services/content, public redistribution of images or text, or downstream model
use. Existing manual-ingestion eligibility gates remain unchanged. This is an
acquisition/extraction/quality foundation, not production OCR or full ingestion.

Decision: keep acquisition in filesystem sidecars instead of a database; reuse
Blue Book's `sha_file` and source naming, with a small immutable writer because
the existing pilot JSON writer replaces files. There was no shared data-root
setting to reuse; the default `data/` and explicit path override follow existing
CLI conventions. No new dependency, general adapter framework, migration or
production OCR change is needed.

## Verification in this change

Offline tests cover authentication headers and redacted failures, bounded retries,
fixtures without credentials, complete atomic publication and cleanup on failure,
identical/changed responses, hash tampering, object metadata joins, source labels,
missing/unexpected schemas, quality rules/thresholds and CLI operation with the
database connection disabled. The full regression suite also runs offline;
results are recorded in the PR.

A read-only smoke assessment used the six existing reference/OCR pairs listed in
`data/reference-transcriptions/registry-draft.json`: `28929106-p001`,
`28929106-p002`, `28930727-p002`, `28930727-p003`, `28930727-p005`, and
`28938318-p001`. All twelve text hashes matched the registry; each entry currently
has image-verification and completeness attestations. Default rules classified
all six references and all six OCR inputs as `likely_usable`. No thresholds were
tuned to these pairs. This exposed sample demonstrates that the rules run on
existing benchmark material, but also that they do not distinguish these OCR
inputs from the references. It establishes no detection accuracy, calibrated
confidence or CER/WER improvement. No new image review, transcription edits,
source copies or model calls were performed.


## Authenticated search validation — 2026-11-14

Three requests, each HTTP 200, were made using both headers specified by NARA:
`Content-Type: application/json` and `x-api-key`. Requests targeted existing local
Blue Book cases; no image or OCR downloads were attempted.

| Request parameters | Total hits | Identity check |
| --- | ---: | --- |
| `naId_is=28929106` | 1 | Case 28929106, five digital objects including 28929107 |
| `q=28929106` | 2 | Includes case 28929106; keyword search is broader |
| `naId_is=28938318` | 1 | Case 28938318, two digital objects |

The case titles and object-ID sequences match the existing repaired catalog.
This verifies metadata identities, not remote image bytes or Catalog viewer
order. Earlier `q=naId:28929106` returned zero hits (2026-11-13), so exact lookups
now use `naId_is`. NARA's own [single-record download example](https://github.com/usnationalarchives/Catalog-API/blob/master/bulk-download-scripts/scripts/DownloadObjects_NoPDF_SingleRecord.py)
also uses this parameter. No downloading behavior from that script was run.

Original successful responses and parameter-specific acquisition sidecars are
retained under `data/raw/nara/api/records/`; the failed-search response was kept
as well. SHA-256 values for the two exact requests:

- 28929106: `dff937b9dcfdff92e2dff7affff09f77c1fe2a60e6e6a1c0cd2a59d8baa34c30`
- 28938318: `f2ee4a927b28df473268bbccdfe2d7573a952780f4a4670c7c858e665606f783`

Credentials and raw responses remain outside Git. No database, ingestion or
production OCR changes were made.


## Single-object extracted-OCR verification — 2026-11-14

Exactly one authenticated, read-only GET was made, with a 30-second timeout,
redirects blocked and no retry or alternate route:

```text
https://catalog.archives.gov/api/v2/extractedText/28929106?objectId=28929107
```

The key was loaded from the existing local `.env` without printing it or
executing its contents. Both NARA-requested headers were supplied. The response
was **HTTP 200**, `Content-Type: application/json; charset=utf-8`, **784 bytes**.
It is a direct JSON object, not the record-search `body.hits` envelope:

```json
{
  "naId": "28929106",
  "page": 1,
  "limit": 1,
  "total": 1,
  "digitalObjects": [
    {
      "extractedText": "<verbatim OCR text omitted from this structural illustration>",
      "objectId": "28929107"
    }
  ]
}
```

The placeholder above is documentation only; the acquired JSON retains the
original bytes. The response contains exactly those keys. Both identifiers are
strings and match the requested case/object. `extractedText` is the only text
field: **641 Unicode characters, 641 UTF-8 bytes, 32 LF characters**, including a
leading newline and apparent recognition errors. No correction or normalization
was applied. The response supplies no title, JPG filename/URL, OCR model/version,
confidence, timestamp or explicit transcription-source label. Those fields must
not be invented. The endpoint identifies this acquisition as extracted text;
this is not a community contribution or independently authored local reference.
The text's agreement with the source image was not assessed in this task.

`page`, `limit` and `total` are returned response metadata. This single response
does not establish pagination behavior, Catalog viewer position or PDF page
mapping. In particular, `page: 1` must not be used as a document-page citation.
Case/title/image metadata remain available separately in the earlier saved
record-search acquisition, joined by identifiers only when an adapter is added.

The existing `fetch()` storage path accepted this response without modification.
The single HTTP response was passed to that storage path without a second call.
Exact bytes and the normal acquisition sidecar are retained, Git-ignored, at:

```text
data/raw/nara/api/extracted-text/28929106-28929107-334a19d0764cfa2a-2084704c5382865ab3e40ac8fef0c5414750279079fd431118a3103101075c9c.json
```

The sidecar has the same basename with `.acquisition.json` and records endpoint
`extractedText/28929106`, parameters `{"objectId": "28929107"}`, requested
case/object IDs, `mode: live`, HTTP status 200, local artifact path, acquisition
UTC time `2026-11-14T17:21:14.422435+00:00` and content SHA-256:

```text
2084704c5382865ab3e40ac8fef0c5414750279079fd431118a3103101075c9c
```

For later exact-text checks, the SHA-256 of the decoded `extractedText` encoded
as UTF-8 without normalization is:

```text
a5eb0891baabdb8b0475b7442270cad86e39410bfc0a800c4d6be05f6637eddf
```

Verification checked stored bytes against the acquisition hash, HTTP status,
live mode, case/object identities and the single-object count. At verification time, the
synthetic-only `parse_transcription()` correctly rejected this real payload as
`unsupported_schema`; it was deliberately left unchanged. No production code or
tests were changed, and no quality assessment, database/embedding write, source
image download or ingestion was performed. No broader schema support is claimed.
The next adapter change can use this inspected structure while retaining strict
identity checks and verbatim text, but is outside this verification task.


## Offline verified-OCR adapter — 2026-11-14

`uap nara extract --input OCR_RESPONSE_PATH --records RECORD_RESPONSE_PATH`
now accepts the saved real OCR response and its adjacent `.acquisition.json`.
The optional record-search response enriches title, filename and URL by exact
case/object IDs. Without it those fields remain null. No credential is needed.

`parse_extracted_ocr()` checks the response case against the acquisition case
and endpoint, checks the acquisition object ID against its request parameters,
and selects that object by ID from the entire `digitalObjects` array. Duplicate
IDs or an absent requested object fail explicitly; array order is irrelevant.
The sidecar's content hash is verified by the existing provenance utility.
The normalized source is `nara_extracted_ocr`; text is preserved character for
character. `sources` retains raw paths, content hashes and acquisition metadata;
`adapter_version: nara-extracted-text-v1` identifies the parser. Response
`page`/`limit`/`total` are retained separately as `response_metadata` and never
used as viewer or PDF page numbers.

Results distinguish `missing_text` (absent, null, empty or whitespace-only text,
with its original value retained), `unsupported_schema` (invalid structure/type),
and `identity_mismatch` (missing acquisition, conflicting request/response IDs,
wrong endpoint, duplicate IDs or inconsistent record enrichment). These results
are saved under the existing derived path and produce CLI exit status 1.
Successful extraction returns `ok`; it does not attest transcription accuracy.

Executed entirely offline on the saved 784-byte response with the API key absent:
**641 characters**, text SHA-256
`a5eb0891baabdb8b0475b7442270cad86e39410bfc0a800c4d6be05f6637eddf`, matching
the acquired string exactly. The normalized result is
`data/derived/nara-api/ec371e3f7e7f8562398e36f582c3563a8125c9faa3120b2b695817edbc1411f6.json`.

The existing `resolve_page(..., object_id="28929107")` verifier confirmed case
28929106, original filename `0500.jpg`, local derived-PDF page 1 and the original
JPG hash `b218f9256f305076dd3bf2eb446402b692a6b6dcb241ab27951d1ad8fafa8d0a`.
Viewer page 1 came from the saved operator-confirmed registry mapping, not API
pagination. The verifier checked the pilot manifest, CSV, source proof and PDF
image. Live record metadata has a newer URL than the pilot; its remote image
bytes were not fetched or newly verified. No page number is inferred or added
to normalized output by this adapter.

Checks: **56 focused tests passed** (`pytest -q tests/test_nara_api.py`), including
synthetic/real adapters, later-array object selection, exact text, missing text,
identity/schema errors, hash tampering and offline CLI behavior. Hash comparisons
confirmed the selected raw responses/sidecars, human reference/registry, pilot
manifest/CSV, original JPG and derived PDF were unchanged. No API calls, scoring,
database writes, embeddings or OCR model execution were performed.

## Human-reference quality evaluation — 2026-11-14

The unchanged scorer labels the API transcription and all five eligible benchmark
OCR pages `likely_usable`, with no reasons, despite three benchmark pages having
24.75–36.79% order-independent word error. One additional matched reference is
excluded by existing annotation checks. See the [per-page measurements,
diagnostics and offline reproduction](nara-ocr-quality-evaluation-20261114.md).
The current heuristic should not be the sole gate for selective Qwen review;
no heuristic or threshold was changed and no model was run.


## Five-case unverified OCR collection — 2026-11-14

Collected only the cases selected by `config/bluebook-pilot.json`. Their local
pilot manifests and `pilot-page-map.csv` identify **45 original object IDs**.
The manifests have no recorded case issues. Local JPG hashes, cached source
proofs, case IDs, filenames and PDF-page/object mappings were checked before
acquisition. The exact record-search responses contain the same object sets and
filenames. No viewer order was inferred from PDF order.

| Case NAID | Original object IDs (inclusive) | Target pages | New OCR requests | OCR extracted | Missing text | Errors |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 28929106 | 28929107–28929111 | 5 | 4 | 5 | 0 | 0 |
| 28930727 | 28930728–28930741 | 14 | 14 | 14 | 0 | 0 |
| 28938318 | 28938319–28938320 | 2 | 2 | 2 | 0 | 0 |
| 28974949 | 28974950–28974963 | 14 | 14 | 14 | 0 | 0 |
| 29000814 | 29000815–29000824 | 10 | 10 | 10 | 0 | 0 |
| **Total** | | **45** | **44** | **45** | **0** | **0** |

The bounded operator run used the existing commands sequentially:

```bash
uap nara fetch --case-naid CASE_NAID
uap nara fetch --kind extracted-text --case-naid CASE_NAID --object-id OBJECT_ID
uap nara extract --input OCR_RESPONSE_PATH --records RECORD_RESPONSE_PATH
uap nara score --input NORMALIZED_OUTPUT_PATH
```

Before fetching, the run checked existing acquisition sidecars for an exact
endpoint/parameter/case/object match, live mode, HTTP 200 and matching content
hash. It reused two stored exact case responses and the stored OCR for
28929107; cached responses were not refreshed. The remaining **47 fetch commands**
produced three new record and 44 new OCR acquisitions, all HTTP 200. New fetches
were sequential with a one-second pause after each completed command; the
existing client retains its 30-second timeout and bounded retries. These are
command/acquisition counts, not separately instrumented HTTP-attempt counts.
No pagination, discovery outside the selected objects or background collection
was added. Existing raw files were retained unchanged.

All 45 extract commands preserved text exactly and retained acquisition hashes,
case/object identity and record metadata. Each normalized transcription now has
`verification_status: "unverified"`, separately from extraction `status: "ok"`.
Re-extracting the previously saved page produced a new derived artifact; earlier
immutable outputs were not overwritten. No transcription was promoted to human
verified status. Newer API image URLs remain separate from earlier pilot URL
proofs; their image bytes were not fetched or newly verified.

All 45 diagnostic score commands completed with unchanged thresholds:
**44 likely_usable, one needs_review, zero likely_failure**. Object 28930738
(local pilot PDF page 11 of case 28930727) triggered `broken_words` with five
matches. These labels do not establish transcription accuracy; all 45 records
remain unverified, including those labeled usable. No Qwen work was triggered.

The Git-ignored collection index is:

```text
data/derived/nara-api/02fe3c70895bd4488f62d5e7fea68dad87df4c59ca9e7096f9e971a2022d7683.json
```

It lists each object's raw acquisition, immutable hash, normalized-output
path/hash, exact text hash, score path/diagnostics and existing local PDF mapping,
plus manifest/selection/page-map hashes. It contains no copied OCR text. Raw
responses/sidecars remain under `raw/nara/api/`; normalized outputs and diagnostic
scores remain under `derived/nara-api/` and `derived/nara-api/quality/`, beneath
the existing data root. The index is the explicit list of the current 45
unverified outputs; earlier experiment outputs remain as historical versions.

Checks: **57 focused tests passed** (`pytest -q tests/test_nara_api.py`), including
an explicit check that a usable diagnostic cannot verify or alter a
transcription. Post-run checks verified 45 unique object identities, exact text,
raw/normalized/score hash links and Git-ignore coverage for every acquired and
derived artifact. Before/after hashes confirmed original JPGs, pilot PDFs,
manifests/maps/proofs, existing raw acquisitions, OCR inputs and human
references/registry were unchanged. No database ingestion, embeddings, image
replacement or model execution occurred.

## Scoring frozen as diagnostics — 2026-11-14

The [final 45-page scoring audit](nara-ocr-scoring-audit-20261114.md) rechecked all
stored diagnostics, compared the five eligible API/reference pairs, and visually
spot-checked six original scans. Rules and default thresholds are unchanged.
New score outputs explicitly declare `diagnostic_only: true`; all categories
preserve transcription `unverified` status and do not trigger models or ingestion
rejection. The audit records the scorer's limits before retrieval work begins.
