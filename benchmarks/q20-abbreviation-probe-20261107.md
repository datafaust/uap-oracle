# Q20 abbreviation expansion diagnostic — 2026-11-07

Expanding F16 improves the supporting source from hypothetical retrieval rank
25 to 19, but no expansion reaches the ten-candidate cutoff. USAF expansion
alone slightly worsens rank. Separate synthetic cases demonstrate persistent
reporter-role confusion. No production change is supported by this experiment.

## Controls and method

Used the unchanged Q20 embedding query with its existing military hint,
`BAAI/bge-small-en-v1.5` dimension 384, version
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.
All 175 competing documents retain their original combined narrative/sentence
scores. For each temporary target passage, embedded its full parent plus
sentences from the current splitter; ranked its best representation against
those fixed competitors. Original text reproduces source rank 25 / .686278,
and original top-ten candidates match the saved benchmark exactly.

These are target-only derived-input diagnostics, not a uniformly transformed
index or scored benchmark improvement. Expanding F16 to fighter aircraft is
explicit diagnostic enrichment, not a correction to original source text.

| Condition | Substitution | Best cosine | Hypothetical rank |
|---|---|---:|---:|
| Control | None | .686278 | 25 |
| USAF | USAF → U.S. Air Force | .683816 | 26 |
| F16 | F16 → F-16 fighter aircraft | .690593 | 19 |
| Combined | Both | .690626 | 19 |

All actual-source conditions win through the parent narrative. The cutoff is
.700331, above every variant. USAF expansion creates an additional sentence
boundary after `U.S.` under the existing splitter (five sentences become six);
the winning parent score is unaffected by sentence splitting itself. No
abbreviation-aware sentence-splitting change was introduced.

## Synthetic reporter-role screen

Created separate source-style challenges keeping the location/report boilerplate
but specifying a civilian reporter with a fighter nearby, a fighter investigating
the civilian report, a fighter explicitly not reporting, or a fighter as the
reported object. Exact texts are in the artifact. They are not real records,
source evidence or labels. Hypothetical ranks use the same fixed 175 competitors.

| Synthetic case | Control | USAF | F16 | Combined |
|---|---:|---:|---:|---:|
| Fighter nearby; civilian reports | 17 | 23 | 14 | 18 |
| Fighter investigates civilian report, does not observe UAP | 12 | 13 | **7** | **8** |
| Fighter explicitly did not report UAP | 26 | 25 | 25 | 24 |
| Civilian reports; fighter is described as reported object | **4** | **4** | **2** | **2** |

The expanded investigator case would enter the candidate pool while the actual
fighter-reporter source remains outside it. The fighter-as-object case ranks
within four even in control. This supports concern about reporter-role matching;
it is bounded synthetic evidence, not proof of a failure in these exact forms
in the real corpus. No condition passes the focused source-recovery/role screen.

## Integrity and disposition

Scored four conditions across the actual source and four synthetic cases,
preserving exact text and all representation scores. Nine database table
fingerprints and protected input/assets/application/migration/dependency/label
file hashes match before/after. No source edits, index writes, model/default
changes or label additions. No reranker, all-question benchmark or application
test suite ran. Experimental control/integrity assertions passed.

Do not promote these substitutions based on this result. If further Q20 work
is useful, a separate forced-pool reranker test can determine whether MiniLM
recognizes the real source when supplied. That would be a diagnostic, not a
retrieval success. Otherwise retain Q20 as a known miss and continue reviewing
remaining questions before selecting a broader model/retrieval experiment.

- [Reproducible script](diagnostics/q20/abbreviation_probe.py)
- [Exact source variants, synthetic cases, scores and integrity checks](results/q20-abbreviation-probe/20261108T025442881453Z/results.json)
- [Military hint on/off control](q20-hint-comparison-20261107.md)

Run `uv run python benchmarks/diagnostics/q20/abbreviation_probe.py`. Results
are timestamped and Git-ignored. November 8 UTC corresponds to November 7 locally.
