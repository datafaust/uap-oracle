import importlib.util
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('score_completed',Path(__file__).with_name('score_completed.py'))
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)


def card():
    return dict(question_number=1,question='Frozen question?',chunk_id='c',document_id='d',passage='Exact passage',
        page_start=1,page_end=1,page_spans=[dict(page_number=1,char_start=0,char_end=13)],source=dict(sha256='pdf'))


def test_identity_separates_other_questions_and_provenance():
    c=card()
    for field,value in [('question','Another question?'),('source',dict(sha256='other')),('page_spans',[]),('passage','Neighbor')]:
        assert s.pair_key(c)!=s.pair_key({**c,field:value})


def test_common_pool_deduplicates_exact_pairs_and_rejects_conflicting_grades():
    c=card()
    assert len(s.common_pool([{'a':c},{'b':c}],[{'a':{'grade':2}},{'b':{'grade':2}}]))==1
    with pytest.raises(AssertionError,match='Conflicting'):
        s.common_pool([{'a':c},{'b':c}],[{'a':{'grade':2}},{'b':{'grade':0}}])


def test_unjudged_cannot_be_scored():
    c={**card(),'review_id':'a','relevance_criteria':'criterion'}
    j=dict(review_id='a',chunk_id='c',question_number=1,passage_sha256=s.hashlib.sha256(c['passage'].encode()).hexdigest(),grade=None,judgment='ambiguous/unjudged')
    with pytest.raises(AssertionError,match='Unjudged'):
        s.validated_review({'passages':[c]},{'judgments':[j],'judgment_scale':{'ambiguous/unjudged':None}},
            {1:dict(question=c['question'],relevance_criteria='criterion')})


def test_partial_and_zero_ideal_keep_full_support_distinct():
    result=s.score([1,0,0,0,0],[2,1,0,0,0])
    assert result['full_support_precision_at_5']==0 and not result['full_support_hit_at_5']
    assert 0<result['pooled_ndcg_at_5']<1
    assert s.score([0]*5,[0]*7)['pooled_ndcg_at_5'] is None
