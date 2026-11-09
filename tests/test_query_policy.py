import json

import pytest
from fastapi.testclient import TestClient

from uap_oracle.api import app
from uap_oracle.query_policy import formulations, fuse_reranked, union_candidates
from uap_oracle.text_views import spacing_view, source_spans, derived_representations

pytestmark = pytest.mark.usefixtures("offline_tokenizers")


def test_narrow_policy_preserves_original_and_excludes_tracking():
    q = 'Return aircraft NOT being followed.'
    assert formulations(q, 'follow-flights-v1') == [q, 'Return flights NOT being followed.']
    for q in ('aircraft tracking objects', 'aircraft followup', 'watercraft being followed', 'flights being followed'):
        assert formulations(q, 'follow-flights-v1') == [q]
    assert formulations('Aircraft following lights', 'off') == ['Aircraft following lights']


def test_union_and_fusion_keep_unique_documents_and_original_parent():
    def item(doc, chunk, score):
        return dict(document_id=doc, chunk_id=chunk, rerank_score=score, passage='raw')
    a, b, c = item('a', 'original', 3), item('b', 'b', 2), item('c', 'c', 1)
    pool = union_candidates([[a, b], [item('a', 'variant', 4), c]])
    assert [x['chunk_id'] for x in pool] == ['original', 'b', 'c']
    result = fuse_reranked([[a, b, c], [c, b, a]], 3)
    assert [x['document_id'] for x in result] == ['a', 'c', 'b']
    assert result[0]['rerank_ranks'] == [1, 3]
    assert 'fusion_score' not in a
    with pytest.raises(ValueError, match='identical unique'):
        fuse_reranked([[a, b], [a, a]], 2)


def test_spacing_mapping_and_multipage_offsets():
    raw = 'A).PICobserved notmovingbutisfollowinghisflight.'
    derived, mapping, edits = spacing_view(raw)
    assert derived == 'A). PIC observed not moving but is following his flight.'
    assert ''.join(c for c, p in zip(derived, mapping) if p is not None) == raw
    assert len(edits) == 2
    assert 'aircraft' not in derived
    assert spacing_view('A flight follows an aircraft.')[0] == 'A flight follows an aircraft.'
    assert source_spans([dict(page_number=1, char_start=10, char_end=13),
                         dict(page_number=2, char_start=20, char_end=23)], 7, 2, 6) == [
        dict(page_number=1, char_start=12, char_end=13),
        dict(page_number=2, char_start=20, char_end=22)]


def test_derived_vectors_keep_raw_evidence_and_cache_source_version(monkeypatch):
    import uap_oracle.text_views as views
    calls = []
    monkeypatch.setattr(views, 'embed', lambda texts: calls.append(texts) or [[1., 0.] for _ in texts])
    derived_representations.cache_clear()
    text = 'It is notmovingbutisfollowinghisflight.'
    spans = json.dumps([dict(page_number=1, char_start=50, char_end=50 + len(text))])
    args = ('chunk', text, spans, True, views.MODEL_NAME, 'revision')
    derived, records = derived_representations(*args)
    assert records[0][0]['text'] == text
    assert records[0][0]['embedding_text'] == derived
    assert records[0][0]['page_spans'][0]['char_start'] == 50
    derived_representations(*args)
    assert len(calls) == 1
    derived_representations(*args[:-1], 'new-revision')
    assert len(calls) == 2
    derived_representations.cache_clear()


def test_policy_requires_reranker_and_valid_profiles():
    client = TestClient(app)
    assert client.get('/api/search', params={'q': 'aircraft followed', 'query_policy': 'follow-flights-v1'}).status_code == 422
    for key in ('query_policy', 'text_view'):
        assert client.get('/api/search', params={'q': 'test', key: 'unknown'}).status_code == 422
