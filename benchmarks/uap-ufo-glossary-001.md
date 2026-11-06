# UAP/UFO glossary expansion experiment

Run `20261106T182121Z` tested two query-only expansions on top of the active
`aviation-v1` glossary. Neither candidate was enabled. Application code, stored
embeddings, documents, and benchmark labels were unchanged.

All 26 original draft-v2 questions were ranked by exact cosine similarity over
the same 57 stored narrative vectors. Trigger rules matched whole UAP/UFO tokens
(including plurals and slash-separated forms) and their full phrases. Only Q1,
Q13, Q21, and Q22 triggered expansion. The original question and existing aviation
glossary text were retained; one candidate suffix was appended:

- Current/historical: `UAP = unidentified anomalous phenomena, historically unidentified aerial phenomena; UFO = unidentified flying object. UAP and UFO are related search terminology.`
- Concise historical: `UAP = unidentified aerial phenomena; UFO = unidentified flying object.`

Terminology sources:

- [NASA UAP FAQ](https://science.nasa.gov/uap/faqs/) explains the move from aerial to anomalous terminology.
- [FAA Notice N 7110.800](https://www.faa.gov/documentLibrary/media/Notice/2025-09-12_Notice_N7110.800_Unidentied_Anomalous_Phenomena_%28UAP%29_Reports_FINAL.pdf) documents replacement of UFO wording with UAP. Used as historical terminology evidence, not current operational guidance; the notice lists a January 2026 cancellation date.

| Measure | Active aviation glossary | Current/historical expansion | Concise historical expansion |
|---|---:|---:|---:|
| Known-source hits @1 | 12/26 | 11/26 | 11/26 |
| Known-source hits @3 | 16/26 | 15/26 | 15/26 |
| Known-source hits @5 | 18/26 | 17/26 | 18/26 |
| MRR @5 | 0.549 | 0.511 | 0.521 |

| Question | Active exact rank | Current/historical exact rank | Concise historical exact rank |
|---|---:|---:|---:|
| Q1: tracking aircraft | 11 | 37 | 28 |
| Q13: dogfighting | 1 | 7 | 4 |
| Q21: radar without TCAS observation | 18 | 18 | 19 |
| Q22: collision-avoidance alerts | 1 | 1 | 1 |

The control reproduced the active saved benchmark's top-five chunk IDs for every
question. Corpus snapshots matched before/after. No search errors occurred.

Conclusion: these appended definitions did not improve retrieval and should not
be enabled. They are valid related vocabulary, but adding topic-wide text can
change vector ranking without improving the specific relationship being sought.
This experiment does not establish that all synonym handling is ineffective:
canonicalizing aliases or fusing separately embedded query variants would be
different interventions. These results come from an incomplete-label development
set, not an independent holdout.

Local artifacts (Git-ignored):

- [Full rankings and provenance](results/uap-ufo-glossary-20261106T182121Z/results.json)
- [Experiment script](results/uap-ufo-glossary-20261106T182121Z/experiment.py)
