# Full local FAA corpus import — 2026-11-08

Imported all 575 supplied PDFs, matching the NARA series metadata's item count.
The index now holds 575 documents/assets, 576 pages/chunks/parent embeddings and
2,246 sentence embeddings. No import failures. An unchanged-input rerun skips
all 575 without modifying document data. This reconciles the supplied local
files with the collection count; no ZIP/item-level remote manifest was supplied.

## Inputs and inventory

Inspected the configured directory `data/raw/nara/493468575/pdfs` and metadata
`data/raw/nara/493468575/catalog-export-493468575.json`. Actual metadata is a
one-record JSON list, series NAID 493468575, with itemCount 575. It remains
collection metadata, not a per-file catalog. Original JSON is retained unchanged.

All 575 files have distinct original-byte SHA-256 hashes, valid PDF headers and
open successfully in PyMuPDF. There are 574 single-page PDFs and one two-page
PDF (`237UAP00115.pdf`), totaling 576 pages. Native text exists on every page;
none triggers the current under-12-word OCR fallback. This exercises native
extraction, not real scanned-page OCR; the existing controlled OCR fixture is
the separate evidence for fallback behavior.

The database initially contained 176 documents; all source filenames/hashes
matched those inputs. There were 399 new files and no changed or missing old
files. Every original document/page/chunk/vector/asset row remains unchanged
after expansion, verified through scoped table fingerprints. Original files
were not rewritten.

One new narrative, `237UAP00153.pdf`, is 2,672 characters and splits into two
chunks under the current 2,000-character policy. This is the only new layout/
length anomaly detected by the inventory; the previously known two-page,
unknown-layout and missing-narrative cases remain preserved.

## Staged checkpoint and repeatability

Selected 75 new files: all anomalous/long reports, five shortest and five
longest narratives, then samples spread over the remaining filenames with
deterministic fill. Saved the exact manifest before ingesting. Used the existing
importer with canonical source-relative PdfInput names; no temporary directory
prefix was introduced into document identities.

| Stage | Processed | Skipped | Failed | Documents after stage |
|---|---:|---:|---:|---:|
| Representative batch | 75 | 0 | 0 | 251 |
| Batch repeat | 0 | 75 | 0 | 251 |
| Full-directory import | 324 | 251 | 0 | 575 |
| Full repeat | 0 | 575 | 0 | 575 |

Run IDs:

- Batch: `0184ff3f-8b63-4390-859f-c1c8d1458d49`.
- Batch repeat: `70f985dc-7444-4a1d-9182-b5b0cf117a71`.
- Full: `95e54225-0acd-4b48-bd69-da230e16b686`.
- Full repeat: `df3860e9-5c18-4c53-8747-b143d732c4af`.

Both repeat checks compare fingerprints of collection/document/page/chunk/
embedding/sentence/asset data. Processing-run audit rows are intentional
additions. A local export of pre-import table records and the original
176-document anchor fingerprints were saved before writes.

## Integrity and source review

At both checkpoints, all currently imported documents were audited against the
inventory: PDF hashes/sizes/page counts, stored page hashes versus fresh native
inventory text, asset hashes, complete parent reconstruction from page spans,
embedding model/revision/dimension, sentence identities, original substring
offsets and page spans. All 575 final documents pass these checks. Every page
has native extraction status `ok`. The original raw Latitude values stored in
document metadata match the parser's unchanged source values; original labels
remain available in page text/PDFs, with no longitude relabeling.

Visually compared original PDFs with stored text for 00153 (long report), 00163
(short report), 00374 (extended sensor/alert account) and 00550 (Washington
Operations Center layout with repeated Latitude labels). Stored source
inconsistencies in the long aircraft list remain verbatim. No coordinates,
reported altitudes, dates or observational assertions were corrected.

Source-span selections total 575 narrative spans, one unknown-layout full-page
span and one missing-narrative full-page span. That count exceeds documents
because the long page is divided and the two-page report retains both pages.

