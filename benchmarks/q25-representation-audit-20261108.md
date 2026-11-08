# Q25 parent and sentence audit — 2026-11-08

The position and shape evidence occupy separate stored sentences. The full
narrative scores higher than every target sentence, but misses the ten-document
pool even with sentence competition removed. This supports testing shorter
context windows; it does not yet establish splitting as the cause or a fix.

## Controls and scope

Unchanged Q25: “Are there reports of a small cylindrical object passing very
close beneath an aircraft’s wing?” No glossary/hint/policy expansion matches.
Used stored parent and sentence vectors for 176 documents, retaining the active
reviewed-spacing overlay for applicable competitors. Model:
`BAAI/bge-small-en-v1.5`, dimension 384, version
`fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`.

Independent combined scoring reproduces the runtime ordering of all 176
documents and all ten saved expanded-benchmark candidate identities/scores
(tolerance 1e-6). Each comparison mode ranks its own full corpus by the best
eligible representation per document. These are first-stage document ranks,
not final reranker ranks or a new all-question benchmark.

## Target ranks

Source: `237UAP00636.pdf`, PDF page 1.

| Mode | Source rank | Winning cosine | Tenth-document cosine |
|---|---:|---:|---:|
| Parent only | 42 | .739375 | .761767 |
| Sentence only | 21 | .731738 | .745902 |
| Parent plus sentences | 44 | .739375 | .763074 |

Sentence-only rank improves despite a lower source score because the competing
representation set changes. Combined mode selects the parent; adding sentences
to the corpus moves the source down two places relative to parent-only mode.
Removing sentence competition therefore does not recover it within ten.

## Every stored target sentence

Offsets below are chunk-relative, zero-based, end-exclusive. Line breaks are
joined for readability here; the artifact preserves exact text and page offsets.

| Offsets | Cosine | Stored sentence |
|---|---:|---|
| [0,242) | .731738 | PRELIM INFO FROM FAA OPS: AVENAL, CA/UFO-UAP ACTIVITY/1500P/LOS ANGELES ARTCC ADVISED PUBLIC USE TROY21, BEECH B350, RIV - SJC, REPORTED AN UNIDENTIFIED AERIAL PHENOMENON TRAVEL 10 FEET BELOW RIGHT WING WHILE AT FL200, 20 SE AVENAL VOR (AVE). |
| [243,270) | .573330 | NO EVASIVE ACTION REPORTED. |
| [271,332) | .627031 | THE UAP WAS DESCRIBED AS A FOOTBALL SIZED, CYLINDRICAL SHAPE. |
| [333,363) | .560041 | LEO NOTIFICATION NOT REPORTED. |
| [364,386) | .496222 | WOC 202-267-3333 JF/MO |

The best sentence is the position statement, not the cylindrical description.
The shape sentence alone does not approach the combined cutoff. This is a
whole-query embedding comparison, not a lexical test of the word cylindrical.
The position sentence also contains substantial operational context; no probe
has isolated its effect.

## Competing representations

Combined first-stage leaders:

1. `237UAP00094.pdf`, .802497, sentence: “Unknown color or size as it passed
   underneath of the aircraft.”
2. `237UAP00105.pdf`, .798200, sentence: “Two other aircraft reported seeing
   same object.”
3. `237UAP00054.pdf`, .786089, parent: a glowing cylindrical object paralleling
   the aircraft approximately 3,000 feet above it.

The first two also lead sentence-only retrieval; parent-only leaders are
00054, 00055 and 00007. Full rankings and exact winning representations for
all three modes are saved. These partial matches do not establish the full
requested conjunction; no new relevance labels were assigned.

## Verification and next diagnostic

All stored sentence substrings were checked against parent offsets. Target
sentence page spans and full parent reconstruction were checked against stored
page text; the original target asset hash was verified. Nine database table
fingerprints and original/assets/application/migration/dependency/label file
hashes match before/after. No index/source/label/application changes, reranking,
new query formulations or window embeddings were performed. Diagnostic
assertions passed; no application test suite was rerun.

Next: test unchanged contiguous source windows, including three-sentence
windows because the no-evasive-action sentence separates position and shape.
Any initial target-only comparison must be marked hypothetical; a fair
retrieval comparison must apply the same window rule to all documents.

- [Reproducible script](diagnostics/q25/representation_audit.py)
- [Exact texts, all rankings and integrity checks](results/q25-representation-audit/20261108T140726185202Z/results.json)
- [Expanded-corpus baseline](baseline-009-expanded-corpus.md)

Run `uv run python benchmarks/diagnostics/q25/representation_audit.py` from the
repository root. Requires the saved baseline, local index and cached embedding
model. Output is timestamped and Git-ignored.
