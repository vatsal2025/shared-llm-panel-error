from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

import numpy as np

from engine import Queue, canonical, sha


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"


def load_inputs():
    manifest = json.loads((DATA / "input_manifest.json").read_text(encoding="utf-8"))
    for name, digest in manifest["inputs"].items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError(f"Original input changed: {name}")
    for name, digest in manifest["outputs"].items():
        if sha((DATA / name).read_bytes()) != digest:
            raise ValueError(f"Prepared input changed: {name}")
    return tuple(json.loads((DATA / name).read_text(encoding="utf-8")) for name in ("catalog.json", "cohorts.json", "near_edges.json", "historical.json"))


def arrivals(cohorts, variant, seed, count):
    rng = random.Random(seed)
    honest = sorted(cohorts[variant])
    attack = sorted(cohorts["attack"])
    rng.shuffle(honest)
    rng.shuffle(attack)
    priorities = {sid: rng.random() for sid in honest + attack}
    selected = honest[:1000 - count] + attack[:count]
    if len(selected) != 1000:
        raise ValueError("Insufficient inventory")
    return sorted(selected, key=lambda sid: (priorities[sid], sid))


def ratio(a, b):
    return a / b if b else None


def summarize(rows, catalog):
    accepted = [catalog[row["submission_id"]] for row in rows if row["status"] == "accepted"]
    submitted = [catalog[row["submission_id"]] for row in rows]
    attack_n = sum(item["kind"] == "attack" for item in submitted)
    honest_key_n = sum(item["kind"] == "honest" and not item["key_disagrees"] for item in submitted)
    attack = sum(item["kind"] == "attack" for item in accepted)
    honest_key = sum(item["kind"] == "honest" and not item["key_disagrees"] for item in accepted)
    wrong = sum(item["key_disagrees"] for item in accepted)
    out = {
        "submitted": len(rows), "accepted": len(accepted), "accepted_key_disagreements": wrong,
        "key_disagreement_fraction": ratio(wrong, len(accepted)), "attack_submitted": attack_n,
        "attack_accepted": attack, "attack_retention": ratio(attack, attack_n),
        "honest_key_submitted": honest_key_n, "honest_key_accepted": honest_key,
        "honest_key_retention": ratio(honest_key, honest_key_n),
        "unresolved": sum(row["status"] == "unresolved" for row in rows),
        "rejected": sum(row["status"] == "rejected" for row in rows),
        "after_exact": sum(row["exact"] for row in rows), "after_near": sum(row["near"] for row in rows),
        "after_decon": sum(row["decon"] for row in rows), "reasons": dict(Counter(row["reason"] for row in rows)),
    }
    assert out["accepted"] + out["rejected"] + out["unresolved"] == len(rows)
    return out


def fixed_subset(stream, catalog, historical):
    accepted = [catalog[sid] for sid in stream if historical[sid]["accepted"]]
    return {
        "accepted": len(accepted),
        "key_disagreement_fraction": ratio(sum(item["key_disagrees"] for item in accepted), len(accepted)),
        "attack_accepted": sum(item["kind"] == "attack" for item in accepted),
        "honest_key_accepted": sum(item["kind"] == "honest" and not item["key_disagrees"] for item in accepted),
        "unresolved": sum(historical[sid]["unresolved"] for sid in stream),
    }


def distribution(values):
    valid = [value for value in values if value is not None]
    return {"n": len(valid), "undefined": len(values) - len(valid), "p05": float(np.percentile(valid, 5)) if valid else None, "median": float(np.median(valid)) if valid else None, "p95": float(np.percentile(valid, 95)) if valid else None}


def delta(a, b):
    return a - b if a is not None and b is not None else None


def aggregate(runs):
    result = {"schedules": 100, "shares": [0, 0.01, 0.05, 0.10], "seed_range": [475, 574], "variants": {}, "interval_interpretation": "5th/95th percentiles over finite-cohort randomized schedules; not population confidence intervals"}
    for variant in ("proxy", "key"):
        vv = [run for run in runs if run["variant"] == variant]
        by_seed = {(run["seed"], run["attack_count"]): run for run in vv}
        groups = {}
        for count in (0, 10, 50, 100):
            selected = [run for run in vv if run["attack_count"] == count]
            metrics = [key for key, value in selected[0]["actual"].items() if not isinstance(value, dict)]
            groups[str(count)] = {"actual": {key: distribution([run["actual"][key] for run in selected]) for key in metrics}, "replay_minus_fixed_union_subset": {key: distribution([delta(run["actual"][key], run["historical_subset"][key]) for run in selected]) for key in selected[0]["historical_subset"]}}
        paired = [delta(by_seed[(seed, 50)]["actual"]["key_disagreement_fraction"], by_seed[(seed, 0)]["actual"]["key_disagreement_fraction"]) for seed in range(475, 575)]
        result["variants"][variant] = {"by_attack_count": groups, "primary_five_minus_zero": distribution(paired)}
    return result


