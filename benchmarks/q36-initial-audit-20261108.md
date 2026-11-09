# Q36 initial retrieval analysis — 2026-11-08

**Supporting 237UAP00030.pdf, page 1, ranks 253rd of 575 in the unchanged combined
first stage and never reaches the ten-candidate reranker.** Its source evidence
is intact. Generic reporting sentences dominate candidate generation, while the
target uses a full-page fallback and splits initial observation from reassessment.
These observations identify plausible contributors, not a demonstrated fix.

Question: **Are there reports where a crew initially described a UFO but later
considered it likely to be another identified flight?**

## Supporting report

[237UAP00030.pdf, PDF page 1](../data/raw/nara/493468575/pdfs/237UAP00030.pdf)
states, verbatim:

> ACFT reported a UFO off of the right side descending with the ACFT. Crew was unsure what the object was but reported it was
> white and following the ACFT. HQ DEN reached out to PCT to query the crew for additional details. 1857 After further discussion
> and point out parallel track of PHL departure SWA814/B737, the crew reported that it was most likely the ACFT about 20 NM off
> the right side over the horizon and into the sun. NFA.

The crew's later assessment remains tentative; the report does not establish
confirmed identification. No verified direct document URL exists. Source text,
page spans, original hash and local asset route verify, and the PDF was visually
compared with the evidence. The page has native extraction status `ok`.

## Saved final five

These are the unchanged baseline-013 final passages, **not a fresh reranking**.
The fresh first-stage query reproduces its ten candidates/IDs/cosines. All are
page 1. Cosine and MiniLM raw logits measure different things; neither is a
probability or an evidence-support judgment.

| Final rank | Source | Candidate rank | Cosine | MiniLM logit |
|---|---|---:|---:|---:|
| 1 | 237UAP00047.pdf | 6 | .790486 | 1.509154 |
| 2 | 237UAP00040.pdf | 3 | .790486 | 1.425955 |
| 3 | 237UAP00410.pdf | 2 | .828168 | .706711 |
| 4 | 237UAP00046.pdf | 5 | .790486 | .450330 |
| 5 | 237UAP00143.pdf | 8 | .790486 | -.392407 |

**1. [237UAP00047.pdf](../data/raw/nara/493468575/pdfs/237UAP00047.pdf)**

> At 0539 PIC reported seeing a UFO in the vicinity of ISO (approximately ISO230040), two bright lights between ORF and RIC
> that appeared like a formation flight flying overhead northeast bound. At approximately 0543Z, they reported to the controller that
> the formation appeared to fly toward them, then turned around. UFO reporting center notified. JH notified.

Formation-like appearance and a later movement update; no reassessment as a
particular identified flight.

**2. [237UAP00040.pdf](../data/raw/nara/493468575/pdfs/237UAP00040.pdf)**

> PIC reported a UFO, described as a string of white lights, off their left side at approximately FL350 while at FL240 W bound
> 30NM SE of Talladega, AL. No evasive action taken. UFO Reporting Center notified.

Sighting and notification; no later identification.

**3. [237UAP00410.pdf](../data/raw/nara/493468575/pdfs/237UAP00410.pdf)**

> PRELIM INFO FROM FAA OPS: WILMINGTON, NC/MISCELLANEOUS/0322E/REPORTED POSSIBLE UFO LOCATED AT
> 11 O'CLOCK POSITION AT FL450 WHILE WESTBOUND 95 SE ILM. THE PILOT DESCRIBED IT AS 3 LIGHTS IN A ROW
> ABOVE THEM THEY SAID THE LIGHTS WERE IN A GEOSYNCHRONOUS ORBIT. SEVERAL OTHER AIRCRAFT
> REPORTED THE SAME SIGHTING. WOC 7-3333 EC/TB

Other aircraft report the same sighting; that does not mean the UFO was
reconsidered to be one of those aircraft.

**4. [237UAP00046.pdf](../data/raw/nara/493468575/pdfs/237UAP00046.pdf)**

> 1918 PIC reported UFO at FL360 while WB TAD180030. It was described as a long cylindrical object that was EB and went over
> the top of the aircraft. UFO reporting center notified.

Cylindrical-object sighting; no reassessment.

**5. [237UAP00143.pdf](../data/raw/nara/493468575/pdfs/237UAP00143.pdf)**

> Via MOR: Aircraft reported an unidentified aerial phenomenon off their front while NW bound at FL380, 40NM SW of PIE. The
> unknown phenomenon had changed altitude, vertical speed and light intensity. UFO Reporting Center notified. AWO advised.

Changes in observed behavior; no later flight identification. These support
assessments are assistant review annotations, not new benchmark judgments.

## Where the source lands

Same question, corpus, embedding model and existing vectors, deduplicated by
document; the three modes are offline representation comparisons:

| Representation | Target rank / 575 | Best target cosine | Tenth-place cosine |
|---|---:|---:|---:|
| Full parent only | 209 | .723635 | .773240 |
| Sentence only | 169 | .719652 | .790486 |
| Combined max per document (reference) | **253** | **.723635** | **.790486** |

