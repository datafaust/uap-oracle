# Q25 contiguous-window probe — 2026-11-08

A three-sentence source window containing both the wing position and cylindrical
shape improves the target cosine only slightly, from .739375 to .742735. It
does not enter ten under any tested condition. Splitting the evidence remains
a representation limitation, but joining it this way is insufficient to fix
the current Q25 miss.

## Scope and controls

Used unchanged Q25 and the same 176-document corpus, pinned
`BAAI/bge-small-en-v1.5` embedding model (384 dimensions), and active
reviewed-spacing overlay as the [step-one audit](q25-representation-audit-20261108.md).
Protected state matches step one. Full baseline ordering and scores reproduce
through runtime retrieval, tolerance 1e-6.

Generated every contiguous exact-width two- and three-sentence window inside
each existing parent chunk, using the existing punctuation splitter. Windows
retain all intervening characters and sentences; none cross chunk boundaries.
The active spacing overlay applies consistently to affected competitors, with
original-text/page mappings preserved. Q25's target has no spacing edits.
Generated 556 two-sentence and 384 three-sentence windows. Embedded these
temporary inputs in memory; no index writes or source rewriting.

First compared target windows against the unchanged scores of the other 175
documents. Then supplemented existing parent/sentence representations with
each window family uniformly across the corpus, retaining max-score-per-document
selection. This is a Q25-only first-stage experiment, not a reranking result,
window-only retrieval comparison, or an all-question benchmark.

## Target windows against fixed competitors

Source: `237UAP00636.pdf`, PDF page 1. Sentence numbering refers to the five
stored sentences documented in step one. Ranks here are hypothetical because
only the target representation changes.

| Window | Content | Cosine | Hypothetical rank |
|---|---|---:|---:|
| 1–2 | Position + no evasive action | .722145 | 70 |
| 2–3 | No evasive action + shape | .685645 | 133 |
| 3–4 | Shape + LEO notice | .687175 | 133 |
| 4–5 | LEO notice + WOC contact | .522579 | 176 |
| 1–3 | Position + no evasive action + shape | **.742735** | **37** |
| 2–4 | No evasive action + shape + LEO notice | .705340 | 107 |
| 3–5 | Shape + LEO notice + WOC contact | .682483 | 137 |

Window 1–3 is exactly the original chunk from character 0 through 332
(end-exclusive), retaining the operational preamble and excluding the final
LEO/WOC text. It includes both requested properties without deleting the
intervening evasive-action sentence. The small improvement cannot isolate
evidence combination from removal of the ending text; the complete parent
already contains the conjunction.

## Uniform corpus comparisons

Every condition below retains existing parents and individual sentences.

| Added representations | Source rank | Source cosine | Source winner | Tenth-document cosine |
|---|---:|---:|---|---:|
| None: baseline | 44 | .739375 | Parent | .763074 |
| Two-sentence windows | 49 | .739375 | Parent | .764018 |
| Three-sentence windows | 39 | .742735 | Window 1–3 | .764018 |
| Both window sizes | 44 | .742735 | Window 1–3 | .766080 |

No source window reaches the original cutoff, even with competitors fixed.
Two-sentence windows do not improve the target score and add stronger
competitors. Three-sentence windows improve its rank, but the gain is too small
to enter the pool. Combining both sizes increases the target score while leaving
its rank unchanged from baseline. These observations do not establish the
behavior of every possible span size, embedding model or aggregation method.

## Verification and disposition

Reconstructed every parent from stored page spans and every window from its
original page offsets. Verified all runtime window tokenizer IDs against
untruncated encodings; maximum window length 185 tokens. Nine protected database
table fingerprints and original/assets/application/migration/dependency/label
hashes match before/after. Diagnostic assertions and `git diff --check` passed.
No source/index/default/label changes, reranker calls, synthetic wording changes,
all-question evaluation or application test suite ran.

Do not promote these windows as a Q25 fix. The next planned diagnostic is to
compare unchanged-source retrieval for separate shape and position queries
against the combined original question. Keep that separate from this run;
query wording probes do not establish a safe production rewrite.

- [Reproducible script](diagnostics/q25/window_probe.py)
- [Exact windows, all condition rankings, scores and integrity checks](results/q25-window-probe/20261108T141013882598Z/results.json)

Run `uv run python benchmarks/diagnostics/q25/window_probe.py` from the repository
root. Requires the saved step-one artifact, unchanged local index and cached
embedding model. Output is timestamped and Git-ignored.
