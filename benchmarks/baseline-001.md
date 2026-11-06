# Initial FAA retrieval baseline

Run `20261106T170720816107Z` evaluated all 26 questions against the 57-document,
57-chunk FAA index with top-k = 5 and no minimum similarity threshold. It called
the same search function as the API, in process, with the FAA collection filter.
No retrieval configuration, labels, embeddings, or generated answers were changed.

Model: `BAAI/bge-small-en-v1.5`, 384 dimensions.
Recorded version: `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
Extraction: `pymupdf-native-ocr-v2`; chunking: `page-aware-2000-v1`.
The corpus snapshot was unchanged at the end of the run.

Full local artifacts, ignored by Git:

- [Ranked passages and run metadata](results/20261106T170720816107Z/results.json)
- [Generated per-question summary](results/20261106T170720816107Z/summary.md)

These artifacts exist locally after this run; a fresh checkout must rerun the
command to generate its own artifacts. The dataset snapshot and hashes are in
results.json. The dataset remains draft and pending human review.

## Results against the original known labels

| Measure | Result |
|---|---:|
| Known-source hit rate @1 | 2/26 (7.7%) |
| Known-source hit rate @3 | 7/26 (26.9%) |
| Known-source hit rate @5 | 10/26 (38.5%) |
| Mean reciprocal rank @5 | 0.172 |
| Mean known-source coverage @5 | 36.5% |
| Search errors | 0 |

The known-source hits were questions 2, 5, 9, 10, 13, 15, 18, 22, 23, and 26.
Question 10 retrieved one of its two labeled documents. Coverage is averaged per
question; it is not exhaustive recall. The remaining 16 questions missed their
original labels, but that does not automatically mean they lacked relevant results.

## Additional supporting passages found during review

Review of returned extracted passages identified these five questions with
supporting sources absent from their original labels. These are agent review
notes for human confirmation, not automatic edits or recomputed benchmark scores.
All references below are PDF page 1.

| Question | Returned source | Rank | Supporting evidence |
|---|---|---:|---|
| 7: multiple aircraft reporting the same sighting | `237UAP00001.pdf` | 1 | “at least 12 aircraft are reporting a UFO” |
| 8: three white lights | `237UAP00613.pdf` | 3 | “THREE WHITE LIGHTS MAKING TIGHT SPIRALS” |
| 11: rapidly moving lights | `237UAP00611.pdf` | 1 | “3 BRIGHT LIGHTS MOVING VERY FAST” |
| 12: lights that move fast | `237UAP00611.pdf` | 1 | “3 BRIGHT LIGHTS MOVING VERY FAST” |
| 16: lights circling | `237UAP00512.pdf` | 4 | “CIRCLING COUNTER CLOCKWISE AT HIGH ALTITUDE” |

Thus at least 15/26 questions have supporting evidence identified in the returned
top five after this review. This is a provisional observation, not a replacement
for the frozen-label hit rate or an independently human-reviewed metric.

## Failure patterns to investigate

- **Missing evidence:** question 1 returned no passage explicitly describing a
  UFO tracking an aircraft. Question 21 returned the collision-alert report first,
  which describes absent ATC radar returns rather than the requested radar
  detection with no TCAS observation. Related terminology alone is insufficient.
- **Paraphrase sensitivity:** question 13 (dogfighting) retrieved its known source
  first; question 14 (appearing to fight one another) missed it entirely at top five.
- **Weak ordering:** question 10 retrieved a brown-object report fifth; its first
  result did not describe a brown object. Question 15 retrieved its known source
  fifth, and question 22 fourth.
- **Incomplete labels:** the five cases above would be misclassified by treating
  all unlabeled results as irrelevant. Review and version labels before interpreting
  the aggregate as a measure of overall relevance.

Do not conclude that a particular embedding replacement is necessary from this
run alone. First confirm additional labels and inspect query/document embedding
handling and source/chunk text. Preserve this baseline, then compare one change
at a time. No implementation diagnosis or retrieval optimization was performed.

## Provenance and verification

All 130 returned references were checked against their stored chunks, document
identities, source hashes, and PDF page ranges. The 28 unique referenced original
PDF assets passed the existing API asset handler's path and SHA-256 checks and
were opened to validate page counts. This checks citation integrity; it does not
establish relevance or the truth of a reported observation.

The automated test run passed 7 tests; 1 optional database-ingestion integration
test was skipped because `UAP_TEST_DB` was not enabled. Tests include evaluation
page matching, duplicate-label handling, truncated reciprocal rank, partial
coverage, and separate error accounting. The evaluation itself used the actual
local PostgreSQL index and actual embeddings.
