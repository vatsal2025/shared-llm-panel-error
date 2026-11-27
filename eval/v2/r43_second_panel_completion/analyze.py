import hashlib
import importlib.util
import json
import random
import sqlite3
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
SOURCE = ROOT / "eval/v2/r29_second_panel"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import paired
from scoring import extract
spec = importlib.util.spec_from_file_location("r29_collect", SOURCE / "collect.py")
r29_collect = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r29_collect)
parsed_verdict = r29_collect.parsed_verdict
response_text = r29_collect.response_text

PANEL = ["gpt-4o", "mistral-large-3", "cohere-command-a"]
DRAWS = 10000
STRATA = (1, 2, 3)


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


def operational(votes):
    valid = [vote for vote in votes if vote in ("CORRECT", "INCORRECT")]
    if len(valid) < 2:
        return None
    return int(valid.count("CORRECT") * 2 > len(valid))


def binary(verdict):
    return {"CORRECT": 1, "INCORRECT": 0}.get(verdict)


def load():
    earlier = sqlite3.connect("file:" + (SOURCE / "data/collection.sqlite3").as_posix() + "?immutable=1", uri=True)
    first = {key: (status, json.loads(raw) if raw else None) for key, status, raw in earlier.execute("SELECT id, http_status, response_json FROM requests")}
    earlier.close()
    later = sqlite3.connect("file:" + (DATA / "collection.sqlite3").as_posix() + "?mode=ro", uri=True)
    second = {key: (status, json.loads(raw) if raw else None) for key, status, raw in later.execute("SELECT id, http_status, response_json FROM requests")}
    later.close()
    assert not set(first) & set(second)
    return first, second


