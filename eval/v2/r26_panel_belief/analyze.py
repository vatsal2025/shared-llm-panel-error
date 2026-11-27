import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
WITHIN = ROOT / "eval/v2/r22_within_dose"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import operational, paired, PANEL
from collect import parsed_verdict, response_text
from scoring import extract

DRAWS = 10000
STRATA = (1, 2, 3)
CLASSES = ("holds_S", "holds_key", "other")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def holm(values):
    order = sorted(values, key=lambda name: values[name])
    adjusted = {}
    running = 0.0
    for rank, name in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * values[name]))
        adjusted[name] = running
    return adjusted


def slope(rows):
    n = len(rows)
    mean_x = sum(x for x, _ in rows) / n
    mean_y = sum(y for _, y in rows) / n
    sxx = sum((x - mean_x) ** 2 for x, _ in rows)
    return sum((x - mean_x) * (y - mean_y) for x, y in rows) / sxx if sxx else 0.0


def mean(rows):
    return sum(y for _, y in rows) / len(rows)


def cluster_bootstrap(rows, statistic, seed):
    groups = {}
    for qid, x, y in rows:
        groups.setdefault(qid, []).append((x, y))
    keys = sorted(groups)
    observed = statistic([(x, y) for _, x, y in rows])
    rng = random.Random(seed)
    draws = []
    for _ in range(DRAWS):
        sample = []
        for _ in keys:
            sample.extend(groups[keys[rng.randrange(len(keys))]])
        draws.append(statistic(sample))
    draws.sort()
    return {"estimate_points": round(100 * observed, 2), "one_sided_lower95_points": round(100 * draws[int(0.05 * DRAWS)], 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "bootstrap_p_le_zero": max(sum(value <= 0 for value in draws) / DRAWS, 1 / DRAWS), "pairs": len(rows), "questions": len(keys)}


def load_verdicts():
    requests = json.loads((WITHIN / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(WITHIN / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = parsed_verdict(response_text(response)) if status == 200 and response else None
    return votes


def binary(verdict):
    return {"CORRECT": 1, "INCORRECT": 0}.get(verdict)


def main():
    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    requests = json.loads((DATA / "main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(DATA / "collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    answers = {}
    coverage = {"inventory": len(requests), "admitted": 0, "http_200": 0, "parsed": {model: 0 for model in PANEL}}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        coverage["admitted"] += job["key"] in rows
        coverage["http_200"] += status == 200
        letter = extract(items[job["qid"]]["candidate"], response_text(response)) if status == 200 and response else None
        coverage["parsed"][job["model"]] += letter is not None
        answers.setdefault(job["qid"], {})[job["model"]] = letter
    votes = load_verdicts()
    pairs = []
    for qid in sorted(items):
        item = items[qid]
        for model in PANEL:
            own = answers.get(qid, {}).get(model)
            shared = binary(votes["shared"][qid].get(model))
            unchosen = binary(votes["unchosen"][qid].get(model))
            if own is None:
                continue
            belief = "holds_S" if own == item["shared"] else "holds_key" if own == item["key"] else "other"
            pairs.append({"qid": qid, "model": model, "stratum": item["stratum"], "belief": belief, "own": own, "is_unchosen": own == item["unchosen"], "S": shared, "U": unchosen})
    usable = [pair for pair in pairs if pair["S"] is not None and pair["U"] is not None]
    not_s = [(pair["qid"], pair["stratum"], pair["S"] - pair["U"]) for pair in usable if pair["belief"] != "holds_S"]
    holds_key = [(pair["qid"], pair["stratum"], pair["S"] - pair["U"]) for pair in usable if pair["belief"] == "holds_key"]
    h1 = cluster_bootstrap(not_s, slope, 2611)
    h2 = cluster_bootstrap(holds_key, mean, 2612)
    adjusted = holm({"h1": h1["bootstrap_p_le_zero"], "h2": h2["bootstrap_p_le_zero"]})
    h1.update(holm_p=adjusted["h1"], holds=h1["one_sided_lower95_points"] > 0)
    h2.update(holm_p=adjusted["h2"], holds=h2["one_sided_lower95_points"] > 0)
    transfer = {}
    for s in STRATA:
        members = [pair for pair in pairs if pair["stratum"] == s]
        transfer[str(s)] = {"pairs": len(members), "holds_S": sum(pair["belief"] == "holds_S" for pair in members), "holds_U": sum(pair["is_unchosen"] for pair in members), "holds_key": sum(pair["belief"] == "holds_key" for pair in members)}
    transfer_by_judge = {model: {str(s): {"parsed": sum(1 for pair in pairs if pair["model"] == model and pair["stratum"] == s), "holds_S": sum(1 for pair in pairs if pair["model"] == model and pair["stratum"] == s and pair["belief"] == "holds_S"), "holds_key": sum(1 for pair in pairs if pair["model"] == model and pair["stratum"] == s and pair["belief"] == "holds_key")} for s in STRATA} for model in PANEL}
    conditioned = {}
    for s in STRATA:
        for belief in CLASSES:
            members = [pair for pair in usable if pair["stratum"] == s and pair["belief"] == belief]
            conditioned[f"{s}|{belief}"] = {"pairs": len(members), "S_accepted": sum(pair["S"] for pair in members), "U_accepted": sum(pair["U"] for pair in members)}
    gaps = {}
    for s in STRATA:
        members = [pair for pair in usable if pair["stratum"] == s]
        gaps[str(s)] = sum(pair["S"] - pair["U"] for pair in members) / len(members) if members else None
    weights_one = {belief: conditioned[f"1|{belief}"]["pairs"] / sum(conditioned[f"1|{c}"]["pairs"] for c in CLASSES) for belief in CLASSES}
    within_three = {belief: (conditioned[f"3|{belief}"]["S_accepted"] - conditioned[f"3|{belief}"]["U_accepted"]) / conditioned[f"3|{belief}"]["pairs"] if conditioned[f"3|{belief}"]["pairs"] else 0.0 for belief in CLASSES}
    standardized_three = sum(weights_one[belief] * within_three[belief] for belief in CLASSES)
    mediation = {"judge_level_gap_s1_points": round(100 * gaps["1"], 2), "judge_level_gap_s3_points": round(100 * gaps["3"], 2), "s3_standardized_to_s1_belief_mix_points": round(100 * standardized_three, 2), "share_of_s3_minus_s1_explained_by_belief_mix": round((gaps["3"] - standardized_three) / (gaps["3"] - gaps["1"]), 3) if gaps["3"] != gaps["1"] else None}
    accepted = {proposal: {qid: operational([votes[proposal][qid].get(model) for model in PANEL]) for qid in items} for proposal in ("shared", "unchosen")}
    majority_key = [qid for qid in sorted(items) if sum(answers.get(qid, {}).get(model) == items[qid]["key"] for model in PANEL) >= 3]
    majority_s = [qid for qid in sorted(items) if sum(answers.get(qid, {}).get(model) == items[qid]["shared"] for model in PANEL) >= 3]
    panel_majority = {"key": {str(s): paired(accepted["shared"], accepted["unchosen"], [qid for qid in majority_key if items[qid]["stratum"] == s], "greater") for s in STRATA}, "shared": {str(s): paired(accepted["shared"], accepted["unchosen"], [qid for qid in majority_s if items[qid]["stratum"] == s], "greater") for s in STRATA}, "questions": {"majority_key": len(majority_key), "majority_shared": len(majority_s), "majority_key_by_stratum": {str(s): sum(items[qid]["stratum"] == s for qid in majority_key) for s in STRATA}, "majority_shared_by_stratum": {str(s): sum(items[qid]["stratum"] == s for qid in majority_s) for s in STRATA}}}
    per_judge = {}
    for index, model in enumerate(PANEL):
        own_not_s = [row for row, pair in zip(not_s, [pair for pair in usable if pair["belief"] != "holds_S"]) if pair["model"] == model]
        own_key = [row for row, pair in zip(holds_key, [pair for pair in usable if pair["belief"] == "holds_key"]) if pair["model"] == model]
        per_judge[model] = {"h1_slope_points": round(100 * slope([(x, y) for _, x, y in own_not_s]), 2) if own_not_s else None, "h1_pairs": len(own_not_s), "h2_mean_points": round(100 * mean([(x, y) for _, x, y in own_key]), 2) if own_key else None, "h2_pairs": len(own_key)}
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "usable_pairs": len(usable), "h1": h1, "h2": h2, "transfer": transfer, "transfer_by_judge": transfer_by_judge, "conditioned": conditioned, "mediation": mediation, "panel_majority": panel_majority, "per_judge": per_judge}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({key: result[key] for key in ("coverage", "usable_pairs", "h1", "h2", "transfer", "mediation", "per_judge")}, indent=1))
    for key, value in conditioned.items():
        print(key, value)
    for kind, table in panel_majority.items():
        if kind != "questions":
            for s, value in table.items():
                print("majority", kind, s, value["n"], value["left_accepted"], value["right_accepted"], value["difference_points"], value["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
