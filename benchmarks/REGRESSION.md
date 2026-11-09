# Reviewed retrieval regression checks

These inputs preserve known behavior and human review after hybrid integration
(`2b1a7a3`, `3542846`). They are exposed regression data, not an independent
holdout. No retrieval or new relevance experiment is needed for documentation
changes. Use the application CLI/API when checking behavior; retain diagnostic
scripts only for their explicit saved-output or scoring role.

## Frozen inputs

| Input | Purpose and preservation rule |
| --- | --- |
| [faa_questions_v7.json](faa_questions_v7.json) | Fifty development questions with additive reviewed source labels. Keep all previous question/label versions and their measurements. |
| [faa_questions_fresh_v2.json](faa_questions_fresh_v2.json) | Twenty user-accepted questions: ordinary 1–10, harder 11–20. Preserve wording, relevance criteria, source hashes/pages/spans and the accepted Q20 replacement. |
| [Original review](reviews/fresh-v2-20261109T151845030197Z/human-judgments.json) | 164/164 confirmed cards for defaults versus optional reference. |
| [Hybrid review](reviews/hybrid-v1-20261109T164821038655Z/human-judgments.json) | 55/55 new confirmed cards, reused with original judgments under exact-pair identity rules. Preserve judgment history and reuse mappings. |
| [Evidence bundles](artifacts/) | Checksummed raw runs, traces, reviews and integration/scoring outputs; no original PDFs/model weights. |

Frozen dataset SHA-256 values at consolidation:

```text
88aad877281b4fc4f1648f463d6ee073820dc34c156953a6bf3baa1ae46b0914  benchmarks/faa_questions_v7.json
c20e54402c2f8d8795d03cbf152afa482c53e15cd966830bbba036be4c6dbb4a  benchmarks/faa_questions_fresh_v2.json
```

Version future dataset or judgment changes; do not overwrite prior reviewed
bytes or relabel old results in place. Original proposal sets and selection
packets remain history. Question numbers repeat across sets: always identify the
dataset/version as well as the question number.

## Checks and their limits

The CLI's filename/page hit metric does not establish that the returned excerpt
fully supports the question. Human full/partial/nonrelevant grades apply to the
exact question, passage and provenance. Do not transfer grades to different
chunks or contexts merely because a filename matches. Synthetic semantic cases
remain diagnostic fixtures, not government evidence or human-judged sources.

| Saved comparison | Expected observation, not a new measurement |
| --- | --- |
| [v7 defaults/reference](baseline-014-defaults-vs-reference-v7.md) | 30/50 versus 42/50 known-source hits @5; incomplete development labels |
| [fresh-v2 defaults/reference](fresh-v2-judged-review-20261109.md) | Full support for 12/20 versus 11/20 questions; Precision@5 15% versus 16% |
| [Reference/hybrid judged comparison](hybrid-candidate-judged-results-20261109.md) | Full support for 11/20 versus 14/20; Precision@5 16% versus 23%; Q7/Q12 fall from rank 1 to 4 |
| [Application integration](../docs/hybrid-search-mode-20261109.md) | Saved outputs reproduced for all twenty questions in each of default/reference/hybrid, with exact hybrid model inputs and verified citations |

Keep ordinary/harder groups separate and retain partial-support grades, undefined
nDCG cases and duplicate-narrative qualifications. The review was assistant-assisted
and configuration-masked; these observations do not establish generalization,
answer accuracy or an automatic default-promotion threshold.

## Verification commands

Run ordinary application tests from the repository root after relevant changes:

```sh
HF_HUB_OFFLINE=1 uv run pytest -q
```

Default pytest discovery collects `tests/` and diagnostic `test_*.py` helpers;
use `uv run pytest -q tests` to restrict collection to application tests. Database
tests are opt-in; use a separate configured test database for `UAP_TEST_DB=1`,
not the preserved
corpus as an incidental documentation check. The real OCR fixture needs host
Tesseract. Model-dependent checks need the documented local caches.

The existing scoring-helper tests check judgment identity, conflicting/unjudged
records and full versus partial credit without retrieval, inference or regrading:

```sh
uv run pytest -q benchmarks/diagnostics/hybrid_v1/test_score_completed.py \
  benchmarks/diagnostics/fresh_v2/test_score_review.py
```

When an application change justifies a retrieval regression, the supported
known-source evaluator uses the same search function as the API:

```sh
uv run uap evaluate --questions benchmarks/faa_questions_v7.json --limit 5
uv run uap evaluate --questions benchmarks/faa_questions_fresh_v2.json --limit 5
uv run uap evaluate --questions benchmarks/faa_questions_fresh_v2.json \
  --search-mode hybrid-v1 --limit 5
```

These commands write timestamped results in ignored `benchmarks/results/` and
run inference. They do not apply human passage grades automatically. Review any
changed passages against source PDFs before claiming preserved relevance.

For exact saved-output equivalence after relevant implementation changes:

```sh
HF_HUB_OFFLINE=1 uv run python benchmarks/diagnostics/hybrid_v1/verify_integration.py
```

This is a specialized reproduction helper, not a quality experiment. It requires
the unchanged 575-document token-safe index, original assets, cached models and
both frozen result trees at the paths named inside the script. It performs sixty
API checks plus citation/model-input verification and writes new artifacts.
A clean checkout alone is insufficient. See the integration notes for the saved
successful pass and durable bundle; inspect bundle entries before restoring only
needed ignored result files, without replacing live code or review inputs.

Checksum manifests also reference frozen code/documentation and ignored outputs.
After consolidation, a whole-manifest check against the live checkout may differ
for intentionally edited documentation. Verify archive digests and frozen members
against the archived snapshot; do not regenerate old manifests to bless new bytes.
Keep bundles and review history unchanged. No new regression run is claimed here.
