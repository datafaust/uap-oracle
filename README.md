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

The FAA collection now indexes verbatim `REMARKS` / `DESCRIPTION` narratives
under chunking version `page-aware-narrative-2000-v2`. Complete extracted page
text and original PDFs remain intact. Chunk metadata records end-exclusive
character offsets into page text. Recognized SKYWATCH footers are excluded;
unknown layouts, continuation pages, missing headings, and empty narratives
fall back to full-page text with an explicit selection reason. Other collections
retain full-page chunking. The 2,000-character cap and page references still apply.

To upgrade an existing index, run `uv run uap ingest` with the same input paths.
The changed chunking version rebuilds chunks and embeddings; a second unchanged
run skips them. No SQL migration is needed. Existing stored chunks are replaced,
so old chunk IDs in saved results are historical references; original document
identities, page text, and PDFs are retained. Earlier benchmark reports remain
available for comparison. Narrative chunking does not add sentence windows,
lexical retrieval, or rank fusion.

Search now uses the versioned [aviation query glossary](docs/aviation-glossary.md)
by default. It adds matched aviation definitions only to query embedding input;
the original question and source passages remain unchanged. Use
`glossary=off` on `/api/search`, or `uap evaluate --glossary off`, to reproduce
unexpanded queries. No reindexing is needed. Responses and evaluation artifacts
record the glossary identity and actual derived input. In the
[glossary comparison](benchmarks/baseline-003-glossary.md), Q22 improved from rank
12 to 1 and hits @5 rose from 17/26 to 18/26 with no lost top-five hits. Only two
questions triggered expansion; broader vocabulary needs further evaluation.

### Optional hybrid search

Use `search_mode=hybrid-v1` for the evaluated keyword-plus-vector approach:

```sh
curl --get 'http://127.0.0.1:8000/api/search' \
  --data-urlencode 'q=Show reports of small UFOs.' \
  --data 'collection_id=nara-493468575' --data 'search_mode=hybrid-v1'
```

This preset selects the evaluated preprocessing, BM25/vector rank fusion, ten
candidates per query formulation and MiniLM reranking. It overrides individual
search-setting selectors; `limit` defaults to 5 and supports 1–10. Collection
filtering and optional adjacent context remain available. Omitted mode or
`search_mode=standard` preserves existing behavior. No migration or reindex is needed.

The evaluator supports the same preset:

```sh
uv run uap evaluate --questions benchmarks/faa_questions_fresh_v2.json \
  --search-mode hybrid-v1 --limit 5
```

Responses expose candidate-generation details and preserve raw passages, source
hashes, page references and original-PDF routes. The [integration notes](docs/hybrid-search-mode-20261109.md)
explain the fixed settings, score meanings and request-local lexical index. The
[reviewed comparison](benchmarks/hybrid-candidate-judged-results-20261109.md) found
full support for 14/20 questions versus 11/20 under the optional reference;
complex relationships remain imperfect. This mode is opt-in, with defaults unchanged.

## OCR and container option

Native PyMuPDF extraction runs first. Pages with fewer than 12 words invoke Tesseract OCR; page records retain method, status, word count, and OCR confidence. Install Tesseract on the host, or use the optional app container (which includes it):

```sh
docker compose --profile app build app
docker compose run --rm app uap migrate
docker compose run --rm app uap ingest --limit 1
docker compose --profile app up -d app
```

The container reads the repository's `data/` directory. For an external ZIP or JSON path, copy it under `data/` or add a local volume mount. On the current workstation, Tesseract 5.3.4 and English language data have been verified; the container remains an alternative to installing host OCR dependencies.

## Checks and known limits

```sh
uv run pytest -q
UAP_TEST_DB=1 uv run pytest -q  # includes database idempotence and duplicate-hash test
docker compose run --rm app pytest -q
```

