"""Hybrid mode contracts; synthetic data, no live database or model downloads."""
from copy import deepcopy
from math import isclose, log
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from uap_oracle import api, hybrid


def item(doc, chunk=None, passage="radar"):
    return dict(document_id=doc, chunk_id=chunk or doc, passage=passage, title=None, score=.5,
        page_start=1, page_end=1, extraction_ok=True,
        source=dict(original_filename=f"{doc}.pdf", sha256="pdf-hash", asset_url=f"/api/assets/{doc}", document_url=None),
        match=dict(representation="narrative", text=passage))


def test_bm25_matches_frozen_formula_and_literal_query_terms():
    index = hybrid.LexicalIndex([item("a", passage="UAS uas"), item("b", passage="drone radar")])
    assert hybrid.tokens("F-22s ATC/TCAS UFOs") == ["f", "22s", "atc", "tcas", "ufos"]
    assert index.retrieve("uas uas") == index.retrieve("UAS")
    assert isclose(index.retrieve("uas")[0]["score"], log(2) * 2 * 2.2 / 3.2)
    assert index.retrieve("drones") == []
    assert hybrid.LexicalIndex([]).retrieve("radar") == []
    assert hybrid.LexicalIndex([item("a", passage="...")]).retrieve("radar") == []


def test_chunk_and_document_ties_parent_selection_and_budget():
    index = hybrid.LexicalIndex([item("d", "z"), item("d", "a"), item("e")])
    assert next(x for x in index.retrieve("radar") if x["document_id"] == "d")["chunk_id"] == "a"
    vector = [item(f"v{i:02}") for i in range(50)]
    lexical = [item(f"l{i:02}") for i in range(50)]
    selected, count = hybrid.fuse_candidates(vector, lexical)
    assert count == 100 and len(selected) == 10
    assert [r["document_id"] for r in selected[:2]] == ["l00", "v00"]
    selected, _ = hybrid.fuse_candidates([item("d", "vector")], [item("d", "lexical"), item("e")])
    assert selected[0]["chunk_id"] == "vector"
    assert selected[0]["candidate_fusion"]["lexical_chunk_id"] == "lexical"
    assert selected[1]["candidate_fusion"]["parent_branch"] == "lexical"


def test_index_does_not_mutate_sources_or_fuse_inputs():
    items = [item("d", passage="It is notmovingbutisfollowinghisflight.")]
    before = deepcopy(items)
    index = hybrid.LexicalIndex(items)
    assert index.retrieve("following")
    hybrid.fuse_candidates(index.retrieve("following"), [])
    assert items == before


def test_loader_filters_before_statistics_and_preserves_source_view():
    raw = "A).PICobserved lights."
    row = ("c", "d", "title", raw, 2, 2, {"page_spans": [{"page_number":2,"char_start":7,"char_end":7+len(raw)}]},
           "asset", "source.pdf", "pdf-hash", "collection", "TEST", "collection-url", None, False, {})
    class Connection:
        def __init__(self): self.rows = [row]; self.calls = []
        def execute(self, sql, params):
            self.calls.append((sql, params)); return SimpleNamespace(fetchall=lambda: self.rows)
    conn = Connection()
    first = hybrid.load_lexical_index(conn, "collection")
    assert conn.calls[0][1] == ("collection", "collection")
    assert "d.collection_id=%s" in conn.calls[0][0]
    r = first.retrieve("observed")[0]
    assert r["passage"] == raw and r["derived_search_text"] == "A). PIC observed lights."
    assert r["match"]["page_spans"] == row[6]["page_spans"]
    assert r["source"]["document_url"] is None and not r["extraction_ok"]
    conn.rows = []
    assert hybrid.load_lexical_index(conn, "other").retrieve("observed") == []
    assert first.retrieve("observed")  # Independent snapshots, not a shared mutable cache.


