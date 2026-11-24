# Proposed Blue Book 50-case sample — 2026-11-23

Ready for selection review: **50 unique locally catalog-verified NAIDs, all 23
title years from 1947–1969, all five pilots, and 381 digital objects**. Retain 41
original candidates and replace nine. This is a purposive engineering/research
sample, not a statistically representative sample of sightings. No NARA requests,
image acquisition, OCR, model calls, ingestion, database access, or service changes
were performed. The proposal changes no existing Blue Book records.

Artifacts:

- [Case acquisition manifest](bluebook-sampling/bluebook-proposed-50.csv): exactly
  50 cases, title-derived year/location, third-party country/admin1, source formats,
  material counts, ingestion evidence, rationale and acquisition requirements.
- [Object manifest](bluebook-sampling/bluebook-proposed-pages.csv): all 381 original
  object IDs, filenames and catalog URLs; existing local JPG paths/hashes, raw API
  OCR paths and mapping status. Candidate ordinals are **not verified page order**.
- [Audit](bluebook-sampling/bluebook-sampling-audit.json): distributions,
  replacements and input hashes. Absolute evidence paths describe this workstation.
- [Offline audit/selector](../scripts/plan_bluebook_sample.py), the unchanged
  [original sampler](../scripts/download_bluebook_sample.py), and preserved
  [original CSV](../scripts/bluebook_sample_50.csv) (rows preserved; CRLF normalized
  to LF). The last two were initially
  untracked local inputs; only these small originals are added, not bulk data.

## Evidence inspected

The original checkout was on `feat/multi-library-rag-evaluation` with untracked
`scripts/`. It remains untouched. Work uses a clean isolated worktree on
`feat/bluebook-50-case-sampling`, created after fetching `origin/main` at `13e696b`.
Read project guidance/overview, sampling inputs, all four files in `scripts/`,
`nara_api.py`, `bluebook_pilot.py`, `bluebook_index.py`, pilot configuration,
local manifests/page map, API acquisitions, and saved ingestion/coverage reports.

The full local export is available: the repaired catalog has **10,622 unique
records**, with title years spanning 1947–1969. This establishes availability of
the saved export, not completeness against today's remote catalog. The unrepaired
90,778,944-byte export exists in both `scripts/` and
`/home/fausto/bluebook-exploration/`, with SHA-256
`f5070879f0a55cfc07bdaf003d253e60315a11429aab51e9553fbf288cff429d`.
It fails JSON parsing at the missing comma. Inserting one comma at character
offset **80,809,367** produces parsed records identical to the repaired local
export (formatting differs). Neither source was modified or downloaded.

`data/raw/nara/597821/samples/` contains **51 case folders / 309 JPGs**. All
filename sets match catalog object counts; 50 `metadata.json` records match the
catalog exactly. Case **28929106** lacks that sidecar and uses the catalog.
Downloaded images alone do not establish ingestion or verified object mapping.
The proposed manifest hashes its 277 available JPGs; readability/scan quality
was not newly reviewed. Earlier pilot image-review findings are explicitly
attributed to `config/bluebook-pilot.json` and the
[historical pilot report](bluebook-ocr-pilot-20261110.md).

Five pilot manifests supply 45 existing URL/hash proofs and a matching page map;
those hashes and object identities were checked against current local files.
There are 45 nonempty raw live API OCR responses with acquisition hash sidecars,
and 45 local pilot OCR text files with matching manifest output hashes. Separate
manual-transcription inputs contain ten text files across 28929106, 28930727 and
28938318; reference-transcription material also exists for those pilot cases.
These files do not add case/page coverage or establish ingestion/review eligibility.
The manual-test provenance file is a local identity check, not ingestion evidence.
The two complete 45-page OCR sets are
**two text sources for the same 45 pages**, not 90 covered pages. OCR availability
and quality are separate: API transcriptions remain unverified.

The saved [retrieval ingestion report](bluebook-ocr-retrieval-pilot-20261114.md)
records 45 processed page-documents and an unchanged repeat, and the local
`data/evaluations/bluebook-ocr-pilot/coverage.json` lists the corresponding 45
case/object filenames. This supports **reported indexed pilot** status for
28929106 (5 pages), 28930727 (14), 28938318 (2), 28974949 (14), and 29000814 (10).
It is historical evidence, not a current database audit. No local ingestion
proof was found for the remaining cases; their status stays explicit and uncertain.

## Assessment and selection decision

