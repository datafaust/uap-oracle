# Q20 military hint on/off — 2026-11-07

The current military hint improves the supporting source's initial rank from
61 to 25 on the 176-PDF corpus, but neither condition reaches the top-ten pool
or returns the source in five. Removing the hint is not a Q20 fix. Military
topic matches remain prominent with or without the hint.

## Controls and results

Ran the API search path twice with the same question, corpus, glossary,
narrative-plus-sentence retrieval, reviewed spacing, follow policy, MiniLM
revision and ten-candidate/five-result limits. Only `query_hint` varies between
`aviation-v1` and `off`. Q20 triggers only the military hint; the follow policy
does not trigger. No source text was transformed.

Question: “Are there sightings reported by military fighter pilots?”

On appends `Related wording: military fighter aircraft; Air Force; USAF; Navy;
USN.` to embedding input. Off uses the question unchanged. MiniLM receives the
unchanged original question in both conditions.

| Measure | Hint on | Hint off |
|---|---:|---:|
| 237UAP00605.pdf initial rank | **25** | **61** |
| Source cosine | .686278 | .711002 |
| Tenth candidate cosine | .700331 | .737308 |
| Source in candidate pool | No | No |
| Source in final five | No | No |

Query vectors differ, so the higher source cosine with hint off does not
indicate better ranking. Rank and score relative to competing documents matter.
The source stays below each condition's ten-candidate cutoff.

Hint-on control reproduced all saved candidate identities/cosines and final
results/MiniLM scores (cosine tolerance 1e-6; reranker tolerance 1e-4). Full
176-document retrieval matched the API's ten-candidate pool in both conditions.
Six of ten candidates are shared; four differ.

## Final results

| Rank | Hint on | Hint off |
|---|---|---|
| 1 | 237UAP00076.pdf | 237UAP00076.pdf |
| 2 | 237UAP00012.pdf | 237UAP00012.pdf |
| 3 | 237UAP00090.pdf | 237UAP00034.pdf |
| 4 | 237UAP00034.pdf | 237UAP00111.pdf |
| 5 | 237UAP00105.pdf | 237UAP00063.pdf |

The military-range and NORAD-investigation reports remain first and second.
Their MiniLM scores are identical across conditions because query and passage
inputs are identical. The nearby-F22 report is initially first in both
conditions. Thus the known reporter-role mismatch persists without the hint;
it cannot be attributed solely to the added military vocabulary. This does not
identify a universal causal explanation or measure exhaustive relevance of the
new final results.

## Integrity and next diagnostic

All nine table fingerprints and protected original/assets/application/migration/
dependency/label file hashes are unchanged. No application changes, index
writes, source edits or label additions. No application test suite or all-26
benchmark ran. This was a two-condition Q20 diagnostic, with the reference
configuration preserved.

Keep the hint while diagnosing this source. Next options are controlled USAF
and F16 expansion in derived diagnostic text, or forced inclusion in a fixed
reranker pool to distinguish retrieval exclusion from ranking failure. Any
wording gain should be checked against military-involvement/reporting-role
contrasts before broader evaluation or promotion.

- [Reproducible script](diagnostics/q20/hint_comparison.py)
- [Both complete retrieval rankings, API responses and integrity checks](results/q20-hint-comparison/20261108T025131776279Z/results.json)
- [Previous candidate audit](q20-expanded-candidate-audit-20261107.md)

Run `uv run python benchmarks/diagnostics/q20/hint_comparison.py` from the
repository root. Output is timestamped and Git-ignored. November 8 UTC is
November 7 locally.
