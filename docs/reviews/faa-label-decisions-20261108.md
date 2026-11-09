# Accepted supplemental FAA labels — 2026-11-08

The user accepted all ten proposed rank-one sources for Q6/Q7/Q8/Q9/Q11/Q15/
Q16/Q21/Q23/Q26. Independent contextual review agrees with those relevance
judgments. The additions are in [faa_questions_v4.json](../../benchmarks/faa_questions_v4.json).
All 50 questions and every previous source label remain unchanged; each of the
ten questions receives exactly one additional filename/page label. V3 and its
historical runs remain intact. No new retrieval or rescoring was performed.

## Independent review

| Question | Accepted PDF, page 1 | Finding |
|---|---|---|
| Q6 | 237UAP00258.pdf | Direct basketball-size description. The report's apparent-balloon description is compatible with this question and its existing label; acceptance does not require an unexplained object. |
| Q7 | 237UAP00075.pdf | Explicitly says multiple aircraft reported the same phenomenon. Tentative identifications later in the account do not negate this condition. |
| Q8 | 237UAP00264.pdf | Directly states three white lights. |
| Q9 | 237UAP00482.pdf | Relevant under the accepted broad reading of triangular patterns; retains the wording qualification below. |
| Q11 | 237UAP00618.pdf | Directly states rapidly moving lights. |
| Q15 | 237UAP00353.pdf | Directly states orbiting lights at varying altitudes. |
| Q16 | 237UAP00129.pdf | Directly states circling lights. Reported altitude is preserved as a source assertion. |
| Q21 | 237UAP00356.pdf | Explicitly states ATC observation and no TCAS observation in the same account, in the requested direction. |
| Q23 | 237UAP00363.pdf | Brightness, smoke and apparent breakup/disappearance all occur in the same narrative. |
| Q26 | 237UAP00357.pdf | Directly mentions a possible Starlink correlation, preserving its tentative wording. |

## Qualifications retained with the labels

**Q9 — formation versus motion.** The source says lights were “moving in
triangular pattern” and then “forming a line.” This is a reasonable broad
relevance match, and the user accepted it. It does not unambiguously establish
a fixed simultaneous triangular arrangement, nor a triangular craft. That
ambiguity remains in the review metadata; the question was not rewritten to
fit the source.

**Possible parallel reports, not independent sightings.** The following pairs
have matching identifying details and appear to describe the same encounters:

| Question | New source / prior label | Matching details |
|---|---|---|
| Q6 | 00258 / 00509 | N5245K/C172, April 25, 2023, near PNS; basketball-sized balloons with wires. |
| Q15 | 00353 / 00609 | DAL757, PHX–ATL, February 14, 2024, FL370, 50 W HSV; orbiting lights at varying altitudes. |
| Q21 | 00356 / 00611 | N151SD, LAS–TEB, February 18, 2024, PUB/Lamar area; same sensor relationship and AAL2514 account. |
| Q23 | 00363 / 00621 | JCT/Junction VOR, eastbound bright smoking rocket-like account near FL360; matching apparent breakup/disappearance. |

These are assistant-inferred relationships, not verified event identities. No
records were merged and no incident dates were changed. In particular, Q23's
two source forms display different dates/time contexts. Each PDF remains a valid
retrieval target, but the pair must not be presented as independent corroboration.

**Preserve uncertainty.** Q23 says “appeared” and “and/or disappear,” not proven
physical fragmentation. Q26 says lights “may correlate,” not confirmed Starlink.
Q21's TCAS statement does not establish a collision-avoidance malfunction.
These qualifications do not invalidate the questions' accepted relevance matches.

## Validation and remaining work

Checked each new source's original-byte SHA-256 and exact evidence substrings
against fresh native extraction. Read full candidate context and compared it
with existing labels. Visually inspected Q9, Q21 and Q23's original PDF pages.
The existing read-only dataset validator passed for all 50 questions. An explicit
preservation check confirmed that only the ten source additions changed the
question records. No application/model/index/database changes or test-suite run
were needed for this data-only revision.

The [review packet](faa-label-review-20261108.md) records the ten acceptances;
its other 95 candidates remain unjudged. Labels remain incomplete, and these
observed-miss additions are development judgments rather than a fresh holdout.
The historical 29/50 score still refers to v3 labels and the pre-token-upgrade
index. A later comparison must separate label changes from index changes.
