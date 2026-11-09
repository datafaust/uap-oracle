import pytest
from fastapi.testclient import TestClient

from uap_oracle import embeddings, token_budget as budget
from uap_oracle.api import app
from uap_oracle.chunk import make_chunks
from uap_oracle.sentences import representations, sentence_spans
from uap_oracle.source import faa_narrative_span

pytestmark = pytest.mark.usefixtures("offline_tokenizers")


def test_exact_token_boundaries_include_special_tokens_and_query_reserve():
    # 381 passage tokens + 3 pair specials + 128 query tokens = 512.
    passage = "word " * 381
    assert budget.fits(passage)
    assert not budget.fits(passage + "word")
    query = "word " * 128
    assert budget.validate_query(query) == 128
    assert len(budget.rerank_tokenizer().encode(query, passage).ids) == 512
    with pytest.raises(budget.TokenOverflow, match="maximum is 128"):
        budget.validate_query(query + "word")
    assert budget.validate_embedding("word " * 510) == 512
    with pytest.raises(budget.TokenOverflow, match="not truncated"):
        budget.validate_embedding("word " * 511)


@pytest.mark.parametrize("text", ["word " * 1400, "x?" * 1400, "abc" * 1500, "\n " * 2200])
def test_long_spans_preserve_every_character_with_bounded_inputs(text):
    spans = list(budget.split_spans(text))
    assert "".join(text[a:b] for a, b in spans) == text
    assert all(0 < b - a <= 2000 and budget.fits(text[a:b]) for a, b in spans)
    assert spans == list(budget.split_spans(text))


def test_long_sentence_and_multipage_chunks_preserve_selected_source():
    narrative = "word " * 1400
    pages = [{"page_number": 1, "text": "Washington Operations Center\nDESCRIPTION\n" + narrative},
             {"page_number": 2, "text": "continued " * 200}]
    chunks = make_chunks(pages, select_span=faa_narrative_span)
    selected = {page["page_number"]: [] for page in pages}
    for index, chunk in enumerate(chunks):
        assert budget.fits(chunk["text"])
        spans = chunk["metadata"]["page_spans"]
        assert chunk["text"] == "\n".join(pages[s["page_number"] - 1]["text"][s["char_start"]:s["char_end"]] for s in spans)
        for span in spans:
            selected[span["page_number"]].append((span["char_start"], span["char_end"]))
        for sentence in representations({**chunk, "chunk_id": str(index)}):
            assert budget.fits(sentence["text"])
            assert chunk["text"][sentence["chunk_char_start"]:sentence["chunk_char_end"]] == sentence["text"]
    for page in pages:
        begin, end, _ = faa_narrative_span(page["text"])
        spans = selected[page["page_number"]]
        assert spans[0][0] == begin and spans[-1][1] == end
        assert all(left[1] == right[0] for left, right in zip(spans, spans[1:]))
    # Also split a legacy oversized parent when backfilling sentences.
    assert len(list(sentence_spans(narrative))) > 1
    assert all(budget.fits(narrative[a:b]) for a, b in sentence_spans(narrative))


def test_combining_short_pages_rechecks_total_pair_budget():
    pages = [{"page_number": i, "text": "word " * 200} for i in (1, 2)]
    chunks = make_chunks(pages)
    assert len(chunks) == 2
    assert all(budget.fits(c["text"]) for c in chunks)


def test_embedding_overflow_fails_before_inference(monkeypatch):
    def forbidden(*args):
        pytest.fail("overflow must fail before model inference")
    monkeypatch.setattr(embeddings, "model", forbidden)
    for function in (embeddings.embed, embeddings.embed_queries):
        with pytest.raises(budget.TokenOverflow):
            function(["word " * 511])


def test_derived_expansion_is_checked_before_chunk_selection(monkeypatch):
    import uap_oracle.text_views as views
    monkeypatch.setattr(views, "spacing_view", lambda text: (text + " word" * 382, [], []))
    assert not budget.fits("short")


def test_prepared_query_and_formulation_overflow_returns_422(monkeypatch):
    import uap_oracle.api as api
    client = TestClient(app)
    monkeypatch.setattr(api, "prepare_query", lambda q, g: {"embedding_text": "word " * 511})
    response = client.get("/api/search", params={"q": "short"})
    assert response.status_code == 422 and "Embedding input" in response.json()["detail"]
    monkeypatch.setattr(api, "formulations", lambda q, p: [q, "word " * 129])
    response = client.get("/api/search", params={"q": "short", "reranker": "minilm-v1"})
    assert response.status_code == 422 and "maximum is 128" in response.json()["detail"]


def test_untruncated_clone_preserves_runtime_configuration():
    tokenizer = budget.rerank_tokenizer()
    tokenizer.enable_truncation(10)
    try:
        clone = budget.untruncated(tokenizer)
        assert len(tokenizer.encode("word " * 20).ids) == 10
        assert len(clone.encode("word " * 20).ids) == 22
        assert tokenizer.truncation["max_length"] == 10
    finally:
        tokenizer.no_truncation()
