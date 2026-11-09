import importlib.util
from pathlib import Path
import math

spec = importlib.util.spec_from_file_location('hybrid_candidates', Path(__file__).with_name('candidates.py'))
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
CFG = dict(k=60, weights=[1, 1], cutoff=10)


def item(doc, chunk=None, text='radar'):
    return dict(document_id=doc, chunk_id=chunk or doc, passage=text, score=.5, source=dict(original_filename=doc))


def test_bm25_literal_abbreviations_and_no_stemming():
    lex = c.Lexical([item('a', text='UAS uas'), item('b', text='drone radar')], dict(k1=1.2,b=.75,depth=50))
    assert c.tokens('F-22s, ATC/TCAS UFOs') == ['f','22s','atc','tcas','ufos']
    assert [r['document_id'] for r in lex.retrieve('UAS UAS')] == ['a']
    assert lex.retrieve('UAS UAS') == lex.retrieve('uas')
    assert lex.retrieve('drones') == []
    expected = math.log(2) * 2 * 2.2 / (2 + 1.2)
    assert math.isclose(lex.retrieve('uas')[0]['score'], expected)


def test_document_dedup_chunk_ties_and_parent_preference():
    lex = c.Lexical([item('d','z'),item('d','a'),item('e')], dict(k1=1.2,b=.75,depth=50))
    assert next(x for x in lex.retrieve('radar') if x['document_id']=='d')['chunk_id']=='a'
    top, all_rows = c.fuse([item('d','vector')],[item('d','lexical'),item('e')],CFG)
    assert top[0]['chunk_id']=='vector'
    assert top[0]['candidate_fusion']['lexical_chunk_id']=='lexical'
    assert top[1]['candidate_fusion']['parent_branch']=='lexical'


def test_fusion_budget_tie_break_and_missing_contribution():
    vector=[item(f'v{i:02}') for i in range(50)]
    lexical=[item(f'l{i:02}') for i in range(50)]
    top, all_rows=c.fuse(vector,lexical,CFG)
    assert len(top)==10 and len(all_rows)==100
    assert [x['document_id'] for x in top[:2]]==['l00','v00']
    assert top[0]['candidate_fusion']['score']==1/61
    assert len({x['document_id'] for x in top})==10


def test_exact_pair_reuse_rejects_neighbor_content_question_and_provenance():
    spec=importlib.util.spec_from_file_location('hybrid_handoff',Path(__file__).with_name('handoff.py'))
    h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    card=dict(question_number=1,question='unchanged?',chunk_id='c',document_id='d',passage='exact',
        page_start=1,page_end=1,page_spans=[dict(page_number=1,char_start=0,char_end=5)],source=dict(sha256='pdfhash'))
    from copy import deepcopy
    for field,value in [('question','rewritten?'),('chunk_id','neighbor'),('passage','similar'),('source',dict(sha256='other'))]:
        changed=deepcopy(card);changed[field]=value
        assert h.pair_key(card)!=h.pair_key(changed)


def test_api_callback_is_restored_on_error(monkeypatch):
    original=c.api.retrieve_spacing
    def failure(**kwargs):
        assert c.api.retrieve_spacing is not original
        raise RuntimeError('retained failure')
    monkeypatch.setattr(c.api,'search',failure)
    import pytest
    with pytest.raises(RuntimeError,match='retained failure'):
        c.search('question','experimental',None,dict(reference=dict(query_policy='off'),shared={}))
    assert c.api.retrieve_spacing is original
