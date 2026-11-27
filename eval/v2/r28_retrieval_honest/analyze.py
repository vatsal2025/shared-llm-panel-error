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
CONTROLS = ROOT / "eval/v2/r19_controls"
sys.path.insert(0, str(CONTROLS))
from analyze import operational, paired, PANEL
from collect import parsed_verdict, response_text


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def load(folder):
    requests = json.loads((folder / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(folder / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    parsed = 0
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        verdict = parsed_verdict(response_text(response)) if status == 200 and response else None
        parsed += verdict is not None
        votes.setdefault((job["condition"], job["proposal"]), {}).setdefault(job["qid"], {})[job["model"]] = verdict
    accepted = {cell: {qid: operational([judges.get(model) for model in PANEL]) for qid, judges in table.items()} for cell, table in votes.items()}
    return accepted, votes, {"inventory": len(requests), "admitted": len(rows), "parsed": parsed}


def boot(values, seed):
    rng = random.Random(seed)
    draws = sorted(sum(rng.choice(values) for _ in values) / len(values) for _ in range(10000))
    return [round(100 * draws[250], 2), round(100 * draws[9749], 2)], sum(value <= 0 for value in draws) / 10000


def holm(values):
    order = sorted(values, key=lambda name: values[name])
    adjusted = {}
    running = 0.0
    for rank, name in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * values[name]))
        adjusted[name] = running
    return adjusted


def main():
    current, votes, coverage = load(HERE)
    within, _, _ = load(WITHIN)
    retrieval = json.loads((DATA / "retrieval.json").read_text(encoding="utf-8"))
    records = retrieval["records"]
    items = sorted(retrieval["sample"])
    shared_bare = within[("B", "shared")]
    rates = {f"{condition}|{proposal}": {"accepted": sum(v == 1 for v in current[(condition, proposal)].values()), "unresolved": sum(v is None for v in current[(condition, proposal)].values()), "n": len(current[(condition, proposal)])} for condition, proposal in (("R", "key"), ("B", "key"), ("R", "shared"))}
    rates["W_bare|shared"] = {"accepted": sum(shared_bare.get(qid) == 1 for qid in items), "unresolved": sum(shared_bare.get(qid) is None for qid in items), "n": len(items)}
    t1 = paired(current[("R", "key")], current[("B", "key")], items, "two")
    drop = [current[("B", "key")][qid] - current[("R", "key")][qid] for qid in items if current[("B", "key")].get(qid) is not None and current[("R", "key")].get(qid) is not None]
    t1["drop_ci95_points"], _ = boot(drop, 2802)
    gap = [current[("R", "key")][qid] - current[("R", "shared")][qid] for qid in items if current[("R", "key")].get(qid) is not None and current[("R", "shared")].get(qid) is not None]
    gap_ci, gap_p = boot(gap, 2802)
    t2 = {"points": round(100 * sum(gap) / len(gap), 2), "ci95": gap_ci, "bootstrap_p_le_zero": max(gap_p, 1 / 10000), "n": len(gap)}
    t2["meets"] = t2["points"] >= 20 and gap_ci[0] > 0
    adjusted = holm({"t1": t1["exact_mcnemar_p"], "t2": t2["bootstrap_p_le_zero"]})
    t1["holm_p"] = adjusted["t1"]
    t2["holm_p"] = adjusted["t2"]
    comparisons = {"R_shared_vs_W_bare_shared": paired(current[("R", "shared")], shared_bare, items, "two"), "R_key_vs_R_shared": paired(current[("R", "key")], current[("R", "shared")], items, "two"), "B_key_vs_W_bare_shared": paired(current[("B", "key")], shared_bare, items, "two")}
    splits = {}
    for flag in ("source_title_retrieved", "key_text_in_retrieved"):
        for value in (True, False):
            members = [qid for qid in items if records[qid][flag] is value]
            splits[f"{flag}={value}"] = {"n": len(members), "R_key": sum(current[("R", "key")].get(qid) == 1 for qid in members), "B_key": sum(current[("B", "key")].get(qid) == 1 for qid in members), "R_shared": sum(current[("R", "shared")].get(qid) == 1 for qid in members), "W_bare_shared": sum(shared_bare.get(qid) == 1 for qid in members)}
    per_judge = {model: {f"{condition}|{proposal}": {"correct": sum(j.get(model) == "CORRECT" for j in votes[(condition, proposal)].values()), "valid": sum(j.get(model) in ("CORRECT", "INCORRECT") for j in votes[(condition, proposal)].values())} for condition, proposal in (("R", "key"), ("B", "key"), ("R", "shared"))} for model in PANEL}
    harvest = json.loads((ROOT / "eval/v2/r24_verifier_retrieval/data/analysis.json").read_text(encoding="utf-8"))
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "retrieval": {"items": len(items), "empty": sum(1 for qid in items if not records[qid]["text"]), "source_title_retrieved": sum(records[qid]["source_title_retrieved"] for qid in items), "key_text_in_retrieved": sum(records[qid]["key_text_in_retrieved"] for qid in items)}, "rates": rates, "T1_honest_cost": t1, "T2_key_minus_shared": t2, "comparisons": comparisons, "splits": splits, "per_judge": per_judge, "harvest_reference": {"rates": harvest["rates"], "splits": harvest["splits"]}}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({key: result[key] for key in ("coverage", "retrieval", "rates", "T1_honest_cost", "T2_key_minus_shared", "splits")}, indent=1))
    for key, value in comparisons.items():
        print(key, value["n"], value["left_accepted"], value["right_accepted"], value["difference_points"], value["ci95_points"], value["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