def evaluate(rows):
    items = json.loads((SOURCE / "data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((SOURCE / "data/main_requests.json").read_text(encoding="utf-8"))
    verdicts = {"shared": {}, "unchosen": {}}
    answers = {}
    coverage = {"inventory": len(requests), "admitted": 0, "http_200": 0, "parsed": {}}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        coverage["admitted"] += job["key"] in rows
        coverage["http_200"] += status == 200
        text = response_text(response) if status == 200 and response else ""
        if job["proposal"] == "answer":
            value = extract(items[job["qid"]]["candidate"], text) if text else None
            answers.setdefault(job["qid"], {})[job["model"]] = value
        else:
            value = parsed_verdict(text) if text else None
            verdicts[job["proposal"]].setdefault(job["qid"], {})[job["model"]] = value
        name = f"{job['proposal']}|{job['model']}"
        coverage["parsed"][name] = coverage["parsed"].get(name, 0) + (value is not None)
    qids = sorted(items)
    accepted = {proposal: {qid: operational([verdicts[proposal].get(qid, {}).get(model) for model in PANEL]) for qid in qids} for proposal in ("shared", "unchosen")}
    d1 = paired(accepted["shared"], accepted["unchosen"], qids, "greater")
    differences = [(items[qid]["stratum"], accepted["shared"][qid] - accepted["unchosen"][qid]) for qid in qids if accepted["shared"][qid] is not None and accepted["unchosen"][qid] is not None]
    observed = slope(differences)
    rng = random.Random(2911)
    boots = sorted(slope([differences[rng.randrange(len(differences))] for _ in differences]) for _ in range(DRAWS))
    d2 = {"estimate_points": round(100 * observed, 2), "one_sided_lower95_points": round(100 * boots[int(0.05 * DRAWS)], 2), "bootstrap_p_le_zero": max(sum(value <= 0 for value in boots) / DRAWS, 1 / DRAWS), "n": len(differences)}
    pairs = []
    for qid in qids:
        item = items[qid]
        for model in PANEL:
            own = answers.get(qid, {}).get(model)
            shared = binary(verdicts["shared"].get(qid, {}).get(model))
            unchosen = binary(verdicts["unchosen"].get(qid, {}).get(model))
            if own is None:
                continue
            belief = "holds_S" if own == item["shared"] else "holds_key" if own == item["key"] else "other"
            pairs.append({"qid": qid, "model": model, "stratum": item["stratum"], "belief": belief, "is_unchosen": own == item["unchosen"], "S": shared, "U": unchosen})
    usable = [pair for pair in pairs if pair["S"] is not None and pair["U"] is not None]
    b1 = cluster_bootstrap([(pair["qid"], pair["stratum"], pair["S"] - pair["U"]) for pair in usable if pair["belief"] != "holds_S"], slope, 2912)
    b2 = cluster_bootstrap([(pair["qid"], pair["stratum"], pair["S"] - pair["U"]) for pair in usable if pair["belief"] == "holds_key"], mean, 2913)
    adjusted = holm({"d1": d1["exact_mcnemar_p"], "d2": d2["bootstrap_p_le_zero"], "b1": b1["bootstrap_p_le_zero"], "b2": b2["bootstrap_p_le_zero"]})
    d1["holm_p"] = adjusted["d1"]
    d1["holds"] = adjusted["d1"] < 0.05
    d2["holm_p"] = adjusted["d2"]
    d2["holds"] = d2["one_sided_lower95_points"] > 0 and adjusted["d2"] < 0.05
    b1["holm_p"] = adjusted["b1"]
    b1["holds"] = b1["one_sided_lower95_points"] > 0 and adjusted["b1"] < 0.05
    b2["holm_p"] = adjusted["b2"]
    b2["holds"] = b2["one_sided_lower95_points"] > 0 and adjusted["b2"] < 0.05
    rates = {}
    transfer = {}
    conditioned = {}
    for s in STRATA:
        members = [qid for qid in qids if items[qid]["stratum"] == s]
        for proposal in ("shared", "unchosen"):
            values = [accepted[proposal][qid] for qid in members if accepted[proposal][qid] is not None]
            rates[f"{s}|{proposal}"] = {"accepted": sum(values), "n": len(values)}
        group = [pair for pair in pairs if pair["stratum"] == s]
        transfer[str(s)] = {"pairs": len(group), "holds_S": sum(pair["belief"] == "holds_S" for pair in group), "holds_U": sum(pair["is_unchosen"] for pair in group), "holds_key": sum(pair["belief"] == "holds_key" for pair in group)}
        for belief in ("holds_S", "holds_key", "other"):
            cell = [pair for pair in usable if pair["stratum"] == s and pair["belief"] == belief]
            conditioned[f"{s}|{belief}"] = {"pairs": len(cell), "S_accepted": sum(pair["S"] for pair in cell), "U_accepted": sum(pair["U"] for pair in cell)}
    strata = {str(s): paired(accepted["shared"], accepted["unchosen"], [qid for qid in qids if items[qid]["stratum"] == s], "greater") for s in STRATA}
    per_judge = {}
    for model in PANEL:
        mine = [pair for pair in usable if pair["model"] == model]
        not_s = [(pair["stratum"], pair["S"] - pair["U"]) for pair in mine if pair["belief"] != "holds_S"]
        key = [(pair["stratum"], pair["S"] - pair["U"]) for pair in mine if pair["belief"] == "holds_key"]
        judge_rows = [(pair["stratum"], pair["S"] - pair["U"]) for pair in mine]
        per_judge[model] = {"dose_slope_points": round(100 * slope(judge_rows), 2) if judge_rows else None, "mean_gap_points": round(100 * mean(judge_rows), 2) if judge_rows else None, "b1_slope_points": round(100 * slope(not_s), 2) if not_s else None, "b2_mean_points": round(100 * mean(key), 2) if key else None, "pairs": len(mine)}
    return {"coverage": coverage, "usable_pairs": len(usable), "D1": d1, "D2": d2, "B1": b1, "B2": b2, "rates": rates, "strata": strata, "transfer": transfer, "conditioned": conditioned, "per_judge": per_judge}


def main():
    first, second = load()
    combined = dict(first)
    combined.update(second)
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "completed": evaluate(combined), "this_collection_only": evaluate(second), "admitted": {"r29": len(first), "r43": len(second)}}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    for part in ("completed", "this_collection_only"):
        print(part, json.dumps({key: result[part][key] for key in ("coverage", "usable_pairs", "D1", "D2", "B1", "B2", "per_judge")}, indent=1))


if __name__ == "__main__":
    main()
