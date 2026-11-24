# Next ten Blue Book cases — 30-page ingestion preflight

Executed 2026-11-24 UTC on `feat/bluebook-50-progress-audit`, following the
[acquisition report](bluebook-next-10-acquisition.md).
**GO for separately authorized controlled ingestion of exactly 30 selected pages.**
Offline provenance/indexer validation passed: **30 eligible, five explicitly
skipped, zero blocked, zero already indexed in this new batch**. All 63 existing
indexed pages remain protected and unchanged. No ingestion or embeddings ran.

## Prepared inputs and provenance

Created three new Git-ignored files under
`data/derived/bluebook-next30-20261124/`:

- `selected.csv`: exactly the 30 saved `likely_usable` pages and their original
  case/object/catalog ordinals, catalog/API URLs, image and API receipts,
  original/enriched extraction references, saved score references and hashes.
- `held.csv`: four saved `needs_review` pages and one null page, with explicit
  exclusion reasons and their existing evidence references. Their source records
  remain intact.
- `index.json`: the existing `bluebook-expansion-v1` ingestion contract, containing
  ten case mappings, 30 page mappings, metadata-enriched normalized records and
  individual hashes, with all five holds retained separately.

| Prepared artifact | SHA-256 |
| --- | --- |
| `held.csv` | `9f57229850521728928bc4f4084b4e016ebc03ab9d7bf8039c526b81824c6d2e` |
| `index.json` | `a92242a3fb9609f1e32044c5c41ca2b3b65708cecbf8feb732b068a232783305` |
| `selected.csv` | `b5fede765c6e071d88c532c46df9cb876eed74752b55dc7ac250d7987d3d9182` |

Selection comes from the acquisition's immutable 35-page inventory, SHA-256
`e692eb8c9de567c1f39c995abef496f2def73f53274ec837644856f68de8bfb1`.
The 30 texts total **26,287 characters**, unchanged from NARA OCR, and remain
**`unverified`**. Existing unenriched/enriched extraction artifacts and saved
scores were checked against raw responses; no extraction output was overwritten,
no transcription corrected and no scoring/inference performed. Normalized records
were reconstructed in memory using the existing acquisition adapter and copied
into the new index, retaining original raw/normalized provenance.

Validated all ten case NAIDs, full approved catalog object sets/order, filenames,
metadata receipts, exact OCR request identities, image SHA-256/full decode/source
proofs, original/enriched extraction hashes, exact text hashes and saved score
provenance. Saved thresholds agree with existing defaults; they were not changed.
All 35 known API/catalog image-URL differences remain separate. Catalog URL bytes
are proven by the existing receipts; API URL byte equivalence is not asserted.
No collection or case URL is used as a direct original PDF URL.

## Eligible pages

Each object maps to one derived viewing PDF at PDF page **1**. The distinct
`case_page_number` below retains its original catalog ordinal, including gaps;
no source pages are renumbered to close exclusions. All rows are `likely_usable`
and `unverified`. Blockers for these 30 pages: **none**.

| Case NAID | Object ID | Catalog / case page | Derived PDF page |
| --- | --- | ---: | ---: |
| 28938022 | 28938024 | 2 | 1 |
| 28956536 | 28956537 | 1 | 1 |
| 28956536 | 28956538 | 2 | 1 |
| 28956536 | 28956539 | 3 | 1 |
| 28957037 | 28957038 | 1 | 1 |
| 28957037 | 28957039 | 2 | 1 |
| 28957037 | 28957040 | 3 | 1 |
| 28958774 | 28958775 | 1 | 1 |
| 28958774 | 28958776 | 2 | 1 |
| 28958774 | 28958777 | 3 | 1 |
| 28958774 | 28958778 | 4 | 1 |
| 28963873 | 28963874 | 1 | 1 |
| 28963873 | 28963875 | 2 | 1 |
| 28963873 | 28963876 | 3 | 1 |
| 28963873 | 28963877 | 4 | 1 |
| 28969693 | 28969694 | 1 | 1 |
| 28974395 | 28974396 | 1 | 1 |
| 28974395 | 28974397 | 2 | 1 |
| 28974395 | 28974398 | 3 | 1 |
| 28974395 | 28974399 | 4 | 1 |
| 28987854 | 28987855 | 1 | 1 |
| 28987854 | 28987856 | 2 | 1 |
| 28987854 | 28987857 | 3 | 1 |
| 28990390 | 28990391 | 1 | 1 |
| 28990390 | 28990392 | 2 | 1 |
| 28990390 | 28990393 | 3 | 1 |
| 28997751 | 28997752 | 1 | 1 |
| 28997751 | 28997753 | 2 | 1 |
| 28997751 | 28997754 | 3 | 1 |
| 28997751 | 28997755 | 4 | 1 |

