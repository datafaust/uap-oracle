# UAP Oracle — Project Blue Book OCR Status

**Date:** 2026-11-10

## Current pilot status

A five-case Project Blue Book pilot was completed using NARA source JPGs.

- 5 cases
- 45 OCR pages
- All page mappings verified against NARA JPG bytes
- Originals left unchanged
- Derived PDFs created under `data/derived/bluebook-pilot`
- Offline reruns correctly skip unchanged cases

## TSV parser issue

The first pilot exposed TSV parser leakage on 22 pages, including 11 pages that had otherwise been marked `ok`.

This was a parser/reconstruction bug rather than an OCR-model issue.

The TSV quote-handling fix was completed with 12 regression tests, including a previously `ok` page.

Current result:

- 236 tests passed
- 4 database tests skipped
- 0 TSV leakage across all 45 pages
- Page mappings remain byte-verified
- Originals, derived PDFs, and source proofs remain unchanged
- OCR execution, thresholds, and review-flag logic were not changed

## OCR quality finding

After fixing the parser, manual review showed that the underlying OCR quality is still poor on many historical pages.

A representative page that is reasonably readable to a human produced heavily corrupted Tesseract output. This indicates that the current Tesseract-first OCR approach is not reliable enough for ingestion or RAG.

The main difficulty appears to be the source material itself:

- faded typewritten text
- uneven scans
- stamps and annotations
- handwriting
- borders and punch holes
- poor contrast
- irregular historical layouts

Because of this, ingestion, embeddings, database work, FAA processing, and frontend changes remain intentionally deferred.

## Quality-review tooling

An offline OCR review report was created at:

`data/derived/bluebook-quality-review-20261110/index.html`

It covers:

- 23 currently flagged pages
- 10 pages with historical visual concerns

The report shows the original image beside saved OCR text, confidence summaries, and review flags, and supports reviewer classification with JSON export/restore.

Manual review confirmed that the problem is broader than low-confidence scoring: some pages are materially unusable despite being visually readable.

## Current recommendation

Do not continue tuning or ingesting the current Tesseract output yet.

The next decision should be based on whether better text already exists or whether a modern OCR approach materially improves the corpus.

### Preferred next steps

1. **Audit NARA-provided text**
   - Check the existing 45-page pilot for:
     - human transcription
     - machine transcription
     - NARA extracted OCR
     - no available text
   - Prefer human-reviewed transcription where available.

2. **NARA API audit**
   - `pilot-page-map.csv` exists under:
     - `uap-oracle/data/derived/bluebook-pilot`
   - A Python audit script has been prepared to query NARA's Catalog API.
   - A NARA read-only API key has been requested and is currently pending.

3. **If NARA text coverage is insufficient**
   - Run a small OCR bake-off on roughly 10–15 representative pages.
   - Compare:
     - current Tesseract
     - preprocessed Tesseract
     - a modern vision/OCR model such as PaddleOCR-VL or GOT-OCR2
     - any NARA-provided text
   - Build a small manually transcribed ground-truth set and compare actual text accuracy rather than relying only on OCR confidence.

4. **Only after text quality is acceptable**
   - define ingestion schema
   - ingest the pilot
   - evaluate retrieval quality
   - then proceed to embeddings/frontend work

## Key conclusion

The pilot successfully validated provenance, deterministic reruns, artifact integrity, and parser correctness.

The remaining blocker is now clearly **OCR quality**, not pipeline integrity.

Before investing further in Project Blue Book OCR, determine whether existing NARA transcriptions or a newer OCR model can produce text of sufficient quality for search and RAG.