@pytest.fixture
def search_fixture(monkeypatch, offline_tokenizers):
    import uap_oracle.rerank as rerank
    import uap_oracle.token_budget as budget
    events = []; calls = []; lexical_loads = []
    class Connection:
        def __init__(self, collection_id=None): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, sql, params=None):
            events.append(sql); return SimpleNamespace(fetchall=lambda: [])
    monkeypatch.setattr(api, "connect", Connection)
    monkeypatch.setattr(api, "register_vector", lambda conn: None)
    monkeypatch.setattr(api, "model_version", lambda: "test")
    monkeypatch.setattr(api, "embed_queries", lambda texts: [[i] for i in range(len(texts))])
    rows = [item(str(i), passage=f"Raw evidence {i}.") for i in range(20)]
    rows[0]["derived_search_text"] = "Raw spaced evidence 0."
    def retrieve(conn, vector, version, collection_id, retrieval, limit):
        calls.append(dict(limit=limit, collection=collection_id, retrieval=retrieval))
        offset = 10 * vector[0]
        return deepcopy(rows[offset:offset+10])[:limit]
    monkeypatch.setattr(api, "retrieve_original", retrieve)
    monkeypatch.setattr(api, "retrieve_spacing", retrieve)
    def load(conn, collection):
        lexical_loads.append((conn, collection)); return hybrid.LexicalIndex([])
    monkeypatch.setattr(api, "load_lexical_index", load)
    pairs = []
    def encode(query, texts, **kwargs):
        pairs.append((query, list(texts))); return [float(-i) for i in range(len(texts))]
    encoder = SimpleNamespace(model=SimpleNamespace(tokenizer=budget.rerank_tokenizer()), rerank=encode)
    monkeypatch.setattr(rerank, "rerank_model", lambda: encoder)
    return SimpleNamespace(client=TestClient(api.app), calls=calls, loads=lexical_loads, rows=rows, pairs=pairs, events=events)


def test_standard_default_has_no_lexical_work_or_new_response_fields(search_fixture):
    s = search_fixture
    base = s.client.get("/api/search", params={"q":"question"}).json()
    explicit = s.client.get("/api/search", params={"q":"question", "search_mode":"standard"}).json()
    assert base == explicit
    assert not s.loads and not s.pairs
    assert "search_mode" not in base and "candidate_generation" not in base
    assert all(c["retrieval"] == "narrative" and c["limit"] == 5 for c in s.calls)


def test_hybrid_preset_budget_preparation_and_citation_metadata(search_fixture):
    s = search_fixture
    response = s.client.get("/api/search", params={"q":"question", "collection_id":"nara-493468575", "search_mode":"hybrid-v1",
        "candidate_limit":30, "text_view":"original", "reranker":"off"})
    assert response.status_code == 200, response.text
    r = response.json()
    assert s.calls == [dict(limit=50, collection="nara-493468575", retrieval="narrative-sentences")]
    assert len(s.loads) == 1 and s.loads[0][1] == "nara-493468575"
    assert s.pairs == [("question", [x.get("derived_search_text", x["passage"]) for x in s.rows[:10]])]
    assert r["results"][0]["passage"] == s.rows[0]["passage"]
    assert r["results"][0]["source"] == s.rows[0]["source"]
    assert r["reranking"]["candidate_count"] == r["reranking"]["candidate_limit"] == 10
    assert len(r["results"]) == 5
    assert r["candidate_generation"]["retrievals"][0]["selected_document_count"] == 10
    assert "candidate_fusion" in r["reranking"]["candidates"][0]
    assert "READ ONLY" in s.events[0]


