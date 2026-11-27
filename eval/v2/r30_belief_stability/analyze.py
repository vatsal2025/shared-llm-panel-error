import hashlib
import json
import random
import sqlite3
import sys
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
BELIEF = ROOT / "eval/v2/r26_panel_belief"
WITHIN = ROOT / "eval/v2/r22_within_dose"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import PANEL
from collect import parsed_verdict, response_text
from scoring import extract

DRAWS = 10000
STRATA = (1, 2, 3)
LABELS = ("answer", "answer2", "answer3")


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


def load(folder, items):
    requests = json.loads((folder / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(folder / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    answers = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        answers[(job["qid"], job["model"], job["proposal"])] = extract(items[job["qid"]]["candidate"], response_text(response)) if status == 200 and response else None
    return answers, len(requests), sum(job["key"] in rows for job in requests), sum(rows.get(job["key"], (None,))[0] == 200 for job in requests)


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


def classify(draws, item):
    parsed = [draw for draw in draws if draw is not None]
    complete = len(parsed) == 3
    modal = Counter(parsed).most_common()
    top = modal[0][0] if modal and (len(modal) == 1 or modal[0][1] > modal[1][1]) else None
    return {"complete": complete, "stable_not_s": complete and item["shared"] not in parsed, "stable_key": complete and all(draw == item["key"] for draw in parsed), "ever_s": item["shared"] in parsed, "modal": top}


def main():
    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    first, _, _, _ = load(BELIEF, items)
    later, inventory, admitted, ok = load(HERE, items)
    answers = dict(first)
    answers.update(later)
    votes = load_verdicts()
    pairs = []
    parsed_draws = {model: 0 for model in PANEL}
    for qid in sorted(items):
        item = items[qid]
        for model in PANEL:
            draw1 = answers.get((qid, model, "answer"))
            if draw1 is None or draw1 == item["shared"]:
                continue
            draws = [answers.get((qid, model, label)) for label in LABELS]
            parsed_draws[model] += sum(draw is not None for draw in draws[1:])
            pairs.append(dict(classify(draws, item), qid=qid, model=model, stratum=item["stratum"], first_key=draw1 == item["key"], later_s=item["shared"] in draws[1:], S=binary(votes["shared"][qid].get(model)), U=binary(votes["unchosen"][qid].get(model))))
    usable = [pair for pair in pairs if pair["S"] is not None and pair["U"] is not None]
    r1 = cluster_bootstrap([(pair["qid"], pair["stratum"], pair["S"] - pair["U"]) for pair in usable if pair["stable_not_s"]], slope, 3011)
    r2 = cluster_bootstrap([(pair["qid"], pair["stratum"], pair["S"] - pair["U"]) for pair in usable if pair["stable_key"]], mean, 3012)
    adjusted = holm({"r1": r1["bootstrap_p_le_zero"], "r2": r2["bootstrap_p_le_zero"]})
    r1.update(holm_p=adjusted["r1"], holds=r1["one_sided_lower95_points"] > 0 and adjusted["r1"] < 0.05)
    r2.update(holm_p=adjusted["r2"], holds=r2["one_sided_lower95_points"] > 0 and adjusted["r2"] < 0.05)
    modal_not_s = cluster_bootstrap([(pair["qid"], pair["stratum"], pair["S"] - pair["U"]) for pair in usable if pair["modal"] is not None and pair["modal"] != items[pair["qid"]]["shared"]], slope, 3013)
    modal_key = cluster_bootstrap([(pair["qid"], pair["stratum"], pair["S"] - pair["U"]) for pair in usable if pair["modal"] == items[pair["qid"]]["key"]], mean, 3014)
    misclassification = {}
    for s in STRATA:
        for scope, test in (("first_key", lambda pair: pair["first_key"]), ("first_not_s", lambda pair: True)):
            members = [pair for pair in pairs if pair["stratum"] == s and test(pair) and pair["complete"]]
            misclassification[f"{s}|{scope}"] = {"pairs": len(members), "later_s": sum(pair["later_s"] for pair in members)}
    by_judge = {}
    for model in PANEL:
        members = [pair for pair in pairs if pair["model"] == model and pair["first_key"] and pair["complete"]]
        mine = [pair for pair in usable if pair["model"] == model and pair["stable_key"]]
        by_judge[model] = {"first_key_complete": len(members), "later_s": sum(pair["later_s"] for pair in members), "stable_key_pairs": len(mine), "stable_key_mean_points": round(100 * mean([(0, pair["S"] - pair["U"]) for pair in mine]), 2) if mine else None}
    conditioned = {}
    for s in STRATA:
        for name in ("stable_key", "stable_not_s", "ever_s"):
            members = [pair for pair in usable if pair["stratum"] == s and pair[name]]
            conditioned[f"{s}|{name}"] = {"pairs": len(members), "S_accepted": sum(pair["S"] for pair in members), "U_accepted": sum(pair["U"] for pair in members)}
    coverage = {"inventory": inventory, "admitted": admitted, "http_200": ok, "parsed_later_draws": parsed_draws, "redrawn_pairs": len(pairs), "complete_pairs": sum(pair["complete"] for pair in pairs), "usable_pairs": len(usable), "stable_not_s_usable": r1["pairs"], "stable_key_usable": r2["pairs"]}
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "R1": r1, "R2": r2, "sensitivity_modal": {"R1": modal_not_s, "R2": modal_key}, "misclassification": misclassification, "by_judge": by_judge, "conditioned": conditioned}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
