# Next10b Blue Book ingestion preflight — 2026-11-24

**GO for separately authorized controlled ingestion of exactly 36 pages.** All
36 pass the existing offline ingestion contract. The live Blue Book baseline
remains **93 pages, 118 parent vectors and 1,728 sentence vectors**. No ingestion,
embeddings, indexing, migrations, acquisition, OCR inference or rescoring ran.

Inspected `overview.md`, agent guidance, current acquisition/indexer/ingestion
code, the [acquisition report](bluebook-next-ten-acquisition-20261124.md), its
[48-object inventory](bluebook-sampling/bluebook-next10b-20261124.csv), raw API
responses and receipts, source JPGs, saved extractions/scores, approved catalog
selection, three historical ingestion contracts and live read-only SQL. Work
started on clean `main` at `9ca8429`; no application code change was needed.

| Scope | Eligible / expected new pages | Skipped holds | Blocked | Already indexed |
| --- | ---: | ---: | ---: | ---: |
| New eight-case contract, 41 objects | 36 | 5 | 0 | 0 |
| Two previously processed cases, seven objects | 0 | 5 | 0 | 2 |
| All 48 acquisition objects | **36** | **10** | **0** | **2** |

The 10 skipped pages are nine `needs_review` pages and one null-OCR page.
The two already indexed pages are excluded from the executable input. Eventual
execution of that input should insert **36 documents/pages/assets, skip zero
submitted documents and block zero**, with no updates to the existing 93.
Across the acquisition inventory, **12 objects are excluded**: ten holds and
two already indexed. Expected page total after successful authorized ingestion:
**129**. New chunk/vector counts require an actual authorized run; they were
not calculated through embedding or indexing here.

## Prepared inputs

New immutable, Git-ignored files are in
`data/derived/bluebook-next10b-20261124/`:

- `selected.csv`: exactly 36 saved `likely_usable` rows, retaining case/object
  IDs, catalog ordinals, filenames, catalog/API URLs and hash-bound evidence.
- `held.csv`: five review-held rows in the eight new cases, with explicit reasons.
- `prior-case-exclusions.csv`: both already indexed objects and the four review
  holds plus one null hold in cases 28969693 and 28938022. These seven objects
  remain covered by the existing `bluebook-next30-20261124/index.json` contract.
- `index.json`: existing `bluebook-expansion-v1` contract for the eight new cases,
  containing 36 page mappings, original normalized references, inline enriched
  normalized OCR records with individual hashes, and five explicit holds.

Keeping the two prior cases in their existing contract avoids resubmitting their
indexed pages or relaxing the adapter's full-case coverage checks. The prior
contract and both earlier contracts were revalidated; their combined identities
exactly equal the live 93-page set. All ten acquisition cases and 48 objects are
accounted for without changing the approved 50-case sample.

| Prepared artifact | SHA-256 |
| --- | --- |
| `held.csv` | `14127ac1d42fff59414fe031fca62f0e9204f6a835c4c3ee79c91179154b43c8` |
| `index.json` | `9a1c2b6e65a97c01e65549564ae4a18320bf5c9fd0b4d1b711400051f4453739` |
| `prior-case-exclusions.csv` | `68e7645b5dc88ce5c1483dd6924884a62215939f180a6d171c7603a88de39543` |
| `selected.csv` | `9f5b1a67f3494d5d8cc67fc92ded278e5020b72759214da62858840549c170fe` |

Source acquisition inventory SHA-256:
`9de249c967f11e9f0cd9cda8876e3064b0564f8005663a61dbe027dd476cf1ce`.
Original and metadata-enriched extractions remain separate. The new input retains
**30,111** OCR characters exactly, without correction, normalization of
source wording, new scoring or human-verification claims. Every selected page
remains **`unverified`**; `likely_usable` is a saved diagnostic classification,
not a transcription-accuracy attestation.

## Exact page disposition

