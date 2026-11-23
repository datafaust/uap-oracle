import hashlib
from pathlib import Path
from typing import Annotated
from time import perf_counter

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse, JSONResponse
from pgvector.psycopg import register_vector

from .query_hints import DEFAULT_QUERY_HINT, QueryHint, apply_hint
from .db import connect_library as connect, LibraryUnavailable, LIBRARY_COLLECTIONS
from .context import DEFAULT_CONTEXT, ContextMode, ContextSourceChanged, add_adjacent_context
from .embeddings import embed_queries, model_version
from .token_budget import TokenOverflow, validate_query
from .glossary import DEFAULT_GLOSSARY, GlossaryProfile, prepare_query
from .sentences import DEFAULT_RETRIEVAL, SENTENCE_VERSION, RetrievalMode, representations
from .rerank import DEFAULT_CANDIDATE_LIMIT, DEFAULT_RERANKER, RerankerProfile, rerank_results
from .query_policy import DEFAULT_QUERY_POLICY, RRF_K, QueryPolicy, formulations, fuse_reranked, policy_identity, union_candidates
from .retrieval import retrieve_original
from .text_views import DEFAULT_TEXT_VIEW, TextView, retrieve_spacing, text_view_identity
from .settings import ASSET_DIR, MODEL_NAME
from .hybrid import (DEFAULT_SEARCH_MODE, SearchMode, candidate_identity, load_lexical_index,
                     retrieve_hybrid, search_options)
from .ask_schemas import AskRequest, AskResponse, LibraryResult
from .answering import answer_question, assemble_library_evidence, error_response
from .generation import AnswerProvider, get_answer_provider
from .feedback import FeedbackRequest, append_feedback

app = FastAPI(title="UAP Oracle local search")


@app.exception_handler(LibraryUnavailable)
def library_unavailable(request, exc):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


def validate_collection(collection_id):
    if collection_id is not None and collection_id not in LIBRARY_COLLECTIONS:
        raise HTTPException(422, f"Unknown collection_id: {collection_id}")


@app.post("/api/feedback", status_code=201)
def feedback(request: FeedbackRequest):
    try:
        append_feedback(request)
    except OSError as exc:
        raise HTTPException(503, "Could not save feedback. Please try again.") from exc
    return {"status": "saved"}


def _score(query, candidates, limit):
    # Model input may use reviewed spacing; returned evidence always retains the raw parent chunk.
    prepared = [{**item, "passage": item.get("derived_search_text", item["passage"])} for item in candidates]
    ranked, metadata = rerank_results(query, prepared, limit)
    originals = {item["chunk_id"]: item for item in candidates}
    for item in ranked:
        item["passage"] = originals[item["chunk_id"]]["passage"]
    return ranked, metadata


