import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('bluebook_ranking_run', Path(__file__).with_name('run.py'))
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


def test_metrics_include_misses_in_denominator():
    result = benchmark.metrics([1, 3, None, 5])
    assert result['hit_at_1'] == .25
    assert result['hit_at_5'] == .75
    assert result['mrr_at_5'] == pytest.approx((1 + 1/3 + 1/5) / 4)
    assert benchmark.metrics([None])['mrr_at_5'] == 0


def test_page_vs_case_rank_and_multiple_acceptable_pages():
    results = [{'rank': 1, 'case_naid': 'A', 'object_id': 'wrong'},
               {'rank': 2, 'case_naid': 'B', 'object_id': 'other'},
               {'rank': 3, 'case_naid': 'A', 'object_id': 'duplicate'}]
    expected = [{'case_naid': 'A', 'object_id': 'target'},
                {'case_naid': 'A', 'object_id': 'duplicate'}]
    assert benchmark.first_rank(results, expected) == 3
    assert benchmark.first_rank(results, expected, case_only=True) == 1
    assert benchmark.first_rank(results[:2], expected) is None
    assert benchmark.first_rank(results[:2], expected, case_only=True) == 1


def test_case_rank_retains_page_slots():
    results = [{'rank': n, 'case_naid': 'A' if n < 5 else 'B', 'object_id': str(n)}
               for n in range(1, 6)]
    assert benchmark.first_rank(results, [{'case_naid': 'B', 'object_id': '5'}], case_only=True) == 5