Every eligible object maps to its own derived viewing PDF at **PDF page 1**.
Catalog ordinals remain separate `case_page_number` values, including gaps from
held pages. They are not printed page labels or an assertion of narrative order.

| Case NAID | Eligible object IDs (inclusive) | Catalog ordinals |
| --- | --- | --- |
| 28930261 | 28930262–28930266 | 1–5 |
| 28930378 | 28930380–28930383 | 2–5 |
| 28931893 | 28931896–28931898 | 3–5 |
| 28968597 | 28968598–28968602 | 1–5 |
| 28972175 | 28972176–28972178 | 1–3 |
| 28992917 | 28992918–28992922 | 1–5 |
| 28999208 | 28999209–28999213 | 1–5 |
| 28929257 | 28929258–28929263 | 1–6 |

| Case NAID | Excluded object | Catalog ordinal | Reason |
| --- | --- | ---: | --- |
| 28969693 | 28969694 | 1 | Already indexed; protected |
| 28969693 | 28969695 | 2 | Review hold: `broken_words` |
| 28969693 | 28969696 | 3 | Review hold: `broken_words` |
| 28938022 | 28938023 | 1 | Review hold: `repeated_artifacts` |
| 28938022 | 28938024 | 2 | Already indexed; protected |
| 28938022 | 28938025 | 3 | Review hold: `short_text` (three characters) |
| 28938022 | 28938026 | 4 | `null_text`; unavailable and unscored |
| 28930378 | 28930379 | 1 | Review hold: `repeated_artifacts` |
| 28931893 | 28931894 | 1 | Review hold: `repeated_artifacts` |
| 28931893 | 28931895 | 2 | Review hold: `broken_words` |
| 28972175 | 28972179 | 4 | Review hold: `short_text` |
| 28972175 | 28972180 | 5 | Review hold: `short_text` |

No hold was released; null OCR remains an acquired null response rather than a
request failure or an invitation to refetch.

## Offline validation and database protection

Reused `build_expansion`, `saved_quality`, `preflight_index`, acquisition receipt
validators and historical ingestion manifests. Checks passed for approved case
and complete object sets/order, catalog filenames/URLs, source image SHA-256,
signatures/dimensions/full decode, catalog URL byte proofs, exact metadata/OCR
request identities and receipts, original/enriched normalized hashes, decoded
source text and text hashes, saved score identities/default thresholds, safe
paths and page mappings. The public CSV agrees field by field with the immutable
acquisition inventory. No scoring function was called.

The existing indexer rebuilds the hash-bound contract before accepting inline
normalized records. Two complete builder/indexer validations agreed before
immutable publication. All three historical inputs also passed with every
indexed identity protected. No duplicate/conflicting case/object identity, stable
document ID, deterministic `CASE/OBJECT.derived.pdf` filename, original-image
hash or exact OCR-text hash was found within the 36 or against the existing 93.
This does not exclude visually similar scans or repeated narratives.

All 48 catalog/API image URL differences remain explicit. Existing proofs bind
catalog URLs to local bytes; API URL byte equivalence is untested. No direct PDF
URL was invented; existing document `source_url` values remain null. Derived
viewing PDFs will be labeled as local derivatives of original JPGs.

Connected only to **`127.0.0.1:5434/uap_bluebook_pilot`**, user `uap`, using libpq
`default_transaction_read_only=on`; verified `transaction_read_only=on` before
SELECTs. No application write connection was used.

| Database measure | Before and after |
| --- | ---: |
| Collections | 1 |
| Documents / pages / assets | 93 / 93 / 93 |
| Parent chunks / parent vectors | 118 / 118 |
| Sentence vectors | 1,728 |
| Processing runs / events | 6 / 0 |

All nine table fingerprints match before/after and the preceding acquisition
baseline, including page text, document/asset metadata and stored vectors.
All 93 document IDs match the collection/filename derivation; pages retain PDF
page 1 and `unverified` status, text matches stored provenance hashes, and all
93 stored PDF assets match their recorded hashes. **2,935** existing
protected files retained SHA-256, size and nanosecond mtime, including raw source
evidence, normalized/score files, receipts, prior contracts, assets and approved
sampling artifacts. New inputs/audit outputs are outside that protected snapshot.

