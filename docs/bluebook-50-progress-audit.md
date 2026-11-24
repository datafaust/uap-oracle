# Blue Book 50-case progress audit — 2026-11-24

> Historical 63-page audit. The [current reconciliation and reproduction command](bluebook-approved-ocr-completion-20261124.md) supersede the counts and commands below. The linked 381-object CSV now reflects the current database and evidence.

**The approved sample contains 50 cases / 381 catalog objects: 63 indexed pages,
318 unindexed objects, and no cached text-bearing pages awaiting ingestion.**
The sample is unchanged. This is a read-only local evidence and PostgreSQL audit;
no NARA request, acquisition, OCR inference, rescoring, ingestion, embedding,
migration, container/service change or deployment occurred.

## Reconciled state

| Measure | Count |
| --- | ---: |
| Fully indexed cases (every approved object indexed) | 7 |
| Partially indexed cases | 1 |
| Not indexed cases | 42 |
| Indexed source pages / documents / derived PDF assets | 63 / 63 / 63 |
| Parent chunks / parent vectors / sentence vectors | 86 / 86 / 1,335 |
| Original images available | 280 (278 JPG, 2 JP2) |
| Available images with validated cached URL/byte proof | 65 |
| Available images requiring provenance verification | 215 |
| Missing source images | 101 (18 JPG, 83 JP2) |
| Case metadata API responses available / missing | 9 / 41 |
| Case records available from repaired catalog | 50 |
| Object OCR responses acquired / not acquired | 84 / 297 |
| Acquired OCR with text / confirmed null text | 63 / 21 |
| Saved text classifications: likely_usable / needs_review | 56 / 7 |
| Objects without saved scoring classification | 318 (21 null + 297 unacquired) |
| Unindexed cached text pages / immediately eligible pages | 0 / 0 |

Checksums of the three fixed inputs:

- Approved cases: `091c847c875227ed94ebb2ed7654a3475076de082b73183ae7b23ca66dc50b75`
- Approved objects: `5aee391cb04af8da985ef8338bc5b7c23f14d4394ef6188fe0b7bad4350a7515`
- Local repaired catalog: `d9f482c5b8570cc61fe73bfdf764be2722960d0532962d60a28e22d80d84205a`

The [page inventory](bluebook-sampling/bluebook-50-progress.csv) has exactly one row
per approved object, with case title/year/count and case status repeated on each
row. It records catalog ordinal, object identity/URL, local image/hash/proof,
metadata availability, raw OCR/hash/text hash, saved score/hash, live document and
asset IDs, vector counts, blockers and recommended batch. Evidence paths are
relative to `data/`; missing image paths indicate the expected destination, not
an existing file. `api_available` means a validated exact-request response;
`catalog_only` means the case record exists locally but its API response is missing.
`verified` concerns cached source-image URL/byte provenance, not OCR accuracy.
All acquired OCR remains **unverified transcription**, including indexed text.
A derived PDF has page **1**; `case_page_number` preserves the separate catalog
ordinal. No direct document URL is inferred from a collection or case URL.

## Indexed cases and explicit holds

Fully indexed cases are **28929106 (5), 28930727 (14), 28938318 (2),
28938894 (1), 28941920 (4), 28974949 (14), and 29000814 (10)**.
Case **28989289** is partially indexed: **13/14**, preserving ordinal **10**,
object **28989299**, as a null-text hold. Its image exists but lacks a URL/byte
proof; the other 13 images have proof and are indexed. It is not a complete case.

The remaining confirmed null-text objects are **302531386–302531403**
(case **302531385**, 18 missing JP2 images, missing API metadata) and
**302537020–302537021** (case **302537019**, two verified JP2 images and API
metadata already saved). Null OCR is known unavailable in the saved response,
not a failed request, an unacquired response, or proof of permanent remote absence.
Do not refetch these 21 responses merely to repeat the same acquisition.

Reconciliation identities: **381 = 63 indexed + 21 null + 297 unacquired OCR**;
**381 = 65 verified images + 215 unverified images + 101 missing images**;
**50 = 7 fully indexed + 1 partial + 42 not indexed**. The 65 verified images
include the two null-text Dallas pages, demonstrating why acquisition completion
must not be counted as indexing completion.

## Recommended acquisition batches

Use existing explicit case selection and cached receipts; never rerun a sampler.
The ordering favors existing JPGs and smaller complete cases. All approved cases
remain included, including later years and larger cases. “Potential pages” is an
upper bound on additional text pages after acquisition and validation, not a
prediction that NARA OCR exists or that text will pass review. No currently
unindexed page has text in hand.

| Batch | Cases | Objects | New images | Verify existing images | Metadata requests | OCR requests | Potential new text pages | Logical requests | Max HTTP attempts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 — next | 10 | 35 | 0 | 35 | 10 | 35 | 0–35 | 80 | 240 |
| 2 | 10 | 53 | 0 | 53 | 10 | 53 | 0–53 | 116 | 348 |
| 3 | 10 | 72 | 0 | 72 | 10 | 72 | 0–72 | 154 | 462 |
| 4 | 10 | 137 | 83 | 54 | 10 | 137 | 0–137 | 284 | 852 |
| 5 — held, defer | 3 | 34 | 18 | 1 | 1 | 0 | 0 | 20 | 60 |
| Total incomplete cases | 43 | 331 | 101 | 215 | 41 | 297 | 0–297 | 654 | 1,962 |

