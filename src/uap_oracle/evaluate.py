"""Small retrieval baseline against known, potentially incomplete source labels."""

import hashlib
import json
import subprocess
from statistics import median
from time import perf_counter
from datetime import datetime, timezone
from pathlib import Path

from .api import search
from .db import connect
from .embeddings import model_version
from .glossary import DEFAULT_GLOSSARY, GlossaryProfile, glossary_identity
from .sentences import DEFAULT_RETRIEVAL, SENTENCE_VERSION, RetrievalMode
from .rerank import DEFAULT_CANDIDATE_LIMIT, DEFAULT_RERANKER, RerankerProfile, reranker_identity
from .query_hints import DEFAULT_QUERY_HINT, QueryHint, hint_identity
from .query_policy import DEFAULT_QUERY_POLICY, QueryPolicy, policy_identity
from .text_views import DEFAULT_TEXT_VIEW, TextView, text_view_identity
from .settings import MODEL_DIM, MODEL_NAME
from .token_budget import budget_identity
from .hybrid import DEFAULT_SEARCH_MODE, SearchMode, candidate_identity, search_options


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def corpus_snapshot(collection_id: str) -> dict:
    with connect() as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        documents = [dict(zip(("filename", "sha256", "page_count", "extraction_version", "chunking_version"), r))
                     for r in conn.execute(
                         "SELECT original_filename, sha256, page_count, extraction_version, chunking_version "
                         "FROM documents WHERE collection_id=%s ORDER BY original_filename", (collection_id,))]
        chunks = conn.execute(
            "SELECT count(*) FROM chunks JOIN documents USING(document_id) WHERE collection_id=%s",
            (collection_id,),
        ).fetchone()[0]
        embeddings = [dict(zip(("model", "version", "dimension", "count"), r)) for r in conn.execute(
            "SELECT e.embedding_model, e.embedding_version, vector_dims(e.embedding), count(*) "
            "FROM chunk_embeddings e JOIN chunks USING(chunk_id) JOIN documents USING(document_id) "
            "WHERE collection_id=%s GROUP BY 1,2,3 ORDER BY 1,2,3", (collection_id,))]
        sentence_embeddings = [dict(zip(("representation_version", "model", "version", "dimension", "count"), r))
                               for r in conn.execute(
            "SELECT s.representation_version,s.embedding_model,s.embedding_version,vector_dims(s.embedding),count(*) "
            "FROM sentence_embeddings s JOIN chunks USING(chunk_id) JOIN documents USING(document_id) "
            "WHERE collection_id=%s GROUP BY 1,2,3,4 ORDER BY 1,2,3,4", (collection_id,))]
    if not documents:
        raise ValueError(f"no documents in collection {collection_id}")
    identity = [{"filename": d["filename"], "sha256": d["sha256"]} for d in documents]
    return {"document_count": len(documents), "chunk_count": chunks, "documents": documents,
            "fingerprint": digest(json.dumps(identity, sort_keys=True).encode()), "embeddings": embeddings, "sentence_embeddings": sentence_embeddings}


def validate_dataset(dataset: dict):
    questions = dataset["questions"]
    if not questions or not isinstance(dataset["collection_id"], str):
        raise ValueError("dataset needs questions and a collection_id")
    numbers = set()
    with connect() as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        for q in questions:
            if q["number"] in numbers or not isinstance(q["number"], int):
                raise ValueError("question numbers must be unique integers")
            numbers.add(q["number"])
            if not isinstance(q["question"], str) or not 1 <= len(q["question"]) <= 500:
                raise ValueError(f"invalid question text: {q['number']}")
            if not q["known_supporting_sources"]:
                raise ValueError(f"no labels for question {q['number']}")
            for source in q["known_supporting_sources"]:
                row = conn.execute(
                    "SELECT p.text FROM pages p JOIN documents USING(document_id) "
                    "WHERE collection_id=%s AND original_filename=%s AND page_number=%s",
                    (dataset["collection_id"], source["filename"], source["page"]),
                ).fetchone()
                if not row or not source["evidence"] or any(quote not in row[0] for quote in source["evidence"]):
                    raise ValueError(f"missing source page or evidence mismatch: question {q['number']}, {source}")


