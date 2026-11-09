# Q24 initial candidate and representation audit — 2026-11-08

**Supporting 237UAP00626.pdf page 1 ranks 75/575 in combined first-stage
retrieval and never reaches the ten-candidate MiniLM pool.** All three requested
conditions are intact in its first indexed sentence. Unlike Q36, neither a
full-page layout fallback nor splitting the conjunction explains this miss.

Question: **Did a Navy aircraft report a spherical object approximately one to
two meters across?**

## Exact supporting chunk

[237UAP00626.pdf, PDF page 1](../data/raw/nara/493468575/pdfs/237UAP00626.pdf),
chunk `b7120d031906df34827eeeaa`, source-page characters **[224,490)**:

> PRELIM INFO FROM FAA OPS: LARAMIE, WY/UFO-UAP ACTIVITY/1537M/DENVER ARTCC ADVISED USN CNV3460,
> C130, UNKN - UNKN, REPORTED AN ORB 1-2 METERS IN DIAMETER MOVING E BOUND WHILE AT FL240 VCNTY LAR.
> NO EVASIVE ACTION TAKEN. LEO NOTIFICATION NOT REQUIRED. WOC 7-3333 JG/JW

This is the complete stored narrative, not an evidence-only rewrite. Reporter
is encoded as `USN CNV3460, C130`, shape as `ORB`, size as `1-2 METERS IN
DIAMETER`. The first sentence contains all three. Treat these as statements in
the record, not independently established observations.

The original PDF and exact sorted native page text match stored source text.
Visual comparison verifies the narrative. Extraction is `ok`/native; selection
is `narrative`, not a layout fallback. Parent 91 BGE tokens, evidence sentence
69; no unknown tokens or observed tokenizer clipping. Direct document URL is
null; the local original PDF and asset route verify. Source labels are preserved.

## Saved final five

These are baseline-013 final results, not a fresh MiniLM run. The fresh audit
query reproduces its ten candidate IDs and cosine scores. All source pages are
PDF page 1. Cosine and MiniLM raw logits are different measures, not probabilities.

| Final rank | Source | Initial candidate rank | Cosine | MiniLM logit |
|---|---|---:|---:|---:|
| 1 | 237UAP00054.pdf | 9 | .763913 | .753050 |
| 2 | 237UAP00290.pdf | 8 | .769324 | .487669 |
| 3 | 237UAP00376.pdf | 7 | .774290 | -.050853 |
| 4 | 237UAP00266.pdf | 6 | .776535 | -.700655 |
| 5 | 237UAP00272.pdf | 5 | .776656 | -1.235097 |

**1. [237UAP00054.pdf](../data/raw/nara/493468575/pdfs/237UAP00054.pdf)**

> Aircraft reported an unidentified aerial phenomenon, a glowing white cylindrical object, off the right side while NE bound at
> FL450, 29 NM SW of GCN. The unknown phenomenon was paralleling the aircraft at the same speed approximately 3,000 feet
> above. PIC stated he was taking pictures and video of the object.

Cylindrical shape; no Navy reporter or one-to-two-meter diameter statement.

**2. [237UAP00290.pdf](../data/raw/nara/493468575/pdfs/237UAP00290.pdf)**

> Aircraft reported an unidentified aerial phenomenon off the left side while E bound at FL370, 11NM SW of PCU. The unknown
> phenomenon was a round, black and white oblong object approximately the size of an Embraer E-145 aircraft. The object was
> traveling W bound at approximately FL360 to FL370. No evasive maneuvers and no additional operational impact reported. AWO
> notified.

Round/oblong wording, aircraft-size comparison; no required Navy/diameter conjunction.

**3. [237UAP00376.pdf](../data/raw/nara/493468575/pdfs/237UAP00376.pdf)**

> Aircraft reported an unidentified aerial phenomenon while SW bound at 40,000 feet, 20 NM NE of ILM. The unknown
> phenomenon was White/Metallic cylindrical object near the aircraft at approximately 38,000 feet. The UAP was not observed on
> ATC facility radar system.

Cylindrical object and altitudes; no required Navy/diameter conjunction.

**4. [237UAP00266.pdf](../data/raw/nara/493468575/pdfs/237UAP00266.pdf)**

> Aircraft reported an unidentified aerial phenomenon while NE bound at FL 190, 10 NM S of JFK. The unknown phenomenon was
> a white cylindrical shape, approximately size of three bowling balls, traveling E bound at approximately FL 190. PIC reported as
> a near miss. No evasive maneuvers taken.

Cylindrical shape, three-bowling-ball comparison; no required Navy/diameter conjunction.

**5. [237UAP00272.pdf](../data/raw/nara/493468575/pdfs/237UAP00272.pdf)**

> Aircraft reported an unidentified aerial phenomenon 200 feet below while SE bound at FL 240 OVHD ALB. The unknown
> phenomenon was a brown, stationary object the size of a Volkswagon. No impact to operations. AWO notified.

Vehicle-size comparison; no Navy/spherical/one-to-two-meter conjunction. These
are assistant passage-support annotations, not additions to benchmark judgments.

