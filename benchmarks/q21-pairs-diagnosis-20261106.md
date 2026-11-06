# Q21: adjacent-sentence-pair diagnosis — 2026-11-06

Q21 is supported by adjacent source sentences that the active sentence index embeds separately. Embedding those two sentences together recovers the source at rank 1. However, adding all adjacent pairs to the current search does not increase overall known-source hits and worsens MRR and coverage. Do not enable a blanket pair index based on this experiment.

## Scope and integrity

Read project guidance, inspected Git status and current retrieval/indexing code, and ran only read-only database/API calls and in-memory embeddings. Application code, active narrative/sentence indexes, original PDFs/page text, benchmark questions and labels are unchanged. Only this report, the diagnostic script, and Git-ignored results/rendered page were written. Before/after fingerprints match for all nine database tables, all application Python and migration files, benchmark bytes and original PDF assets. No migrations, reindexing, ingestion or database-writing application tests ran.

Current corpus: 57 single-page documents, one narrative chunk each, 57 narrative vectors and 237 sentence vectors. Model: BAAI/bge-small-en-v1.5, dimension 384, revision `fastembed-0.9.1:aa8f8b060edb00e03bfdd08813a2949946c8ba55`. Sentence version: `punctuation-sentences-v1`. Extraction/chunking versions remain `pymupdf-native-ocr-v2` / `page-aware-narrative-2000-v2`.

## Reproduced path

Question: “Are there reports where air traffic control radar detected a UAP, but the aircraft’s collision-avoidance system did not?”

The aviation-v1 glossary matches TCAS and ATC and appends their existing definitions, including RA/TA. The exact same prepared query is used for every condition. No query rewriting, glossary changes, new model, lexical search, or reranker was tested.

Both Q21 API top-50 orders match independently computed exact cosine orders (maximum score differences below 3e-7). All 26 control top-five lists match the previously saved narrative and narrative-plus-sentence runs. Fresh vectors exactly match the stored target narrative and all seven target sentence vectors. Fresh PDF extraction matches stored page text. A newly rendered original PDF page was visually checked and contains the evidence.

Token counts including special tokens: prepared query 54, target narrative 148, evidence pair 22, longest candidate pair 99, versus tokenizer limit 512. Truncation is not involved.

| Condition | Q21 target rank | Cosine |
|---|---:|---:|
| narrative | 18 | 0.709717 |
| narrative_sentences | 7 | 0.752491 |
| Add evidence pair to target only (isolation probe) | 1 | 0.847734 |
| All documents: pairs_only | 1 | 0.847734 |
| All documents: narrative_pairs | 1 | 0.847734 |
| All documents: narrative_sentences_pairs | 1 | 0.847734 |

The current winning target sentence is “HOWEVER, UAP WAS OBSERVED ON ATC FACILITY RADAR.” (0.752491). “UAP NOT OBSERVED ON TCAS.” alone scores 0.702977. Together, the exact verbatim span scores 0.847734:

> UAP NOT OBSERVED ON TCAS. HOWEVER, UAP WAS OBSERVED ON ATC FACILITY RADAR.

Source: `237UAP00611.pdf`, PDF page 1; parent chunk `26cbd19ff4abdd81510f655e`. Pair offsets [383,457) within that chunk, [605,679) in unchanged page text. Parent narrative offsets [222,746). The target-only probe changes only its score and is not a fair retrieval improvement measurement. The all-document comparison below is the general test.

## Actual competitor evidence

The current narrative-plus-sentence top five do not establish the requested ATC-positive / TCAS-negative relationship:

| Rank | Source | Score | Evidence reviewed |
|---:|---|---:|---|
| 1 | 237UAP00606.pdf | 0.787611 | UAP NOT OBSERVED ON ATC RADAR — opposite radar condition |
| 2 | 237UAP00612.pdf | 0.783531 | UAP NOT OBSERVED ON ATC FACILITY RADAR — opposite radar condition |
| 3 | 237UAP00632.pdf | 0.782671 | TCAS RA received, but no primary or secondary ATC radar returns — opposite sensor pattern |
| 4 | 237UAP00631.pdf | 0.771855 | UAP NOT OBERSVED ON ATC RADAR — opposite radar condition; original spelling retained |
| 5 | 237UAP00618.pdf | 0.764287 | UAP WAS NOT OBSERVED ON ATC RADAR SYSTEMS — opposite radar condition |

