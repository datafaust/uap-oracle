from copy import deepcopy

import pytest

from neighbor_context import attach_context, quote_covered


def chunk(index, text="evidence", doc="doc", version="v1"):
    return {"chunk_id": f"{doc}:{version}:{index}", "document_id": doc, "chunk_index": index,
        "chunking_version": version, "text": text, "page_start": index + 1, "page_end": index + 1,
        "metadata": {"page_spans": [{"page_number": index + 1, "char_start": 0, "char_end": len(text)}]}}


def result(c):
    return {"chunk_id": c["chunk_id"], "document_id": c["document_id"], "passage": c["text"],
            "score": .7, "rerank_score": 2.1, "page_start": c["page_start"], "page_end": c["page_end"],
            "source": {"original_filename": "doc.pdf", "asset_url": "/api/assets/original"}}


def test_neighbors_preserve_primary_rank_scores_and_separate_page_provenance():
    chunks = [chunk(i) for i in range(5)]
    primary = result(chunks[2]); before = deepcopy(primary)
    expanded = attach_context(primary, chunks)
    assert primary == before
    assert {k: v for k, v in expanded.items() if k != "context"} == before
    assert [c["chunk_index"] for c in expanded["context"]["passages"]] == [1, 3]
    assert [c["page_start"] for c in expanded["context"]["passages"]] == [2, 4]
    assert all(not c["ranked"] and "score" not in c for c in expanded["context"]["passages"])


def test_same_document_and_version_only_and_no_jump_to_distant_chunks():
    anchor = chunk(0)
    expanded = attach_context(result(anchor), [anchor, chunk(1, doc="other"), chunk(1, version="old"), chunk(2)])
    assert expanded["context"]["passages"] == []


def test_budget_skips_whole_neighbor_without_clipping_or_jumping():
    chunks = [chunk(0, "long prior context"), chunk(1), chunk(2, "next"), chunk(3)]
    context = attach_context(result(chunks[1]), chunks, max_added_chars=4)["context"]
    assert [c["chunk_index"] for c in context["passages"]] == [2]
    assert context["passages"][0]["passage"] == "next"
    assert context["added_characters"] == 4
    assert attach_context(result(chunks[1]), chunks, max_added_chars=0)["context"]["passages"] == []


@pytest.mark.parametrize("index,expected", [(0, [1]), (1, [0, 2]), (2, [1])])
def test_start_middle_end_of_three_chunk_report(index, expected):
    chunks = [chunk(i) for i in range(3)]
    assert [c["chunk_index"] for c in attach_context(result(chunks[index]), chunks)["context"]["passages"]] == expected


def test_quote_crossing_contiguous_chunk_boundary_is_covered_but_gaps_are_not():
    text = "child aboard; later found safe"
    spans = [{"char_start": 0, "char_end": 12}, {"char_start": 12, "char_end": len(text)}]
    assert quote_covered(text, spans, "aboard; later found")
    assert not quote_covered(text, [{"char_start": 0, "char_end": 5}, {"char_start": 20, "char_end": len(text)}], "child safe")
    assert not quote_covered(text, spans, "UFO-shaped")
    with pytest.raises(ValueError, match="invalid source"):
        quote_covered(text, [{"char_start": -1, "char_end": 5}], "child")


def test_mismatched_primary_is_rejected():
    anchor = chunk(0)
    with pytest.raises(ValueError, match="primary result"):
        attach_context({**result(anchor), "document_id": "wrong"}, [anchor])
