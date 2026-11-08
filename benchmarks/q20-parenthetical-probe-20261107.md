# Q20 parenthetical annotation diagnostic — 2026-11-07

Parenthetical categories improve the supporting source's hypothetical rank
from 25 to at best 17, outside the ten-candidate cutoff. They also promote
synthetic investigator/object cases above it. No variant passes the focused
screen, so no forced-pool reranker follow-up or production change was made.

## Method and source results

Kept the Q20 query, existing military hint, model/version and other 175
documents' combined retrieval scores fixed. Tested temporary annotations on
the actual source and the exact four synthetic reporter-role cases from the
[previous abbreviation experiment](q20-abbreviation-probe-20261107.md).
Each passage was scored through its full narrative and current sentence spans,
using its best representation. Controls reproduce all five previous control
ranks/scores and all 175 competitor identities/scores (tolerance 1e-6).

| Source condition | Cosine | Hypothetical rank |
|---|---:|---:|
| Original | .686278 | 25 |
| USAF → USAF (military) | .684839 | 25 |
| F16 → F16 (military fighter aircraft) | .692190 | 19 |
| Both annotations | .694944 | 17 |

All actual-source winners remain parent narratives. The candidate cutoff is
.700331. These are target-only derived-input probes against fixed competitors,
not benchmark hits or the result of annotating the whole index.

## Separate synthetic role challenges

Each cell is the hypothetical rank of an independent synthetic replacement for
the target; these are not actual reports or additional relevance labels.

| Case | Original | USAF annotation | F16 annotation | Both |
|---|---:|---:|---:|---:|
| Fighter nearby; civilian reports | 17 | 23 | 17 | 18 |
| Fighter investigates civilian report, does not observe UAP | 12 | 13 | **7** | **6** |
| Fighter explicitly did not report UAP | 26 | 30 | 19 | 24 |
| Civilian reports; fighter is the reported object | **4** | **4** | **2** | **2** |

The combined annotation slightly improves separation from the nearby and
negated-report cases. But the investigator and reported-object cases still
outscore the actual reporter source. Against the object case, the cosine gap
worsens from -.030385 to -.037937. Improving the source's score therefore
does not establish better reporter-role matching. No condition both recovers
the actual source within ten and excludes the unsupported cases.

## Integrity and disposition

Twenty source/scenario conditions were evaluated with all representation texts
and scores retained. Original source/asset files, all nine database tables,
application/migration/dependency files and benchmark label bytes match protected
before/after fingerprints. No index writes, source edits, model/default changes,
label additions, reranker calls, all-question benchmark or application test suite
ran. Experimental control/integrity assertions passed.

Do not enable these annotations based on this result. Stop this line of Q20
wording tuning; retain its source and role contrasts for broader retrieval/model
evaluation. Other remaining misses can now be reviewed. The source remains a
known failure under the unchanged reference configuration.

- [Reproducible script](diagnostics/q20/parenthetical_probe.py)
- [All exact inputs, scores, rankings and integrity fingerprints](results/q20-parenthetical-probe/20261108T025835697717Z/results.json)

Run `uv run python benchmarks/diagnostics/q20/parenthetical_probe.py` from the
repository root. Requires the previous abbreviation artifact and writes a
timestamped Git-ignored result. November 8 UTC corresponds to November 7 locally.