**Focused tests: 137 passed, one database integration test skipped**, with Python
socket connections disabled, `UAP_TEST_DB=0`, offline model flags and pytest
cache/bytecode writes disabled. Suites: `test_bluebook_expansion.py`,
`test_bluebook_index.py`, `test_bluebook_acquire.py`, `test_nara_api.py`.
One existing Starlette/httpx deprecation warning remains. The separate real-data
validator disabled Python networking after connecting read-only SQL, and blocked
scoring, ingestion, image requests and PDF generation. No models were invoked.

Local audit evidence and the bounded preparation script are retained under
`data/acquisition/bluebook-50/audits/next10b-preflight-20261124/`:
`pre-files.json`, `prepare.py`, `readiness.json` and `repeat-cli.json`. Raw evidence, prepared inputs
and audit artifacts remain Git-ignored; only documentation is committed.

## Repeat offline preflight

From the repository root (no acquisition, ingestion or PDF generation):

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UAP_TEST_DB=0 \
.venv/bin/python -m uap_oracle.bluebook_expansion \
  --data-root /home/fausto/apps/uap-oracle/data \
  --inventory data/derived/bluebook-next10b-20261124/selected.csv \
  --held-inventory data/derived/bluebook-next10b-20261124/held.csv \
  --pilot-index data/derived/nara-api/02fe3c70895bd4488f62d5e7fea68dad87df4c59ca9e7096f9e971a2022d7683.json \
  --output /tmp/uap-oracle-bluebook-next10b/data/derived/pdfs \
  --prepare-index data/derived/bluebook-next10b-20261124/index.json
```

The documented repeat CLI completed successfully with identical immutable input:
**36 eligible, five skipped, zero blocked, zero already indexed**. The CLI separately validates the original 45-page pilot; its pilot
counts use historical manifest identities. The read-only SQL audit above
establishes the actual full 93-page baseline and the two indexed acquisition
objects. The five other holds remain in the prior contract, yielding the
48-object disposition above.

## Eventual controlled ingestion — not executed

Remaining technical input blockers for the 36: **none**. Actual ingestion still
requires separate authorization, a fresh baseline/non-overlap/hash check, and
verification of the existing BGE model/cache and asset configuration. Live model
operation and derived-PDF generation/rendering were deliberately not exercised.
No new visual transcription review or retrieval-accuracy measurement is claimed;
the acquisition report's source comparisons and OCR limitations still apply.

The indexer requires input/output trees to be separate; the CLI also requires
output under its working directory's `data/`. Use a separate staging directory,
without a branch or checkout. Only after authorization:

```bash
mkdir -p /tmp/uap-oracle-bluebook-next10b
cd /tmp/uap-oracle-bluebook-next10b
PYTHONPATH=/home/fausto/apps/uap-oracle/src PYTHONDONTWRITEBYTECODE=1 \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
UAP_MODEL_CACHE=/home/fausto/apps/uap-oracle/data/cache/fastembed \
UAP_ASSET_DIR=/home/fausto/apps/uap-oracle/data/assets \
DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
/home/fausto/apps/uap-oracle/.venv/bin/python -m uap_oracle.cli \
  index-bluebook-ocr \
  --index /home/fausto/apps/uap-oracle/data/derived/bluebook-next10b-20261124/index.json \
  --raw-root /home/fausto/apps/uap-oracle/data \
  --output data/derived/pdfs
```

That future command creates derived PDFs, writes the database and embeds text;
it was **not run** here. After authorization, verify 36 inserts, all prior 93
records/assets/vectors unchanged, all ten holds absent, page/citation/image
fidelity and an unchanged-input repeat skipping all 36. Measure resulting vector
counts rather than extrapolating them from pages. No migrations, service changes,
Qwen/retrieval changes or scoring-threshold changes are part of this preparation.
