"""Offline presentation prototype; never changes model inputs or ranked results."""
from copy import deepcopy

PROFILE = "adjacent-chunks-v1"
MAX_NEIGHBORS = 2
MAX_ADDED_CHARS = 4000


def attach_context(result, chunks, *, max_added_chars=MAX_ADDED_CHARS):
    by_id = {c["chunk_id"]: c for c in chunks}
    anchor = by_id[result["chunk_id"]]
    if anchor["document_id"] != result["document_id"] or anchor["text"] != result["passage"]:
        raise ValueError("primary result does not match its source chunk")
    neighbors, used = [], 0
    for index in (anchor["chunk_index"] - 1, anchor["chunk_index"] + 1):
        matches = [c for c in chunks if c["document_id"] == anchor["document_id"]
                   and c["chunking_version"] == anchor["chunking_version"] and c["chunk_index"] == index]
        if len(matches) > 1:
            raise ValueError("ambiguous neighboring chunk")
        if not matches:
            continue
        chunk = matches[0]
        if used + len(chunk["text"]) > max_added_chars:
            continue
        neighbors.append({"chunk_id": chunk["chunk_id"], "document_id": chunk["document_id"],
            "chunk_index": index, "chunking_version": chunk["chunking_version"],
            "passage": chunk["text"], "page_start": chunk["page_start"], "page_end": chunk["page_end"],
            "page_spans": deepcopy(chunk["metadata"]["page_spans"]), "source": deepcopy(result["source"]),
            "role": "neighboring_context", "ranked": False,
            "side": "previous" if index < anchor["chunk_index"] else "next"})
        used += len(chunk["text"])
    assert len(neighbors) <= MAX_NEIGHBORS
    return {**deepcopy(result), "context": {"profile": PROFILE, "passages": neighbors,
        "added_characters": used, "max_added_characters": max_added_chars, "max_neighbors": MAX_NEIGHBORS}}


def quote_covered(page_text, spans, quote):
    """Check literal evidence against exposed intervals, never joining source gaps."""
    intervals = sorted((s["char_start"], s["char_end"]) for s in spans)
    merged = []
    for start, end in intervals:
        if not 0 <= start < end <= len(page_text):
            raise ValueError("invalid source interval")
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return bool(quote) and any(quote in page_text[a:b] for a, b in merged)
