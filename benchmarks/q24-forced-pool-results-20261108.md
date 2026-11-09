# Q24 unchanged-source forced-pool check — 2026-11-08

**Supporting 237UAP00626.pdf finishes eighth of eleven after manual inclusion.**
It remains outside the final five. The original ten-candidate control and every
shared candidate score reproduce exactly. Q24 has both candidate exclusion and
conditional ranking limitations with the current question/model/source inputs.

## Frozen experiment

Followed the [two-call design](q24-forced-pool-design-20261108.md): original Q24
question, pinned production MiniLM/runtime and the original ten full-parent
passages in saved retrieval order. First reproduced their control; then appended
the unchanged supporting narrative as slot eleven. No removals, shortening,
abbreviation expansion, query rewriting or source-specific evidence substitution.

Question: **Did a Navy aircraft report a spherical object approximately one to
two meters across?**

Source 00626 is PDF page 1, chunk `b7120d031906df34827eeeaa`. Its actual measured
combined first-stage rank remains **75/575**. Slot eleven is an artificial
insertion, not an improvement to retrieval. The full parent retains `USN
CNV3460, C130` and `REPORTED AN ORB 1-2 METERS IN DIAMETER` together in its first
sentence. The [initial audit](q24-initial-audit-20261108.md) shows the exact chunk,
final-five passages and parent/sentence ranks.

## Actual results

| Measure | Result |
|---|---:|
| Maximum control difference from saved scores | **0.0** |
| Maximum shared score difference after insertion | **0.0** |
| Supporting-source forced-pool rank | **8 / 11** |
| Supporting-source raw MiniLM score | **-2.573311** |
| Fifth original competitor's score | -1.235097 |
| Target minus fifth original competitor | **-1.338214** |
| Target in hypothetical final five | **No** |

Raw scores are logits, not probabilities. The final five remain identical:

| Rank | PDF, all page 1 | Raw MiniLM score |
|---|---|---:|
| 1 | 237UAP00054.pdf | .753050 |
| 2 | 237UAP00290.pdf | .487669 |
| 3 | 237UAP00376.pdf | -.050853 |
| 4 | 237UAP00266.pdf | -.700655 |
| 5 | 237UAP00272.pdf | -1.235097 |
| 6 | 237UAP00077.pdf | -1.918181 |
| 7 | 237UAP00105.pdf | -1.953169 |
| **8** | **237UAP00626.pdf — supporting source** | **-2.573311** |
| 9 | 237UAP00318.pdf | -2.731167 |
| 10 | 237UAP00094.pdf | -4.235026 |
| 11 | 237UAP00630.pdf | -9.369127 |

The unchanged final five do not establish the Navy-reporter/spherical-object/
one-to-two-meter conjunction. Candidate retrieval improvement alone would not
recover the source in this fixed pool and current full-parent preparation.
This is not a claim about every possible wider pool or alternative model.

## Recommended next step

Run a separately frozen one-factor terminology comparison, beginning with the
Navy/USN relationship. Compare the original fixed pool with a single query-side
definition, and separately a uniform whole-word USN expansion in derived passage
inputs; do not combine the changes. First inspect all affected real inputs and
record the exact definition before scoring. Keep shape and numeric wording
unchanged so the experiment can isolate the proposed contributor.

Any recovery must be accompanied by reporter-role and conjunction controls:
Navy as observer versus notified/investigating party; civilian observer; wrong
shape/size; explicit denial; and facts from different incidents. Synthetic
replacements must have no real citations. Q22/Q36 demonstrate why positive-source
recovery by itself is insufficient. Vocabulary remains an untested hypothesis;
no follow-up clarification, synthetic scoring or new condition ran here.

Do not prioritize layout cleanup or adjacent windows for this source: the
correctly selected narrative already holds all conditions in one sentence.
Keep candidate-pool changes separate from ranking interventions and retain
production defaults/labels/index unchanged.

## Verification and reproduction

Executed **two scoring calls / 21 actual model pairs**, maximum **223 tokens**.
Every runtime token sequence equals independent untruncated encoding. Verified
eleven current chunks/assets and sixteen returned/candidate references, source
page/character spans, fresh native PDF text, original hashes and local asset
routes. Table fingerprints match the initial Q24 corpus and before/after state.

All nine database table/protected source/application/dependency fingerprints
and frozen design/script/reference/audit/v7 hashes match. No retrieval/embedding,
source/index/label/default/model/application changes, aggregate benchmark or app
test-suite run. Diagnostic control/source/token/state assertions pass; the source
recovery criterion fails. Existing FastAPI/httpx deprecation warning emitted.

```sh
uv run python benchmarks/diagnostics/q24/forced_pool.py
```

- [Script](diagnostics/q24/forced_pool.py)
- [Pre-scoring exact inputs and hashes](results/q24-forced-pool/20261109T004708482369Z/frozen-inputs.json)
- [Exact rankings, inputs, token IDs, citation checks and state fingerprints](results/q24-forced-pool/20261109T004708482369Z/results.json)

Requires unchanged local corpus/original assets, saved Q24 audit/reference and
cached MiniLM. Outputs are Git-ignored. November 9 UTC / November 8 locally.