@app.get("/api/search")
def search(q: str = Query(min_length=1, max_length=500), limit: int = Query(5, ge=1, le=50),
           collection_id: str | None = None, glossary: GlossaryProfile = DEFAULT_GLOSSARY,
           retrieval: RetrievalMode = DEFAULT_RETRIEVAL,
           reranker: RerankerProfile = DEFAULT_RERANKER,
           candidate_limit: Annotated[int, Query(ge=1, le=50)] = DEFAULT_CANDIDATE_LIMIT,
           query_policy: QueryPolicy = DEFAULT_QUERY_POLICY, text_view: TextView = DEFAULT_TEXT_VIEW,
           query_hint: QueryHint = DEFAULT_QUERY_HINT, context: ContextMode = DEFAULT_CONTEXT,
           search_mode: SearchMode = DEFAULT_SEARCH_MODE):
    validate_collection(collection_id)
    try:
        options = search_options(search_mode, glossary=glossary, retrieval=retrieval, reranker=reranker,
                                 candidate_limit=candidate_limit, query_policy=query_policy,
                                 text_view=text_view, query_hint=query_hint)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    glossary, retrieval, reranker = (options[k] for k in ("glossary", "retrieval", "reranker"))
    candidate_limit, query_policy, text_view, query_hint = (
        options[k] for k in ("candidate_limit", "query_policy", "text_view", "query_hint"))
    if context not in ("off", "adjacent"):
        raise HTTPException(422, "unknown context mode")
    if retrieval not in ("narrative", "narrative-sentences"):
        raise ValueError(f"unknown retrieval mode: {retrieval}")
    if reranker not in ("off", "minilm-v1"):
        raise ValueError(f"unknown reranker: {reranker}")
    if not 1 <= candidate_limit <= 50 or (reranker != "off" and limit > candidate_limit):
        raise HTTPException(422, "candidate_limit must be 1–50 and at least limit when reranking")
    if query_policy != "off" and reranker != "minilm-v1":
        raise HTTPException(422, "query_policy requires reranker=minilm-v1")
    policy = policy_identity(query_policy)
    view = text_view_identity(text_view)
    queries = formulations(q, query_policy)
    preparations = [apply_hint(query, prepare_query(query, glossary), query_hint) for query in queries]
    try:
        if reranker != "off":
            for query in queries:
                validate_query(query)
        vectors = embed_queries([p["embedding_text"] for p in preparations])
    except TokenOverflow as exc:
        raise HTTPException(422, str(exc)) from exc
    pool_limit = candidate_limit if reranker != "off" else limit
    version = model_version()
    pools = []
    candidate_retrievals = []
    with connect(collection_id) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        register_vector(conn)
        if retrieval == "narrative-sentences":
            chunks = conn.execute(
                "SELECT c.chunk_id,c.text,c.metadata FROM chunks c JOIN documents d USING(document_id) "
                "WHERE (%s::text IS NULL OR d.collection_id=%s)", (collection_id, collection_id)).fetchall()
            for chunk_id, text, metadata in chunks:
                expected = {x["sentence_id"] for x in representations(
                    {"chunk_id": chunk_id, "text": text, "metadata": metadata})}
                actual = {x[0] for x in conn.execute(
                    "SELECT sentence_id FROM sentence_embeddings WHERE chunk_id=%s AND "
                    "representation_version=%s AND embedding_model=%s AND embedding_version=%s",
                    (chunk_id, SENTENCE_VERSION, MODEL_NAME, version))}
                if expected != actual:
                    raise HTTPException(409, "Sentence index incomplete; run uap index-sentences for this collection")
        retrieve = retrieve_spacing if text_view != "original" else retrieve_original
        lexical = load_lexical_index(conn, collection_id) if search_mode == "hybrid-v1" else None
        for query, vector in zip(queries, vectors, strict=True):
            try:
                if search_mode == "hybrid-v1":
                    pool, details = retrieve_hybrid(conn, query, vector, version, collection_id, retrieval, retrieve, lexical)
                    candidate_retrievals.append(details)
                else:
                    pool = retrieve(conn, vector, version, collection_id, retrieval, pool_limit)
            except TokenOverflow as exc:
                raise HTTPException(422, str(exc)) from exc
            if query_policy != "off":
                pool = [{**item, "retrieval_query": query, "query_retrieval_rank": i}
                        for i, item in enumerate(pool, 1)]
            pools.append(pool)
    response = {"query_hint": preparations[0]["query_hint"], "query": q, "query_preparation": preparations[0], "text_view": view,
                "query_policy": {**policy, "matched": len(queries) > 1, "formulations": queries},
                "retrieval": {"mode": retrieval, "grouping": "maximum_score_per_document",
                              "sentence_version": SENTENCE_VERSION if retrieval == "narrative-sentences" else None},
                "results": pools[0]}
    if search_mode == "hybrid-v1":
        response.update(search_mode=search_mode, candidate_generation={**candidate_identity(), "retrievals": candidate_retrievals})
        response["retrieval"]["grouping"] = "RRF over unique documents; maximum per-document score within each branch"
    if reranker != "off":
        try:
            if len(queries) == 1:
                response["results"], response["reranking"] = _score(q, pools[0], limit)
            else:
                started = perf_counter()
                union = union_candidates(pools)
                passes = [_score(query, union, len(union)) for query in queries]
                response["results"] = fuse_reranked([ranked for ranked, _ in passes], limit)
                first = passes[0][1]
                response["reranking"] = {**first, "ordering": "fusion_score",
                    "candidate_ordering": "original-first union pool position, not relevance rank",
                    "elapsed_ms": (perf_counter() - started) * 1000,
                    "passes": [{"query": query, **metadata} for query, (_, metadata) in zip(queries, passes, strict=True)]}
                response["query_policy"].update({"rrf_k": RRF_K, "weights": [1, 1],
                    "candidate_count": len(union), "max_union_candidates": 2 * candidate_limit,
                    "retrievals": [{"query": query, "query_preparation": prep,
                        "candidates": [{**{k: item[k] for k in ("chunk_id", "document_id", "page_start", "page_end", "source", "score", "query_retrieval_rank")},
                                        **({"candidate_fusion": item["candidate_fusion"]} if "candidate_fusion" in item else {})}
                                       for item in pool]}
                        for query, prep, pool in zip(queries, preparations, pools, strict=True)]})
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(503, "Reranker unavailable; retry or request reranker=off") from exc
        response["reranking"]["candidate_limit"] = candidate_limit
    else:
        response["reranking"] = {"profile": "off"}
    if context == "adjacent":
        try:
            response["results"] = add_adjacent_context(response["results"], collection_id)
        except ContextSourceChanged as exc:
            raise HTTPException(409, str(exc)) from exc
    return response


