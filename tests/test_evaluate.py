from uap_oracle.evaluate import label_ranks, metrics


def result(filename, start, end):
    return {"source": {"original_filename": filename}, "page_start": start, "page_end": end}


def test_source_matching_uses_page_range_and_deduplicates_labels():
    labels = [{"filename": "one.pdf", "page": 2}, {"filename": "one.pdf", "page": 2},
              {"filename": "two.pdf", "page": 1}]
    results = [result("one.pdf", 1, 1), result("other.pdf", 2, 2),
               result("one.pdf", 1, 3), result("one.pdf", 2, 2)]
    assert label_ranks(labels, results) == [
        {"filename": "one.pdf", "page": 2, "rank": 3},
        {"filename": "two.pdf", "page": 1, "rank": None},
    ]


def test_metrics_distinguish_partial_coverage_misses_and_errors():
    records = [
        {"status": "ok", "first_known_rank": 1, "known_source_ranks": [{"rank": 1}, {"rank": None}]},
        {"status": "ok", "first_known_rank": 5, "known_source_ranks": [{"rank": 5}]},
        {"status": "ok", "first_known_rank": None, "known_source_ranks": [{"rank": None}]},
        {"status": "error", "first_known_rank": None, "known_source_ranks": [{"rank": None}]},
    ]
    measured = metrics(records, 5)
    assert measured["known_source_hit_rate"] == {"1": 0.25, "3": 0.25, "5": 0.5}
    assert measured["mean_reciprocal_rank"] == 0.3
    assert measured["mean_known_source_coverage"] == 0.375
    assert measured["search_errors"] == 1
    assert measured["question_count"] == 4