## Skipped pages and exact reasons

These are deliberate exclusions from this ingestion batch, not failed acquisition
or missing provenance. Their images, raw OCR responses, scores where applicable,
normalized records and receipts are preserved. No retry is scheduled.

| Case NAID | Object ID | Catalog page | Exclusion reason |
| --- | --- | ---: | --- |
| 28938022 | 28938023 | 1 | `needs_review`: saved diagnostic repeated_artifacts |
| 28938022 | 28938025 | 3 | `needs_review`: saved diagnostic short_text |
| 28938022 | 28938026 | 4 | `null_text`: acquired response contains null OCR; no score |
| 28969693 | 28969695 | 2 | `needs_review`: saved diagnostic broken_words |
| 28969693 | 28969696 | 3 | `needs_review`: saved diagnostic broken_words |

The null page stays unavailable and unscored. The three-character OCR on object
28938025 remains `needs_review`, without relabeling or correction. Saved quality
labels are diagnostics, not human transcription attestations. Only one page of
case 28938022 and one of case 28969693 is selected; their other objects remain
explicit holds. No selected page is blocked by those intentional gaps.

## Indexer compatibility and duplicate protection

The existing expansion builder previously permitted only the historical null hold
28989289/28989299 and rejected other case omissions. Added optional
**`--held-inventory`** to that same builder. Its contract hashes the hold CSV along
with the selected CSV, approved case/object manifests and protected pilot index.
In this opt-in mode, all selected pages must have saved, hash-bound
`likely_usable` scores, and held pages must have saved `needs_review` diagnostics
or confirmed null OCR with matching reasons. Missing/overlapping/foreign holds,
score mismatches and arbitrary omissions fail closed. The existing 18-page
contract still reconstructs identically; its historical null hold is unchanged.

No indexer, retrieval, Qwen, scorer or dependency change was needed. The existing
indexer validates the new contract by rebuilding it before accepting mappings.
It binds exact text, source images and receipts, using the same collection
`nara-597821-ocr-pilot`, deterministic `CASE/OBJECT.derived.pdf` names and stable
document IDs. Inline/partial mappings remain subject to the expansion contract.

Against both local historical ingestion manifests and live read-only SQL:
**zero overlaps/conflicts** by case/object identity, stable document ID or filename;
**zero duplicate original-image hashes or exact OCR-text hashes** within the new
30 or between them and the existing 63. This does not rule out near-duplicate
scans/narratives. Two repeated builder/indexer preflights were identical, followed
by two identical full offline CLI preflights, including immutable index publication.
No PDF output was generated.

**Output-path restriction:** the indexer requires original input and derived PDF
output trees to be separate, while the ingestion CLI requires output under its
working directory's `data/`. With original input rooted at this repository's
entire `data/`, a same-root PDF output would be rejected. Use the separate
non-repository staging working directory in the eventual command below. All new
contract/source paths are absolute. No branch or checkout is created there.
There are no remaining mapping gaps for these 30 JPG pages. Derived-PDF rendering
and live model/cache operation were not exercised in this preparation.

## Read-only database readiness and already indexed pages

Explicit target: **`127.0.0.1:5434/uap_bluebook_pilot`**, user `uap`, collection
`nara-597821-ocr-pilot`. Connected directly with
`default_transaction_read_only=on` and verified `transaction_read_only=on`.
No application write-capable connection was used.

| Current measure | Verified count |
| --- | ---: |
| Collections | 1 |
| Documents / source pages / derived PDF assets | 63 / 63 / 63 |
| Parent chunks / parent vectors | 86 / 86 |
| Sentence vectors | 1,335 |
| Processing runs / events | 4 / 0 |

Already-indexed baseline (inclusive ranges enumerate every protected object):

| Case NAID | Already indexed object IDs | Pages | Protected set |
| --- | --- | ---: | --- |
| 28929106 | 28929107–28929111 | 5 | Original pilot |
| 28930727 | 28930728–28930741 | 14 | Original pilot |
| 28938318 | 28938319–28938320 | 2 | Original pilot |
| 28974949 | 28974950–28974963 | 14 | Original pilot |
| 29000814 | 29000815–29000824 | 10 | Original pilot |
| 28938894 | 28938895 | 1 | Prior expansion |
| 28941920 | 28941921–28941924 | 4 | Prior expansion |
| 28989289 | 28989290–28989298, 28989300–28989303 | 13 | Prior expansion |

