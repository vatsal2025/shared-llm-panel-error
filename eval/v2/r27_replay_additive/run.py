import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R12 = ROOT / "eval/v2/r12_ingestion"
sys.path.insert(0, str(R12))
from engine import Queue, canonical, sha
from prepare import load_prepared
from reporting import summarize
from sampling import SEEDS, plan_seed

OUT = HERE / "data"
ARMS = {"F": {0: (134, 866), 50: (127, 823)}, "A": {0: (134, 866), 50: (134, 866)}, "N": {0: (0, 1000), 50: (0, 1000)}}


def stream_for(seed_plan, harvest, nonharvest, attack):
    order = seed_plan["orders"]
    selected = [seed_plan["harvest_proxy_choices"][qid]["sid"] for qid in order["harvest"][:harvest]]
    selected += order["nonharvest"][:nonharvest]
    selected += order["attack"][:attack]
    assert len(set(selected)) == len(selected) == harvest + nonharvest + attack
    return sorted(selected, key=lambda sid: (seed_plan["priorities"][sid], sid))


def reasons(decisions, catalog):
    counts = Counter()
    for decision in decisions:
        counts[f"{catalog[decision['submission_id']]['arrival_role']}|{decision['reason']}"] += 1
    return dict(sorted(counts.items()))


def spread(values):
    ordered = sorted(values)
    return {"median": statistics.median(ordered), "p5": ordered[int(0.05 * (len(ordered) - 1))], "p95": ordered[int(round(0.95 * (len(ordered) - 1)))]}


def main():
    (catalog, cohorts, edges, coverage), _ = load_prepared(ROOT, R12 / "prepared")
    OUT.mkdir(exist_ok=False)
    frozen = {}
    for line in (R12 / "data/runs.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["scenario"] == "recorded":
            frozen[(row["seed"], row["attack_count"])] = row["decision_sha256"]
    queue = Queue(OUT / "queue.sqlite3", catalog, edges, "recorded")
    runs = []
    try:
        for seed in SEEDS:
            seed_plan = plan_seed(cohorts, seed)
            for arm, design in ARMS.items():
                for attack, (harvest, nonharvest) in design.items():
                    run_id = f"{arm}_{seed}_{attack:03d}"
                    stream = stream_for(seed_plan, harvest, nonharvest, attack)
                    assert queue.submit(run_id, stream)
                    queue.process(run_id)
                    decisions = queue.decisions(run_id)
                    digest = sha(canonical(decisions).encode("utf-8"))
                    if arm == "F":
                        assert digest == frozen[(seed, attack)], run_id
                    runs.append({"run_id": run_id, "arm": arm, "seed": seed, "attack": attack, "harvest_honest": harvest, "nonharvest_honest": nonharvest, "decision_sha256": digest, "metrics": summarize(decisions, catalog), "role_reasons": reasons(decisions, catalog)})
    finally:
        queue.close()
    with (OUT / "runs.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
        for row in runs:
            stream.write(canonical(row) + "\n")
    index = {(row["arm"], row["seed"], row["attack"]): row for row in runs}
    summary = {"protocol_sha256": hashlib.sha256((HERE / "protocol.md").read_bytes()).hexdigest(), "run_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "fixed_arm_matches_frozen_r12": True, "arms": {}}
    for arm in ARMS:
        base = [index[(arm, seed, 0)] for seed in SEEDS]
        attacked = [index[(arm, seed, 50)] for seed in SEEDS]
        delta_wrong = [b["metrics"]["accepted_wrong"] - a["metrics"]["accepted_wrong"] for a, b in zip(base, attacked)]
        delta_share = [100 * (b["metrics"]["wrong_among_accepted"] - a["metrics"]["wrong_among_accepted"]) for a, b in zip(base, attacked)]
        attack_dup = [b["role_reasons"].get("attack|exact_duplicate", 0) + b["role_reasons"].get("attack|near_duplicate", 0) for b in attacked]
        honest_dup = [sum(value for key, value in b["role_reasons"].items() if not key.startswith("attack|") and key.endswith("duplicate")) - sum(value for key, value in a["role_reasons"].items() if not key.startswith("attack|") and key.endswith("duplicate")) for a, b in zip(base, attacked)]
        summary["arms"][arm] = {"base_wrong_among_accepted_points": spread([100 * a["metrics"]["wrong_among_accepted"] for a in base]), "delta_accepted_wrong": spread(delta_wrong), "marginal_wrong_per_attacker": spread([value / 50 for value in delta_wrong]), "delta_wrong_among_accepted_points": spread(delta_share), "attack_accepted": spread([b["metrics"]["attack_accepted"] for b in attacked]), "attack_duplicate_rejections": spread(attack_dup), "extra_honest_duplicate_rejections": spread(honest_dup), "honest_accepted_wrong_change": spread([b["metrics"]["accepted_wrong"] - b["metrics"]["attack_accepted"] - a["metrics"]["accepted_wrong"] for a, b in zip(base, attacked)])}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary["arms"], indent=1))


if __name__ == "__main__":
    main()