def label_ranks(labels: list[dict], results: list[dict]) -> list[dict]:
    """Match each unique filename/page once, even when several chunks cite it."""
    matched = []
    for filename, page in dict.fromkeys((s["filename"], s["page"]) for s in labels):
        rank = next((i for i, r in enumerate(results, 1)
                     if r["source"]["original_filename"] == filename
                     and r["page_start"] <= page <= r["page_end"]), None)
        matched.append({"filename": filename, "page": page, "rank": rank})
    return matched


def metrics(records: list[dict], k: int) -> dict:
    n = len(records)
    cuts = sorted({cut for cut in (1, 3, 5, k) if cut <= k})
    return {
        "question_count": n,
        "search_errors": sum(r["status"] == "error" for r in records),
        "known_source_hit_rate": {str(cut): sum(
            any(s["rank"] is not None and s["rank"] <= cut for s in r["known_source_ranks"])
            for r in records) / n for cut in cuts},
        "mean_reciprocal_rank": sum(1 / r["first_known_rank"] if r["first_known_rank"] else 0
                                    for r in records) / n,
        "mean_known_source_coverage": sum(
            sum(s["rank"] is not None for s in r["known_source_ranks"]) / len(r["known_source_ranks"])
            for r in records) / n,
    }


def summary(run: dict) -> str:
    k, m = run["limit"], run["metrics"]
    lines = ["# FAA retrieval baseline", "", f"Run: `{run['started_at']}`.", "",
             f"Questions: {m['question_count']}; documents: {run['corpus']['document_count']}; "
             f"chunks: {run['corpus']['chunk_count']}; top-k: {k}.", "",
             f"Model: `{run['embedding']['model']}`; version: `{run['embedding']['version']}`; "
             f"dimension: {run['embedding']['dimension']}.", "",
             f"Retrieval mode: `{run.get('retrieval', {}).get('mode', 'narrative')}`.", "",
             f"Reranker: `{run.get('reranking', {}).get('profile', 'off')}`; candidate limit: `{run.get('reranking', {}).get('candidate_limit')}`.", "",
             f"Query policy: `{run.get('query_policy', {}).get('profile', 'off')}`; text view: `{run.get('text_view', {}).get('profile', 'original')}`.", "",
             f"Query hint: `{run.get('query_hint', {}).get('profile', 'off')}`.", "",
             f"Query glossary: `{run.get('query_preparation', {}).get('profile', 'off')}`.", "",
             "Labels remain draft and incomplete. Unlisted sources are unjudged, not irrelevant. "
             "These are known-source measures, not exhaustive recall or answer accuracy.", "",
             "| Measure | Result |", "|---|---:|"]
    for cut, value in m["known_source_hit_rate"].items():
        lines.append(f"| Known-source hit rate @{cut} | {value:.1%} |")
    if run.get("search_mode") == "hybrid-v1":
        lines.insert(2, "Search mode: `hybrid-v1` (fixed BM25/vector/RRF + MiniLM preset).\n")
    lines += [f"| Mean reciprocal rank @{k} | {m['mean_reciprocal_rank']:.3f} |",
              f"| Mean known-source coverage @{k} | {m['mean_known_source_coverage']:.1%} |",
              f"| Search errors | {m['search_errors']} |", "",
              "Coverage is averaged per question over unique labeled filename/page pairs. "
              "Missing sources and search errors contribute zero. Errors are also reported separately.", "",
              "## Per-question results", "",
              "Ranks refer only to known labels. A dash means no known source retrieved. "
              "Paraphrases share a group and should not be treated as independent topics.", "",
              "| # | Question | Group | Known source ranks | Top result | Status |",
              "|---|---|---|---|---|---|"]
    for r in run["questions"]:
        ranks = "; ".join(f"{s['filename']} p{s['page']}: {s['rank'] or '—'}" for s in r["known_source_ranks"])
        top = r["results"][0]["source"]["original_filename"] if r["results"] else "—"
        question = r["question"].replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {r['number']} | {question} | {r.get('paraphrase_group', '—')} | {ranks} | {top} | {r['status']} |")
    lines += ["", "## Interpretation", "",
              "Review passages in results.json for apparent misses: another valid source may have been "
              "retrieved. Distinguish missing evidence from low-ranked evidence. Preserve this run if "
              "labels change, and evaluate the revised dataset separately. No automatic relevance "
              "judgments or LLM answers were produced.", ""]
    return "\n".join(lines)