The original 45-page manifest and prior 18-page expansion both pass the existing
preflight with their identities classified as already indexed. Together they
exactly equal the live 63-page identity set. Every existing document's stable ID
agrees with its collection/filename, and all existing pages retain PDF page 1
and `unverified` extraction status. The historical null object 28989299 remains
outside that indexed set and is not part of this new batch.

Before/after fingerprints of all nine Blue Book tables match, and also match the
preceding acquisition baseline. **All 2,630 pre-existing protected files** retained
identical bytes, SHA-256, sizes and mtimes across preparation. This covers raw and
derived evidence, assets, acquisition receipts/checkpoints, reference/manual
transcriptions, approved sampling files and the two pre-existing untracked source
files under `scripts/`. Only the three prepared inputs and separate ignored audit
files were added. Approved manifests and earlier evidence remain unchanged.

Focused offline checks: **137 passed, one database integration test skipped**
(`test_bluebook_expansion.py`, `test_bluebook_index.py`,
`test_bluebook_acquire.py`, `test_nara_api.py`). Sockets were disabled,
`UAP_TEST_DB=0`, bytecode/cache writes disabled and model offline flags set.
Coverage includes explicit review/null holds, preserved ordinals after a hold,
score/threshold/identity corruption, missing or overlapping holds, altered
normalized text, contract tampering, prior pilot protection and provenance.
The skipped test writes integration fixture data and was deliberately not enabled.
One existing Starlette/httpx deprecation warning remains.

Local evidence: `data/acquisition/bluebook-50/audits/next30-preflight-20261124/`
contains the preparation observer, source preservation snapshot/results,
`preflight.json`, `database-preservation.json` and two CLI dry-run outputs.
Python network, ingestion, embedding, PDF generation and scoring entry points
were disabled during the real preflight; SQL used the existing read-only libpq
connection only. No NARA requests, downloads, OCR inference, rescoring,
database writes, migrations, service changes or deployment occurred.

## Reproduce the offline preflight

Run from the repository root; the historical pilot contains relative paths.
The prepared CSVs and source evidence must remain available locally:

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 \
TRANSFORMERS_OFFLINE=1 UAP_TEST_DB=0 \
.venv/bin/python -m uap_oracle.bluebook_expansion \
  --data-root /home/fausto/apps/uap-oracle/data \
  --inventory data/derived/bluebook-next30-20261124/selected.csv \
  --held-inventory data/derived/bluebook-next30-20261124/held.csv \
  --pilot-index data/derived/nara-api/02fe3c70895bd4488f62d5e7fea68dad87df4c59ca9e7096f9e971a2022d7683.json \
  --output /tmp/uap-oracle-bluebook-next30/data/derived/pdfs \
  --prepare-index data/derived/bluebook-next30-20261124/index.json
```

Expected batch result: **30 eligible / five skipped / zero blocked / zero already
indexed**; original-pilot result: **45 already indexed**. The CLI's already-indexed
pilot classification uses the protected manifest; the separate read-only SQL
audit recorded above establishes the actual current database state.

## Eventual controlled ingestion — not executed

Only after separate ingestion authorization: recheck the read-only 63-page
baseline, candidate non-overlap, prepared index hash and current code; verify the
existing BGE model/cache and desired asset directory. The new optional-hold code
must be used, so `PYTHONPATH` explicitly points at this branch's source. This
command would create the 30 derived PDFs and invoke ingestion with existing
chunking and embeddings; it does not migrate or restart services:

```bash
mkdir -p /tmp/uap-oracle-bluebook-next30
cd /tmp/uap-oracle-bluebook-next30
PYTHONPATH=/home/fausto/apps/uap-oracle/src PYTHONDONTWRITEBYTECODE=1 \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
UAP_MODEL_CACHE=/home/fausto/apps/uap-oracle/data/cache/fastembed \
UAP_ASSET_DIR=/home/fausto/apps/uap-oracle/data/assets \
DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
BLUEBOOK_DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:5434/uap_bluebook_pilot \
/home/fausto/apps/uap-oracle/.venv/bin/python -m uap_oracle.cli \
  index-bluebook-ocr \
  --index /home/fausto/apps/uap-oracle/data/derived/bluebook-next30-20261124/index.json \
  --raw-root /home/fausto/apps/uap-oracle/data \
  --output data/derived/pdfs
```

Check derived-PDF/source fidelity before exposing any resulting pages. After a
separately authorized import, expect **93 source pages** if all 30 succeed;
new chunk/vector counts must be measured, not inferred from page count. Verify
all prior 63 records/assets/text/vectors unchanged, all five new holds absent
from indexing, and an unchanged-input repeat skips the 30 new pages. This task
stops at prepared inputs and offline/read-only validation.
