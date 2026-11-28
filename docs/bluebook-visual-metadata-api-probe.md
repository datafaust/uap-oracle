# Blue Book visual metadata: bounded NARA API v2 probe

Date: 2026-11-28. Follow-up to the
[offline 381-object metadata audit](bluebook-visual-classification-metadata-audit.md).
Investigation only; production code and original evidence were unchanged.

**Result: no additional visual-content metadata was found.** Live default
responses for three approved cases, containing **59 objects**, had exactly the
same `_source` metadata as their saved responses. Explicit full-record variants
for two cases added no record fields. Our acquisition retains complete response
bytes; its smaller normalized records do not erase the raw metadata.

**Recommendation:** keep current metadata capture. There is no demonstrated
metadata omission that justifies a production change for visual classification.
Image inspection, whether human or a separately authorized model experiment,
is still needed to establish page content. This probe does not establish that
every possible API resource lacks useful information: the community-tag request
failed and optional text resources were deliberately not requested.

## Documentation and implementation reviewed

Official sources:

- [NARA getting-started guide](https://www.archives.gov/research/catalog/help/api-getting-started)
  documents authenticated v2 search, material-type filters, the response envelope,
  and contributions.
- [NARA's Catalog API repository](https://github.com/usnationalarchives/Catalog-API)
  distinguishes description, authority, digital-object and contribution metadata
  and describes full versus selected-field retrieval.
- [Official Swagger UI](https://catalog.archives.gov/api/v2/api-docs/) and its
  linked [v2 OpenAPI specification](https://catalog.archives.gov/api/v2/swagger.json)
  were fetched with the existing client and preserved locally. The specification
  has `info.version: "0.2.0"`. The UI also advertises a v3 specification; this
  investigation stayed on v2 and did not fetch it.

Relevant source code: `src/uap_oracle/nara_api.py` (`endpoint`, `request_json`,
`fetch`, `parse_records`, `extract`) and `bluebook_acquire.py` (`cached_api`,
`metadata_check`, `load_selection`). The existing `request_json` client supplied
`x-api-key`, redirect refusal, timeout and byte limits. Credentials were read
privately from the existing environment/local configuration; no API key was
printed or included in receipts.

### What acquisition actually retains

1. `request_json` reads response bytes, with a default **16 MiB** ceiling. It does
   not project JSON fields. Exceeding the ceiling raises an error rather than
   silently truncating a stored response.
2. `fetch` parses those bytes for basic validity, computes their SHA-256, and
   immutably writes the **original bytes**, plus an endpoint/parameter/hash
   receipt. It retains the whole JSON envelope, including facets and source
   ingestion metadata, rather than only `_source.record`.
3. `parse_records` returns whole record dictionaries under
   `body.hits.hits[]._source.record`; it does not drop optional record fields.
4. `extract` deliberately produces smaller normalized rows containing identity,
   title, source image references and text/provenance. Those rows are a derived
   view; all other returned metadata remains in the hash-bound raw response.

Current record acquisition requests `GET records/search?naId_is=CASE`. It does
not request `abbreviated=true` or restrict `sourceIncludes`. Complete capture of
the server's response does **not** mean all optional API resources or server-side
text fields have been requested.

## Relevant documented capabilities

| Endpoint or parameter | Relevant fields / behavior | Classification relevance |
| --- | --- | --- |
| `GET /records/search`, `naId_is` | Exact archival record; records contain `recordType`, `levelOfDescription`, `digitalObjects[]` | Retrieves the case and its page objects together |
| `dataSource`, `levelOfDescription` | Description versus authority; record group, collection, series, file unit, item | A digital object is not necessarily a separately described archival item |
| `typeOfMaterials` | Filter for intellectual forms such as photographs/graphic materials, drawings, textual records, maps | Record-level material filter, not a hidden per-page classification switch |
| `sourceIncludes` | Restricts returned `_source.record` fields | Projection, not enrichment; omitting it already retains returned record fields |
| `abbreviated` | `true` requests shorter results | Explicit `false` was tested; no additional record metadata appeared |
| `debug` | Adds search execution metadata | Useful to inspect server-side field selection, not page content |
| `digitalObjectCount` | Adds a result aggregation counting digital objects | Count check, not a visual type |
| `GET /records/parentNaId/{parentNaId}` | Immediately subordinate archival descriptions | Could expose separately cataloged child items; does not enumerate `digitalObjects[]` as child descriptions |
| `GET /contributions/` and documented target-NAID/object-ID routes | Community tags, comments, transcriptions and target identities | Potential supplementary hints if populated; contributions need separate attribution and are not archival findings |
| `includeExtractedText`, `includeOtherExtractedText` | Opt-in `digitalObjects[].extractedText` / `otherExtractedText`; both default to false | Existing/partner text, not structural visual labels; neither flag was enabled under the no-OCR-request constraint |

The v2 specification lists case-level `scopeAndContentNote`, `generalNotes[]`,
`subjects[]` (including specific-records-type references), and `audiovisual`.
Its digital-object schema describes `objectDescription`, `objectDesignator`,
`objectType`, `objectFilename`, `objectUrl`, `objectId`, `objectFileSize`,
`thumbnailUrl`, `extractedText`, `otherExtractedText`, and the literally spelled
`extractedTextAccurracy`. Richer notes or subject headings could help identify
visual material **when populated**, but case-level descriptions still cannot
assign that content to a particular scan without page-level evidence.

Do not hard-code the schema as proof of actual field presence or spelling:
the file-unit schema says `generalRecordTypes`, whereas saved/live records use
**`generalRecordsTypes`**. The schema models `audiovisual` as Boolean, while
the probed JPG case uses string `"false"`; both JP2 cases omit it.

## Request selection and exact ledger

Three approved cases were selected deliberately, not as a prevalence sample:

| Case NAID | Saved title | Objects | Reason |
| --- | --- | --- | --- |
| 28929106 | Rehobuth Bomen, Delaware, June 1947 | 5 JPG | Original pilot, older acquisition, available NARA OCR |
| 302531385 | Deford, Michigan, January 1964 | 18 JP2 | Recovered case represented in Set 2, including prior local mixed-diagram triage |
| 302573581 | Cincinnati, Ohio, January 1968 | 36 JP2 | Largest approved case; represented in Set 2 and the five-page extension |

Local triage motivated coverage, not claims about NARA metadata. No image was
downloaded or classified. All requests below used the existing authenticated
client against `https://catalog.archives.gov/api/v2/`. Parameter values are shown
as sent. There were **10 HTTP attempts total, zero retries**; documentation
fetches are included conservatively in that ceiling. Each attempt was written
to an append-only local ledger **before** the request; a durable guard refuses
attempt 11. Requests started between 23:50 and 23:51 UTC on November 28.

| Attempt | Route | Parameters | Result |
| --- | --- | --- | --- |
| 1 | `api-docs/` | none | HTTP 200; Swagger HTML |
| 2 | `api-docs/swagger-ui-init.js` | none | HTTP 200; identifies v2 schema URL |
| 3 | `swagger.json` | none | HTTP 200; v2 OpenAPI JSON |
| 4 | `records/search` | `naId_is=28929106` | HTTP 200; one case, five objects |
| 5 | `records/search` | `naId_is=302531385` | HTTP 200; one case, 18 objects |
| 6 | `records/search` | `naId_is=302573581` | HTTP 200; one case, 36 objects |
| 7 | `records/search` | `naId_is=28929106`, `abbreviated=false`, `debug=true`, `sourceIncludes=*`, `digitalObjectCount=true` | HTTP 200; identical record; count five |
| 8 | `records/search` | `naId_is=302573581`, `abbreviated=false`, `debug=true`, `sourceIncludes=*`, `digitalObjectCount=true` | HTTP 200; identical record; count 36 |
| 9 | `records/parentNaId/302573581` | `abbreviated=false`, `debug=true`, `limit=100` | HTTP 200; exact total zero, empty hits |
| 10 | `contributions/` | `targetNaId=302573581`, `contributionType=tag`, `status=active`, `includeTotalCount=true` | **HTTP 504**; not retried |

The tag request intentionally avoided transcription/OCR requests. Its result is
**unknown**, not an empty tag set. The existing client discards HTTP-error bodies;
the failure receipt preserves status/error/parameters, but there is no saved
tag response body. There were nine successful response bodies, including six
successful metadata queries and three documentation fetches. Successful metadata
JSON payloads also reported `statusCode: 200`; outer HTTP success alone was not
treated as proof of payload success.

## Exact response differences and indicators

Let `R = body.hits.hits[0]._source.record`. For each of the three default case
queries, **the entire `_source` dictionary was equal to its saved counterpart**,
including `R`, all 59 digital objects, and `_source.metadata`. Differences outside
`_source` were changing search scores/sort scores and response date/content-length
values. There were no newly populated case or page-content fields.

For the two explicit full-field queries, `R` remained exactly equal to the
default response. New response paths were operational:

- `body.took`, `body.timed_out`, `body._shards.*`;
- `body.aggregations.digitalObjectCount.value` (5 and 36);
- top-level `meta`, containing the search engine request, connection and execution
  details. This is distinct from `_source.metadata`.

`sourceIncludes=*` produced server-side `_source.includes: ["record.*"]`, so
`body.hits.hits[0]._source.metadata` was **omitted in that variant**. The default
response is actually broader in that respect: it already retains source
`metadata.fileName`, `metadata.controlGroup`, `metadata.ingestTime`, and
`metadata.uuid`. These are ingestion provenance, not scan-content labels.

At `meta.request.params.body`, the debug response contains a JSON string. Parsing
it shows these `_source.excludes` in both full-field search probes:

```text
record.digitalObjects.extractedText
record.digitalObjects.otherExtractedText
record.digitalObjects.completeExtractedText
record.referenceUnits.mailCode
record.physicalOccurrences.referenceUnits.mailCode
```

These server exclusions explain why full response capture does not include
optional text or internal mail codes. They do not reveal a withheld photograph,
sketch, diagram, caption, region, or mixed-media classification field. No attempt
was made to bypass exclusions or enable text inclusion.

### Material-type facet clarification

`typeOfMaterials` is absent as a literal field in these case/object dictionaries,
but **already present** in saved response envelopes at
`body.aggregations.typeOfMaterials.buckets[].key`. Offline inspection of all
**50 saved exact-case responses** found only `Textual Records` buckets. The
debug query confirms the aggregation source:
`aggs.typeOfMaterials.terms.field = "record.generalRecordsTypes.keyword"`.
Thus the search parameter/facet is another view of existing case-level material
metadata, not additional page-level information missed by acquisition. This
clarifies the earlier audit's case/object-field finding without changing it.

### Content findings

Across the 59 unique live objects:

- `R.digitalObjects[].objectDescription` is always `Image provided by Fold3.`;
  `objectType` is JPG/JP2 format only. Neither identifies a photographed subject.
- `R.scopeAndContentNote`, `R.generalNotes`, and `R.subjects` remain absent.
  No `thumbnailUrl` or schema `extractedTextAccurracy` field appeared either.
- `R.generalRecordsTypes` remains `['Textual Records']`; physical media remain
  loose sheets/paper. These file-unit properties cannot classify enclosures.
- Recursive checks of live `_source` string values using
  `photo|sketch|diagram|drawing|illustrat|mixed.media|still.picture`
  (case-insensitive) found **zero explicit visual indicators**, at case and
  object levels. The observed key/value inspection supports that lexical result;
  it is not a claim about actual image contents or every possible synonym.

The child-description probe returned no subordinate records for Cincinnati.
Its **36 digital objects still exist inside the parent case**. This single
negative result does not establish that other cases have no child descriptions.

## Evidence, checks and recommendation

Probe files are separate from production acquisition and remain Git-ignored:

```text
data/experiments/nara-visual-metadata-api-probe-20261128/
  probe.py                 # manually sequenced client wrapper and attempt guard
  requests.jsonl           # ten pre-request attempt records
  *.response               # nine unchanged successful HTTP response bodies
  *.receipt.json           # ten status/parameter/hash receipts
  protected-before.json    # original evidence hashes, sizes, mtimes
  compare.py               # offline checks; makes no requests
  comparison.json          # field paths, comparisons, source hashes and ledger
  schema.pretty.json       # derived readable copy of downloaded specification
```

`comparison.json` SHA-256:
`b3a67d28906369446601b5ecbab653170bec6557526633bde11411fdd0364faa`.
Original Swagger JSON SHA-256:
`bf51585d32eec5acaca4d420bc8edbcdd80bd7bcbc4c6c4c096ec9e4fad6b6ef`.
Per-response hashes and exact saved-response bindings are in the receipts and
comparison. The debug response bodies remain local; operational connection
details are not copied into this report.

Executed checks:

- All nine successful bodies matched receipt hashes and byte counts. All ten
  attempts matched receipts; no retry or eleventh attempt occurred.
- Exact case IDs, single-hit totals, complete `_source` equality, full/default
  record equality, 59-object coverage and zero new record-field paths passed.
- **3,194 original files** retained SHA-256, size and nanosecond modification time
  under the source/acquisition/pilot/vision-review directories protected by the
  preceding audit, plus that audit's generator and manifests. No original
  acquisition record, checkpoint, review decision or experiment manifest changed.
- `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -p no:cacheprovider tests/test_nara_api.py -q`
  — **63 passed**, using offline fixtures/mocks.
- Offline evidence recheck, which does not repeat any live probe:
  `.venv/bin/python -B data/experiments/nara-visual-metadata-api-probe-20261128/compare.py`.

No production capture changes are justified by these results. Continue retaining
raw responses separately from normalized rows. A future metadata inspection
could expose populated notes, subjects or object descriptions in a derived view
without reacquiring or rewriting existing evidence. Community tags/comments
remain a separate, unverified possibility; no additional requests are recommended
as part of this exhausted budget.

The earlier 20-page experiment selection needs no revision from these probes.
Image-based classification remains necessary to establish photographs, drawings,
sketches or mixed content in those pages, with human reference inspection needed
to assess any model's results. No image downloads, OCR requests, Qwen inference,
database access, ingestion, embeddings, reindexing, service restarts,
infrastructure changes or production-code edits occurred.