## Supporting-source ranks and representations

Same question, corpus, model and existing vectors; compare document maxima:

| Retrieval mode | Target rank / 575 | Best cosine | Tenth-place cosine |
|---|---:|---:|---:|
| Parent only | **223** | .704506 | .760692 |
| Sentence only | **15** | .732276 | .746393 |
| Combined reference | **75** | .732276 | .762786 |

Combined candidate margin against tenth place is **-.030510**. There is no
target MiniLM score or final reranker rank in this reference because it is
excluded before scoring. A rank in a forced pool remains unknown.

The correct evidence sentence wins for the target, improving its score over
the complete narrative. The other indexed sentence scores are `.477444` for
`NO EVASIVE ACTION TAKEN.`, `.503024` for `LEO NOTIFICATION NOT REQUIRED.` and
`.507510` for `WOC 7-3333 JG/JW`. No irrelevant target sentence wins.

Fourteen documents beat the target in sentence-only search; 74 do in combined
search. The extra **60** gain admission above its unchanged .732276 score via
their parent representations. This is measured max-pooling competition; it
does not prove that sentence-only retrieval would improve the benchmark.

The reference ten are six parent winners and four sentence winners. Initial
leader 00105 wins through `Two other aircraft reported seeing same object.`
(.792895), which does not express Navy/shape/size. Other winning sentences include
00318's aircraft-size comparison (.780639), 00094's `Unknown color or size as it
passed underneath of the` / `aircraft.` (.778752), and 00376's cylindrical-object
description (.774290). The candidate generator is rewarding broad aircraft,
object and size language without enforcing the conjunction. That observation
does not reveal which particular query term drives the model internally.

The original embedding question receives no glossary expansion, query hint or
extra formulation. Possible terminology mismatch is explicit: **Navy ↔ USN**,
**spherical ↔ ORB**, **one to two meters across ↔ 1-2 METERS IN DIAMETER**.
Its causal contribution is untested. No truncation, missing labels in this
known-source audit, or omitted target evidence explains candidate exclusion.

## Recommended diagnostic sequence

1. **Fixed-pool ranking capability first.** Reproduce the saved ten-parent
   MiniLM control and append the unchanged full supporting narrative in slot 11.
   Report target rank, fifth-competitor margin and common-candidate score changes.
   Do not rewrite source text or expand query terms in this test. This separates
   candidate exclusion from another possible ranking failure before tuning retrieval.
2. **One-factor terminology tests only if needed.** Freeze a small comparison:
   original query versus a single USN/Navy clarification, or uniformly expanded
   whole-word USN in derived source inputs. Keep query-side and source-side
   changes separate. Treat ORB/shape and numeric wording as separate hypotheses,
   not a combined rewrite selected for recovery. Measure target score/rank and
   all changed competitors; preserve source text/page spans.
3. **Role/conjunction screen before any promotion.** Keep a Navy reporter with
   a one-to-two-meter orb as positive; contrast civilian reporter, Navy only as
   notified/investigating party, cylindrical object, wrong size, explicit denial
   and facts split across different incidents. Synthetic cases get no real
   citations. Require positive-over-negative preference as well as no unsupported
   top-five promotions. Retain Q22/Q36 and historical role/sensor checks.
4. **Representation-pool comparison later.** Sentence rank 15 versus combined
   75 warrants a bounded candidate-union or quota experiment with both controls
   and broader fixed-label evaluation. A modest combined depth 15 would not
   admit rank 75. Do not replace max-pooling or choose a production pool size
   from this one case; previous wider/union experiments had mixed final outcomes.

Do not prioritize REMARKS/layout cleanup or adjacent-sentence windows here: the
target is already a correctly selected DESCRIPTION narrative and the complete
conjunction is in one sentence. Those interventions address issues not observed
in this source. No proposed intervention or forced-pool run was executed here.

## Verification and reproduction

One unchanged first-stage query, actual **17-token** query encoding equals its
independent untruncated encoding. All 575 reconstructed combined document ranks
match the runtime retriever, and saved top-ten IDs/cosines match within 1e-6.
Verified target parent/sentence source/page spans and tokenizer coverage, fresh
sorted native target text, original hashes and asset routes: **11 unique
chunks/assets and 16 returned/candidate references**. Visually inspected 00626.

All nine database table/protected-file fingerprints and frozen script/design/
reference/v7 hashes match before/after. No fresh reranking, synthetic inference,
query/model/source/index/label/default changes, full benchmark or application
test-suite run. Audit assertions pass; existing FastAPI/httpx warning emitted.

```sh
uv run python benchmarks/diagnostics/q24/initial_audit.py
```

- [Script](diagnostics/q24/initial_audit.py)
- [Frozen scope](q24-initial-audit-design-20261108.md)
- [Full rankings, exact source/chunks, saved final five and integrity checks](results/q24-initial-audit/20261109T004251191840Z/results.json)
- [Supporting-page rendering](results/q24-initial-audit/20261109T004251191840Z/original-page.png)

Requires saved local reference, current index/original assets and cached model.
Outputs are Git-ignored. Execution was November 9 UTC / November 8 locally.
