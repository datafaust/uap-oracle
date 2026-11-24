# Blue Book expansion ingestion preparation — 2026-11-24

**Offline preparation passes; ingestion still requires separate authorization.**
Continues `feat/bluebook-50-case-sampling` in its existing worktree. Reviewed the
[nine-case provenance audit](bluebook-nine-case-provenance-audit.md), its
[18-page inventory](bluebook-sampling/bluebook-18-provenance-20261124.csv), approved
case/object selections, acquisition adapter/receipts, repaired catalog, saved OCR
and normalized records, pilot manifests/index and existing indexer.

The [executed preflight report](bluebook-sampling/bluebook-18-preflight-20261124.json)
contains every case/object/page mapping and the protected pilot identities.

| Scope | Eligible | Skipped | Blocked | Already indexed* |
| --- | ---: | ---: | ---: | ---: |
| Expansion, 19 inventoried objects | 18 | 1 | 0 | 0 |
| Original pilot | 0 | 0 | 0 | 45 |
| Combined | 18 | 1 | 0 | 45 |

*“Already indexed” means protected by the historical, hash-bound pilot index and
its documented successful ingestion. No live database state was inspected.

| Case | Eligible object IDs | Catalog ordinals |
| --- | --- | --- |
| 28938894 | 28938895 | 1 |
| 28941920 | 28941921–28941924 | 1–4 |
| 28989289 | 28989290–28989298, 28989300–28989303 | 1–9, 11–14 |

Object **28989299**, case **28989289**, ordinal **10**, is explicitly held for
`null_text`. The preparation artifact retains its approved catalog identity,
original image path/hash (without claiming a remote byte proof), exact null OCR
response/hash/receipt and case metadata acquisition. Ordinals 11–14 remain intact.
Each eligible object maps to one derived viewing PDF, PDF page **1**, with its
separate catalog ordinal in `case_page_number`. No PDFs were generated here.

## Implementation and validation

The existing indexer now validates all input mappings before any file writes;
the fixed five-case/45-page count guard is replaced by exact unique object-set
coverage. The separate `bluebook-expansion-v1` preparation contract binds the
inventory, approved sample, repaired catalog and protected pilot index. It reuses
the acquisition adapter's safe paths, full-case metadata/order check, cached API
receipt validation, image decode/hash/receipt checks and the existing indexer's
raw-OCR reconstruction and text-hash checks. At ingestion preparation time, the
contract is rebuilt and compared before any derived PDF is written. Inline or
partial mappings require this contract; arbitrary omissions are rejected.

New metadata-enriched normalized records are stored **inside the new versioned
preparation JSON**, with individual hashes, original normalized paths/hashes and
complete source receipts. Old normalized files remain unchanged. Text remains
exactly **29,727 characters**, with **12 likely_usable / six needs_review** labels
read from the hash-bound inventory; no scoring or inference ran. OCR remains
`unverified` in page/document/asset provenance. Catalog and API image URLs remain
separate; direct document URLs remain null. Pilot collection, filenames, adapter
version and processing identities remain unchanged. Expansion/pilot overlap and
duplicate identities are rejected; eventual reruns use existing ingestion's
stable collection/case/object IDs and unchanged-input skip behavior.

Executed **126 passing tests, one database integration test skipped**, with
sockets disabled, `UAP_TEST_DB=0`, offline model flags, bytecode/cache writes off.
Focused cases cover receipts, mapping/ordinal/path/hash corruption, text fidelity,
pilot overlap, null holds, contract tampering, coverage, duplicate protection and
validation before output. Existing acquisition/API/indexer regressions passed.
Two real-data preflights were identical; all 18 expansion and 45 pilot pages
passed. **996 existing evidence/asset files** retained identical SHA-256, size and
nanosecond mtime across validation and preparation publication. Network, database,
embedding, sentence-indexing and PDF-generation functions were disabled in that
verification process. One existing Starlette/httpx deprecation warning remains.
No ingestion, database connection/write, embeddings, migrations, OCR inference,
rescoring, service changes, retrieval/Qwen changes or sample edits occurred.

## Commands

Use the existing environment and this worktree's source. Historical pilot paths
are relative to the original repository, so run the preflight from that directory:

```bash
cd /home/fausto/apps/uap-oracle
export PYTHONPATH=/tmp/uap-oracle-bluebook-50/src
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 UAP_TEST_DB=0
.venv/bin/python -m uap_oracle.bluebook_expansion \
  --data-root /home/fausto/apps/uap-oracle/data \
  --inventory /tmp/uap-oracle-bluebook-50/docs/bluebook-sampling/bluebook-18-provenance-20261124.csv \
  --case-manifest /tmp/uap-oracle-bluebook-50/docs/bluebook-sampling/bluebook-proposed-50.csv \
  --object-manifest /tmp/uap-oracle-bluebook-50/docs/bluebook-sampling/bluebook-proposed-pages.csv \
  --pilot-index data/derived/nara-api/02fe3c70895bd4488f62d5e7fea68dad87df4c59ca9e7096f9e971a2022d7683.json \
  --output /tmp/uap-oracle-bluebook-50/data/derived/bluebook-expansion-pdfs
```

This is a read-only dry run. It reports eligible/skipped/blocked/already-indexed
identities and exits nonzero on failure. A broken shared dependency blocks the
whole expansion batch; the error report lists every target as blocked rather than
allowing a partial import. Add
`--prepare-index data/derived/bluebook-expansion-20261124/index.json` to save the
immutable mapping/enriched-normalization artifact after both validations pass.
That artifact was saved in this task, SHA-256
`d7cb7e64413a154a46a70aec3153324ad5379c8dfe7aa22a610d9115474ebaae`.
Original evidence stays outside Git; no text or scans are redistributed here.

**Future ingestion only, after explicit authorization:** select/verify the intended
existing Blue Book database through `DATABASE_URL`. Do not run migrations or
start/restart services as part of this preparation. From the worktree, the
following command would create derived PDFs and invoke existing ingestion:

```bash
cd /tmp/uap-oracle-bluebook-50
PYTHONPATH=src /home/fausto/apps/uap-oracle/.venv/bin/python -m uap_oracle.cli \
  index-bluebook-ocr \
  --index /home/fausto/apps/uap-oracle/data/derived/bluebook-expansion-20261124/index.json \
  --raw-root /home/fausto/apps/uap-oracle/data \
  --output data/derived/bluebook-expansion-pdfs
```

Remaining gates: authorization and verification of the intended database/model
configuration before actual ingestion; no live duplicate-state or embedding /
chunk creation check is claimed here. Technical provenance blockers for these
18 JPGs are cleared. Six review flags and all OCR uncertainty remain. The held
null object and broader JP2 ingestion support remain outside this expansion;
neither blocks its 18 text-bearing pages. The approved 50-case sample is unchanged.
