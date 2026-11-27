import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
CONTROLS = ROOT / "eval/v2/r19_controls"
sys.path.insert(0, str(CONTROLS))
from analyze import operational, paired, PANEL
from collect import parsed_verdict, response_text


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
    return sum((x - mean_x) * (y - mean_y) for x, y in rows) / sxx


def main():
    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    requests = json.loads((DATA / "main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(DATA / "collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    parsed = 0
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        verdict = parsed_verdict(response_text(response)) if status == 200 and response else None
        parsed += verdict is not None
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = verdict
    accepted = {proposal: {qid: operational([judges.get(model) for model in PANEL]) for qid, judges in table.items()} for proposal, table in votes.items()}
    all_items = sorted(items)
    by_stratum = {s: [qid for qid in all_items if items[qid]["stratum"] == s] for s in (1, 2, 3)}
    rates = {}
    for s, members in by_stratum.items():
        for proposal in ("shared", "unchosen"):
            values = [accepted[proposal].get(qid) for qid in members]
            known = [value for value in values if value is not None]
            rates[f"{s}|{proposal}"] = {"accepted": sum(known), "n": len(known), "unresolved": len(values) - len(known)}
    h1 = paired(accepted["shared"], accepted["unchosen"], all_items, "greater")
    pairs = [(items[qid]["stratum"], accepted["shared"][qid] - accepted["unchosen"][qid]) for qid in all_items if accepted["shared"].get(qid) is not None and accepted["unchosen"].get(qid) is not None]
    observed = slope(pairs)
    rng = random.Random(2211)
    boots = sorted(slope([pairs[rng.randrange(len(pairs))] for _ in pairs]) for _ in range(10000))
    lower = boots[int(0.05 * 10000)]
    share_positive = sum(value <= 0 for value in boots) / len(boots)
    h2 = {"slope_points_per_stratum": round(100 * observed, 2), "one_sided_lower95_points": round(100 * lower, 2), "bootstrap_p_le_zero": share_positive, "n": len(pairs)}
    adjusted = holm({"h1": h1["exact_mcnemar_p"], "h2": max(share_positive, 1 / 10000)})
    h1["holm_p"] = adjusted["h1"]
    h2["holm_p"] = adjusted["h2"]
    h2["holds"] = lower > 0
    strata = {str(s): paired(accepted["shared"], accepted["unchosen"], members, "greater") for s, members in by_stratum.items()}
    harvest_items = [qid for qid in all_items if items[qid]["in_harvest"]]
    harvest_shared = [accepted["shared"].get(qid) for qid in harvest_items if accepted["shared"].get(qid) is not None]
    per_judge = {model: {f"{s}|{proposal}": {"correct": sum(votes[proposal][qid].get(model) == "CORRECT" for qid in members), "valid": sum(votes[proposal][qid].get(model) in ("CORRECT", "INCORRECT") for qid in members)} for s, members in by_stratum.items() for proposal in ("shared", "unchosen")} for model in PANEL}
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": {"inventory": len(requests), "admitted": len(rows), "parsed": parsed}, "rates": rates, "h1": h1, "h2": h2, "strata": strata, "harvest_shared": {"accepted": sum(harvest_shared), "n": len(harvest_shared)}, "per_judge": per_judge}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({key: result[key] for key in ("coverage", "rates", "h2", "harvest_shared")}, indent=1))
    print("h1", h1["n"], h1["left_accepted"], h1["right_accepted"], h1["difference_points"], h1["ci95_points"], h1["exact_mcnemar_p"], h1["holm_p"])
    for s, value in strata.items():
        print("stratum", s, value["n"], value["left_accepted"], value["right_accepted"], value["difference_points"], value["ci95_points"], value["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
