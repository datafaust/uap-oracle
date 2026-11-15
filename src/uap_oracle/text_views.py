"""Opt-in insertion-only search views; original passages and indexed rows stay intact."""
import hashlib
import json
from copy import deepcopy
from functools import lru_cache
from typing import Literal

import numpy as np

from .embeddings import embed
from .retrieval import retrieve_original
from .sentences import sentence_spans
from .settings import MODEL_NAME
from .source import stable_id
from .db import asset_url

TextView = Literal["original", "reviewed-spacing-v1"]
DEFAULT_TEXT_VIEW: TextView = "original"
SPACING_RULES = (("notmovingbutisfollowinghisflight", "not moving but is following his flight"),
                 (").PICobserved", "). PIC observed"))


def text_view_identity(profile: TextView):
    if profile not in ("original", "reviewed-spacing-v1"):
        raise ValueError(f"unknown text view: {profile}")
    return {"profile": profile, "derived": profile != "original",
            "rules_sha256": hashlib.sha256(json.dumps(SPACING_RULES).encode()).hexdigest()
            if profile != "original" else None}


def spacing_view(text: str):
    derived, mapping, edits = text, list(range(len(text))), []
    for old, new in SPACING_RULES:
        offset = 0
        while (start := derived.find(old, offset)) != -1:
            previous = mapping[start:start + len(old)]
            replacement, j = [], 0
            for char in new:
                if j < len(old) and char == old[j]:
                    replacement.append(previous[j])
                    j += 1
                else:
                    if char != " ":
                        raise ValueError("spacing view must insert spaces only")
                    replacement.append(None)
            if j != len(old):
                raise ValueError("spacing view removed original characters")
            positions = [p for p in previous if p is not None]
            edits.append({"before": old, "after": new,
                          "chunk_char_start": min(positions), "chunk_char_end": max(positions) + 1})
            derived = derived[:start] + new + derived[start + len(old):]
            mapping = mapping[:start] + replacement + mapping[start + len(old):]
            offset = start + len(new)
    if "".join(ch for ch, pos in zip(derived, mapping, strict=True) if pos is not None) != text:
        raise ValueError("spacing view failed source reconstruction")
    return derived, mapping, edits


def source_spans(page_spans, text_length, start, end):
    result, pos = [], 0
    for span in page_spans:
        length = span["char_end"] - span["char_start"]
        a, b = max(start, pos), min(end, pos + length)
        if a < b:
            result.append({"page_number": span["page_number"],
                           "char_start": span["char_start"] + a - pos,
                           "char_end": span["char_start"] + b - pos})
        pos += length + 1
    if pos - 1 != text_length:
        raise ValueError("chunk source spans do not match its text")
    return result


@lru_cache(maxsize=128)
def derived_representations(chunk_id, text, spans_json, include_sentences, model_name, model_revision):
    # Source content/settings/model revision are all cache keys. Nothing is written to the index.
    if model_name != MODEL_NAME:
        raise ValueError("unexpected search-view model")
    derived, mapping, edits = spacing_view(text)
    spans = [("narrative", 0, len(derived))]
    if include_sentences:
        spans += [("sentence", a, b) for a, b in sentence_spans(derived)]
    records = []
    for kind, a, b in spans:
        positions = [p for p in mapping[a:b] if p is not None]
        lo, hi = min(positions), max(positions) + 1
        records.append({"representation": kind, "text": text[lo:hi], "embedding_text": derived[a:b],
                        "derived": True, "text_view": "reviewed-spacing-v1", "sentence_id": None,
                        "derived_representation_id": stable_id(chunk_id, "reviewed-spacing-v1", kind, str(a), str(b)),
                        "chunk_char_start": lo, "chunk_char_end": hi,
                        "derived_char_start": a, "derived_char_end": b,
                        "page_spans": source_spans(json.loads(spans_json), len(text), lo, hi), "edits": edits})
    vectors = embed([r["embedding_text"] for r in records])
    return derived, tuple((record, vector) for record, vector in zip(records, vectors, strict=True))


def retrieve_spacing(conn, vector, version, collection_id, retrieval, limit):
    rows = conn.execute(
        "SELECT c.chunk_id,d.document_id,d.title,c.text,c.metadata,c.page_start,c.page_end, "
        "a.asset_id,a.original_filename,a.sha256,co.collection_id,co.source_system,co.catalog_url,d.source_url, "
        "(SELECT bool_and(p.extraction_status='ok') FROM pages p WHERE p.document_id=d.document_id "
        "AND p.page_number BETWEEN c.page_start AND c.page_end), a.metadata "
        "FROM chunks c JOIN documents d USING(document_id) JOIN collections co USING(collection_id) "
        "JOIN chunk_embeddings e USING(chunk_id) "
        "JOIN assets a ON a.document_id=d.document_id AND (a.asset_type='original_pdf' OR a.asset_type='derived_pdf') "
        "WHERE e.embedding_model=%s AND e.embedding_version=%s "
        "AND (%s::text IS NULL OR d.collection_id=%s) "
        "AND (position(%s in c.text)>0 OR position(%s in c.text)>0) ORDER BY c.chunk_id",
        (MODEL_NAME, version, collection_id, collection_id, SPACING_RULES[0][0], SPACING_RULES[1][0]),
    ).fetchall()
    existing = retrieve_original(conn, vector, version, collection_id, retrieval, limit,
                                 exclude=[r[0] for r in rows])
    candidates = list(existing)
    query = np.asarray(vector)
    for r in rows:
        derived, representations = derived_representations(r[0], r[3], json.dumps(r[4]["page_spans"], sort_keys=True),
                                                           retrieval == "narrative-sentences", MODEL_NAME, version)
        scored = [(float(np.dot(query, v) / (np.linalg.norm(query) * np.linalg.norm(v))), match)
                  for match, v in representations]
        score, match = max(scored, key=lambda x: x[0])  # Narrative wins exact within-chunk ties.
        candidates.append({"chunk_id": r[0], "document_id": r[1], "title": r[2], "passage": r[3],
                           "page_start": r[5], "page_end": r[6], "score": score, "extraction_ok": r[14],
                           "match": deepcopy(match), "derived_search_text": derived,
                           "source": {"system": r[11], "collection_id": r[10], "collection_url": r[12],
                                      "document_url": r[13], "original_filename": r[8], "sha256": r[9],
                                      "asset_url": asset_url(r[7], r[10])}})
        from .retrieval import pdf_provenance
        candidates[-1].update(pdf_provenance(r[15], r[5], r[6]))
    # Deduplicate after adding overlays, so multiple parent chunks cannot occupy result slots.
    candidates.sort(key=lambda x: (-x["score"], x["match"]["representation"], x["chunk_id"]))
    docs = {}
    for item in candidates:
        docs.setdefault(item["document_id"], item)
    return sorted(docs.values(), key=lambda x: (-x["score"], x["source"]["original_filename"], x["document_id"]))[:limit]
