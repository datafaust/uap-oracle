# Phase 1 isolated setup verification — 2026-11-09

**Passed after one cold-cache blocker fix.** No development database or asset
paths were used. This verifies the current working tree at base commit
`e350fbd9dc2c2f6d097617d3d803435f68c3ec02`, including pre-existing uncommitted
parent-vector recovery changes in `ingest.py` and its integration test.

## Isolation and inputs

Fresh uv environment, asset directory, Hugging Face home and model cache under
`/tmp/uap-clean-20261109`; fresh PostgreSQL container `uap-clean-20261109`,
loopback port 55433, database `uap_clean`, tmpfs database storage. API used port
58001. The existing Compose database/volume and `data/assets` were untouched.
The existing Docker image and uv package download cache were reused; Python
packages were installed into a new environment and models downloaded afresh.
This is a local setup rehearsal, not a clean operating-system/container-build test.

Read-only inventory of supplied inputs found 575 PDFs / 576 pages. Only ten PDFs
were imported: `237UAP00001.pdf`–`237UAP00007.pdf`, `237UAP00115.pdf` (two pages),
`237UAP00153.pdf` (longest extracted text), and `237UAP00388.pdf` (Washington
layout and duplicate `Latitude` labels). This includes SKYWATCH reports and a
continuation/attachment page. Collection JSON is a one-element series record,
NAID 493468575; preserved JSON equals the input. No original ZIP was supplied or
verified. File hashes and selection reasons are in the evidence bundle.

Metadata SHA-256: `f3e3e8bab946b353afa9511286c423ac0afdd76950fadfda25385992f20c0298`.
Lockfile SHA-256: `0cd7a1e90dbc30fb827315640e207ab965f85ab586f874547564f2c7341040f4`.

## Reproduction commands

Run from the repository root with these inputs available. Use a new `RUN`,
container name and unused ports for another rehearsal. The standalone container
uses the same image/settings as Compose, with isolated storage and port.

```sh
export RUN=/tmp/uap-clean-20261109
mkdir -p "$RUN/sample"
export UV_PROJECT_ENVIRONMENT="$RUN/venv"
export DATABASE_URL=postgresql://uap:uap_local@127.0.0.1:55433/uap_clean
export UAP_ASSET_DIR="$RUN/assets" UAP_MODEL_CACHE="$RUN/models"
export HF_HOME="$RUN/huggingface" TOKENIZERS_PARALLELISM=false
uv sync --extra dev
docker run -d --name uap-clean-20261109 \
  -e POSTGRES_DB=uap_clean -e POSTGRES_USER=uap -e POSTGRES_PASSWORD=uap_local \
  -p 127.0.0.1:55433:5432 --tmpfs /var/lib/postgresql/data pgvector/pgvector:pg16
# Wait for: docker exec uap-clean-20261109 pg_isready -U uap -d uap_clean
uv run uap migrate
for id in 00001 00002 00003 00004 00005 00006 00007 00115 00153 00388; do
  cp "data/raw/nara/493468575/pdfs/237UAP${id}.pdf" "$RUN/sample/"
done
export METADATA=data/raw/nara/493468575/catalog-export-493468575.json
uv run uap inventory --pdf-dir "$RUN/sample" --metadata "$METADATA"
uv run uap ingest --pdf-dir "$RUN/sample" --metadata "$METADATA" --limit 1
uv run uap ingest --pdf-dir "$RUN/sample" --metadata "$METADATA"
# check.py / http-check.py are retained in the evidence bundle.
uv run python "$RUN/check.py" before
uv run uap ingest --pdf-dir "$RUN/sample" --metadata "$METADATA"
uv run python "$RUN/check.py" after
uv run uap migrate
uv run uap audit-tokens --collection nara-493468575
HF_HUB_OFFLINE=1 uv run uap audit-tokens --collection nara-493468575
uv run pytest -q
UAP_TEST_DB=1 uv run pytest -q tests/test_database_integration.py
UAP_TEST_DB=1 uv run pytest -q tests/test_context.py tests/test_sentences.py
uv run uvicorn uap_oracle.api:app --host 127.0.0.1 --port 58001
# Separate terminal with the same environment:
curl 'http://127.0.0.1:58001/api/search?q=hovering%20lights&limit=5'
uv run python "$RUN/http-check.py"
# Stop uvicorn, then:
docker stop uap-clean-20261109
```

