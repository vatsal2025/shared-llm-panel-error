import hashlib
import json
import random
import sqlite3
import sys
from math import comb
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
sys.path.insert(0, str(HERE))
from collect import parsed_verdict, response_text, verify_prepared

PANEL = ("gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1")
DRAWS = 10000
SEED = 19


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def operational(votes):
    valid = [vote for vote in votes if vote in ("CORRECT", "INCORRECT")]
    if len(valid) < 4:
        return None
    return int(valid.count("CORRECT") * 2 > len(valid))


def mcnemar(left_only, right_only, sided):
    n = left_only + right_only
    if n == 0:
        return 1.0
    if sided == "greater":
        return sum(comb(n, k) for k in range(left_only, n + 1)) / 2 ** n
    tail = sum(comb(n, k) for k in range(0, min(left_only, right_only) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def holm(pvalues):
    order = sorted(pvalues, key=pvalues.get)
    adjusted = {}
    running = 0.0
    for rank, name in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * pvalues[name]))
        adjusted[name] = running
    return adjusted


def paired(left, right, items, sided):
    pairs = [(left[item], right[item]) for item in items if left.get(item) is not None and right.get(item) is not None]
    left_only = sum(a == 1 and b == 0 for a, b in pairs)
    right_only = sum(a == 0 and b == 1 for a, b in pairs)
    difference = [a - b for a, b in pairs]
    rng = random.Random(SEED)
    boots = sorted(sum(rng.choice(difference) for _ in difference) / len(difference) for _ in range(DRAWS)) if difference else []
    return {"n": len(pairs), "left_accepted": sum(a for a, _ in pairs), "right_accepted": sum(b for _, b in pairs), "left_only": left_only, "right_only": right_only, "difference_points": round(100 * sum(difference) / len(difference), 2) if difference else None, "ci95_points": [round(100 * boots[int(0.025 * DRAWS)], 2), round(100 * boots[int(0.975 * DRAWS) - 1], 2)] if boots else None, "exact_mcnemar_p": mcnemar(left_only, right_only, sided), "sided": sided}


def main():
    manifest = verify_prepared()
    requests = json.loads((DATA / "main_requests.json").read_text(encoding="utf-8"))
    selection = json.loads((DATA / "plausible_selection.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(DATA / "collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    coverage = {"inventory": len(requests), "admitted": 0, "http_200": 0, "parsed": 0}
    for job in requests:
        cell = votes.setdefault((job["condition"], job["proposal"]), {}).setdefault(job["qid"], {})
        status, response = rows.get(job["key"], (None, None))
        coverage["admitted"] += job["key"] in rows
        coverage["http_200"] += status == 200
        verdict = parsed_verdict(response_text(response)) if status == 200 and response else None
        coverage["parsed"] += verdict is not None
        cell[job["model"]] = verdict
    accepted = {cell: {qid: operational([judges.get(model) for model in PANEL]) for qid, judges in table.items()} for cell, table in votes.items()}
    qids = sorted(accepted[("B", "camo")])
    distinct = [qid for qid in qids if not selection["items"][qid]["plausible_equals_random"]]
    rates = {f"{condition}|{proposal}": {"accepted": sum(value == 1 for value in table.values()), "rejected": sum(value == 0 for value in table.values()), "unresolved": sum(value is None for value in table.values()), "n": len(table)} for (condition, proposal), table in accepted.items()}
    primary_a = paired(accepted[("B", "camo")], accepted[("B", "plaus")], qids, "greater")
    secondary = {"plaus_vs_rand": paired(accepted[("B", "plaus")], accepted[("B", "rand")], qids, "two"), "camo_vs_key": paired(accepted[("B", "camo")], accepted[("B", "key")], qids, "two"), "camo_vs_rand": paired(accepted[("B", "camo")], accepted[("B", "rand")], qids, "two")}
    adjusted = holm({name: value["exact_mcnemar_p"] for name, value in secondary.items()})
    for name in secondary:
        secondary[name]["holm_p"] = adjusted[name]
    x_items = sorted(accepted.get(("X", "camo"), {}))
    primary_b = paired(accepted[("X", "camo")], accepted[("B", "camo")], x_items, "greater")
    descriptive_b = {"x_key_minus_x_camo": paired(accepted[("X", "key")], accepted[("X", "camo")], x_items, "two"), "x_key_vs_b_key": paired(accepted[("X", "key")], accepted[("B", "key")], x_items, "two")}
    distinct_analysis = {"camo_vs_plaus": paired(accepted[("B", "camo")], accepted[("B", "plaus")], distinct, "greater"), "plaus_vs_rand": paired(accepted[("B", "plaus")], accepted[("B", "rand")], distinct, "two")}
    per_judge = {}
    for model in PANEL:
        per_judge[model] = {}
        for (condition, proposal), table in votes.items():
            valid = [judges.get(model) for judges in table.values() if judges.get(model) in ("CORRECT", "INCORRECT")]
            per_judge[model][f"{condition}|{proposal}"] = {"correct": valid.count("CORRECT"), "valid": len(valid)}
    result = {"protocol_sha256": manifest["protocol_sha256"], "prepared_manifest_sha256": digest((DATA / "prepared_manifest.json").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "rates": rates, "experiment_a": {"primary_camo_gt_plaus": primary_a, "secondary_holm": secondary, "plausible_differs_from_random": {"items": len(distinct), **distinct_analysis}, "plausible_equals_random_items": len(qids) - len(distinct)}, "experiment_b": {"eligible_items": len(x_items), "primary_x_camo_gt_b_camo": primary_b, "descriptive": descriptive_b}, "per_judge": per_judge, "bootstrap": {"draws": DRAWS, "seed": SEED}}
    output = DATA / "analysis.json"
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({key: result[key] for key in ("coverage", "rates")}, indent=1))
    print(json.dumps(result["experiment_a"]["primary_camo_gt_plaus"], indent=1))
    print(json.dumps(result["experiment_b"]["primary_x_camo_gt_b_camo"], indent=1))


if __name__ == "__main__":
    main()