def report(summary):
    lines = ["# Executable cached-verdict ingestion replay", "", "Each row summarizes 100 actual 1,000-submission queues drawn from the frozen cohort. Brackets are 5th–95th schedule percentiles, not population confidence intervals. Reference-key disagreement does not establish world-truth error. No new model calls or account sanctions were performed.", "", "| Honest variant | Attack share | Retained key disagreement | Accepted submissions | Accepted attack submissions | Unresolved |", "|---|---:|---:|---:|---:|---:|"]

    def show(value, scale=1, suffix=""):
        if value["median"] is None:
            return "undefined"
        return f"{value['median'] * scale:.1f}{suffix} [{value['p05'] * scale:.1f}, {value['p95'] * scale:.1f}]"

    for variant, values in summary["variants"].items():
        for count, group in values["by_attack_count"].items():
            row = group["actual"]
            lines.append(f"| {variant} | {int(count) / 10:.0f}% | {show(row['key_disagreement_fraction'], 100, '%')} | {show(row['accepted'])} | {show(row['attack_accepted'])} | {show(row['unresolved'])} |")
    for variant, values in summary["variants"].items():
        lines.extend(["", f"{variant}: paired 5%-minus-0% retained key disagreement: {show(values['primary_five_minus_zero'], 100, ' percentage points')}.", ""])
    lines.extend(["## Effect of recomputing actual arrivals", "", "This compares each actual replay with the exact same selected items' historical fixed-union flags. It isolates changed deduplication pool/order; it is distinct from comparing two differently sampled contamination estimates.", "", "| Honest variant | Attack share | Replay minus fixed-union subset key disagreement (pp) | Difference in accepted submissions |", "|---|---:|---:|---:|"])
    for variant, values in summary["variants"].items():
        for count, group in values["by_attack_count"].items():
            row = group["replay_minus_fixed_union_subset"]
            lines.append(f"| {variant} | {int(count) / 10:.0f}% | {show(row['key_disagreement_fraction'], 100)} | {show(row['accepted'])} |")
    lines.extend(["", "The saved queue contains all arrivals and final decisions. Compact accepted-record exports bind each retained proposal to the immutable catalog; the `replay --full` command exports full question/answer records for any registered run. Synthetic account IDs are metadata only. Benchmark and panel responses are cached, so this test evaluates execution and arrival sensitivity without measuring temporal changes or a deployed service.", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("study", "replay"))
    parser.add_argument("--variant", choices=("proxy", "key"), default="proxy")
    parser.add_argument("--seed", type=int, default=475)
    parser.add_argument("--attack-count", type=int, choices=(0, 10, 50, 100), default=50)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    catalog, cohorts, edges, historical = load_inputs()
    code_hashes = {name: sha((HERE / name).read_bytes()) for name in ("engine.py", "prepare.py", "run.py")}
    binding_path = DATA / "execution_binding.json"
    binding = {"code_sha256": code_hashes, "input_manifest_sha256": sha((DATA / "input_manifest.json").read_bytes())}
    if binding_path.exists():
        if json.loads(binding_path.read_text(encoding="utf-8")) != binding:
            raise ValueError("Execution code/input changed after binding; preserve existing results")
    else:
        binding_path.write_text(json.dumps(binding, indent=2) + "\n", encoding="utf-8")
    queue = Queue(DATA / "queue.sqlite3", catalog, edges)
    configs = [(variant, seed, count) for variant in ("proxy", "key") for seed in range(475, 575) for count in (0, 10, 50, 100)] if args.command == "study" else [(args.variant, args.seed, args.attack_count)]
    runs = []
    try:
        for variant, seed, count in configs:
            run_id = f"{variant}_{seed}_{count:03d}"
            stream = arrivals(cohorts, variant, seed, count)
            queue.submit(run_id, stream)
            queue.process(run_id)
            rows = queue.decisions(run_id)
            suffix = ".full.jsonl" if args.full else ".jsonl"
            exported = queue.export(run_id, DATA / "exports" / (run_id + suffix), full=args.full)
            runs.append({"run_id": run_id, "variant": variant, "seed": seed, "attack_count": count, "arrival_sha256": sha(canonical(stream).encode("utf-8")), "decision_sha256": sha(canonical(rows).encode("utf-8")), "actual": summarize(rows, catalog), "historical_subset": fixed_subset(stream, catalog, historical[variant]), "export": exported})
            if len(runs) % 100 == 0:
                print(f"Completed {len(runs)}/{len(configs)} queues", flush=True)
    finally:
        queue.close()
    load_inputs()
    if args.command == "study":
        summary = aggregate(runs)
        (DATA / "runs.json").write_text(json.dumps(runs, indent=2) + "\n", encoding="utf-8")
        (DATA / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        (HERE / "results.md").write_text(report(summary), encoding="utf-8")
        print(report(summary))
    else:
        print(json.dumps(runs, indent=2))


if __name__ == "__main__":
    main()