def evaluate(questions_path: Path, limit: int, output_dir: Path,
             glossary: GlossaryProfile = DEFAULT_GLOSSARY,
             retrieval: RetrievalMode = DEFAULT_RETRIEVAL,
             reranker: RerankerProfile = DEFAULT_RERANKER,
             candidate_limit: int = DEFAULT_CANDIDATE_LIMIT,
             query_policy: QueryPolicy = DEFAULT_QUERY_POLICY,
             text_view: TextView = DEFAULT_TEXT_VIEW,
             query_hint: QueryHint = DEFAULT_QUERY_HINT,
             search_mode: SearchMode = DEFAULT_SEARCH_MODE) -> tuple[Path, int]:
    options = search_options(search_mode, glossary=glossary, retrieval=retrieval, reranker=reranker,
                             candidate_limit=candidate_limit, query_policy=query_policy,
                             text_view=text_view, query_hint=query_hint)
    glossary, retrieval, reranker = (options[k] for k in ("glossary", "retrieval", "reranker"))
    candidate_limit, query_policy, text_view, query_hint = (
        options[k] for k in ("candidate_limit", "query_policy", "text_view", "query_hint"))
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")
    if not 1 <= candidate_limit <= 50 or (reranker != "off" and limit > candidate_limit):
        raise ValueError("candidate_limit must be 1–50 and at least limit when reranking")
    if query_policy != "off" and reranker != "minilm-v1":
        raise ValueError("query_policy requires reranker=minilm-v1")
    policy = policy_identity(query_policy)
    view = text_view_identity(text_view)
    hint = hint_identity(query_hint)
    raw = questions_path.read_bytes()
    dataset = json.loads(raw)
    validate_dataset(dataset)
    corpus = corpus_snapshot(dataset["collection_id"])
    version = model_version()
    indexed = sum(e["count"] for e in corpus["embeddings"]
                  if (e["model"], e["version"], e["dimension"]) == (MODEL_NAME, version, MODEL_DIM))
    if indexed != corpus["chunk_count"] or not indexed:
        raise ValueError("not all collection chunks are indexed with the current query model/version")
    root = Path(__file__).resolve().parents[2]

    def git(*args):
        result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
        return result.stdout.strip() if result.returncode == 0 else None

    initialization_start = perf_counter()
    reranking = reranker_identity(reranker)
    initialization_ms = (perf_counter() - initialization_start) * 1000
    started = datetime.now(timezone.utc)
    folder = output_dir / started.strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True, exist_ok=False)
    run = {"started_at": started.isoformat(), "dataset_sha256": digest(raw), "dataset": dataset,
           "git_revision": git("rev-parse", "HEAD"), "git_status": git("status", "--short"),
           "implementation_sha256": {name: digest((root / "src/uap_oracle" / name).read_bytes())
                                     for name in ("api.py", "evaluate.py", "embeddings.py", "glossary.py", "sentences.py", "rerank.py", "query_policy.py", "text_views.py", "retrieval.py", "query_hints.py", "token_budget.py", "chunk.py", "settings.py")},
           "collection_id": dataset["collection_id"], "limit": limit, "minimum_score": None,
           "query_policy": policy, "text_view": view, "query_hint": hint,
           "reranking": {**reranking, "candidate_limit": candidate_limit if reranker != "off" else None,
                         "initialization_ms": initialization_ms},
           "retrieval": {"mode": retrieval, "grouping": "maximum_score_per_document",
                         "sentence_version": SENTENCE_VERSION if retrieval == "narrative-sentences" else None},
           "distance": "cosine", "execution": "same API search function, called in process",
           "embedding": {"model": MODEL_NAME, "version": version, "dimension": MODEL_DIM},
           "token_budget": budget_identity(),
           "query_preparation": glossary_identity(glossary),
           "corpus": corpus, "questions": []}
    if search_mode == "hybrid-v1":
        run.update(search_mode=search_mode, candidate_generation=candidate_identity())
        run["distance"] = "cosine vector branch; BM25 lexical branch; RRF candidate fusion"
        run["retrieval"]["grouping"] = "RRF over unique documents; maximum per-document score within each branch"
        run["implementation_sha256"]["hybrid.py"] = digest((root / "src/uap_oracle/hybrid.py").read_bytes())
    for q in dataset["questions"]:
        record = {**q, "status": "ok", "results": []}
        query_started = perf_counter()
        try:
            response = search(q=q["question"], limit=limit, collection_id=dataset["collection_id"],
                              glossary=glossary, retrieval=retrieval, reranker=reranker, candidate_limit=candidate_limit,
                              query_policy=query_policy, text_view=text_view, query_hint=query_hint,
                              **({"search_mode": search_mode} if search_mode != "standard" else {}))
            if search_mode == "hybrid-v1":
                record["candidate_generation"] = response["candidate_generation"]
            record["query_preparation"] = response["query_preparation"]
            record["reranking"] = response["reranking"]
            record["query_policy"] = response.get("query_policy", {"profile": "off"})
            record["query_hint"] = response.get("query_hint", {"profile": "off"})
            record["text_view"] = response.get("text_view", {"profile": "original"})
            if reranker != "off":
                record["candidate_known_source_ranks"] = label_ranks(q["known_supporting_sources"], response["reranking"]["candidates"])
            record["results"] = [{"rank": i, **result} for i, result in enumerate(response["results"], 1)]
        except Exception as exc:
            record.update(status="error", error=f"{type(exc).__name__}: {exc}")
        record["elapsed_ms"] = (perf_counter() - query_started) * 1000
        record["known_source_ranks"] = label_ranks(q["known_supporting_sources"], record["results"])
        ranks = [s["rank"] for s in record["known_source_ranks"] if s["rank"] is not None]
        record["first_known_rank"] = min(ranks, default=None)
        run["questions"].append(record)
        print(f"Question {q['number']}: {record['status']}; first known rank: {record['first_known_rank']}", flush=True)
    run["corpus_unchanged"] = corpus_snapshot(dataset["collection_id"]) == corpus
    run["finished_at"] = datetime.now(timezone.utc).isoformat()
    run["metrics"] = metrics(run["questions"], limit)
    latencies = sorted(q["elapsed_ms"] for q in run["questions"])
    run["latency_ms"] = {"median": median(latencies), "mean": sum(latencies) / len(latencies),
                         "p95": latencies[min(len(latencies)-1, int(.95 * len(latencies)))],
                         "model_initialization_excluded": True}
    if reranker != "off":
        candidates = []
        for q in run["questions"]:
            ranks = q.get("candidate_known_source_ranks", [{**s, "rank": None} for s in q["known_source_ranks"]])
            candidates.append({"status": q["status"], "known_source_ranks": ranks,
                               "first_known_rank": min((s["rank"] for s in ranks if s["rank"]), default=None)})
        if query_policy == "off":
            run["candidate_metrics"] = metrics(candidates, candidate_limit)
        run["candidate_pool_metrics"] = {
            "question_count": len(candidates), "search_errors": sum(x["status"] == "error" for x in candidates),
            "known_source_hit_rate": sum(x["first_known_rank"] is not None for x in candidates) / len(candidates),
            "mean_known_source_coverage": sum(sum(s["rank"] is not None for s in x["known_source_ranks"]) / len(x["known_source_ranks"]) for x in candidates) / len(candidates),
            "rank_interpretation": "union pool position, not relevance rank" if query_policy != "off" else "retrieval rank"}
    (folder / "results.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n")
    (folder / "summary.md").write_text(summary(run))
    if not run["corpus_unchanged"]:
        raise RuntimeError(f"corpus changed during evaluation; do not compare this run: {folder}")
    return folder, run["metrics"]["search_errors"]