The original CSV contains **50 valid unique catalog matches / 304 images**.
Every title, decade, object count and original eligibility restriction matches
the local catalog. Four pilots overlap: **28930727, 28938318, 28974949, 29000814**.
All 50 original candidates already have JPGs locally; their CSV `selected` label
is a sampling label, not acquisition or ingestion status.

The sampler sorts eligible records by numeric NAID, uses one `Random(42)` across
ordered decade draws, and selects **10/20/20** cases from the 1940s/1950s/1960s.
It requires 2–15 objects, only HTTPS `catalog.archives.gov` JPG URLs, integer
case NAIDs, no `[BLANK]`/`[ILLEGIBLE]` title markers, and a final matched title
year within 1947–1969. It excludes any existing `samples/<NAID>` folder, even an
incomplete one. Re-running against an empty folder does **not** reproduce the
CSV; excluding only the earlier **28929106** folder reproduces all 50 IDs in
exact order. This is a demonstrated reconstruction, not proof of the original
filesystem history. The preserved CSV and hashes fix the selection independently
of future folder contents. Do not run the original downloader for this proposal.

Strengths are bounded acquisition size, explicit IDs/URLs, decade quotas,
repeatable random draws for a fixed candidate pool, domestic/international
variety and substantial reuse. Limitations and biases:

- **Time:** Original selection covers only 15 years; missing 1951, 1959 and
  1964–1969. Seventeen of its 20 nominal 1960s cases are from 1960–1961.
  The JPG-only requirement excludes JP2 objects, which occur extensively in the
  later catalog; decade quotas therefore do not assure within-decade coverage.
  Titles supply years, not independently verified incident/document dates.
- **Geography:** Original Atlas join has 41 US, seven non-US and two unknown
  country codes. The proposal has 40 US, eight non-US and two unknown. US labels
  include Northeast, Midwest, South, West and Alaska; international titles include
  Newfoundland, Japan, the English Channel, Cuba, Thailand and added Macao/China.
  Japan is also explicit in one title whose Atlas country is blank; Johnson Island
  remains unresolved. Country/admin1 are third-party derived metadata, not NARA
  findings or precise event coordinates. No coordinates enter this proposal.
- **Complexity:** Original counts are 28 files of 2–5 images and 22 of 6–15;
  singleton and longer files are excluded. Proposed counts are **1 singleton,
  22 of 2–5, 23 of 6–15, and 4 of 16–36**. Object count is a workload proxy,
  not a count of independent reports, printed pages or layout complexity.
- **Quality:** Excluding marked titles favors better-described records and loses
  metadata challenges; it does not measure image legibility. The added Dallas
  `[Blank] 1965` title exercises partial metadata. Its scan quality is unknown.
  Existing pilots provide documented faint print, skew, forms and handwriting;
  all other quality assignments remain unknown. This does not claim a balanced
  distribution of scan quality or include fully undated/illegible records.
- **Reproducibility:** Folder exclusion changes the population between runs.
  Fixed seed alone is insufficient. Lowest-NAID replacement tie breaks introduce
  archival-order/early-month bias, intentionally accepted for a small validation
  sample. Very large files above 40 images and unknown years remain untested.

Keep decade totals at 10/20/20. Add the fifth pilot and one case for each missing
year, using explicit size/metadata strata and the lowest eligible numeric NAID.
Preserve pilots, unique-year coverage and original non-US/unknown-country cases.
For each insertion remove a domestic nonpilot in the same decade from the most
represented year, then the shortest file, then the highest NAID. Nine changes
are the minimum for the eight absent years plus the absent pilot. New source
formats include JP2, retaining original object references without inventing JPG
URLs. Selected catalog URLs are references, not newly verified remote assets.

| Removed | Added | Purpose |
| --- | --- | --- |
| 28937157 | 28929106 | Fifth pilot; Delaware, 1947, 5 images |
| 28970275 | 28938894 | 1951 singleton; multi-place title |
| 28968151 | 28983568 | Macao/China, 1959, 18 images |
| 28993402 | 302531385 | Deford, Michigan, 1964, 18 JP2 objects |
| 28989243 | 302537019 | Dallas, Texas, `[Blank] 1965`, 2 JP2 objects |
| 28993810 | 302546614 | Liberty Center, Ohio, 1966, 18 JP2 objects |
| 28991644 | 302559509 | Nevada, 1967, 2 JP2 objects |
| 28985678 | 302573581 | Cincinnati, Ohio, 1968, 36 JP2 objects |
| 28991471 | 302581593 | Cleveland, Ohio, 1969, 9 JP2 objects |

## Acquisition estimate and bounded follow-up

