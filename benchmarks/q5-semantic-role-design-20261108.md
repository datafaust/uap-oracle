# Q5 semantic-role screen — frozen design, 2026-11-08

Keep the original Q5 embedding query, BGE-small revision/dimension and current
575-document combined ranking fixed. Reproduce the preceding representation
audit and saved top ten before interpreting new scores.

Use twelve synthetic sentences: four wording families, each with (a) affirmative
object-to-aircraft resemblance, (b) an aircraft merely providing the observer's
location/role without asserting resemblance, and (c) explicitly negated
resemblance. Texts and classifications are frozen in the companion JSON before
scoring. Observer-only cases are unsupported, not necessarily contradictory;
negated cases explicitly oppose the requested relation.

Embed all cases using the ordinary document embedding path and compare cosine
against the unchanged question. Within each family, report whether the positive
outranks each control; ties do not pass. Report all scores/margins, without
choosing a favorable subset or tuning after results. Optionally locate each
synthetic score among the 575 unchanged real-document scores as a hypothetical
single-entry insertion, with ties after real documents. Those are not real
retrieval hits or a fair model/corpus evaluation.

Re-embed six unchanged real-source representations as controls: the original
source's parent and evidence sentence, three previously high-scoring generic
observer sentences, and the space-junk parent's complete text. Require their
scores to reproduce within 1e-5 and the actual retrieval top ten within 1e-6.
Capture actual inference token IDs and compare with untruncated encodings.
Verify real-source chunk/page/asset integrity and protected state.

The bounded screen passes only if all four positives outrank both their
observer-only and negated counterparts. This diagnostic rule is not a general
model quality threshold. Synthetic IDs have no real document/page/PDF citation.
No source/index/label/default changes, query rewrite, reranking, all-question
benchmark, partial-credit work or generated answer is authorized by this screen.
Report failures and limitations; do not promote a production rule from one query.
