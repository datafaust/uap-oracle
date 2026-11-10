# Five-case offline OCR quality-review report — 2026-11-10

Open the local [review report](../data/derived/bluebook-quality-review-20261110/index.html)
in a browser. It works directly from disk without a server, network, database or
application frontend. Keep its entire folder together when moving it (~217 MiB);
the original-resolution JPGs and unchanged text sidecars are included locally.
Generated artifacts remain Git-ignored under `data/`.

The report includes **33 distinct pages**: all **23 current flagged pages**, plus
**10 additional pages** explicitly listed in the saved historical visual concerns.
Selection uses the union of `pages.json` review flags, `quality-review.json`
page flags and its historical observation page lists. It does not add thresholds
or infer new flags. Historical flags/notes retain their group scope and pre-fix
label; resolved TSV corruption is not presented as a current defect.

| Case NAID | Included pages | Current flagged | Historical concerns only |
| --- | ---: | ---: | ---: |
| 28929106 | 5 | 5 | 0 |
| 28930727 | 10 | 8 | 2 |
| 28938318 | 2 | 1 | 1 |
| 28974949 | 13 | 7 | 6 |
| 29000814 | 3 | 2 | 1 |
| **Total** | **33** | **23** | **10** |

Each page pairs its original, byte-identical JPG with verbatim saved v3 OCR text.
It shows mean word confidence, token/native-word counts, extraction status/version,
current flags, applicable historical observations, case title, 1-based derived PDF
page index, archival object identity/filename, local source path and hashes.
Confidence is a heuristic, not measured transcription accuracy. Historical group
flags do not establish a defect on every listed page. No new OCR or exhaustive
transcription review was performed; unlisted pages are not certified clean.

Choose one primary reviewer classification: **acceptable**, **handwriting failure**,
**reading-order failure**, **poor scan**, **probable duplicate**, or **severe OCR failure**.
All fields initially remain unreviewed. Use **Export review JSON** to save judgments,
and **Restore review JSON** to resume. Browser caching is best-effort; exports are
the portable record. Restore validates the report snapshot, complete page set and
classification vocabulary before applying judgments. Judgments remain separate
from source data and processing outputs; they never update the pilot or database.

## Actual verification

- Inspected current five-case manifests, page records, text sidecars, review file
  and parser-fix documentation rather than using the older baseline flags.
- Checked manifest page/text hashes, page-to-source identities, all 33 original
  image hashes and byte-identical report copies/text sidecars.
- `build-audit.json` records **551 protected files unchanged** across the raw
  source tree, existing pilot outputs, application source, tests, frontend,
  migrations and configuration (generated caches/build directories excluded).
- Headless Chrome opened `index.html` as an offline `file://` document. All 33
  images decoded at the recorded original dimensions; all text matched saved
  records; every selector offered exactly the six requested classifications.
  Browser cache/reload, all six choices, JSON export/restore and rejection of
  mismatched snapshots/invalid classifications passed. Desktop side-by-side and
  narrow stacked layouts passed; zero HTTP requests or JavaScript errors.
  A screenshot was visually inspected for the first page layout.
- Browser testing left all delivered classifications unreviewed; temporary test
  judgments were removed. `browser-check.json` and `browser-preview.png` record
  the check. This is report verification, not a human OCR accuracy assessment.

The artifact folder contains `build-report.py`, `report-data.json`, `index.html`,
`images/`, `text/`, `build-audit.json`, and browser check evidence. Rebuild from the
repository root with:

```sh
python3 data/derived/bluebook-quality-review-20261110/build-report.py
```

The builder reads existing local outputs and copies source images; it never runs
OCR or imports application code. `check-report.cjs` records the local browser
check and requires the existing external Playwright installation and Chrome.
No OCR settings, thresholds, PDFs, ingestion, database, embeddings or frontend
code changed. The only tracked changes for this task are documentation; the
report and its builder remain local generated artifacts.
