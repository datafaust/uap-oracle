"""Bounded, separately cited viewing context, added only after ranking."""
from collections import defaultdict
from copy import deepcopy
from typing import Literal

from .db import connect_library as connect, asset_url

ContextMode = Literal["off", "adjacent"]
DEFAULT_CONTEXT: ContextMode = "off"
PROFILE = "adjacent-chunks-v1"
MAX_NEIGHBORS = 2
MAX_ADDED_CHARS = 4000


class ContextSourceChanged(ValueError):
    """The ranked result no longer matches the current source snapshot."""


def attach_context(result: dict, chunks: list[dict], *, max_added_chars=MAX_ADDED_CHARS):
    anchor = next((c for c in chunks if c["chunk_id"] == result["chunk_id"]), None)
    if (anchor is None or anchor["document_id"] != result["document_id"]
            or anchor["text"] != result["passage"]
            or (anchor["page_start"], anchor["page_end"]) != (result["page_start"], result["page_end"])
            or any(result["source"].get(k) != v for k, v in anchor["source"].items())):
        raise ContextSourceChanged("Search source changed; repeat the query to load neighboring context")
    neighbors, used = [], 0
    for index in (anchor["chunk_index"] - 1, anchor["chunk_index"] + 1):
        matches = [c for c in chunks if c["document_id"] == anchor["document_id"]
                   and c["chunking_version"] == anchor["chunking_version"] and c["chunk_index"] == index]
        if len(matches) > 1:
            raise ContextSourceChanged("Neighboring source chunks are ambiguous; repeat the query")
        if not matches:
            continue
        chunk = matches[0]
        if used + len(chunk["text"]) > max_added_chars:
            continue
        neighbors.append({"chunk_id": chunk["chunk_id"], "document_id": chunk["document_id"],
            "chunk_index": index, "chunking_version": chunk["chunking_version"],
            "passage": chunk["text"], "page_start": chunk["page_start"], "page_end": chunk["page_end"],
            "page_spans": deepcopy(chunk["metadata"]["page_spans"]), "source": deepcopy(chunk["source"]),
            "extraction_ok": chunk["extraction_ok"], "role": "neighboring_context", "ranked": False,
            "side": "previous" if index < anchor["chunk_index"] else "next"})
        used += len(chunk["text"])
    return {**deepcopy(result), "context": {"profile": PROFILE, "passages": neighbors,
        "added_characters": used, "max_added_characters": max_added_chars, "max_neighbors": MAX_NEIGHBORS}}


def add_adjacent_context(results: list[dict], collection_id=None) -> list[dict]:
    if not results:
        return []
    with connect(collection_id) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        # At most three rows per ranked document: its primary and direct neighbors.
        rows = conn.execute(
            "SELECT c.chunk_id,c.document_id,c.chunk_index,c.text,c.page_start,c.page_end,c.chunking_version,c.metadata,"
            "d.original_filename,a.asset_id,a.sha256,co.collection_id,co.source_system,co.catalog_url,d.source_url,"
            "(SELECT bool_and(p.extraction_status='ok') FROM pages p WHERE p.document_id=c.document_id "
            "AND p.page_number BETWEEN c.page_start AND c.page_end) "
            "FROM chunks anchor JOIN chunks c ON c.document_id=anchor.document_id "
            "AND c.chunking_version=anchor.chunking_version "
            "AND c.chunk_index BETWEEN anchor.chunk_index-1 AND anchor.chunk_index+1 "
            "JOIN documents d ON d.document_id=c.document_id JOIN collections co USING(collection_id) "
            "JOIN assets a ON a.document_id=c.document_id AND (a.asset_type='original_pdf' OR a.asset_type='derived_pdf') "
            "WHERE anchor.chunk_id=ANY(%s) ORDER BY c.document_id,c.chunk_index",
            ([r["chunk_id"] for r in results],)).fetchall()
        by_doc = defaultdict(dict)
        for row in rows:
            chunk = dict(zip(("chunk_id", "document_id", "chunk_index", "text", "page_start", "page_end",
                              "chunking_version", "metadata"), row[:8]))
            chunk["source"] = {"system": row[12], "collection_id": row[11], "collection_url": row[13],
                               "document_url": row[14], "original_filename": row[8], "sha256": row[10],
                               "asset_url": asset_url(row[9], row[11])}
            chunk["extraction_ok"] = row[15]
            by_doc[chunk["document_id"]][chunk["chunk_id"]] = chunk
        return [attach_context(result, list(by_doc[result["document_id"]].values())) for result in results]