The current local batch contains 176 PDFs across 177 pages (175 single-page reports and one two-page report), all ingested with native extraction status `ok`. The expansion added 119 PDFs and retained the existing 57; a repeat run skipped all 176 without failures. Original hashes, PDF page counts, and chunk text/page spans were verified, with 176 narrative chunk embeddings and 731 sentence embeddings. Representative pages, including both pages of the two-page report, were visually compared with extracted text. See the [ingestion work log](docs/work-log/2026-11-07.md#expanded-local-corpus-ingestion). A generated image-only PDF exercises real Tesseract OCR; scanned pages from the full archive still need review. The NARA JSON is series-level metadata and reports 575 items, not per-file titles or document URLs. The importer preserves both source fields labeled `Latitude` without relabeling either. Parsed document dates and titles are derived from page text and should be reviewed on broader samples. The unchanged best reference configuration achieved 20/26 known-source hits @5 on the expanded corpus, versus 25/26 on 57 PDFs, with zero errors; see the [expanded-corpus benchmark](benchmarks/baseline-009-expanded-corpus.md). Relevance labels remain incomplete. Review NARA rights and restrictions before public PDF redistribution.

See [overview.md](overview.md) for Phase 1 scope and [docs/decisions.md](docs/decisions.md) for implementation choices.

Draft retrieval benchmark questions and supporting evidence are in
[benchmarks/](benchmarks/README.md). Run the current 26-question development baseline:

```sh
uv run uap evaluate --questions benchmarks/faa_questions.json --limit 5
```

This uses the same search function as the API without needing a server. It saves
ranked passages, configuration, corpus fingerprints, errors, and known-source
metrics under the Git-ignored `benchmarks/results/` directory. Labels remain draft
and incomplete. See the [first baseline report](benchmarks/baseline-001.md) for
results and their limitations.

The [updated label report](benchmarks/baseline-001-labels-v2.md) records the rescore
after five additional supporting labels were confirmed. Dated implementation and
verification notes are maintained in the [work log](docs/work-log/README.md).

The current [narrative baseline](benchmarks/baseline-002-narrative.md) records the
verified reindex: known-source hits @5 increased from 15/26 to 17/26 and MRR @5
from 0.310 to 0.511. Q2 and Q22 regressed; Q1 still misses at five. Labels and
questions were unchanged, and these remain development-set measurements.

## Optional narrative + sentence search

Ingestion now retains the complete narrative embedding and also stores a vector
for each verbatim sentence in a separate `sentence_embeddings` table. Sentence
records include the parent chunk, model/revision, representation version
`punctuation-sentences-v1`, chunk offsets and original page character spans.
PDFs, page text, narrative chunks and narrative vectors remain intact.

Apply the additive migration, then backfill an existing collection from stored
chunks without repeating PDF extraction or narrative embedding:

```sh
uv run uap migrate
uv run uap index-sentences --collection nara-493468575
```

New ingestion creates both representations automatically. Ingesting unchanged
inputs repairs missing sentence vectors; an unchanged repeat skips them.
Backfill commits per document, records failures in processing runs/events,
returns a nonzero CLI exit status on failure, and can be retried. Deleting a
parent chunk also deletes its sentence vectors. Representation/model revisions
are indexed separately; search uses only the current versions.

Narrative-only search remains the default. Opt in through the API or evaluator:

```sh
curl --get 'http://127.0.0.1:8000/api/search' \
  --data-urlencode 'q=Are there reports of a stationary light repeatedly turning on and off?' \
  --data 'collection_id=nara-493468575' --data 'retrieval=narrative-sentences'
uv run uap evaluate --retrieval narrative
uv run uap evaluate --retrieval narrative-sentences
```

Both modes return unique documents, ordered by each document's highest matching
score. The optional mode considers narrative and sentence vectors using the same
query preparation and cosine similarity. It scores all eligible representations
before selecting documents, so duplicate sentences cannot consume result slots.
Responses expose the retrieval mode/version. `passage`, `chunk_id` and page range
refer to the complete parent chunk; `match` identifies the winning representation
and, for sentence matches, its text, sentence ID, chunk offsets and page spans.
The local original-PDF asset link remains available.

An incomplete sentence index returns HTTP 409 in the optional mode; run the
backfill for the requested collection (or every collection if searching without
a collection filter). Narrative-only mode remains usable. No frontend toggle is
required.

Sentence splitting uses punctuation followed by whitespace/end, preserves
verbatim source spans, and leaves decimals intact. Abbreviations can split
incorrectly; sentences spanning existing chunk boundaries remain separate
fragments. Narrative vectors retain context for relationships spanning sentences.
Exact maximum-score search and completeness checks suit this small local corpus;
performance and sentence-count bias need review before scaling. Sentence mode
alone includes no lexical retrieval or reranking; optional reranking is described
below. See the
[implementation benchmark](benchmarks/baseline-004-sentences.md) for measured gains
and ranking regressions on the incomplete-label development set.

## Optional local reranking

Search can retrieve a pool of reports and then use a local cross-encoder to
reorder them by relevance to the original question. The simple `minilm-v1`
profile uses FastEmbed's `Xenova/ms-marco-MiniLM-L-6-v2` model, pinned to revision
`a09144355adeed5f58c8ed011d209bf8ee5a1fec`, on CPU with two threads.
It downloads its model files into `data/cache/fastembed/rerank` on first use;
subsequent inference is local. Documents and questions are not sent to a hosted
inference service. No migration or reindexing is needed.

Install the current dependencies and opt in:

```sh
uv sync --extra dev
curl --get 'http://127.0.0.1:8000/api/search' \
  --data-urlencode 'q=Are there reports of a stationary light repeatedly turning on and off?' \
  --data 'collection_id=nara-493468575' --data 'retrieval=narrative-sentences' \
  --data 'reranker=minilm-v1' --data 'candidate_limit=10' --data 'limit=5'
uv run uap evaluate --retrieval narrative-sentences --reranker off
uv run uap evaluate --retrieval narrative-sentences --reranker minilm-v1 --candidate-limit 10
```

Both `retrieval` modes support reranking. `reranker=off` remains the default.
`candidate_limit` defaults to 10 and accepts 1–50; when reranking it must be at
least the requested result `limit`. The pool contains unique documents selected
by the existing cosine search. The reranker reads the original question, without
appended glossary definitions, together with each candidate's entire parent
chunk. These chunks contain the complete narratives in the current 57-report
corpus; longer future reports may have several chunks, and only the retrieved
parent chunk is reviewed. The first-stage aviation glossary remains unchanged.

Returned passages, parent chunk IDs, first-stage `match` provenance and original
PDF references are retained. `score` remains the original cosine similarity;
`rerank_score` is a separate raw model score, and results are ordered by that
score when enabled. Raw reranker scores can be negative and are not probabilities
or comparable with cosine similarity. `retrieval_rank` records the original
candidate position. `reranking` metadata records the pinned model, runtime,
original-question/full-parent-chunk input policy, candidate references and scores,
token counts and reranking duration. Evaluations also save candidate known-source
metrics and total query latency.

Reranker failure returns HTTP 503 rather than silently falling back to another
ordering. Query/passage pairs exceeding its 512-token limit return HTTP 422
instead of silently clipping evidence. The largest tested benchmark pair was
178 tokens. A reranker cannot recover a document outside its candidate pool, and
relevance scoring does not certify facts or logical consistency.

On the current development benchmark, top-10 reranking improved hits @5 from
21/26 to 22/26 and MRR from 0.647 to 0.734, recovering Q25. It did not recover
Q21 and regressed Q5/Q22 within five. Median warm query time increased from about
44 ms to 287 ms on this machine. See the [reranking report](benchmarks/baseline-005-reranker.md)
for actual runs, provenance, and limitations. The profile remains optional.

### Optional narrow multi-query policy

The experimental `follow-flights-v1` policy keeps the original query and adds one
`aircraft` → `flights` formulation only when whole-word `aircraft` and
`follow`/`follows`/`followed`/`following` occur together. Tracking alone does not
trigger it. Enable it with MiniLM; both settings default off.

```bash
uv run uap evaluate --retrieval narrative-sentences --reranker minilm-v1 \
  --candidate-limit 10 --query-policy follow-flights-v1 \
  --text-view reviewed-spacing-v1
```

The API accepts the same names as query parameters: `query_policy=follow-flights-v1`
and `text_view=reviewed-spacing-v1`. No reindex or migration is needed. Each
formulation retrieves ten unique documents by default; the complete deduplicated
union (at most twenty) is reranked with each formulation. Equal reciprocal-rank
fusion with k=60 orders the final five. Original-query order breaks fusion ties.
When formulations select different chunks from one document, the original-query
parent is retained. The policy requires `reranker=minilm-v1`.

The separate text view defaults to `original`. `reviewed-spacing-v1` applies only
two reviewed literal space insertions (`notmovingbutisfollowinghisflight` and
`).PICobserved`) uniformly to matching chunks. It embeds derived narratives and
sentences in a bounded in-memory cache keyed by source content, provenance,
retrieval setting and model revision, and supplies the spaced parent to MiniLM.
It leaves stored vectors, source text and original PDFs unchanged. Returned
`passage` and `match.text` remain raw; `embedding_text`, `derived_search_text`, edit
records and mapped source offsets identify the derived model input. This is a
small-corpus experimental view, not a general word-splitting solution.

Responses expose formulations, prepared retrieval queries, candidate pools,
per-formulation reranker scores/ranks, and `fusion_score`. With this policy,
`score` belongs to `retrieval_query`; `rerank_score` is the original-query MiniLM
score. Union `retrieval_rank` is a pool position, not a relevance ranking. The
evaluator reports candidate-pool membership separately from final retrieval
metrics. Nonmatching queries use one retrieval/reranking pass.

On the unchanged 26-question development benchmark, enabling **both** settings
with narrative + sentence search and MiniLM improved known-source hits@5 from
22 to 23, recovering Q2 at rank 5. Neither option alone recovered Q2. Q14, Q20
and Q21 remain top-five misses; labels are incomplete, and this policy was tuned
on these development examples. See `benchmarks/baseline-006-follow-policy.md`.

To enable the optional Q14 wording hint, add `--query-hint dogfighting-v1` to
that command (API: `query_hint=dogfighting-v1`). Default: `off`. The narrow rule
requires whole-word `aircraft` and the phrase `fight one another`, ignoring case.
It appends `Related wording: aircraft dogfighting.` only to embedding input;
MiniLM receives the original question. Questions containing recognized negation
(no/not/never/without/neither/nor/cannot or n't contractions) skip the hint.
This conservative check is not a general language parser. Response
`query_hint` metadata identifies matches, applied hints and negation skips;
query preparation exposes actual model input. There is no additional query,
model, ingestion step or reindex. With the other optional settings above, the
live benchmark reaches 24/26 hits@5; Q14's expected report is third. Q20 and Q21
remain misses. This remains a development-tuned opt-in rule.

For the experimental military expansion as well, use `--query-hint aviation-v1`
(API: `query_hint=aviation-v1`) **in place of** `dogfighting-v1`. This combined
hint profile retains the dogfighting rule and adds the measured military hint
when whole-word `military` and the phrase `fighter pilots` occur together:
`Related wording: military fighter aircraft; Air Force; USAF; Navy; USN.`
The same conservative negation check applies. `dogfighting-v1` retains its prior
behavior; hints still default off. The hint profile is separate from the
`aviation-v1` glossary option. Both affect embedding input, while the original
question feeds MiniLM. Responses list matched/applied rules. These terms are
candidate-retrieval hints, not assertions or synonyms equating military branches.

```bash
uv run uap evaluate --retrieval narrative-sentences --reranker minilm-v1 \
  --candidate-limit 10 --query-policy follow-flights-v1 \
  --text-view reviewed-spacing-v1 --query-hint aviation-v1
```

This optional combination gives25/26 known-source hits@5 on the development set;
Q14 and Q20 finish third, Q21 remains a miss. Q20 enters exactly at candidate
rank10 and still has unsupported reports above it. Broader wording, military
branches and larger corpora remain unvalidated. See
`benchmarks/baseline-008-aviation-hints.md`.

The [Q21 investigation and disposition](benchmarks/q21-disposition-20261107.md)
documents the remaining miss, glossary and reranker experiments, and the decision
to defer further tuning of that question. The current glossary and optional
configuration are retained; the experimental sensor-evidence checker is not
integrated. Broader corpus validation and fresh human-reviewed questions are
the next priorities. The 25/26 result is a development known-source hit rate,
not answer accuracy or proof of generalization.