Sentence-only rank improves despite a lower target score because competitors
change too. Combined scoring retains the target's parent score, while competitors
can gain from their sentences. No final reranker rank or score exists for this
excluded source in the reference. Its position in a forced reranking is unknown.

All ten candidate winners are sentences. The first two are `Multiple other
aircraft reported a similar sighting.` (.844753) and `SEVERAL OTHER AIRCRAFT`
followed by `REPORTED THE SAME SIGHTING.` (.828168). Eight of ten win through
case variants of `UFO reporting center notified.` (.790486). Nine documents tie
at that score across ranks 3–11; deterministic filename order determines which
eight enter. This tie is not evidence of meaningful relevance distinctions.

## Source representation findings

The target starts `SKYWATCH INCIDENT | EXPORTED BY: ...`, whereas the narrative
selector recognizes a prefix of `SKYWATCH INCIDENT REPORT`. It therefore records
`full_page_unknown_layout` and retains the header, form fields and footer along
with REMARKS. See [the selector](../src/uap_oracle/source.py). This is a deliberate
lossless fallback, not missing source evidence. Its retrieval effect has not
been isolated. The first indexed sentence includes the entire form header plus
the initial UFO statement; the footer is also indexed as a sentence.

| Target representation | Cosine | BGE tokens |
|---|---:|---:|
| Full-page parent, including complete narrative | .723635 | 210 |
| Header/form + initial UFO sentence | .682756 | 101 |
| Crew unsure, white object following aircraft | .719652 | 20 |
| Request for more details | .629966 | 17 |
| Later likely-SWA814/B737 reassessment | **.684144** | **50** |
| NFA | .472215 | 5 |
| Report footer | .688983 | 27 |

The reassessment sentence contains the key conclusion, but its pronoun `it`
depends on preceding context and the sentence does not itself say UFO. No single
indexed sentence includes the initial claim and later explanation together.
The complete parent does contain both. Context fragmentation and header dilution
are hypotheses to test separately; their causal contributions are unmeasured.

## Recommended bounded next diagnostics

1. **Separate retrieval from ranking capability.** Freeze the ten current full
   parent passages, reproduce their MiniLM control, then append the unchanged
   supporting parent as candidate 11. Measure its rank, fifth-competitor margin
   and unchanged shared-candidate scores. This is a forced-pool diagnostic, not
   a retrieval improvement or justification for depth 253.
2. **Isolate layout fallback.** Offline, compare full-page parents with verbatim
   REMARKS-only spans under one documented selector applied uniformly to every
   matching exported-SKYWATCH layout. Keep query/model/scoring fixed; retain page
   offsets and verify the removed text is form material, not narrative. Measure
   target rank and all changed competitors before considering an index change.
3. **Isolate temporal context.** Separately test fixed adjacent sentence windows
   across the corpus, preserving the original narrative. Compare with the original
   sentence/parent control; do not hand-pick only the target evidence. Test both
   a linked initial-claim/reassessment account and unrelated later updates.
4. **Screen semantics before promotion.** Freeze positive and matched controls:
   a crew reconsiders the object likely another flight; a crew explicitly rejects
   that explanation; another aircraft merely reports the same sighting; only
   movement changes; and the reassessment concerns a different incident. Keep
   uncertainty and chronology explicit. Any query-component test should use a
   small predeclared set and remain separate from representation changes.

Start with the forced-pool check to learn whether a better candidate generator
would expose another ranking failure. Then prioritize the layout comparison,
which tests a concrete observed preprocessing difference. Broader sentence-window
work follows only if those results justify it. The target is much deeper than
Q40's rank 12; a modest depth increase is not a plausible isolated recovery here.
Do not infer that removing notification sentences alone would fix rank 253.

## Verification and artifacts

One unchanged first-stage query; all 575 combined document ranks reproduce the
actual retrieval implementation, and top-ten IDs/cosines match the saved run
within 1e-6. The 23-token actual query encoding matches untruncated tokens; target
representations have no unknown tokens or observed tokenizer clipping. Verified
16 returned/candidate references covering 11 unique chunks/assets (top ten plus
target), source/page spans, asset hashes and HTTP routes. The target native page
text matches fresh sorted extraction. All nine database and protected-file
fingerprints plus frozen script/design/reference/v7 hashes match before/after.

No fresh reranking, synthetic scoring, intervention, application/index/source/
label/default changes, aggregate benchmark or application test-suite run.
Diagnostic assertions passed; a FastAPI/httpx deprecation warning occurred.

- [Audit script](diagnostics/q36/initial_audit.py)
- [Frozen audit scope](q36-initial-audit-design-20261108.md)
- [Full ranks, representations, saved top five and integrity checks](results/q36-initial-audit/20261109T001920883395Z/results.json)
- [Layout metadata, cutoff ties and visual-review appendix](results/q36-initial-audit/20261109T001920883395Z/inspection.json)
- [Rendered supporting page](results/q36-initial-audit/20261109T001920883395Z/original-page.png)

Run `uv run python benchmarks/diagnostics/q36/initial_audit.py` from the repo root.
Requires the saved reference, unchanged current collection and cached model.
Generated outputs are Git-ignored. Execution was November 9 UTC / November 8 local.
