# Phase 4C: local vision OCR benchmark — 2026-11-10

**Qwen vision performed best against this five-page reference sample.** Both vision models reduced order-independent word errors versus NARA OCR. This does not establish semantic accuracy, reliable field associations, or generalization to other documents.

## Scope and reproduction

Inspected `AGENTS.md`, `overview.md`, Phase 4B code/tests/documentation, open PRs #1–#3, the current local registry, original JPGs, pilot manifests/CSV/cached Catalog proofs, NARA OCR and references. Branch `experiment/phase4c-vision-ocr` starts at PR #3 head `c61482f`; no PR was merged. Production ingestion, database, embeddings and frontend were untouched.

```sh
uv run python -m uap_oracle.vision_ocr_experiment \
  --references data/reference-transcriptions/registry-draft.json --preflight
uv run python -m uap_oracle.vision_ocr_experiment \
  --references data/reference-transcriptions/registry-draft.json
```

Run from the repository root in the existing local environment. `--input`, `--raw` and `--pilot` accept alternate local paths, with Phase 4B defaults. `UAP_OLLAMA_BASE_URL` accepts loopback HTTP only. Models are fixed to the two requested installed tags; missing models or absent vision support are reported in `summary.json`, never downloaded. API/connectivity failures exit nonzero. Unload other resident Ollama models explicitly before execution; the benchmark refuses to evict unrelated models.

Six pairs were found; five passed the existing independent-human-reference, completeness, viewer/object, SHA-256 and cached-source-proof gates. `28930727-p003` remains excluded for its unresolved illegibility annotation. Four unmatched OCR files were skipped. No image, OCR, registry or reference was edited. No NARA request was needed.

There were no surviving Phase 4B model outputs or human-reference scored results available locally. The published Phase 4B narrative reports an earlier unscored conservative trial and blocked reference evaluations. Conservative/permissive text-only Qwen values are **unavailable for all five pages and aggregates**; no text-only inference was repeated and no missing score was inferred.

## Optional temporary transcription export

Add `--export-transcriptions` to compare the actual text side by side:

```sh
uv run python -m uap_oracle.vision_ocr_experiment \
  --references data/reference-transcriptions/registry-draft.json \
  --export-transcriptions
```

The flag is disabled by default. After the normal benchmark finishes, it prints
the temporary export directory clearly. Each eligible case/viewer page has:

```text
data/experiments/vision-ocr/trial-XXXX/exports/28929106-p001/
├── nara-ocr.txt
├── qwen-vision.txt
└── glm-ocr.txt
```

Leave the final review prompt open. In another terminal, open the files in your
text editor or run (replace `trial-XXXX` with the printed directory):

```sh
cd data/experiments/vision-ocr/trial-XXXX/exports/28929106-p001
diff -u nara-ocr.txt qwen-vision.txt
diff -u nara-ocr.txt glm-ocr.txt
```

Exports preserve the original NARA OCR bytes and raw model text encoded as UTF-8,
including whitespace, line endings, Markdown, duplicate words and trailing-newline
differences. No scoring normalization or correction is applied to these copies.
Original OCR, references, JPGs and provenance metadata remain unchanged. A failed,
blocked or unevaluated model has **no export file** for that page; the console
reports the reason, and `summary.json` retains the benchmark outcome. No empty
placeholder or baseline substitution is created. Model requests and scoring are
unchanged. `--preflight` performs no inference or export.

The export folder shares the existing trial cleanup: Enter, EOF, Ctrl-C or an
ordinary exception deletes it. It remains Git-ignored; do not commit or copy NARA
derivatives into persistent storage while reuse permissions remain unresolved.
There is no permanent export or retention-bypass option.

Export verification: **21** synthetic experiment tests pass; full suite
**304 passed, 4 skipped** (optional database tests), with the existing
Starlette/httpx warning. Tests cover disabled-by-default exports, exact UTF-8
bytes (Unicode, CRLF, whitespace, Markdown and duplicate values), unchanged
source files and summary metadata, failed/blocked model handling, and export
cleanup on EOF/Ctrl-C. Ruff and `git diff --check` pass. All three export paths
are Git-ignored, and `git ls-files data/` is empty. No live inference was needed
for this output-only change; the historical results below are unchanged.

## Method