Three new original-asset routes (00153, 00163, 00550) served HTTP 200 with correct
PDF hashes. A batch vector-search smoke returned five passages and all five
asset URLs served PDFs. These are functional checks, not scored benchmark hits.

Distinct PDF hashes do not mean distinct encounters: diagnostic casefolded,
whitespace-collapsed narrative text has 11 repeated-text groups and 13 extra
document entries beyond their first members. No documents were merged or
discarded, and text equality alone is not treated as verified event identity.

## Concrete token-length limitation discovered

Ingestion and source-integrity checks passed, but the long report exposes an
existing limitation of character-based splitting and punctuation-based sentence
representations:

| Representation in 00153 | Untruncated BGE tokens | Current tokenizer active tokens |
|---|---:|---:|
| First 2,000-character parent chunk | 732 | 512 |
| Long sentence within that chunk | 599 | 512 |

Original page/chunk/sentence text is intact, but those two embedding inputs are
truncated by the existing tokenizer. No other parent/sentence representation
exceeds 512 tokens in the final index. Dimension/model identity checks alone
do not establish complete embedding input coverage.

A focused query, “reports listing multiple aircraft sightings of a balloon with
a basket”, returns vector results with HTTP 200, but its ten-candidate MiniLM
search returns HTTP 422: a retrieved query/parent pair exceeds 512 tokens. A
representative pair for the first parent is 740 tokens. The guard correctly
refuses to silently truncate reranking evidence. The actual frozen 50-question
full-corpus benchmark has **zero** errors, so this limitation did not cause an
error in that measured run. It remains a real issue for other searches.

After the batch source/idempotence checks passed, completed the authorized
full import and frozen measurement with this limitation recorded. No chunking,
sentence, model or reranker settings were changed to mask it. A subsequent
general token-aware representation change needs separate versioning and
evaluation; this report does not declare all text fully represented by vectors.

## Handoff and artifacts

The [full-corpus 50-question benchmark](../benchmarks/baseline-011-full-575.md)
compares unchanged settings/labels against the 176-PDF baseline. No application
implementation, defaults or benchmark labels changed. No application test suite
was rerun; actual inventory/import/repeat/citation audits and functional checks
are recorded here. Git excludes bulk inputs, assets, model caches and artifacts.

- [Inventory and native-page diagnostics](../benchmarks/results/full-corpus-575/20261108T181156300944Z/inventory.json)
- [Exact batch manifest](../benchmarks/results/full-corpus-575/20261108T181156300944Z/batch-manifest.json)
- [Batch import/audit/repeat](../benchmarks/results/full-corpus-575/20261108T181156300944Z/batch-audit.json)
- [Full import/audit/repeat](../benchmarks/results/full-corpus-575/20261108T181156300944Z/full-audit.json)
- [Batch smoke and token-limit reproduction](../benchmarks/results/full-corpus-575/20261108T181156300944Z/batch-smoke.json)
- [Final token scan, repeated narratives and asset checks](../benchmarks/results/full-corpus-575/20261108T181156300944Z/post-import-checks.json)
- [Checkpoint script](../benchmarks/diagnostics/full_corpus/ingest_checkpoint.py)

The existing CLI accepts the actual input paths:

```sh
uv run uap inventory --pdf-dir data/raw/nara/493468575/pdfs \
  --metadata data/raw/nara/493468575/catalog-export-493468575.json
uv run uap ingest --pdf-dir data/raw/nara/493468575/pdfs \
  --metadata data/raw/nara/493468575/catalog-export-493468575.json
```

The diagnostic checkpoint wrapper additionally consumes the saved inventory
and batch manifest; replaying it requires those local artifacts. Its two stages
are `--stage batch` and `--stage full`, both with
`--inventory-dir benchmarks/results/full-corpus-575/20261108T181156300944Z`.
