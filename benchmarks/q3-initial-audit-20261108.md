# Q3 initial retrieval and representation audit — 2026-11-08

**Supporting 237UAP00005.pdf page 1 ranks 19/575 in combined retrieval**, outside
the current ten-candidate reranker pool. The complete rapid/stationary/rapid
sequence remains intact in one 30-token sentence. No layout fallback, omitted
sequence, abbreviation gap or tokenizer clipping is demonstrated.

Question: **are there reports of a bright light alternating between rapid
movement and remaining stationary?**

## Exact supporting chunk

[237UAP00005.pdf, PDF page 1](../data/raw/nara/493468575/pdfs/237UAP00005.pdf),
chunk `b6312ed9fa8df923f7d4b905`, source-page characters **[680,1009)**:

> Aircraft reported sighting a UFO, 30 SE ELY, and described it as a bright light that moves rapidly then is stationary then moves
> rapidly again. At 0533Z ZLC reports that an AAL197, B752, BOS-SFO, 60 SW ELY now in the same position as N933CL reports
> a bright lights but states it is probably a planet that sits low on the horizon.

This is the entire indexed narrative. The first sentence directly supplies the
requested bright-light motion sequence. The second attributes a tentative planet
explanation to the subsequent AAL197 report; it is not a confirmed identification
or necessarily a retraction by the first reporter. Preserve both accounts and
their uncertainty. This audit does not establish the observed object's nature.

Correct narrative selection, extraction status `ok`, fresh sorted native PDF
text, source/page spans, original hash and asset route verify. Visually compared
the supporting page. Direct document URL is null; the local original is available.

## Saved final five

These are saved baseline-013 final results, **not fresh reranking**. One new
unchanged first-stage query reproduces the saved ten candidate IDs/cosines.
Every citation below is PDF page 1. MiniLM raw logits and cosine scores are
different measures, not probabilities or calibrated evidence-support thresholds.

| Final rank | Source | Candidate rank | Cosine | MiniLM logit |
|---|---|---:|---:|---:|
| 1 | 237UAP00277.pdf | 3 | .804545 | -4.589503 |
| 2 | 237UAP00482.pdf | 10 | .790929 | -4.809049 |
| 3 | 237UAP00481.pdf | 9 | .790929 | -4.912623 |
| 4 | 237UAP00616.pdf | 6 | .798133 | -6.548337 |
| 5 | 237UAP00523.pdf | 1 | .840616 | -6.700788 |

**1. [237UAP00277.pdf](../data/raw/nara/493468575/pdfs/237UAP00277.pdf)**

> Aircraft reported an unidentified aerial phenomenon while S bound at 14,200 feet, 20NM SW of LAX. The unknown phenomenon
> was described as multiple stationary lights appearing to be synchronized. No evasive action taken. HQ DEN requested NORAD
> to check their systems, negative results. AWO advised.

Stationary lights; no rapid/stationary/rapid transition.

**2. [237UAP00482.pdf](../data/raw/nara/493468575/pdfs/237UAP00482.pdf)**

> PRELIM INFO FROM FAA OPS: BROWNLEE, ID/UFO-UAP ACTIVITY/2220M/W-ROC ADVISED UNITED 1325, B739, DEN -
> PDX, PILOTS REPORTED SEEING LIGHTS MOVING IN TRIANGULAR PATTERN AT THE 12 O'CLOCK POSITION AND
> ABOUT 15 TO 20 DEGREES ABOVE THE HORIZON. LIGHTS WERE MOVING AT A HIGH RATE OF SPEED. REPORTED
> SEEING AS MANY AS 2 TO 4 LIGHTS. THEY ALSO REPORTED THEM FORMING A LINE. ONE LIGHT GOT REALLY
> BRIGHT THEN DISAPPEARED. ACFT WAS AT UNKN ALTITUDE VCNTY OF THE BROWNLEE RESERVOIR. WOC 7-3333
> HM/JO

Rapid motion and brightness/disappearance changes; no stationary interval.

**3. [237UAP00481.pdf](../data/raw/nara/493468575/pdfs/237UAP00481.pdf)**

> PRELIM INFO FROM FAA OPS: BROWNLEE, ID/UFO-UAP ACTIVITY/2220M/W-ROC ADVISED DELTA 1156, A319, SLC -
> VANCOUVER, CANADA (CYVR), PILOTS REPORTED SEEING LIGHTS MOVING IN TRIANGULAR PATTERN AT THE 12
> O'CLOCK POSITION AND ABOUT 15 TO 20 DEGREES ABOVE THE HORIZON. LIGHTS WERE MOVING AT A HIGH RATE
> OF SPEED. REPORTED SEEING AS MANY AS 2 TO 4 LIGHTS. THEY ALSO REPORTED THEM FORMING A LINE. ONE
> LIGHT GOT REALLY BRIGHT THEN DISAPPEARED. ACFT WAS AT UNKN ALTITUDE VCNTY OF THE BROWNLEE
> RESERVOIR. WOC 7-3333 HM/JO

Same limitation as 00482. Their similar time/location/descriptions suggest related
accounts, but event identity is not established here. Preserve separate archival
identities and do not count similarity as independent corroboration.

**4. [237UAP00616.pdf](../data/raw/nara/493468575/pdfs/237UAP00616.pdf)**

> PRELIM INFO FROM FAA OPS: PRESQUE ISLE, ME/UFO-UAP ACTIVITY/0240E/BOSTON ARTCC ADVISED CANADA
> REGISTERED SUNWING 381, B738, VARADERO, CUBA (MUVR) - QUEBEC CITY, CANADA (CYQB), REPORTED AN
> UNIDENTIFIED AERIAL PHENOMENON VCNTY PRESQUE ISLE. THE UAP WAS DESCRIBED AS MULTIPLE BRIGHT
> WHITE LIGHTS AT FL550. THE LIGHTS APPEARED TO BE MOVING RAPIDLY AND CHANGING DIRECTIONS. WOC 7-
> 3333 HM/MC

