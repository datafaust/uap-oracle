# Q5 original source: why initial rank 7? — 2026-11-08

The original source 00007 ranks **4th using full parents**, **5th using sentences**
and **7th using the maximum of both per document**. Its best sentence contains
the correct aircraft-resemblance evidence. Several competitors gain still-higher
scores from generic aircraft-reporting sentences. Thus the combined representation
pool explains the immediate rank movement; this does not establish the internal
semantic reason the model prefers those competitors.

This diagnoses original-source coverage, not partial-credit judgments or new
label acceptance. The additional Q5 source already accepted in v7 is unchanged.
No reranking or overall question-score measurement ran here.

## Fixed controls and actual measurements

Froze the [design](q5-representation-design-20261108.md) before scoring. Used the
unchanged Q5 wording, prepared embedding input, BGE model/revision/dimension,
575-document token-safe index and reviewed-spacing view. No glossary/hint or
multi-query expansion triggers for Q5. Computed source rankings separately by
parent, sentence and maximum across both. These are first-stage cosine rankings,
not new MiniLM rankings or proposed application defaults.

| Representation | Original source rank | Winning cosine |
|---|---:|---:|
| Full parent only | 4 | .769749 |
| Sentence only | 5 | .776464 |
| Parent + sentence, maximum per document | 7 | .776464 |

The highest target match is:

> 2359 PCT reports the pilot was interviewed and he reported that
> the aircraft was red and had structure, was not a balloon, not round, not elliptical and seemed to be an aircraft.

The sentence is correctly separated and mapped to original page 1, characters
924–1102 (end-exclusive), chunk characters 400–578. It has 40 embedding tokens,
no unknown tokens and no truncation. Its parent has 154 tokens and no unknown
tokens. Sentence splitting has not hidden the relevant description.

## The six documents ahead of the original source

| Initial rank | PDF | Winning representation | Cosine |
|---|---|---|---:|
| 1 | 00300 | “Multiple other aircraft reported a similar sighting.” | .832940 |
| 2 | 00105 | “Two other aircraft reported seeing same object.” | .827915 |
| 3 | 00410 | “SEVERAL OTHER AIRCRAFT REPORTED THE SAME SIGHTING.” | .823874 |
| 4 | 00230 | Full narrative describing flashes that may be space junk | .785876 |
| 5 | 00312 | “PIC reported lights indicating the target was an aircraft.” | .781504 |
| 6 | 00063 | Full narrative with no additional appearance information | .780862 |
| 7 | **00007** | **Pilot's aircraft-description sentence quoted above** | **.776464** |

The top three winning sentences describe aircraft as observers, not the observed
object's resemblance. This supports a focused test of reporter/object relationships
and generic reporting-language similarity. It does not prove a particular internal
attention mechanism, nor that the model identifies space junk as an aircraft.

Sentence mode improves the target's own score, but also boosts competing
documents. Combining the modes brings together competitors from both: the
target score does not fall, yet its rank becomes seven. In particular,
00300/00105/00410/00312 overtake its combined score via sentence representations
despite having lower parent scores than the original source's parent.
The space-junk source and 00063 also outrank it in parent-only retrieval, so the
problem is not solely maximum-per-document fusion or sentence selection.

The original source remains inside the ten-candidate pool. Its later saved
MiniLM rank 6 is a separate ordering problem; this audit does not claim that
switching to parent-only retrieval fixes final ranking or improves all questions.

## Source/extraction checks

Fresh native text matches the stored original page exactly; parent reconstruction,
sentence offsets and original asset hash verify. Visual inspection confirms the
joined words in earlier source sentences also appear in the rendered PDF. They
are not an established extraction-only defect. They remain unchanged, and the
correct evidence sentence is intact. Zero unknown-token counts do not prove
formatting has no semantic effect, but there is no measured truncation or missing
evidence to explain this rank.

All 575 independently assembled combined document ranks/scores match actual
runtime retrieval; the saved top ten chunk IDs/scores reproduce within 1e-6.
All target representation runtime token IDs match untruncated encodings. All
nine database table fingerprints and protected application/source/asset/input
file hashes remain unchanged. Actual diagnostic assertions pass; no application
test suite was rerun for this read-only measurement.

## Recommended next probe

Run a small, separately frozen semantic-role screen before changing production:

1. Compare controlled positive resemblance wording, an aircraft merely reporting
   an object, and an explicitly negated resemblance. Keep vocabulary and surrounding
   context as similar as practical; label the fixtures synthetic with no real PDF
   citations. Compare their scores against the unchanged query and each other.
2. Separately test an equivalent query wording such as “objects that looked like
   aircraft” against all unchanged document representations. Require baseline
   reproduction first and inspect whether generic observer sentences still win.
   Do not combine query rewrites and passage edits in one condition.
3. If necessary, isolate source context by comparing the intact evidence sentence
   with clearly marked derived excerpts. Treat that as a diagnostic substitution,
   not a production evidence-selection rule or benchmark recovery.

Evaluate positives and negative cases together. Do not promote a wording change
because it helps this known source, disable sentence retrieval from this one
query, expand the pool unnecessarily when the source is already present, or fix
source spelling to obtain a better score. Broader evaluation follows any promising
screen. Investigate MiniLM's final 6th-place ordering separately afterward.

## Artifacts

```sh
uv run python benchmarks/diagnostics/q5/representation_audit.py
```

- [Design](q5-representation-design-20261108.md)
- [Diagnostic script](diagnostics/q5/representation_audit.py)
- [All rankings, target sentence scores and integrity evidence](results/q5-representation-audit/20261108T232520639917Z/results.json)
- [Original PDF page render](results/q5-representation-audit/20261108T232520639917Z/original-page.png)

Saved at `2026-11-08T23:25:20.639917+00:00`. Execution embeds one unchanged query
and the existing derived spacing representations as needed; it performs no
reranking, index/source/label/default edits, partial-credit work or database writes.
Artifacts are local and Git-ignored. The semantic-role screen above has not run.
