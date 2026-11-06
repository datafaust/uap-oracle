# UAP Oracle: local retrieval foundation

Local semantic search over original NARA FAA PDFs. The API returns source-backed passages, not generated answers. Report text describes claims in records; it is not an official finding.

## Setup

Install [uv](https://docs.astral.sh/uv/) and Docker Compose. From the repository root:

```sh
uv sync --extra dev
docker compose up -d --wait db
uv run uap migrate
```

Compose exposes PostgreSQL with pgvector on `127.0.0.1:5433`. The application defaults to `postgresql://uap:uap_local@localhost:5433/uap_oracle`; set `DATABASE_URL` to override it. The first embedding run downloads `BAAI/bge-small-en-v1.5` into `data/cache/fastembed`. Original PDFs are copied unchanged to `data/assets` and never stored in PostgreSQL. `data/` is ignored by Git.

The supplied local sample uses `data/raw/nara/493468575/catalog-export-493468575.json` and `data/raw/nara/493468575/pdfs/`. Override either input path when working with the full archive:

```sh
uv run uap inventory --zip /absolute/path/to/493468575.zip --metadata /absolute/path/to/catalog-export-493468575.json
uv run uap ingest --limit 1
uv run uap ingest --zip /absolute/path/to/493468575.zip --metadata /absolute/path/to/catalog-export-493468575.json
```

`--pdf-dir` accepts an extracted directory instead of `--zip`; `--limit` processes a small first slice. `inventory` reports names, sizes, and hashes without writing to the database. Ingestion records per-file failures in `processing_events` and prints processed/skipped/failed counts. Re-running unchanged files skips them. The full ZIP has not yet been inspected, so its actual entries and count remain to be verified.

Start local search:

```sh
uv run uvicorn uap_oracle.api:app --reload
curl 'http://127.0.0.1:8000/api/search?q=hovering%20lights&limit=5'
```

Each result includes a PDF page range, collection URL, nullable direct document URL, original filename, hash, extraction status summary, and `/api/assets/{asset_id}` link to the local original PDF. The collection page is never presented as a direct document citation. Use `collection_id=nara-493468575` to restrict a search.

## OCR and container option

Native PyMuPDF extraction runs first. Pages with fewer than 12 words invoke Tesseract OCR; page records retain method, status, word count, and OCR confidence. Install Tesseract on the host, or use the optional app container (which includes it):

```sh
docker compose --profile app build app
docker compose run --rm app uap migrate
docker compose run --rm app uap ingest --limit 1
docker compose --profile app up -d app
```

The container reads the repository's `data/` directory. For an external ZIP or JSON path, copy it under `data/` or add a local volume mount. The host's existing `pdftotext` and Tesseract installations in the development environment have a missing `libtiff` library; the app container avoids that host dependency.

## Checks and known limits

```sh
uv run pytest -q
UAP_TEST_DB=1 uv run pytest -q  # includes database idempotence and duplicate-hash test
docker compose run --rm app pytest -q
```

The current ten-PDF sample is text-bearing and one page per file. Two sample pages were visually compared with extracted text. A generated image-only PDF exercises real Tesseract OCR in the app container; scanned pages from the full archive still need review. The NARA JSON is series-level metadata and reports 575 items, not per-file titles or document URLs. The importer preserves both source fields labeled `Latitude` without relabeling either. Parsed document dates and titles are derived from page text and should be reviewed on broader samples. Retrieval quality has not been measured against a human-labeled query set. Review NARA rights and restrictions before public PDF redistribution.

See [overview.md](overview.md) for Phase 1 scope and [docs/decisions.md](docs/decisions.md) for implementation choices.
