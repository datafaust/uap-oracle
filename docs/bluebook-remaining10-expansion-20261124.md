# Blue Book remaining ten-case batch — 2026-11-24

Processed **100/100 selected objects in ten approved cases**: **89 OCR texts, 11 null responses, six new review holds, and 83 newly indexed unverified pages**. The approved 50-case sample is unchanged. See the [complete validation and final coverage report](bluebook-approved-ocr-completion-20261124.md) for deployment checks, preservation pauses, provenance gates and reproduction.

| Case | Objects | OCR text | Review-held | Null |
| --- | ---: | ---: | ---: | ---: |
| 28993025 | 8 | 8 | 1 | 0 |
| 28934119 | 9 | 9 | 0 | 0 |
| 28938375 | 9 | 9 | 0 | 0 |
| 28992969 | 9 | 9 | 0 | 0 |
| 28964795 | 10 | 10 | 0 | 0 |
| 28995906 | 12 | 12 | 1 | 0 |
| 28995042 | 14 | 14 | 2 | 0 |
| 302559509 | 2 | 0 | 0 | 2 |
| 302581593 | 9 | 0 | 0 | 9 |
| 28983568 | 18 | 18 | 2 | 0 |

Acquisition reused the existing resumable, paced CLI with an exact pending-URL allowlist: **210 logical requests / 210 attempts / zero retries**, all HTTP 200. This comprised 100 OCR requests, ten case metadata requests, 71 image-proof GETs and 29 missing-image acquisitions (18 JPG and 11 JP2). Two offline repeats scheduled zero requests. Raw responses, receipts, hashes and original images were preserved.

Used existing extraction/scoring defaults without corrections or rescoring old text. New scores: **83 likely_usable / six needs_review / zero likely_failure**, with **11 nulls unscored** (100-object denominator). The six held texts remain excluded. The eleven nulls belong to two entirely null JP2 cases; their evidence remains in the complete inventory and separate contract exclusions, with no JP2 ingestion.

Read-only preflight verified Blue Book host/port/database identity on **127.0.0.1:5434/uap_bluebook_pilot**, historical records, source bytes, receipts, immutable scores, catalog order, contract reconstruction, identity/hash non-overlap and unchanged 384-dimensional model versions. Scope: **83 eligible / 17 excluded / zero blocked / zero already indexed**. Executable contract: 83 eligible plus six held skips; eleven null-only exclusions are separate. Ingestion proceeded only after the gates passed.

| Measure | Before | After ingestion | After repeat |
| --- | ---: | ---: | ---: |
| Documents/pages/assets | 191 each | 274 each | 274 each |
| Chunks/parent vectors | 236 each | 333 each | 333 each |
| Sentence vectors | 3,279 | 4,542 | 4,542 |
| Processing runs | 10 | 11 | 12 |
| Processing events | 0 | 0 | 0 |

Initial import processed 83 with zero failures. Identical repeat processed zero, skipped 83, failed zero, and added only the expected processing-run record. All historical SQL rows/vectors remain present unchanged. Two helper-only preservation stops were reviewed with exact before/after hashes; source evidence was unchanged. See the full report for the original failed checks and successful reviewed reruns rather than interpreting those stops as OCR/source failures.

**83/83** new pages were retrieved within the top five (worst rank 3) using exact-text smoke probes, and **83/83** local PDFs passed HTTP, hash, one-page citation and exact embedded-original-JPG checks. These probes establish discoverability, not general retrieval accuracy. OCR stays unverified. Two source scans were visually compared with text and three PDFs rendered; layout and recognition defects remain documented without correction.

After this batch, coverage was **294 texts + 33 nulls + 54 unacquired = 381 objects**; 20 unindexed texts were held. The remaining 54 responses were processed in the [final two-case batch](bluebook-remaining2-acquisition-20261124.md).

The [100-object batch CSV](bluebook-sampling/bluebook-remaining10-20261124.csv) contains page-level identities, provenance paths/hashes and scoring reasons. Ignored evidence roots: `data/acquisition/bluebook-50/audits/remaining10-20261124/`, sibling `remaining10-preflight-20261124/` and `remaining10-ingestion-20261124/`; contract `data/derived/bluebook-remaining10-20261124/`. Focused offline tests: **151 passed / one opt-in database test skipped**. No FAA writes, migrations, service restarts, model/retrieval/threshold changes or Qwen OCR.