## Versions and results

Python 3.11.17; uv 0.13.5; PostgreSQL 16.15; pgvector 0.8.7;
PyMuPDF 1.28.2; FastEmbed 0.9.1; ONNX Runtime 1.22.1; tokenizers 0.23.3;
FastAPI 0.162.0; Tesseract 5.3.4. Docker image ID:
`sha256:0dd3149a06e4579a0d70d8fef9945636cd514005e7237deb27f9b67886f8dc4f`.
BGE `BAAI/bge-small-en-v1.5`, revision
`aa8f8b060edb00e03bfdd08813a2949946c8ba55`, 384 dimensions;
MiniLM `Xenova/ms-marco-MiniLM-L-6-v2`, pinned revision
`a09144355adeed5f58c8ed011d209bf8ee5a1fec` (token sizing/audit).
Extraction `pymupdf-native-ocr-v2`; chunks `page-aware-narrative-token-v3`;
sentences `punctuation-token-safe-v2`. Full tokenizer identities are saved.

| Check | Actual result |
| --- | --- |
| Both ordered migrations, then repeat | Passed on empty database; repeat passed |
| First slice / remaining batch | 1 processed; then 9 processed / 1 skipped; zero file failures |
| Final sample | 1 collection, 10 documents/assets, 11 pages, 12 chunks/parent vectors, 41 sentence vectors |
| Unchanged repeat | 0 processed / 10 skipped / 0 failed; all six document-data tables identical including row transaction IDs |
| Embedding completeness | Every parent has current model/version vector, dimension 384; exact expected sentence IDs, spans and dimensions verified |
| Source integrity | All ten input/stored/HTTP PDFs byte-identical; recorded hashes/sizes agree; pages contiguous, actual page counts correct; chunk text reconstructs from page offsets |
| Extraction | 11 native pages, all `ok`; stored text equals sorted PyMuPDF extraction |
| Token audit, online and offline | `ok=true`, zero issues; 12 parents / 41 sentences / 12 derived parents / 42 derived sentences; maxima 381 embedding / 382 empty-query pair tokens |
| HTTP | Three queries, 15 ranked citations verified against DB; all ten PDF routes returned original bytes; missing asset 404, invalid limit 422 |
| Tests | 113 passed / 4 database skips; explicit database tests 2 passed; sentence/context files with database enabled 21 passed |

Visually compared rendered pages 00001 p1, 00388 p1 and 00115 p2 against stored
text: narrative, repeated labels, attachment names and page index agree. Real
Tesseract image-only fixture passed in the normal suite; sample PDFs needed no OCR.
Database tests also passed duplicate-byte ingestion and partial parent-vector
repair without rewriting source rows. The HTTP queries used default narrative
search, optional sentence search and adjacent context; no relevance metrics or
retrieval tuning were performed.

## Failure, fix and limits

The first cold MiniLM-tokenizer download raised `TypeError` because
`huggingface_hub.snapshot_download()` returns a string, while the helper's warm
branch returns `Path`. Normalize the downloaded result to `Path` in `rerank.py`;
added a cold/warm cache regression test. Repeated the first ingest with an empty
reranker cache successfully; the later audit also downloaded its inference model
successfully. Failed initialization committed no processing run or documents.
All three successful ingestion runs have zero failure events.

An initial ad hoc selection script assumed the Washington heading began the
unsorted text and stopped; inspection corrected selection to actual content.
The integrity harness was corrected to compare `get_text(sort=True)`, matching
the existing extractor. Neither required an application change. Non-blocking
warnings: unauthenticated Hugging Face downloads and existing Starlette/httpx
deprecation. No dependency, migration, retrieval-setting or ingestion-code change
was needed for this task. Pre-existing recovery edits remain uncommitted.

Services were stopped after verification. Logs, scripts, hashes, exact tested
code diff, inventory, audits and HTTP results are preserved in the
[evidence bundle](../benchmarks/artifacts/clean-setup-20261109.tar.gz), with
[SHA-256](../benchmarks/artifacts/clean-setup-20261109.sha256).
The bundle excludes PDFs, rendered pages, model weights and credentials.
This small-sample result does not assert full-corpus completeness, fresh relevance
quality, authoritative ZIP completeness or verification on another operating system.