@app.post("/api/ask", response_model=AskResponse)
def ask(request: AskRequest, response: Response,
        provider: Annotated[AnswerProvider, Depends(get_answer_provider)]):
    collections = request.collection_ids or [request.collection_id]
    for collection in collections:
        validate_collection(collection)
    groups, libraries = [], []
    for collection in collections:
        try:
            retrieved = search(q=request.question, limit=5, collection_id=collection)
            rows = retrieved["results"]
            # A routing/configuration defect must not leak another library's evidence.
            if collection is not None and any(row["source"]["collection_id"] != collection for row in rows):
                raise ValueError("Retrieval returned evidence from another library")
            groups.append(rows)
            # Legacy omission searches only DATABASE_URL, just as before. Report
            # actual returned collections without probing any other database.
            found = [collection] if collection else list(dict.fromkeys(
                row["source"]["collection_id"] for row in rows)) or ["default-database"]
            libraries.extend(LibraryResult(collection_id=cid, status="available",
                retrieved_count=sum(row["source"]["collection_id"] == cid for row in rows),
                evidence_count=0) for cid in found)
        except HTTPException as exc:
            if exc.status_code == 422:
                raise
            groups.append([])
            libraries.append(LibraryResult(collection_id=collection or "default-database", status="unavailable",
                                           retrieved_count=0, evidence_count=0))
        except Exception:
            groups.append([])
            libraries.append(LibraryResult(collection_id=collection or "default-database", status="unavailable",
                                           retrieved_count=0, evidence_count=0))
    try:
        evidence = assemble_library_evidence(groups)
    except Exception:
        # Invalid source metadata cannot be supplied as trusted evidence.
        result = error_response(request, "retrieval_unavailable")
    else:
        for library in libraries:
            library.evidence_count = sum(e.source.collection_id == library.collection_id for e in evidence)
        if any(library.status == "unavailable" for library in libraries):
            result = error_response(request, "retrieval_unavailable", evidence)
            failed = ", ".join(library.collection_id for library in libraries if library.status == "unavailable")
            result.error.message = f"Selected libraries unavailable: {failed}. No answer generated; retry later."
        else:
            result = answer_question(request, evidence, provider, libraries)
    result.libraries = libraries
    if result.error:
        response.status_code = {
            "retrieval_unavailable": 503, "provider_unavailable": 503,
            "provider_timeout": 504, "invalid_model_output": 502,
        }[result.error.code]
    return result


@app.get("/api/assets/{asset_id}")
def asset(asset_id: str, collection_id: str | None = None):
    validate_collection(collection_id)
    with connect(collection_id) as conn:
        row = conn.execute(
            "SELECT storage_uri, original_filename, sha256 FROM assets "
            "WHERE asset_id=%s AND (asset_type='original_pdf' OR asset_type='derived_pdf')", (asset_id,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "asset not found")
    path = Path(row[0]).resolve()
    if not path.is_relative_to(ASSET_DIR) or not path.is_file():
        raise HTTPException(404, "asset file not found")
    if hashlib.sha256(path.read_bytes()).hexdigest() != row[2]:
        raise HTTPException(409, "asset hash mismatch")
    return FileResponse(path, media_type="application/pdf", filename=Path(row[1]).name,
                        content_disposition_type="inline")