Bright lights moving rapidly and changing direction; no stationary interval.

**5. [237UAP00523.pdf](../data/raw/nara/493468575/pdfs/237UAP00523.pdf)**

> PRELIM INFO FROM FAA OPS: LOS ANGELES, CA/UFO-UAP ACTIVITY/2152P/LOS ANGELES ARTCC ADVISED DELTA
> 2054, B738, SFO - LAX, REPORTED AN UNIDENTIFIED AERIAL PHENOMENON WHILE S BOUND AT 14,200 FEET 20 SW
> LAX. PHENOMENON DESCRIBED AS MULTIPLE STATIONARY LIGHTS APPEARING TO BE SYNCHRONIZED. NO
> EVASIVE ACTION TAKEN. LEO NOTIFICATION NOT REPORTED. WOC 7-3333 MO/JG

Stationary lights; no alternating movement. Similarity to 00277 is not a verified
event association. These passage-support notes are assistant analysis, not new
accepted relevance labels; source labels remain incomplete.

## Representation findings

Same original query, corpus, model and stored vectors, deduplicated by document:

| Mode | Target rank / 575 | Target best cosine | Tenth-place cosine |
|---|---:|---:|---:|
| Parent only | **14** | .739400 | .741651 |
| Sentence only | **19** | .766930 | .790929 |
| Combined reference | **19** | .766930 | .790929 |

The target's combined margin below tenth is **-.023999**. Sentence scoring raises
its similarity but competitors gain too; the better numeric score does not imply
better rank. The winning target sentence already contains the whole relationship.
There is no target MiniLM score/final rank yet, because it is excluded.

| Target input | Cosine | BGE tokens |
|---|---:|---:|
| Complete narrative, both sentences | .739400 | 85 |
| Bright light rapidly → stationary → rapidly | **.766930** | **30** |
| Subsequent report, tentative planet explanation | .643980 | 57 |

No unknown tokens or observed tokenizer clipping. Source text is unchanged by
the spacing profile. Glossary/hints add nothing and query policy adds no extra
formulation. A causal effect from the later planet account on MiniLM has not
been tested; do not strip that source context merely to improve scores.

All ten initial winners are sentences. Highest similarity is stationary lights
appearing synchronized (.840616), while the exact alternating sequence scores
.766930. Other leaders are stationary lights, moving lights or fast direction
changes. Initial ranks 6/7 and 9/10 contain repeated sentence text with tied
scores. The measured competition therefore favors partial topic matches over
the complete temporal relation; it does not establish an internal model cause.

Inspecting stored winners at ranks 11–20 finds additional partial motion,
brightness and stationary matches. Rank 18 says a bright light was `turning and
then stationary at times`, but does not itself explicitly state the requested
rapid/stationary/rapid sequence. This is not an accepted alternative label or a
full relevance review of those deeper reports.

## Recommended bounded next steps

1. **Compare actual candidate depth 10 versus 20, final five fixed.** Rank 19
   is close enough to admit without changing query/model/source representation.
   Freeze both conditions and verify the depth-ten control, exact shared scores,
   all twenty citations/token coverage and source's final rank/fifth-competitor
   margin. This tests it against the real additional competitors, rather than
   only manually appending it to the original ten. No production depth change
   or aggregate gain should follow from one source recovery.
2. **If ranking also fails, isolate it before any rewriting.** A forced eleven-
   source pool can separate the target-versus-original-ten question from the
   added competitors. Keep the entire original narrative, including the tentative
   planet account. Do not assume either the low raw logits or the later account
   explains failure; inspect inputs and scores first.
3. **Retain temporal-conjunction controls.** Compare a positive alternating
   account with stationary-only, rapid-only, brightness flashing while stationary,
   direction changes, different objects providing different behaviors, explicit
   denial and different incidents supplying separate conditions. Require correct
   pairwise preference and no unsupported promotions, not only source recovery.
   Synthetic cases must carry no real citations. Q22/Q24/Q36 failures show why
   this screen remains needed even if a larger pool recovers the real report.

Do not prioritize layout fixes, abbreviation expansion or sentence windows here:
no matching defect is observed and the complete sequence is already one short
sentence. Keep wider candidate/reranker/model work separate and measured across
fixed reviewed labels later. No proposed experiment was executed in this audit.

## Verification and artifacts

One unchanged first-stage query, actual **17-token** query encoding matches
independent untruncated encoding. All 575 reconstructed combined ranks match the
runtime retriever; saved top-ten IDs/cosines reproduce within 1e-6. Verified target
parent/sentence page spans and tokenizer coverage, fresh native PDF text and
eleven original assets/chunks/sixteen references with source hashes/HTTP routes.
Visually compared the supporting page.

All nine database table/protected-file fingerprints and frozen script/design/
reference/v7 hashes match before/after. No new reranking, synthetic inference,
source/index/labels/default/model changes, full benchmark or app test-suite run.
Audit assertions passed; existing FastAPI/httpx warning emitted.

```sh
uv run python benchmarks/diagnostics/q3/initial_audit.py
```

- [Script](diagnostics/q3/initial_audit.py)
- [Frozen audit scope](q3-initial-audit-design-20261108.md)
- [Full ranks, source/chunks, saved top five and verification](results/q3-initial-audit/20261109T005334382434Z/results.json)
- [Supporting-page rendering](results/q3-initial-audit/20261109T005334382434Z/original-page.png)

Requires saved local reference, unchanged corpus/original assets and cached model.
Outputs remain Git-ignored. Run was November 9 UTC / November 8 locally.
