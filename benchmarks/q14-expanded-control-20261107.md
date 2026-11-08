# Q14 expanded-corpus control verification — 2026-11-07

Reproduced the expanded 176-PDF benchmark's Q14 behavior through the API search
function and independently through fixed-pool reranking. All ten candidate
identities, final ordering and MiniLM scores reproduced (score tolerance 1e-4;
retrieval cosine tolerance 1e-6). The supporting source remains ninth in initial
retrieval and seventh after reranking. No experimental query or source rewrites
were tested in this control.

## Exact inputs and truncation

Embedding input:

> Are there reports of unidentified aircraft appearing to fight one another? Related wording: aircraft dogfighting.

Actual MiniLM query captured at the runtime tokenizer boundary:

> Are there reports of unidentified aircraft appearing to fight one another?

The hint is embedding-only. The follow-flights policy does not trigger. All ten
MiniLM passage inputs match their complete stored parent chunks without spacing
edits. The supporting input is `237UAP00604.pdf`, PDF page 1, chunk
`5043c13c8873d609d522b90f`:

> PRELIM INFO FROM FAA OPS: SAN FRANCISCO, CA/UFO-UAP ACTIVITY/0502P/OAKLAND ARTCC ADVISED CHINA
> REGISTERED EVA 008, B77W, TAIPEI, TAIWAN (RCTP) - SFO, REPORTED AN UNIDENTIFIED AERIAL PHENOMENON
> OF ACFT DOGFIGHTING AT FL500 FROM THE 12 O'CLOCK POSITION WHILE W BOUND AT FL370 450 NM WEST OF
> SFO. ATC REPORTED NO UAP OBSERVED ON RADAR. WOC 7-3333 RC/JA

Captured actual query/passage pairs during the fixed-pool call and compared
every non-padding runtime token ID with independently encoded, untruncated,
unpadded token IDs. All ten match exactly and have zero overflow encodings.
The source pair uses **116 tokens**; the largest pair uses **220**, below the
application's 512-token limit. Recorded counts also match the saved benchmark.
The complete dogfighting sentence reaches the model; truncation is ruled out
for this run.

## Reproduced ten-candidate ranking

MiniLM scores are raw logits, not probabilities.

| Final rank | PDF | Initial rank | MiniLM score | Pair tokens |
|---|---|---:|---:|---:|
| 1 | 237UAP00055.pdf | 7 | 1.325608 | 76 |
| 2 | 237UAP00105.pdf | 1 | 1.315877 | 220 |
| 3 | 237UAP00064.pdf | 10 | 1.277410 | 77 |
| 4 | 237UAP00075.pdf | 2 | 0.611865 | 154 |
| 5 | 237UAP00083.pdf | 4 | -2.582047 | 69 |
| 6 | 237UAP00012.pdf | 8 | -2.753827 | 104 |
| **7** | **237UAP00604.pdf** | **9** | **-3.511518** | **116** |
| 8 | 237UAP00618.pdf | 5 | -3.675111 | 109 |
| 9 | 237UAP00034.pdf | 3 | -4.019288 | 116 |
| 10 | 237UAP00628.pdf | 6 | -5.001030 | 134 |

## Integrity and next step

Verified the ten source asset hashes, document/page identities, and exact
reconstruction of parent text from recorded page spans. All nine database table
fingerprints, original input and asset hashes, application/migration files,
dependencies and benchmark labels are unchanged before/after. No application
test suite or whole-question benchmark ran; no index or application changes were
made. Runtime instrumentation was confined to this diagnostic process.

The control establishes a reproducible ranking failure with complete, correct
inputs. It does not establish that terminology, abbreviations or formatting
cause the failure. Next, test those factors one at a time on this unchanged
ten-document pool, retaining contradiction checks before proposing a change.

- [Reproducible script](diagnostics/q14/expanded_control.py)
- [Exact captured inputs, scores, token checks and integrity fingerprints](results/q14-expanded-control/20261108T023452980588Z/results.json)
- [Expanded-corpus benchmark](baseline-009-expanded-corpus.md)

Run `uv run python benchmarks/diagnostics/q14/expanded_control.py`. It requires
the historical expanded-corpus result and writes a timestamped, Git-ignored
artifact. November 8 UTC corresponds to November 7 locally.
