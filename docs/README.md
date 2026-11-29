# Documentation map

Current as of 2026-11-09. Start with the [operator README](../README.md) and
[overview](../overview.md). The local retrieval application is implemented;
Phase 1 remains retrieval with inspectable PDF citations. The
[isolated setup rehearsal](clean-setup-verification-20261109.md) passed on a
representative ten-PDF sample after fixing a cold-cache download type mismatch.

## Supported application paths

| Area | Application code / instructions |
| --- | --- |
| Blue Book visual classification | [20-page experiment and separate human-review package](bluebook-visual-classification-experiment.md); unverified structure/content labels, no OCR or ingestion |
| Blue Book visual metadata API probe | [Bounded v2 probes and capture recommendation](bluebook-visual-metadata-api-probe.md); ten attempts including docs, no additional visual fields in three cases / 59 objects; tag endpoint timed out |
| Blue Book visual metadata audit | [Offline metadata findings and 20-page experiment inventory](bluebook-visual-classification-metadata-audit.md); zero explicit visual-content indicators in 381 objects, Set 2 plus five seeded additions; no inference |
| Blue Book Qwen OCR ingestion | [82 candidates indexed with provenance and review status](bluebook-qwen-ocr-ingestion.md); 356 pages / 425 parent / 5,946 sentence vectors, all unverified |
| Blue Book missing image recovery | [72 originals, three metadata records, preservation and offline overlay validation](bluebook-missing-image-recovery-20261124.md); zero OCR requests, 72 newly eligible pages, frozen experiment preserved |
| Blue Book recovered 72-page Qwen run | [Overlay-bound recovery and combined review package](bluebook-qwen-vision-ocr-recovery-complete.md); no ingestion |
| Blue Book Qwen Vision recovery | [Remaining local pages and complete human-review package](bluebook-qwen-vision-ocr-recovery.md); no ingestion |
| Blue Book Qwen Vision null-OCR experiment | [Ten-page offline recovery, references, latency and review requirements](bluebook-qwen-vision-ocr-evaluation.md); no ingestion, human-reference verification pending |
| Blue Book preceding NARA OCR baseline and frozen 50-case inventory | [Approved OCR acquisition complete: 83 new pages, 274 total, validation and final coverage](bluebook-approved-ocr-completion-20261124.md); 333 parent / 4,542 sentence vectors; 294 nonempty texts, 87 nulls, zero unacquired OCR responses, 20 review holds across 381 objects. [Ten-case batch](bluebook-remaining10-expansion-20261124.md), [final two-case batch](bluebook-remaining2-acquisition-20261124.md) |
| Blue Book preceding 36-page ingestion | [36 inserted pages, 129 total, preservation, retrieval/citations and idempotency](bluebook-next10b-ingestion.md); 159 parent / 2,221 sentence vectors, all 93 prior pages unchanged |
| Blue Book preceding ingestion preflight | [36 eligible pages, ten holds, two indexed, protected 93-page baseline and future command](bluebook-next10b-ingestion-preflight.md); inputs prepared, no ingestion |
| Blue Book preceding next-ten acquisition | [48-object acquisition report and page-level readiness](bluebook-next-ten-acquisition-20261124.md); 90 requests, 36 additional preparation candidates, nine review holds, one null, two already indexed; database unchanged |
| Blue Book next-ten controlled ingestion | [30 inserted pages, 93 total, provenance/preservation and repeat validation](bluebook-next-10-ingestion.md); 118 parent / 1,728 sentence vectors, all 63 prior pages unchanged |
| Blue Book next-ten ingestion preflight | [30 eligible pages, five holds, protected 63-page baseline and future command](bluebook-next-10-ingestion-preflight.md); prepared inputs only, no ingestion |
| Blue Book next-ten acquisition | [35-page provenance, request counts, OCR scores and preparation recommendation](bluebook-next-10-acquisition.md); 34 nonempty texts, one null hold, no ingestion |
| Blue Book 18-page expansion ingestion | [Executed safety checks, 63-page database counts, provenance, pilot preservation and repeat ingestion](bluebook-expansion-ingestion-20261124.md); 18 new unverified OCR pages, 45 pilot pages unchanged |
| Blue Book 50-case selection | [Offline sampling assessment and acquisition proposal](bluebook-sampling-20261123.md); 50 cases, no acquisition or ingestion |
| Blue Book nine-case OCR assessment | [OCR-only acquisition, 82-page quality/readiness table and indexing blockers](bluebook-nine-case-ocr-assessment.md); all 37 pending responses acquired, 18 new nonempty texts, no ingestion |
| Multi-library RAG evaluation | [15-question source-reviewed baseline, metrics and reproduction](multi-library-rag-evaluation-20261123.md); unchanged retrieval/Qwen behavior |
| Compact evidence implementation | [Real Qwen replay and baseline comparison](multi-library-compact-rank-qwen-20261123.md); full API provenance preserved |
| Targeted Qwen instruction trial | [Before/after and revert decision](multi-library-targeted-instruction-qwen-20261123.md); Q5 fixed experimentally, OCR caveats regressed |
| Offline evidence selection | [Compact context and rank-balanced comparison](multi-library-evidence-selection-20261123.md); saved retrieval only, no production change |
| Setup and storage | [README setup](../README.md#setup), `compose.yaml`, `migrations/001_initial.sql` and `002_sentence_embeddings.sql` |
| Blue Book file-only OCR pilot | `python -m uap_oracle.bluebook_pilot`; [five-case findings](bluebook-ocr-pilot-20261110.md) and [TSV parser correction](bluebook-tsv-parser-fix-20261110.md). Original JPGs stay distinct from derived PDFs/OCR; no database ingestion |
| Unified FAA + Blue Book API | [Routing, startup and executed checks](unified-library-api-20261115.md); one API and the two existing local databases |
| Blue Book OCR retrieval pilot | [45-page indexing, CLI workflow and results](bluebook-ocr-retrieval-pilot-20261114.md); [15-question image-grounded ranking baseline](bluebook-retrieval-ranking-20261115.md); existing BGE/pgvector with unverified case/object/JPG provenance |
| Blue Book offline quality review | [33-page report scope and verification](bluebook-offline-quality-review-20261110.md); local standalone HTML, saved OCR/source images and exportable reviewer classifications |
| Import and provenance | `source.py`, `extract.py`, `ingest.py`, `chunk.py` in `src/uap_oracle/`; [full-corpus evidence](full-corpus-ingestion-20261108.md) |
| Token-safe representations | `token_budget.py`, `embeddings.py`, `sentences.py`, `token_audit.py`; [upgrade/audit notes](token-safe-indexing-20261108.md) |
| Default and optional vector search | `api.py`, `retrieval.py`, `rerank.py`, query preparation modules; [operator options](../README.md#optional-narrative--sentence-search) |
| Fixed opt-in hybrid preset | `hybrid.py` and existing search pipeline; [preset contract and integration verification](hybrid-search-mode-20261109.md) |
| Cited neighboring context | `context.py`; [adjacent context contract](adjacent-context-api-20261108.md) |
| Known-source evaluation | `evaluate.py` via `uap evaluate`; [reviewed regression inputs and checks](../benchmarks/REGRESSION.md) |

The flat package is the application boundary. Default search remains `standard`
with narrative retrieval and the aviation glossary; sentence search, MiniLM,
query policy/hints, spacing view and adjacent context are opt-in. `hybrid-v1`
selects a fixed evaluated combination and does not change defaults. Historical
benchmark helpers are not imported by the runtime.

## Evidence and historical material

- [Decisions](decisions.md) explain implemented choices; dated entries retain the
  versions and limits in effect when written.
- [Benchmark index](../benchmarks/README.md) links measurements, frozen review
  packets and durable evidence bundles. `benchmarks/results/` is ignored local
  output, so links there may require restoring a saved bundle.
- [Label reviews](reviews/) preserve source-review qualifications and additive
  development-label decisions. [Passage judgments](../benchmarks/reviews/) apply
  to exact query/passage/provenance pairs, not every excerpt from the same PDF.
- [Work log](work-log/README.md) records dated inspections, implementation and
  verification. Older pending/next-step statements describe historical state.
- [2026-11-08 next-actions review](next-actions-20261108.md) is a historical
  backlog. Token-safe indexing, later label reviews, fresh-v2 passage judgments
  and optional hybrid integration now have their own completed evidence.
- `benchmarks/diagnostics/`, `benchmarks/proposals/`, `proposed_questions.json`
  and earlier question versions retain experimental and selection history.
  Some scripts require former indexes or ignored run artifacts; their presence
  does not make them supported operator commands or approved future work.

Keep evidence at its current paths: moving dated scripts/reports or rewriting
review inputs would break links, hashes and reproducibility. The twenty reviewed
questions now serve as regressions; independent validation would require new
questions under a separate scope.

## Remaining handoff gaps

These are recorded limitations, not changes implemented by this consolidation:

- Separate database setup, repeat ingestion, token audit and HTTP PDF recovery
  now pass on ten representative PDFs; see the linked rehearsal for versions,
  evidence and platform/full-corpus limits. Pre-existing working-tree parent-vector
  recovery edits also passed their database regression test; their commit status
  remains separate from this verification.
- Saved historical runs may need restoration from bundles and original local
  PDFs/model caches. Bundles intentionally exclude bulk source files and weights.
  Matching 575 supplied PDFs to the series count is not verification against an
  authoritative item-level manifest; the original ZIP path remains unspecified.
- Relationship/negation ranking, incomplete source labels, duplicate narratives
  and evidence spanning chunks/pages remain evaluation limits. Q7/Q12 rank
  regressions and the assisted, exposed-question review caveat remain explicit.

Do not change retrieval settings, introduce features or promote hybrid to the
default as part of documentation consolidation. Generated answers, a public
frontend, deployment, GraphRAG and MCP remain deferred.
