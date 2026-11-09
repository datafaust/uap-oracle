from copy import deepcopy
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

import uap_oracle.rerank as module
from uap_oracle.api import app


def test_tokenizer_download_with_empty_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "MODEL_CACHE", tmp_path)
    downloaded = tmp_path / "downloaded"
    calls = []

    def download(model, **kwargs):
        calls.append((model, kwargs))
        return str(downloaded)

    monkeypatch.setattr(module, "snapshot_download", download)
    assert module.rerank_tokenizer_path() == downloaded / "tokenizer.json"
    assert calls == [(module.RERANK_MODEL, {
        "revision": module.RERANK_REVISION,
        "cache_dir": str(tmp_path / "rerank"), "allow_patterns": ["tokenizer.json"],
    })]
    cached = tmp_path / "rerank" / "models--Xenova--ms-marco-MiniLM-L-6-v2" / "snapshots" / module.RERANK_REVISION
    cached.mkdir(parents=True)
    (cached / "tokenizer.json").write_text("{}")
    assert module.rerank_tokenizer_path() == cached / "tokenizer.json"
    assert len(calls) == 1


def candidate(index):
    return {"document_id": f"doc-{index}", "chunk_id": f"chunk-{index}", "passage": f"Evidence {index}.",
            "page_start": 1, "page_end": 1, "score": .9 - .1 * index,
            "source": {"original_filename": f"{index}.pdf", "asset_url": f"/api/assets/{index}"},
            "match": {"representation": "sentence", "text": "Evidence"}}


def fake_model(monkeypatch, scores):
    tokenizer = Tokenizer(WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = Whitespace()
    calls = []
    def rerank(query, texts, **kwargs):
        calls.append((query, texts))
        return iter(scores)
    encoder = SimpleNamespace(model=SimpleNamespace(tokenizer=tokenizer), rerank=rerank)
    monkeypatch.setattr(module, "rerank_model", lambda: encoder)
    return calls


def test_rerank_preserves_citations_cosines_and_stable_ties(monkeypatch):
    calls = fake_model(monkeypatch, [-2., 3., 3.])
    candidates = [candidate(i) for i in range(3)]
    before = deepcopy(candidates)
    results, metadata = module.rerank_results("original question?", candidates, 2)
    assert calls == [("original question?", [c["passage"] for c in candidates])]
    assert [r["document_id"] for r in results] == ["doc-1", "doc-2"]
    assert [r["retrieval_rank"] for r in results] == [2, 3]
    assert results[0]["score"] == candidates[1]["score"]
    assert results[0]["source"] == candidates[1]["source"]
    assert results[0]["match"] == candidates[1]["match"]
    assert candidates == before
    assert metadata["candidate_count"] == 3 and len(metadata["candidates"]) == 3
    assert metadata["score_type"] == "raw_logit"
    assert metadata["revision"] == module.RERANK_REVISION


@pytest.mark.parametrize("scores", [[1], [1, float('nan')], [float('inf'), 2]])
def test_bad_reranker_outputs_fail_explicitly(monkeypatch, scores):
    fake_model(monkeypatch, scores)
    with pytest.raises(RuntimeError, match="missing or non-finite"):
        module.rerank_results("question", [candidate(0), candidate(1)], 2)


def test_truncation_rejected_and_empty_pool_supported(monkeypatch):
    calls = fake_model(monkeypatch, [])
    long = {**candidate(0), "passage": "word " * 513}
    with pytest.raises(ValueError, match="512 tokens"):
        module.rerank_results("question", [long], 1)
    assert calls == []
    results, metadata = module.rerank_results("question", [], 5)
    assert results == [] and metadata["candidate_count"] == 0
    assert calls == []


def test_off_does_not_load_model_and_api_validates_options(monkeypatch):
    monkeypatch.setattr(module, "rerank_model", lambda: pytest.fail("off must not load a model"))
    assert module.reranker_identity("off") == {"profile": "off"}
    with pytest.raises(ValueError, match="unknown reranker"):
        module.reranker_identity("unknown")
    client = TestClient(app)
    for params in [{"reranker": "unknown"}, {"candidate_limit": 0}, {"candidate_limit": 51},
                   {"reranker": "minilm-v1", "candidate_limit": 3, "limit": 5}]:
        assert client.get('/api/search', params={"q": "question", **params}).status_code == 422


def test_evaluator_records_candidate_metrics_timing_and_search_errors(tmp_path, monkeypatch, offline_tokenizers):
    import json
    import uap_oracle.evaluate as evaluation
    dataset = {"dataset_id": "fixture", "collection_id": "fixture", "questions": [
        {"number": i, "question": f"question {i}", "known_supporting_sources": [
            {"filename": "a.pdf", "page": 1}]} for i in (1, 2)]}
    path = tmp_path / 'questions.json'
    path.write_text(json.dumps(dataset))
    corpus = {"document_count": 1, "chunk_count": 1, "documents": [], "embeddings": [
        {"model": evaluation.MODEL_NAME, "version": "fixture", "dimension": evaluation.MODEL_DIM, "count": 1}]}
    monkeypatch.setattr(evaluation, 'validate_dataset', lambda _: None)
    monkeypatch.setattr(evaluation, 'corpus_snapshot', lambda _: corpus)
    monkeypatch.setattr(evaluation, 'model_version', lambda: 'fixture')
    monkeypatch.setattr(evaluation, 'reranker_identity', lambda profile: {"profile": profile})
    def fake_search(**kwargs):
        assert kwargs['reranker'] == 'minilm-v1' and kwargs['candidate_limit'] == 10
        if kwargs['q'] == 'question 2':
            raise RuntimeError('controlled scoring failure')
        item = {"source": {"original_filename": "a.pdf"}, "page_start": 1, "page_end": 1}
        return {"query_preparation": {}, "results": [item],
                "reranking": {"profile": "minilm-v1", "candidates": [item]}}
    monkeypatch.setattr(evaluation, 'search', fake_search)
    folder, errors = evaluation.evaluate(path, 5, tmp_path / 'runs', reranker='minilm-v1')
    run = json.loads((folder / 'results.json').read_text())
    assert errors == 1
    assert run['metrics']['known_source_hit_rate']['5'] == .5
    assert run['candidate_metrics']['known_source_hit_rate']['10'] == .5
    assert run['candidate_metrics']['search_errors'] == 1
    assert run['questions'][0]['candidate_known_source_ranks'][0]['rank'] == 1
    assert 'controlled scoring failure' in run['questions'][1]['error']
    assert run['latency_ms']['median'] >= 0
    assert run['corpus_unchanged']
