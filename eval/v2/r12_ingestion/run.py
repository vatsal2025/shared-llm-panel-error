import argparse
import json
from pathlib import Path

from engine import Queue, canonical, sha
from prepare import HERE, code_bindings, file_binding, load_prepared, prepare, write_json
from reporting import aggregate, compact_table, generate_macros, readable_report, summarize
from sampling import ATTACK_COUNTS, SCENARIOS, SEEDS, allocation, arrivals, plan_seed


def study(root, prepared, output):
    (catalog, cohorts, edges, coverage), preparation = load_prepared(root, prepared)
    output.mkdir(parents=True, exist_ok=False)
    execution = {"status": "single fixed-seed study; successful output immutable", "code": code_bindings(), "preparation_manifest": file_binding(prepared / "preparation_manifest.json"), "input_binding": preparation["input_binding"], "design": {"seeds": list(SEEDS), "attack_counts": list(ATTACK_COUNTS), "scenarios": list(SCENARIOS)}, "determinism": "No current timestamps, absolute paths, retries or resampling; JSON outputs deterministic for bound inputs/code"}
    write_json(output / "execution_binding.json", execution)
    runs = []
    queues = {}
    try:
        for scenario in SCENARIOS:
            queues[scenario] = Queue(output / f"queue_{scenario}.sqlite3", catalog, edges, scenario)
        with (output / "schedule_choices.jsonl").open("x", encoding="utf-8", newline="\n") as choices, (output / "runs.jsonl").open("x", encoding="utf-8", newline="\n") as records:
            for seed in SEEDS:
                seed_plan = plan_seed(cohorts, seed)
                choices.write(canonical(seed_plan) + "\n")
                seed_plan_hash = sha(canonical(seed_plan).encode("utf-8"))
                for count in ATTACK_COUNTS:
                    stream = arrivals(seed_plan, count)
                    stream_hash = sha(canonical(stream).encode("utf-8"))
                    for scenario in SCENARIOS:
                        run_id = f"{scenario}_{seed}_{count:03d}"
                        queue = queues[scenario]
                        if not queue.submit(run_id, stream):
                            raise ValueError("A study run may execute only once")
                        queue.process(run_id)
                        decisions = queue.decisions(run_id)
                        row = {"run_id": run_id, "scenario": scenario, "seed": seed, "attack_count": count, "allocation": allocation(count), "schedule_choices_sha256": seed_plan_hash, "arrival_sha256": stream_hash, "decision_sha256": sha(canonical(decisions).encode("utf-8")), "metrics": summarize(decisions, catalog)}
                        runs.append(row)
                        records.write(canonical(row) + "\n")
                if (seed - SEEDS[0] + 1) % 10 == 0:
                    print(f"Completed {seed - SEEDS[0] + 1}/{len(SEEDS)} paired seeds", flush=True)
    finally:
        for queue in queues.values():
            queue.close()
    summary = aggregate(runs, coverage)
    write_json(output / "summary.json", summary)
    texts = {"numbers_common_population.tex": generate_macros(summary), "common_population_table.tex": compact_table(), "report.md": readable_report(summary)}
    for name, text in texts.items():
        with (output / name).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
    load_prepared(root, prepared)
    outputs = {path.name: file_binding(path) for path in sorted(output.iterdir()) if path.is_file()}
    write_json(output / "SUCCESS.json", {"status": "complete; do not overwrite or repeat with replacement seeds", "runs": len(runs), "outputs": outputs, "execution_binding_sha256": file_binding(output / "execution_binding.json")["sha256"]})
    print(json.dumps({"status": "complete", "runs": len(runs), "output_files": len(outputs)}, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "study"))
    parser.add_argument("--root", type=Path, default=HERE.parents[2])
    parser.add_argument("--input-dir", type=Path, default=HERE / "prepared")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        print(json.dumps(prepare(args.root.resolve(), args.output_dir.resolve()), indent=2))
    else:
        study(args.root.resolve(), args.input_dir.resolve(), args.output_dir.resolve())


if __name__ == "__main__":
    main()