The same Phase 4B `eligible_pairs`, `load_reference`, recognition metrics, weighted aggregates and change audit are reused. The existing immutable `OllamaProvider` supplies connection/model settings; a small experiment-only REST helper permits image bytes and plain text output without changing its production JSON generation method. No new dependencies or OCR framework.

Original JPG bytes are base64-encoded directly into the image message: no resizing, enhancement, crops, baseline OCR, reference text or page metadata goes to either model. Qwen receives the faithful historical transcription instruction in code, with no inference/outside-knowledge permission. GLM uses the documented exact `Text Recognition:` mode ([Ollama model documentation](https://ollama.com/library/glm-ocr)); the image transport follows [Ollama vision documentation](https://docs.ollama.com/capabilities/vision). GLM mode is used unchanged, rather than mixing it with a conversational prompt.

Settings: temperature 0, context 16,384, output cap 4,096, thinking off, nonstreaming, timeout 300 seconds, requested GPU layers 99. Each model first transcribes one page; the remaining four run only after its nonempty, nontruncated image response and GPU checks pass. Model loads/inference/unloads are sequential. All ten succeeded without truncation; there were no retries.

Strict CER uses exact characters including whitespace; strict WER uses whitespace-separated, case/punctuation-sensitive tokens. Case-insensitive metrics apply Unicode casefold. Order-independent (OI) errors use per-page token multisets preserving duplicates and punctuation: `max(missing, extra)`, divided by reference words. Aggregates sum per-page distances/counts and denominators; errors cannot cancel across pages. They are imperfect recognition proxies, not semantic scores.

Only simple Markdown pipe delimiters and all-dash/alignment separator rows are normalized, symmetrically for scoring. Escaped pipes and cell words/values are retained; no headers, prose, markup fences, punctuation, checkbox glyphs, hyphenation, or values are otherwise discarded. Raw transcriptions remain unchanged. No Markdown tables occurred in this run, so this normalization had no effect.

For tables, **OI metrics are primary**. Reading-order-sensitive rates are diagnostics only and do not count as evidence of worse recognition. Different column/grouped traversal is accepted. OI metrics cannot establish that a value belongs to the correct field.

## Per-page results

All CER/WER entries below are percentages. OI columns show **errors (missing/extra); rate**. CI means case-insensitive. Every comparison uses the same verified reference for that page.

| Page | Method | Strict CER/WER % | CI CER/WER % | OI errors (M/E); rate | CI OI errors (M/E); rate |
| --- | --- | --- | --- | --- | --- |
| 28929106-p001 (table) | NARA | 10.59/17.86 | 10.28/16.96 | 19 (16/19); 16.96% | 18 (15/18); 16.07% |
| 28929106-p001 (table) | Qwen vision | 49.84/51.79 | 48.91/50.89 | 9 (5/9); 8.04% | 8 (4/8); 7.14% |
| 28929106-p001 (table) | GLM-OCR | 36.14/36.61 | 35.83/35.71 | 9 (8/9); 8.04% | 8 (7/8); 7.14% |
| 28929106-p002 | NARA | 11.59/39.62 | 11.16/38.68 | 39 (36/39); 36.79% | 38 (35/38); 35.85% |
| 28929106-p002 | Qwen vision | 5.15/13.21 | 5.15/13.21 | 13 (11/13); 12.26% | 13 (11/13); 12.26% |
| 28929106-p002 | GLM-OCR | 14.45/18.87 | 14.31/17.92 | 19 (19/5); 17.92% | 18 (18/4); 16.98% |
| 28930727-p002 | NARA | 7.28/25.86 | 7.28/25.86 | 15 (13/15); 25.86% | 15 (13/15); 25.86% |
| 28930727-p002 | Qwen vision | 1.64/6.90 | 1.64/6.90 | 4 (2/4); 6.90% | 4 (2/4); 6.90% |
| 28930727-p002 | GLM-OCR | 18.31/18.97 | 18.31/18.97 | 11 (11/0); 18.97% | 11 (11/0); 18.97% |
| 28930727-p005 | NARA | 9.71/26.73 | 8.81/25.74 | 25 (25/25); 24.75% | 24 (24/24); 23.76% |
| 28930727-p005 | Qwen vision | 1.80/2.97 | 1.80/2.97 | 3 (3/2); 2.97% | 3 (3/2); 2.97% |
| 28930727-p005 | GLM-OCR | 1.08/2.97 | 1.08/2.97 | 3 (3/2); 2.97% | 3 (3/2); 2.97% |
| 28938318-p001 (table) | NARA | 0.84/5.94 | 0.84/5.94 | 6 (5/6); 5.94% | 6 (5/6); 5.94% |
| 28938318-p001 (table) | Qwen vision | 21.01/23.76 | 21.01/23.76 | 6 (2/6); 5.94% | 6 (2/6); 5.94% |
| 28938318-p001 (table) | GLM-OCR | 34.45/36.63 | 33.28/36.63 | 7 (7/6); 6.93% | 7 (7/6); 6.93% |

## Aggregates

All five pages: **478 reference words; 2,918 reference characters**. No failed pages are hidden in these aggregates.

| Subset | Method | Strict CER/WER % | CI CER/WER % | OI errors (M/E); rate | CI OI errors (M/E); rate |
| --- | --- | --- | --- | --- | --- |
| All five | NARA | 8.19/23.01 | 7.85/22.38 | 104 (95/104); 21.76% | 101 (92/101); 21.13% |
| All five | Qwen vision | 17.07/21.55 | 16.86/21.34 | 35 (23/34); 7.32% | 34 (22/33); 7.11% |
| All five | GLM-OCR | 21.32/23.43 | 20.97/23.01 | 49 (48/22); 10.25% | 47 (46/20); 9.83% |
| Two tables | NARA | 5.90/12.21 | 5.74/11.74 | 25 (21/25); 11.74% | 24 (20/24); 11.27% |
| Two tables | Qwen vision | 35.97/38.50 | 35.49/38.03 | 15 (7/15); 7.04% | 14 (6/14); 6.57% |
| Two tables | GLM-OCR | 35.33/36.62 | 34.60/36.15 | 16 (15/15); 7.51% | 15 (14/14); 7.04% |
| Three narratives | NARA | 9.88/31.70 | 9.40/30.94 | 79 (74/79); 29.81% | 77 (72/77); 29.06% |
| Three narratives | Qwen vision | 3.15/7.92 | 3.15/7.92 | 20 (16/19); 7.55% | 20 (16/19); 7.55% |
| Three narratives | GLM-OCR | 11.01/12.83 | 10.95/12.45 | 33 (33/7); 12.45% | 32 (32/6); 12.08% |

## Table interpretation

- **28929106-p001**: NARA/Qwen/GLM OI errors are **19 / 9 / 9**. Both vision methods improve token recognition against this reference despite higher strict CER/WER caused substantially by traversal/spacing. Qwen expands the historical spelling of the conclusion term; GLM omits the document title and incompletely reads a damaged label. Both disagree with the reference on a speed bound. Qwen marks negative checkboxes while GLM renders them unmarked: association/state review is required.
- **28938318-p001**: NARA/Qwen/GLM OI errors are **6 / 6 / 7**. Qwen ties NARA in strict OI errors; GLM regresses. There is no demonstrated vision advantage on this clearer form. Checkbox symbols contribute extra tokens; GLM joins a mark to a negative-choice word and omits the document title. Qwen restores damaged label spelling relative to the reference; this is not automatically a genuine correction. The shared investigative-conclusion wording does not validate every field association.

## Hardware and performance

Ollama reported version **0.40.11**. GPU: NVIDIA GeForce RTX 3090, 24,576 MiB; driver 595.99.02, reported CUDA 13.2. Before inference, no Ollama model was resident. `/api/show` confirmed vision for both tags; `/api/ps` reported `size_vram == size` before inference and after every response. This verifies observed weight residency, not that every encoder/operator ran on GPU. No CPU fallback was accepted.

| Model | Installed model | Digest | Per-page seconds (benchmark order) | Sum / mean | Observed total GPU memory |
| --- | --- | --- | --- | --- | --- |
| Qwen vision | 27.3B, Q4_K_M | `3f17b7a79bba71c75ea0404e9160304103e7cef8bfd503fc86d8c4d3af47c843` | 12.98, 9.41, 8.52, 8.89, 9.26 | 49.05s / 9.81s | 19,933–19,962 MiB |
| GLM-OCR | 891.14M, F16 | `89d735dd9c07791953756edd275e5501464df61288b1cd5486c5c50c8c058b32` | 40.26, 2.48, 2.05, 2.25, 2.41 | 49.44s / 9.89s | 5,121–5,150 MiB |

Times measure the image chat call, excluding explicit model preload/unload, Python evaluation and review. Qwen image calls were about 8.5–13 seconds. GLM’s first image call took 40.26 seconds, with 38.78 seconds in prompt processing; the four later calls took 2.05–2.48 seconds. First-use initialization/cache effects are plausible, not isolated causes. These are single-run latency observations, not a controlled speed ranking or a claim that the smaller model is always faster. The initial runner logs showed image-batch initialization; both models were unloaded between smoke checks and batches.

## Sensitive differences and human review

All five JPGs and ten outputs were visually spot-checked by the coding assistant against the unchanged references. This is assisted inspection, not independent human certification. Full character edits in temporary `review.json` separately flag names, dates, numbers, negations and conclusions as human-review-required for both baseline-to-vision and reference-to-vision comparisons. Missing/extra token counts are suspicions, not proven omissions/hallucinations.

| Page | Names / dates / numbers | Negations / investigative conclusions / missing text |
| --- | --- | --- |
| 28929106-p001 | Both vision outputs disagree with reference speed bound; date capitalization differs. | Qwen expands the conclusion term spelling; checkbox state differences require image review. GLM omits title. |
| 28929106-p002 | Qwen differs on incident identifier, October year, place/program spelling and address digits; GLM has another address reading. | GLM omits the entire incident/date heading. Both retain qualified identification language in the body; this does not certify semantic equivalence. |
| 28930727-p002 | Qwen retains heading identifier/date; GLM omits heading and both classification stamps. | Body negations appear retained in spot-checking. GLM’s otherwise clean body cannot compensate for missing page text. |
| 28930727-p005 | Both models disagree with reference compass direction. | Both retain the sound/trail negations and tentative reflection explanation in spot-checking; punctuation/line joining differ. |
| 28938318-p001 | Date/time and location appear consistent in spot-checking; damaged header spellings differ. | Both retain conclusion wording; checkbox state/mark association still needs review. GLM omits title. |

Some reference readings are themselves debatable in the faint images (especially the narrative incident heading, year/address, compass direction and damaged form labels). The registry’s human attestations establish eligibility, not an infallible gold standard. References were neither corrected nor re-attested by the assistant. Do not label all disagreements hallucinations or all lower scores true corrections. A human should adjudicate disputed readings and completeness separately before any further benchmark revision.

## Retention and verification

Outputs stay only in Git-ignored `data/experiments/vision-ocr/trial-*`. During the final prompt, inspect `summary.json`, each `transcription.txt` and `review.json` against original JPG paths, or use the optional temporary exports above. Enter, EOF, Ctrl-C and ordinary exceptions remove the temporary directory; SIGKILL cannot guarantee cleanup. There is no permanent retention, approval or indexing option. Existing unresolved NARA content-use restrictions remain in force. Reports retain numerical metrics and review categories only, with no source passages or generated transcriptions.

The executed inference used the initial module before import cleanup and additive timing/provenance metadata changes; prompts, image transport, GPU settings and scoring did not change. Its recorded code hash was `1bb5597fbc3168a252a16edc43d00864c7760440d5b77662e20d90ee48627515`. Final metadata also records load durations, UTC start and evaluation-helper hash. The inference was not repeated for those metadata changes.

Verification: 16 synthetic experiment tests cover image-only payloads, source-hash changes, incomplete outputs, GPU/CPU placement gate, reference-before-model validation, smoke-first sequential model lifecycle, failed-smoke blocking, Markdown duplicate/value preservation, all-excluded gating and EOF/Ctrl-C cleanup. Full suite: **299 passed, 4 skipped** (opt-in database tests), with the existing Starlette/httpx deprecation warning. Ruff and `git diff --check` passed. All **501** original input/OCR/reference/pilot-file hashes matched the snapshot taken during the initial model run after review and cleanup. No vision trial directory remained; both models were unloaded. `git check-ignore` confirmed source, registry and trial paths remain excluded. Missing/nonvision model tests also verify that neither loading nor downloads are attempted. No accuracy claim comes from synthetic tests.

**Answer:** Qwen vision is the strongest local candidate on this sample (35 OI errors versus NARA’s 104 and GLM’s 49). GLM also improves the aggregate recognition proxy but omits important page text. Neither is consistently better on both tables or certified for semantic accuracy. Keep both outside production ingestion.
