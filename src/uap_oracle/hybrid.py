"""Versioned, request-local BM25/vector candidates matching the reviewed experiment."""
import math
import re
from collections import Counter
from typing import Literal

from .text_views import spacing_view
from .db import asset_url

SearchMode = Literal["standard", "hybrid-v1"]
DEFAULT_SEARCH_MODE: SearchMode = "standard"
HYBRID_OPTIONS = dict(glossary="aviation-v1", retrieval="narrative-sentences", reranker="minilm-v1",
                      candidate_limit=10, query_policy="follow-flights-v1",
                      text_view="reviewed-spacing-v1", query_hint="aviation-v1")
VECTOR_DEPTH = LEXICAL_DEPTH = 50
CANDIDATE_LIMIT = 10
RRF_K = 60
BM25_K1 = 1.2
BM25_B = .75
TOKEN = re.compile(r"[a-z0-9]+")


def search_options(mode: SearchMode, **options):
    """A preset owns preprocessing/ranking settings; collection/limit/context stay independent."""
    if mode not in ("standard", "hybrid-v1"):
        raise ValueError(f"unknown search mode: {mode}")
    return {**options, **HYBRID_OPTIONS} if mode == "hybrid-v1" else options


def candidate_identity():
    return dict(profile="bm25-rrf-v1", lexical=dict(method="BM25", k1=BM25_K1, b=BM25_B,
        text_view="reviewed-spacing-v1", tokenizer=TOKEN.pattern, normalization="lowercase",
        query="existing formulation without embedding glossary/hints", query_terms="unique",
        stop_words=[], stemming=False, abbreviations="literal",
        idf="log(1+(N-df+0.5)/(df+0.5))", statistics="parent chunks in request snapshot"),
        vector_depth=VECTOR_DEPTH, lexical_depth=LEXICAL_DEPTH,
        fusion=dict(method="RRF", k=RRF_K, weights=[1, 1], deduplication="document_id",
            ties=["original_filename", "document_id"], parent_selection="vector parent when present; otherwise lexical parent"),
        candidate_limit=CANDIDATE_LIMIT,
        score="selected branch score: cosine for vector parent, BM25 for lexical-only; candidate_fusion.score is RRF",
        formulations="ten per formulation; original-first union before unchanged reranking/fusion")


def tokens(text):
    return TOKEN.findall(text.lower())


class LexicalIndex:
    """Built once per request from the same read-only snapshot as vector retrieval."""
    def __init__(self, items):
        self.items = items
        self.counts = [Counter(tokens(spacing_view(x["passage"])[0])) for x in items]
        self.lengths = [sum(c.values()) for c in self.counts]
        self.average = sum(self.lengths) / len(items) if items else 0
        self.df = Counter(t for c in self.counts for t in c)

    def retrieve(self, query):
        terms = sorted(set(tokens(query)))
        scored = []
        for item, counts, length in zip(self.items, self.counts, self.lengths, strict=True):
            score = 0.0
            for term in terms:
                tf = counts[term]
                if tf:
                    idf = math.log(1 + (len(self.items) - self.df[term] + .5) / (self.df[term] + .5))
                    score += idf * tf * (BM25_K1 + 1) / (tf + BM25_K1 * (1 - BM25_B + BM25_B * length / self.average))
            if score > 0:
                scored.append({**item, "score": score})
        scored.sort(key=lambda x: (-x["score"], x["chunk_id"]))
        docs = {}
        for item in scored:
            docs.setdefault(item["document_id"], item)
        return sorted(docs.values(), key=lambda x: (-x["score"], x["source"]["original_filename"], x["document_id"]))[:LEXICAL_DEPTH]


def fuse_candidates(vector, lexical):
    branches = [{x["document_id"]: (i, x) for i, x in enumerate(xs, 1)} for xs in (vector, lexical)]
    rows = []
    for did in set(branches[0]) | set(branches[1]):
        v, l = (b.get(did) for b in branches)
        parent = (v or l)[1]
        score = sum(1 / (RRF_K + entry[0]) for entry in (v, l) if entry)
        rows.append({**parent, "candidate_fusion": dict(score=score,
            vector_rank=v[0] if v else None, lexical_rank=l[0] if l else None,
            vector_score=v[1]["score"] if v else None, lexical_score=l[1]["score"] if l else None,
            vector_chunk_id=v[1]["chunk_id"] if v else None, lexical_chunk_id=l[1]["chunk_id"] if l else None,
            parent_branch="vector" if v else "lexical")})
    rows.sort(key=lambda x: (-x["candidate_fusion"]["score"], x["source"]["original_filename"], x["document_id"]))
    return rows[:CANDIDATE_LIMIT], len(rows)


def load_lexical_index(conn, collection_id):
    # Collection filtering precedes corpus statistics. No long-lived cache can
    # mix collections or retain stale source text, spans, or asset locations.
    rows = conn.execute(
        "SELECT c.chunk_id,c.document_id,d.title,c.text,c.page_start,c.page_end,c.metadata,"
        "a.asset_id,a.original_filename,a.sha256,co.collection_id,co.source_system,co.catalog_url,d.source_url,"
        "(SELECT bool_and(p.extraction_status='ok') FROM pages p WHERE p.document_id=c.document_id "
        "AND p.page_number BETWEEN c.page_start AND c.page_end), a.metadata "
        "FROM chunks c JOIN documents d USING(document_id) JOIN collections co USING(collection_id) "
        "JOIN assets a ON a.document_id=d.document_id AND (a.asset_type='original_pdf' OR a.asset_type='derived_pdf') "
        "WHERE (%s::text IS NULL OR d.collection_id=%s) ORDER BY c.chunk_id",
        (collection_id, collection_id)).fetchall()
    items = []
    for r in rows:
        item = dict(chunk_id=r[0], document_id=r[1], title=r[2], passage=r[3], page_start=r[4], page_end=r[5],
            extraction_ok=r[14], match=dict(representation="narrative", text=r[3], sentence_id=None,
                page_spans=r[6]["page_spans"], chunk_char_start=0, chunk_char_end=len(r[3]), retrieval_method="bm25"),
            source=dict(system=r[11], collection_id=r[10], collection_url=r[12], document_url=r[13],
                original_filename=r[8], sha256=r[9], asset_url=asset_url(r[7], r[10])))
        from .retrieval import pdf_provenance
        item.update(pdf_provenance(r[15], r[4], r[5]))
        derived, _, edits = spacing_view(r[3])
        if edits:
            item["derived_search_text"] = derived
        items.append(item)
    return LexicalIndex(items)


def retrieve_hybrid(conn, query, vector, version, collection_id, retrieval, retrieve_vector, lexical):
    vector_rows = retrieve_vector(conn, vector, version, collection_id, retrieval, VECTOR_DEPTH)
    lexical_rows = lexical.retrieve(query)
    selected, total = fuse_candidates(vector_rows, lexical_rows)
    return selected, dict(query=query, vector_candidate_count=len(vector_rows),
        lexical_candidate_count=len(lexical_rows), fused_document_count=total, selected_document_count=len(selected))
