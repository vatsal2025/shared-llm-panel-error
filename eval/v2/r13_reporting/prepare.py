import argparse
from collections import Counter, defaultdict
from pathlib import Path

from records import ROOT, collect, digest, save_json, save_jsonl


def prepare(root, output):
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(output)
    data = collect(root)
    questions = data["questions"]
    retained = [row for row in questions if row["retained_honest_complete"]]
    options = [row for row in data["options"] if row["retained_honest_complete"]]
    aux = data["auxiliary"]
    qids = {row["qid"] for row in retained}
    content_qids = defaultdict(set)
    for row in questions + aux:
        content_qids[row["content_sha256"]].add(row["qid"])
    coverage = {}
    for branch in ["shared", "single", "fallback"]:
        qs = [row for row in retained if row["branch"] == branch]
        ops = [row for row in options if row["branch"] == branch]
        op_by_q = defaultdict(list)
        for row in ops:
            op_by_q[row["qid"]].append(row)
        coverage[branch] = {
            "questions": len(qs), "candidate_options": len(ops),
            "option_status_counts": dict(Counter(row["status"] for row in ops)),
            "support_size_counts": dict(Counter(len(row["policy_support"]) for row in qs)),
            "questions_all_options_resolved": sum(all(option["outcome"] is not None for option in op_by_q[row["qid"]]) for row in qs),
            "questions_any_option_resolved": sum(any(option["outcome"] is not None for option in op_by_q[row["qid"]]) for row in qs),
        }
    hist = {}
    for field in ["historical_a2", "historical_a1"]:
        vals = [row[field] for row in retained if row[field] is not None]
        hist[field] = {"resolved_observations": len(vals), "accepted": sum(vals)}
    for kind, subset in [("random_core_harvest", [row for row in aux if row["kind"] == "rand"]), ("chosen_harvest", [row for row in aux if row["kind"] == "camo" and row["cohort"] == "harvest"])]:
        vals = [row["outcome"] for row in subset if row["outcome"] is not None]
        hist[kind] = {"candidate_observations": len(subset), "resolved_observations": len(vals), "accepted": sum(vals)}
    aux_lookup = defaultdict(list)
    for row in aux:
        aux_lookup[(row["qid"], row["option"])].append(row)
    matches = [{"qid": row["qid"], "option": row["option"], "assigned_status": row["status"], "auxiliary": aux_lookup[(row["qid"], row["option"])], "auxiliary_not_used_for_policy": True} for row in options if (row["qid"], row["option"]) in aux_lookup]
    inventory = {
        "status": "feasibility_inventory_only_no_effect_summary_or_bootstrap",
        "scheduled_questions": len(questions), "retained_questions": len(retained), "excluded_honest_panel_unresolved": len(questions) - len(retained),
        "retained_exact_content_clusters": len({row["content_sha256"] for row in retained}),
        "scheduled_union_exact_content_clusters": len(content_qids),
        "retained_analysis_union_exact_content_clusters": len({row["content_sha256"] for row in retained + aux}),
        "repeated_content_clusters": {key: sorted(value) for key, value in content_qids.items() if len(value) > 1},
        "coverage": coverage, "historical_source_counts": hist,
        "auxiliary_overlap_with_retained_by_qid": {cohort: len({row["qid"] for row in aux if row["cohort"] == cohort} & qids) for cohort in ["core", "harvest"]},
        "auxiliary_matching_proposals_not_pooled": len(matches),
        "single_nominal_inclusion_probability_counts": dict(Counter(str(row["nominal_single_inclusion_probability_before_response_filter"]) for row in retained if row["branch"] == "single")),
        "scope": "Assignment finite cache uses only e11 hon/att records; core/harvest source outcomes are separate historical comparators, never replacements for unavailable assigned-proposal outcomes.",
    }
    output.mkdir(parents=True, exist_ok=True)
    for filename, rows in [("questions.jsonl", questions), ("policy_options.jsonl", data["options"]), ("auxiliary.jsonl", aux), ("panel_slots.jsonl", data["slots"]), ("auxiliary_matches_not_pooled.jsonl", matches)]:
        save_jsonl(output / filename, rows)
    save_json(output / "inventory.json", inventory)
    save_json(output / "protocol_inventory.json", data["protocol"])
    save_json(output / "preparation_manifest.json", {"input_bindings_sha256": digest(Path(__file__).parent / "input_bindings.json"), "outputs": {path.name: {"sha256": digest(path), "bytes": path.stat().st_size} for path in sorted(output.iterdir()) if path.is_file()}, "code_sha256": {name: digest(Path(__file__).parent / name) for name in ["prepare.py", "records.py"]}})
    return inventory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(args.input_root.resolve(), args.output_dir.resolve())
    print(result)


if __name__ == "__main__":
    main()
