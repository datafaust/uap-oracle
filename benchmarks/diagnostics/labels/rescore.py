"""Offline label-only rescore: preserve all saved predictions and runtime metadata."""
import argparse
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from uap_oracle.evaluate import label_ranks, metrics, summary


def sha(data):
    return hashlib.sha256(data).hexdigest()


LABEL_FIELDS = {"known_supporting_sources", "known_source_ranks", "first_known_rank",
                "candidate_known_source_ranks"}


def candidate_records(questions):
    records = []
    for q in questions:
        ranks = q.get("candidate_known_source_ranks", [])
        records.append({"status": q["status"], "known_source_ranks": ranks,
                        "first_known_rank": min((s["rank"] for s in ranks if s["rank"]), default=None)})
    return records


def pool_metrics(questions, interpretation):
    records = candidate_records(questions)
    return {"question_count": len(records), "search_errors": sum(r["status"] == "error" for r in records),
            "known_source_hit_rate": sum(r["first_known_rank"] is not None for r in records) / len(records),
            "mean_known_source_coverage": sum(sum(s["rank"] is not None for s in r["known_source_ranks"]) /
                                               len(r["known_source_ranks"]) for r in records) / len(records),
            "rank_interpretation": interpretation}


def prediction_fingerprint(run):
    rows = [{k: v for k, v in q.items() if k not in LABEL_FIELDS} for q in run["questions"]]
    return sha(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    raw, labels_raw = args.results.read_bytes(), args.questions.read_bytes()
    original, dataset = json.loads(raw), json.loads(labels_raw)
    assert dataset["collection_id"] == original["collection_id"]
    assert sha(json.dumps(original["dataset"], sort_keys=True).encode()) == sha(json.dumps(
        json.loads(Path("benchmarks/faa_questions_v3.json").read_text()), sort_keys=True).encode()), "unexpected parent dataset"
    assert metrics(original["questions"], original["limit"]) == original["metrics"]
    assert pool_metrics(original["questions"], original["candidate_pool_metrics"]["rank_interpretation"]) == original["candidate_pool_metrics"]
    by_number = {q["number"]: q for q in dataset["questions"]}
    assert len(by_number) == len(dataset["questions"])
    assert set(by_number) == {q["number"] for q in original["questions"]}
    run = copy.deepcopy(original)
    changes = []
    for q in run["questions"]:
        revised = by_number[q["number"]]
        old_labels = copy.deepcopy(q["known_supporting_sources"])
        assert {k: v for k, v in revised.items() if k != "known_supporting_sources"} == {
            k: v for k, v in next(item for item in original["dataset"]["questions"] if item["number"] == q["number"]).items()
            if k != "known_supporting_sources"}, "question content changed"
        assert revised["known_supporting_sources"][:len(old_labels)] == old_labels, "prior labels changed"
        added = revised["known_supporting_sources"][len(old_labels):]
        for source in added:
            matching = [r for r in q["results"] if r["source"]["original_filename"] == source["filename"]
                        and r["page_start"] <= source["page"] <= r["page_end"]]
            assert any(r["source"]["sha256"] == source["sha256"] and
                       all(quote in r["passage"] for quote in source["evidence"]) for r in matching), "new label not supported by saved evidence"
        before = q["first_known_rank"]
        q["known_supporting_sources"] = copy.deepcopy(revised["known_supporting_sources"])
        q["known_source_ranks"] = label_ranks(q["known_supporting_sources"], q["results"])
        q["first_known_rank"] = min((s["rank"] for s in q["known_source_ranks"] if s["rank"]), default=None)
        q["candidate_known_source_ranks"] = label_ranks(q["known_supporting_sources"], q["reranking"]["candidates"])
        if added:
            changes.append({"number": q["number"], "old_first_known_rank": before,
                            "new_first_known_rank": q["first_known_rank"], "added_sources": added})
    assert len(changes) == 10 and {q["number"] for q in changes} == set(dataset["label_review"]["accepted_question_numbers"])
    run["dataset"], run["dataset_sha256"] = dataset, sha(labels_raw)
    run["metrics"] = metrics(run["questions"], run["limit"])
    run["candidate_pool_metrics"] = pool_metrics(run["questions"], original["candidate_pool_metrics"]["rank_interpretation"])
    if "candidate_metrics" in run:
        run["candidate_metrics"] = metrics(candidate_records(run["questions"]), run["reranking"]["candidate_limit"])
    groups = {}
    for group in dataset["evaluation_groups"] + [{"group_id": "all_50", "question_numbers": sorted(by_number)}]:
        numbers = set(group["question_numbers"])
        old = [q for q in original["questions"] if q["number"] in numbers]
        new = [q for q in run["questions"] if q["number"] in numbers]
        assert len(new) == len(numbers)
        groups[group["group_id"]] = {"original_metrics": metrics(old, run["limit"]),
            "revised_metrics": metrics(new, run["limit"]),
            "original_candidate_pool_metrics": pool_metrics(old, original["candidate_pool_metrics"]["rank_interpretation"]),
            "revised_candidate_pool_metrics": pool_metrics(new, original["candidate_pool_metrics"]["rank_interpretation"])}
    assert prediction_fingerprint(original) == prediction_fingerprint(run)
    changed_top_keys = {"dataset", "dataset_sha256", "metrics", "candidate_metrics", "candidate_pool_metrics", "questions"}
    assert {k: v for k, v in original.items() if k not in changed_top_keys} == {
        k: v for k, v in run.items() if k not in changed_top_keys}
    now = datetime.now(timezone.utc)
    run["label_rescore"] = {"rescored_at": now.isoformat(), "operation": "offline_label_only_rescore",
        "source_results": str(args.results), "source_results_sha256": sha(raw),
        "revised_labels": str(args.questions), "revised_labels_sha256": sha(labels_raw),
        "script_sha256": sha(Path(__file__).read_bytes()), "predictions_sha256": prediction_fingerprint(run),
        "predictions_and_runtime_metadata_unchanged": True, "original_metrics": original["metrics"],
        "original_candidate_pool_metrics": original["candidate_pool_metrics"],
        "note": "started_at/finished_at/latency/implementation hashes describe original inference; dataset evaluation_status describes label creation time. No new search, model call or database access."}
    folder = args.output_dir / now.strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "results.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n")
    (folder / "comparison.json").write_text(json.dumps({"groups": groups, "changes": changes,
        "remaining_misses": [q["number"] for q in run["questions"] if q["first_known_rank"] is None],
        "remaining_without_labeled_candidate": [q["number"] for q in run["questions"] if q["first_known_rank"] is None and
            not any(s["rank"] is not None for s in q["candidate_known_source_ranks"])],
        "remaining_with_labeled_candidate": [q["number"] for q in run["questions"] if q["first_known_rank"] is None and
            any(s["rank"] is not None for s in q["candidate_known_source_ranks"])],
        "provenance": run["label_rescore"]}, indent=2) + "\n")
    (folder / "summary.md").write_text("# Label-only rescore of saved rankings\n\nNo new inference. Timing, corpus, settings and predictions below belong to the original pre-token-upgrade run.\n\n" + summary(run))
    assert args.results.read_bytes() == raw and args.questions.read_bytes() == labels_raw
    print(json.dumps({"output": str(folder), "groups": groups, "remaining_misses":
                     [q["number"] for q in run["questions"] if q["first_known_rank"] is None]}, indent=2))


if __name__ == "__main__":
    main()
