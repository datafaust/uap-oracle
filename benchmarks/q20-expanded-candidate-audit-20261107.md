# Q20 candidate representation audit — 2026-11-07

Inspected unchanged Q20 retrieval with its existing military hint. Reproduced
the saved top-ten candidate order and inspected each winning representation,
full parent passage and best stored sentence. This is an audit, not a changed
query, new benchmark, abbreviation test or causal test of the hint.

Question: “Are there sightings reported by military fighter pilots?”

Embedding-only hint: `Related wording: military fighter aircraft; Air Force;
USAF; Navy; USN.`

## Initial candidates

Ranks are before MiniLM reranking. Scores are cosine similarities, not
relevance probabilities. Descriptions below are source-based review notes, not
new benchmark labels. All references are PDF page 1.

| Initial rank | PDF | Winning representation | Score | Passage review |
|---|---|---|---:|---|
| 1 | 237UAP00034.pdf | Parent | .734276 | DoD reports F22s nearby; does not identify a fighter pilot as sighting reporter. |
| 2 | 237UAP00076.pdf | Parent | .725080 | Military range queried, no activity/flares; reporting aircraft not established as military fighter. |
| 3 | 237UAP00618.pdf | Parent | .723696 | NETJETS 316 / E55P reports lights; no military fighter reporter identified. |
| 4 | 237UAP00012.pdf | Parent | .716005 | NORAD investigation and no military activity; no military fighter reporter identified. |
| 5 | 237UAP00051.pdf | Parent | .713891 | Aircraft observations and replay review; no military fighter reporter identified. |
| 6 | 237UAP00058.pdf | Parent | .704273 | Unspecified flight crew reports phenomenon; no military fighter reporter identified. |
| 7 | 237UAP00105.pdf | Sentence | .702373 | “Two other aircraft reported seeing same object.” |
| 8 | 237UAP00090.pdf | Parent | .701444 | Lights and flight crew reporting; no military fighter reporter identified. |
| 9 | 237UAP00039.pdf | Parent | .701357 | UAL1065 / AMX and nearby aircraft; no military fighter reporter identified. |
| 10 | 237UAP00509.pdf | Parent | .700331 | Reporting aircraft explicitly N5245K / CESSNA C172. |
| **25** | **237UAP00605.pdf** | **Parent** | **.686278** | **EGLIN AFB ADVISED USAF RACER2, F16, REPORTED…** |

Nine of the ten candidates win via full parent chunks, not sentence fragments.
Generic best-sentence competition therefore is not the dominant representation
pattern in this Q20 pool. One generic sentence does contribute candidate 7.

The top two and fourth candidates contain military-related involvement without
identifying the sighting reporter as a fighter pilot. Other high-scoring reports
contain general aircraft/reporting language without explicitly identifying such
a reporter. The entire pool therefore illustrates both topical matches and
failure to enforce the question's reporting-role requirement. Merely mentioning
fighters nearby is insufficient.

## Supporting source

`237UAP00605.pdf`, page 1, chunk `61ceda75e41e8b546dbaa8b3`:

> PRELIM INFO FROM FAA OPS: VALPARAISO/DESTIN-FT WALTON BEACH, FL/UFO-UAP ACTIVITY/1011C/EGLIN AFB
> ADVISED USAF RACER2, F16, REPORTED AN UNIDENTIFIED AERIAL PHENOMENON AT UNKN ALTITUDE 10 S OF
> VPS. DESCRIPTION OF UAP WAS NOT PROVIDED. NO EVASIVE ACTION REPORTED. LEO NOTIFICATION NOT
> PROVIDED. WOC 7-3333 HM/MC

Its whole-parent cosine is .686278; the best sentence is the first sentence,
including USAF/F16, at .668932. Both receive lower similarity than the .700331
ten-candidate cutoff. Relevant evidence is present in both representations;
missing text is not demonstrated. No new external verification of aircraft or
operator identifiers was needed or performed for this source-text audit.

## Interpretation and next diagnostic

The results support investigating reporter-role matching and the effect of the
existing broad military hint. They do not establish that any one word causes a
score or that disabling the hint improves retrieval. A controlled hint-on/off
comparison is now particularly useful; abbreviation expansion remains a
separate option. Preserve the fixed query, corpus and labels while testing.

Read-only connections were used. Candidate passages/document/page ranges match
stored chunks; all nine table fingerprints and protected input/assets/code/
migration/dependency/label hashes are unchanged before/after. No reranker,
application tests, whole-question benchmark or production changes ran.

- [Reproducible audit script](diagnostics/q20/expanded_candidate_audit.py)
- [All 176 rankings, exact matches, parent/sentence scores and integrity checks](results/q20-expanded-candidate-audit/20261108T024802966004Z/results.json)
- [Expanded-corpus baseline](baseline-009-expanded-corpus.md)

Run `uv run python benchmarks/diagnostics/q20/expanded_candidate_audit.py` from
the repository root. Output is timestamped and Git-ignored. November 8 UTC
corresponds to November 7 locally.