This demonstrates that current similarity ranking favors sensor/topic overlap while failing to order the required relationship correctly. It does not prove an internal model mechanism or that the model handles all negation poorly. The glossary may also influence scores, but its contribution was held fixed and not isolated here.

## Consistent whole-benchmark comparison

Generated every adjacent two-sentence window within each existing narrative chunk using the active sentence splitter: 180 exact source spans across 55 documents. Two documents have only one sentence and therefore no pair; pair-only retrieval cannot retrieve them. No windows cross parent chunks. Every pair was checked against its recorded original page substring. No sentences were paraphrased, reordered, or normalized.

All methods use the same 26 unchanged draft-v2 questions, labels, aviation-v1 preparation and model/revision. Scores are exact cosine, grouped by maximum per document before selecting five unique documents. `narrative_pairs` retains narratives but omits single-sentence vectors; `narrative_sentences_pairs` adds pairs to the full current mode. No parameters were fitted.

| Method | Hits @1 | @3 | @5 | MRR @5 | Coverage @5 | Errors |
|---|---:|---:|---:|---:|---:|---:|
| narrative | 12/26 | 16/26 | 18/26 | 0.549 | 64.1% | 0 |
| narrative_sentences | 15/26 | 18/26 | 21/26 | 0.647 | 73.7% | 0 |
| pairs_only | 13/26 | 18/26 | 19/26 | 0.587 | 66.0% | 0 |
| narrative_pairs | 12/26 | 18/26 | 19/26 | 0.567 | 66.0% | 0 |
| narrative_sentences_pairs | 13/26 | 19/26 | 21/26 | 0.607 | 71.8% | 0 |

All changes to first-known rank versus the current `narrative_sentences` mode follow. — means absent from five. Other first-known ranks are unchanged; full per-source ranks and result lists remain in JSON.

| Intervention | Per-question changes |
|---|---|
| pairs_only | Q3: 5 → —; Q9: 1 → 3; Q16: 1 → —; Q21: — → 1; Q22: 1 → 2; Q24: 5 → — |
| narrative_pairs | Q1: 1 → 2; Q3: 5 → —; Q9: 1 → 3; Q16: 1 → —; Q21: — → 1; Q22: 1 → 2; Q24: 5 → — |
| narrative_sentences_pairs | Q9: 1 → 3; Q16: 1 → 3; Q21: — → 1; Q22: 1 → 2; Q24: 5 → — |

The additive candidate retains Q19 at rank 1 and Q1 at rank 1. It recovers Q21 but loses Q24, with Q9 and Q16 falling from 1 to 3 and Q22 from 1 to 2. Hits @5 stay 21/26, while MRR declines from 0.647 to 0.607 and coverage from 73.7% to 71.8%. Q2/Q14/Q20/Q25 remain misses. Pair-only replacement performs worse and has no justification.

## Interpretation and next step

The span comparison supports splitting of related evidence as a contributing factor: neither individual sentence preserves both required clauses, whereas their combined source span scores substantially higher and ranks first even when the same pairing rule is applied to competitors. Narrative context dilution is also plausible because the full narrative scores lower, but individual distracting tokens were not isolated. These are development-set findings, not independent generalization evidence. Labels remain incomplete and unlisted sources remain unjudged.

Keep the active index unchanged. The most useful next experiment is reranking the current top-10 candidates using their full parent narratives: Q21 already enters at rank 7, so no new representation is needed to put it in that candidate pool. A reranker would need to distinguish ATC observation plus absent TCAS observation from the opposite combination; that capability and all-benchmark regressions must be measured, not assumed. The current candidate pool has a known-source hit for 23/26 questions at 10 and 25/26 at 20, so neither cutoff supplies every known source. This experiment did not test reranking, latency or larger-corpus behavior.

## Artifacts

- [Diagnostic script](diagnostics/q21/diagnose.py)
- [Complete results, controls, source spans and fingerprints](results/q21-pairs-20261106T184835477227Z/results.json)
- [Compact console results](results/q21-pairs-20261106T184835477227Z/console.json)
- [Visually reviewed source page](results/q21-pairs-20261106T184835477227Z/target-page.png)

Run `uv run python benchmarks/diagnostics/q21/diagnose.py` from the repository root. Each run writes to a new timestamped Git-ignored results directory, uses read-only direct database transactions, and asserts unchanged protected state. The imported API function also uses read-only transactions.