def test_multiple_formulations_union_and_context_remain_after_ranking(search_fixture, monkeypatch):
    s = search_fixture
    seen = []
    def context(results, collection_id=None):
        assert len(s.pairs) == 2
        seen.append(results); return [{**r,"context":{"passages":[]}} for r in results]
    monkeypatch.setattr(api, "add_adjacent_context", context)
    q = "aircraft following lights"
    response = s.client.get("/api/search", params={"q":q,"search_mode":"hybrid-v1","context":"adjacent"})
    assert response.status_code == 200, response.text
    r = response.json()
    assert len(s.loads) == 1 and len(s.calls) == 2
    assert [q for q,_ in s.pairs] == [q, "flights following lights"]
    assert all(len(texts) == 20 for _,texts in s.pairs)
    assert r["query_policy"]["candidate_count"] == 20
    assert len(r["query_policy"]["retrievals"][0]["candidates"]) == 10
    assert "candidate_fusion" in r["query_policy"]["retrievals"][0]["candidates"][0]
    assert len(seen) == 1 and all("context" in x for x in r["results"])


def test_invalid_mode_and_hybrid_limit_fail_before_work(search_fixture):
    s = search_fixture
    for params in ({"search_mode":"unknown"}, {"search_mode":"hybrid-v1", "limit":11}):
        assert s.client.get("/api/search",params={"q":"question",**params}).status_code == 422
    assert not s.events and not s.calls and not s.loads and not s.pairs


def test_cli_forwards_search_mode(monkeypatch, capsys):
    import sys
    import uap_oracle.cli as cli
    import uap_oracle.evaluate as evaluate
    calls = []
    monkeypatch.setattr(evaluate,"evaluate",lambda *args,**kwargs: calls.append((args,kwargs)) or ("saved",0))
    monkeypatch.setattr(sys,"argv",["uap","evaluate","--search-mode","hybrid-v1"])
    cli.main()
    assert calls[0][1]["search_mode"] == "hybrid-v1"
    assert "saved" in capsys.readouterr().out


def test_evaluator_records_effective_preset_and_candidate_provenance(tmp_path, monkeypatch, offline_tokenizers):
    import json
    import uap_oracle.evaluate as evaluation
    path = tmp_path / "questions.json"
    path.write_text(json.dumps(dict(collection_id="test",questions=[dict(number=1,question="question",
        known_supporting_sources=[dict(filename="a.pdf",page=1)])])))
    corpus = dict(document_count=1,chunk_count=1,documents=[],embeddings=[dict(
        model=evaluation.MODEL_NAME,version="test",dimension=evaluation.MODEL_DIM,count=1)])
    monkeypatch.setattr(evaluation,"validate_dataset",lambda _:None)
    monkeypatch.setattr(evaluation,"corpus_snapshot",lambda _:corpus)
    monkeypatch.setattr(evaluation,"model_version",lambda:"test")
    monkeypatch.setattr(evaluation,"reranker_identity",lambda profile:dict(profile=profile))
    def search(**kwargs):
        assert kwargs["search_mode"] == "hybrid-v1"
        assert all(kwargs[k] == v for k,v in hybrid.HYBRID_OPTIONS.items())
        r = item("a")
        return dict(query_preparation={},results=[r],reranking=dict(profile="minilm-v1",candidates=[r]),
            candidate_generation={**hybrid.candidate_identity(),"retrievals":[]})
    monkeypatch.setattr(evaluation,"search",search)
    out,errors = evaluation.evaluate(path,5,tmp_path/"runs",search_mode="hybrid-v1")
    run = json.loads((out/"results.json").read_text())
    assert errors == 0 and run["search_mode"] == "hybrid-v1"
    assert run["reranking"]["candidate_limit"] == 10
    assert run["retrieval"]["mode"] == "narrative-sentences"
    assert run["text_view"]["profile"] == "reviewed-spacing-v1"
    assert run["query_policy"]["profile"] == "follow-flights-v1"
    assert run["candidate_generation"]["profile"] == "bm25-rrf-v1"
    assert run["questions"][0]["candidate_generation"]["profile"] == "bm25-rrf-v1"
    assert "hybrid.py" in run["implementation_sha256"]
    assert "Search mode: `hybrid-v1`" in (out/"summary.md").read_text()