| Proposed category | Cases | Objects | Existing JPGs | Missing images | Existing API OCR pages |
| --- | ---: | ---: | ---: | ---: | ---: |
| Existing pilots, reported indexed | 5 | 45 | 45 | 0 | 45 |
| Downloaded, no ingestion evidence | 37 | 232 | 232 | 0 | 0 |
| New acquisition | 8 | 104 | 0 | 104 | 0 |
| Total | **50** | **381** | **277** | **104** | **45** |

Missing images comprise **19 JPGs and 85 JP2s**. The nine deselected local cases
retain their 32 JPGs untouched. Approximately **104 image-pages need acquisition**
and **336 object-level extracted-text responses** need checking/acquisition if
all selected pages offer NARA OCR. Remote OCR availability for those objects is
unknown; response count is a request budget, not a success guarantee. Byte/time
estimates would be unreliable (earlier `objectFileSize` values are placeholders).

All 50 have local catalog metadata. Exact live API case metadata is already
cached for the five pilots. A bounded future metadata pass is **45 logical
requests**, exactly those case-manifest rows with blank `existing_exact_api_metadata`
(all 37 downloaded nonpilots plus these eight new cases): **28938894, 28983568,
302531385, 302537019, 302546614, 302559509, 302573581, 302581593**. Their object
references are already local; live confirmation is deferred to acquisition.
Stop on identity/count/order conflicts instead of substituting new candidates.
The existing client can retry up to three times, so 45 metadata plus 336 OCR
logical requests imply at most 1,143 HTTP attempts under current retry settings;
use a smaller staged pass before authorizing the full budget.

## Implementation plan after review

1. Reuse `uap nara fetch --case-naid CASE` through `nara_api.py`, authenticated
   with environment `NARA_API_KEY`. Preserve raw responses/acquisition sidecars;
   compare original object IDs, filenames, formats and URLs against this manifest.
   Start with metadata for the eight new cases, especially six JP2 cases; then
   the 37 downloaded nonpilots if metadata agrees. No new API client is needed.
2. Acquire only the 104 missing source objects after that comparison. Retain JPG
   and JP2 bytes unchanged with hashes. Do not rewrite `.jp2` URLs as `.jpg`.
   Validate JP2 decoding and extend only the existing source-format/PDF bridge if
   needed; the legacy downloader is JPG-only. For the 232 available nonpilot JPGs,
   reconcile object identities and source proofs before trusting ordinal names.
3. Reuse `uap nara fetch --kind extracted-text --case-naid CASE --object-id OBJECT`,
   then existing `nara extract`/`nara score`. Join exact original IDs, preserve
   unverified status, review source scans and missing/poor OCR using existing
   review/fallback facilities. Do not introduce a second OCR pipeline. Retain the
   45 pilot API/local OCR outputs as distinct existing artifacts.
4. Build on `bluebook_index.py` and `bluebook_pilot.py` provenance/derived-PDF
   handling. Their current **five-case / 45-page guards are pilot-specific**;
   a later bounded extension needs configurable counts and selection manifests,
   format validation and repeat/citation tests before it can ingest this sample.
   Preserve the current pilots, source-vs-derived distinction, 1-based derived PDF
   pages versus case/object mappings and existing retrieval/embedding behavior.
   Reuse five pilots toward coverage; plan only 45 additional cases / 336 objects
   for new indexing. Begin with a small slice covering singleton, long and JP2
   cases and review mappings before expanding. Database changes are out of scope
   for this selection task.

## Reproduce and validation

From this branch's root, with the existing ignored data restored:

```bash
python3 scripts/plan_bluebook_sample.py \
  --data-root /home/fausto/apps/uap-oracle/data \
  --atlas /home/fausto/apps/uap-oracle/scripts/encounter-atlas-bluebook.csv \
  --original-catalog /home/fausto/apps/uap-oracle/scripts/catalog-export-597821.json \
  --output docs/bluebook-sampling
```

Input paths are explicit; missing inputs fail rather than download. Output must
be outside the source data tree. Assertions check original uniqueness/eligibility,
metadata matches, historical draw reconstruction, the catalog repair, final 50
unique identities/all years/five pilots, unique object IDs, available JPG/proof
hashes, saved page mappings, local OCR hashes and raw API acquisition hashes.
The audit includes input hashes and distributions. Two offline runs produced
byte-identical artifacts; independent CSV checks reconciled all 50 cases and 381
object references/counts. This verifies selection and local evidence, not current
remote metadata, OCR accuracy, live ingestion status or retrieval performance.