The last row's 331 objects include **13 already indexed** pages of the partial
case; only **318** objects remain unindexed. Seven fully indexed cases require
zero requests. Batch 5 contains 21 null-text objects and those 13 indexed pages;
its 20 requests are the current tool's full-case source-completion budget,
**not recommended immediate traffic**. Defer them until a separate text strategy
is authorized. Batches 1–4 cost **634 logical requests** in total. Budgets assume
unchanged cached files, no conflicts, one successful request per missing response
or image, and one proof GET per existing unverified image. The existing transport
allows up to three attempts per request; no request was made during this audit.
A proof GET transfers bytes even when it reuses the existing local image file.

Exact case selections (also assigned in the CSV):

1. **Next batch:** `28956536, 28957037, 28969693, 28987854, 28990390,
   28938022, 28958774, 28963873, 28974395, 28997751`.
   All 35 JPGs already exist; acquire 10 metadata and 35 OCR responses and verify
   35 source associations. Budget **80**, with **0–35** potential pages.
2. `28930261, 28930378, 28931893, 28968597, 28972175, 28992917, 28999208,
   28929257, 28930019, 28935874`.
3. `28954855, 28987735, 28933484, 28956631, 28966741, 28978411, 28987982,
   28986678, 28993025, 28934119`.
4. `28938375, 28992969, 28964795, 28995906, 28995042, 302559509, 302581593,
   28983568, 302546614, 302573581`.
5. Held follow-up: `28989289, 302537019, 302531385`.

## Blockers, discrepancies and limits

- **297 objects have unknown OCR availability.** Acquiring those responses first
  can avoid unnecessary source-proof traffic for null pages. Existing `--ocr-only`
  and `--provenance-only` scopes support staging. The table conservatively budgets
  full-case completion; text-only source work may cost less after availability is
  known. No local fallback OCR is inferred to exist for unacquired responses.
- **215 existing images lack proof**, and 101 images are absent. Filename/order
  agreement and a local hash alone do not establish a verified source association.
  All 41 missing metadata responses have catalog records; they are not missing
  cases. Validate full object ordering and retain API/catalog URL differences.
- **21 null pages need a separately authorized text strategy** before they can
  be indexed; acquiring their images alone will not unblock them. Preserve holds
  and ordinals. Future JP2 ingestion additionally needs an adapter/fidelity review;
  the tested expansion used JPGs. Null responses are not scored as poor text.
- **Saved quality labels are diagnostics, not human validation.** Seven indexed
  pages are `needs_review`; all 63 indexed texts remain `unverified`. Source/text
  accuracy and narrative page order were not newly reviewed visually here.
- The approved CSV is a historical snapshot: acquisition counts and
  `reported_indexed...snapshot_only` labels are stale. The 18-page expansion is
  live and the Dallas canary is acquired but not indexed. Historical nine-case
  assessments/checkpoints also predate later requests. Current validated artifacts
  and SQL take precedence; no old evidence or manifest was rewritten.
- The overview's exploratory **51 folders / 309 JPGs** is a different sample,
  not the approved **50 cases / 381 objects**. Extra local cases/files do not
  expand this audit. No case/object/count/title inconsistency requiring sample
  replacement was found. Alternative API image URLs remain distinct from the
  catalog URLs whose bytes were historically verified. **64 objects across eight
  API-acquired cases have URL differences**; remote equivalence was not tested.
- Initial tracked files were clean on `main`; two pre-existing untracked files,
  `scripts/catalog-export-597821.json` and `scripts/encounter-atlas-bluebook.csv`,
  were left untouched and excluded. Fetched `origin`, fast-forward-checked `main`
  at `f68c8693c61d6c114441c65f3441f8db87cd7d33`, then created the requested branch.
  The saved deployed-revision record matches that main commit. This audit verifies
  the requested port-5434 database baseline, not a new live API retrieval run.

## Reproduce and verify

From the repository root, using existing dependencies and local evidence:

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 \
TRANSFORMERS_OFFLINE=1 UAP_TEST_DB=0 \
.venv/bin/python scripts/audit_bluebook_50.py
```

The [audit script](../scripts/audit_bluebook_50.py) compares the committed CSV
with a fresh reconstruction. `--write` regenerates only that CSV. Its single
explicit database target is `127.0.0.1:5434/uap_bluebook_pilot`, user `uap`, with
`default_transaction_read_only=on`, verified before SELECTs. It validates all 50
case/object selections against the repaired catalog, local sample metadata,
exact-request API receipts, image hashes/full decode/proofs, saved score hashes,
and the 45-pilot/18-expansion identity sets. Indexed text, source ordinals,
asset hashes and per-document vector counts must agree. It reads existing
classifications without scoring. Python network connections are disabled after
opening the read-only local SQL connection.

Successful reconstruction preserved **1,597 evidence/asset files** byte-for-byte,
with identical sizes and mtimes. Inventory SHA-256:
`b9e9e2cc142ff9fa8c0f293b21734408d8c17ba6b4dea6812898eb0d2a3f8616`.
Before/after fingerprints cover evidence bytes, sizes and mtimes, and every row
of all nine Blue Book database tables. The script fails on changes or CSV drift.
Its JSON stdout supplies exact input hashes, database counts/fingerprints and
computed batch budgets. It invokes no acquisition execution or checkpoint writer.
Offline acquisition/API regression checks passed: **102 tests**, sockets disabled,
`UAP_TEST_DB=0`, bytecode and pytest caches disabled. `git diff --check` passed.
