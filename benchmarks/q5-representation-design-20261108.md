# Q5 original-source representation audit — frozen design, 2026-11-08

Keep the original question, 575-document token-safe index, embedding model,
query preparation, spacing view and ten-candidate cutoff unchanged. Reproduce
the saved top ten before interpreting the original 00007 source's rank 7.
Do not investigate or score partial candidate acceptance in this audit.

Compare full-parent-only, sentence-only and combined maximum-per-document
scores/ranks against the same query and collection. For the target, inspect
every sentence, its offsets, token length and score, plus its parent. Display
the six higher-ranked documents and their winning source representations.
Verify verbatim target/page/asset integrity, no tokenizer truncation, current
model/representation identity and unchanged protected state. Inspect the source
PDF for extraction/segmentation issues before proposing text corrections.

Separate observed causes (a competing sentence's higher similarity, malformed
boundaries, parent versus sentence competition) from hypotheses about internal
model behavior. Do not infer that the model identifies space junk as aircraft
from a high relevance score.

This is a read-only representation diagnostic, not a retrieval improvement.
No query rewriting, selected evidence-only substitution, forced-pool source
insertion, model replacement, reranking, source/index edits, label changes,
partial-credit work or all-question benchmark. Any subsequent formatting or
semantic-role test needs its own frozen controls and negative cases.
