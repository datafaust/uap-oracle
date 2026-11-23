# Single-case live acquisition canary — 2026-11-23

**Result: GO for separately authorized, staged acquisition of the remaining nine
cases.** The JP2 acquisition/metadata path passed; both object OCR responses were
acquired successfully but contained null text. This case is **not text-complete**
or ready for ingestion. No other case was acquired.

## Selection and execution

Selected **302537019**, NARA title “Dallas, Texas, [Blank] 1965,” from the
recommended first ten: two absent JP2 objects make it the smallest JP2 canary
exercising metadata, source images and object-level OCR. Reviewed the acquisition
and readiness reports, approved case/object CSVs, overview, implementation and
local inputs. Used the existing isolated worktree `/tmp/uap-oracle-bluebook-50`,
branch `feat/bluebook-50-case-sampling`, implementation commit `9a75a47` unchanged.

Before execution, the offline plan showed **2 missing images, 2 unacquired OCR
responses, 1 missing metadata response**, and no existing images requiring proof
GETs: **5 logical requests, at most 15 HTTP attempts**. These counts and the
selection were reported before live traffic.

Executed the existing manifest-driven `bluebook_acquire.execute()` with only
`['302537019']` and `verify_existing=True`, using `nara_api.fetch()` for API calls.
A local observer recorded request starts/statuses without headers or credentials,
enforced an exact five-URL allowlist and the 15-attempt/three-per-URL ceiling,
and captured pre/post file inventories. Transport limits/retries were unchanged:
one start per second, 60-second/30-MiB image bounds, 30-second/16-MiB API bounds,
at most three attempts and bounded server-directed waits.

## Requests and inventory

Live requests ran **23:18:26–23:18:31 UTC**. Each request below returned **HTTP
200 on attempt 1**: **5 total attempts, zero retries, zero request failures**.
Minimum observed start interval was **1.00017 seconds**.

| Order | Request | Result |
| --- | --- | --- |
| 1 | `records/search?naId_is=302537019` | Raw case metadata, 4,901 bytes |
| 2 | Approved catalog image URL ending `0053/images/0612.jp2` | Object 302537020, 949,390 bytes, 2824 × 4202 |
| 3 | `extractedText/302537019?objectId=302537020` | Raw OCR response, 114 bytes; `extractedText: null` |
| 4 | Approved catalog image URL ending `0053/images/0613.jp2` | Object 302537021, 971,046 bytes, 2864 × 4238 |
| 5 | `extractedText/302537019?objectId=302537021` | Raw OCR response, 114 bytes; `extractedText: null` |

Both original images remain **JP2**, without conversion, at
`data/acquisition/bluebook-50/images/302537019/<OBJECT>.jp2`. JP2 signatures,
required boxes, box lengths, codestream termination, dimensions and full native
PyMuPDF decoding passed during acquisition and again offline. Adjacent receipts
bind original filename, exact catalog URL, case/object ID, candidate ordinal,
dimensions, actual size, SHA-256, UTC acquisition time and verification method.

| Candidate catalog ordinal | Object ID | Original filename | Original-image SHA-256 |
| --- | --- | --- | --- |
| 1 | 302537020 | 0612.jp2 | `be860184c644a07cf911beb122b9d14b4d473a91734486cc8658d90d8e78d084` |
| 2 | 302537021 | 0613.jp2 | `d97a0ac83549fd98c45a2cac7088018de08eb9017620c7fc91847aa0f471c873` |

Live metadata agrees with the approved case, object order, filenames and URLs;
there were **zero API/catalog URL differences**. Ordinals remain catalog-array
candidates, not verified viewer, narrative, printed or derived-PDF page numbers.

All three raw API responses and their acquisition sidecars remain under
`data/raw/nara/api/{records,extracted-text}/`, preserving exact bytes, request
parameters, response hashes, identities, HTTP status and retrieval times.
Each OCR response has the matching case/object identity and
`page=1, limit=1, total=1`, with null text. Both are accurately
`unavailable / missing_text`, with text verification `unverified`: this records
absence of usable text in these responses, not a permanent NARA-wide absence.
Neither is still unacquired, an HTTP failure or an absent-object response.

## Completeness, preservation and checks

Before: **5 pending operations**, no local case images or API responses.
After: **3 completed** (metadata and two images), **2 unavailable** (OCR),
**0 failed, 0 pending, 0 further requests estimated**. Case state is
`unavailable`, preserving the OCR limitation despite complete request coverage.
The execution ledger is
`data/acquisition/bluebook-50/batches/6a28c7c441c5129996d85ac0af939115f3624dd06031020bf3ffd5bc540614da.json`.

- All **2,085 pre-existing files** retained identical SHA-256, size and mtime.
  Snapshot coverage: raw sources/API artifacts, derived evidence, assets,
  reference/manual transcriptions, pre-existing acquisition artifacts and every
  approved sampling artifact. Both approved CSV hashes remain those in the
  [acquisition report](bluebook-acquisition-20261123.md).
- There are **12 new operational files**: two images, two image receipts, three
  raw API responses, three API receipts, one ledger and one lock. All acquired
  objects belong to this case. Audit files are additional, separate local records.
- Actual execution/resume with networking disabled reused every completed and
  unavailable operation, made **zero requests**, and created no duplicate
  artifacts. All evidence bytes, sizes and mtimes were unchanged. Only the batch
  ledger mtime refreshed; its bytes/hash remained identical.
- The initial observer assertion also required the mutable ledger mtime to stay
  fixed, so it failed after the successful offline resume. Inspection isolated
  that expected checkpoint refresh; a corrected offline check passed. This was
  an audit assertion issue, with no source/provenance/integrity failure. Acquisition
  implementation and original observer were preserved.
- Focused offline checks, with sockets disabled and `UAP_TEST_DB=0`:
  `tests/test_bluebook_acquire.py tests/test_nara_api.py`: **94 passed**.
  Independent offline inventory revalidated image receipts, API receipt/hash
  pairs, manifest/catalog mappings, null OCR semantics and preservation/resume.

Machine-readable pre/post snapshots, request events, execution/resume results,
`verified-inventory.json`, `preservation.json`, `resume-check.json`, and observer/
verification scripts are retained locally under
`/home/fausto/apps/uap-oracle/data/acquisition/bluebook-50/audits/canary-20261123/`.
The dry-run summary's `live_requests_made: 0` describes that offline invocation;
the separate `requests.jsonl` and `request-summary.json` record the five live calls.
Large images and raw API/audit artifacts are not committed.

## Recommendation and limits

**GO for acquisition only**, in the previously recommended stages after separate
authorization; stop on mapping, integrity, provenance, authentication or budget
failures. There were no such failures here. Null OCR is handled correctly and
does not require automatic retries or inference. **No-go for ingestion of this
case** without a separately reviewed unavailable-text policy.

This live canary demonstrates real JP2 acquisition and validated null-OCR handling.
It does not demonstrate nonempty OCR for a new JP2, a new live JPG download,
remote verification of an existing JPG, retry/server-hold behavior or derived
PDF fidelity. Those remain review points in subsequent authorized stages.
The remaining nine cases were not executed. No database, ingestion, embedding,
reindexing, OCR inference/correction, retrieval, Qwen, evidence selection,
dependency, persistent service, Docker or Ollama changes were made.
