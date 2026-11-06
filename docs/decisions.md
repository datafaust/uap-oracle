# Phase 1 decisions

- **Local runtime:** `uv` runs Python; Compose supplies one PostgreSQL/pgvector database. An optional app image includes Tesseract for portable OCR. The database uses host port 5433 because 5432 was occupied on the development machine.
- **Schema:** One SQL migration keeps collection, document, page, chunk, embedding, asset, and processing-run records separate. NARA mapping lives in `source.py`; raw collection JSON and original page text are retained. A source entry's collection ID and relative name determine document identity; a hash tracks bytes and detects changes.
- **Embeddings:** FastEmbed's `BAAI/bge-small-en-v1.5` produces 384-dimensional vectors in a local test. The indexed model version records the FastEmbed version and resolved model snapshot commit. The same model/version is required for query results. Exact pgvector cosine search is the baseline; the HNSW index allows later growth.
- **Chunks:** A deterministic page-aware 2000-character cap produces one chunk for short reports and multiple chunks for longer pages. Chunks keep PDF page ranges; page text stays separate. This is a baseline to review against a larger sample.
- **Source links:** NARA series metadata has no verified direct URL for these PDFs. Search returns the collection URL separately and a local asset route for the original file. No document NAIDs are inferred from filenames.
- **OCR:** Pages with under 12 native words attempt Tesseract OCR. Low confidence and failures are recorded. The threshold is an initial heuristic to revisit with scanned examples from the full archive.
