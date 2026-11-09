import importlib.util
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('score_review',Path(__file__).with_name('score_review.py'))
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_partial_credit_does_not_become_full_support():
    s=module.score([1,2,0,0,0],[1,2,0,0,0])
    assert s['full_support_precision_at_5']==.2
    assert s['partial_support_fraction_at_5']==.2
    assert s['full_support_mrr_at_5']==.5
    assert 0 < s['pooled_ndcg_at_5'] < 1


def test_zero_ideal_pool_is_undefined_not_perfect():
    s=module.score([0]*5,[0]*9)
    assert s['pooled_ndcg_at_5'] is None
    assert s['full_support_precision_at_5']==0
    assert s['full_support_hit_at_5'] is False


def test_common_union_ideal_can_include_other_arm_support():
    s=module.score([1,0,0,0,0],[2,1,0,0,0,0])
    assert 0 < s['pooled_ndcg_at_5'] < 1/3
    assert module.score([2,1,0,0,0],[2,1,0,0,0,0])['pooled_ndcg_at_5']==pytest.approx(1)
