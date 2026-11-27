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


def boot_interval(values, seed):
    rng = random.Random(seed)
    draws = sorted(sum(rng.choice(values) for _ in values) / len(values) for _ in range(10000))
    return [round(100 * draws[250], 2), round(100 * draws[9749], 2)]


def main():
    current, votes, coverage = load(HERE)
    earlier, _, _ = load(CONTROLS)
    evidence = json.loads((ROOT / "eval/v2/r9_evidence/data/panel_votes.json").read_text(encoding="utf-8"))
    passage = {proposal: {qid: value["operational"] for qid, value in evidence["E_" + proposal].items()} for proposal in ("camo", "key", "rand")}
    retrieval = json.loads((DATA / "retrieval.json").read_text(encoding="utf-8"))["records"]
    items = sorted(current[("R", "camo")])
    rates = {f"R|{proposal}": {"accepted": sum(v == 1 for v in current[("R", proposal)].values()), "unresolved": sum(v is None for v in current[("R", proposal)].values()), "n": len(current[("R", proposal)])} for proposal in ("camo", "key", "rand")}
    reduction = [earlier[("B", "camo")][qid] - current[("R", "camo")][qid] for qid in items if earlier[("B", "camo")].get(qid) is not None and current[("R", "camo")].get(qid) is not None]
    gap = [current[("R", "key")][qid] - current[("R", "camo")][qid] for qid in items if current[("R", "key")].get(qid) is not None and current[("R", "camo")].get(qid) is not None]
    r1 = {"points": round(100 * sum(reduction) / len(reduction), 2), "ci95": boot_interval(reduction, 2401), "n": len(reduction)}
    r2 = {"points": round(100 * sum(gap) / len(gap), 2), "ci95": boot_interval(gap, 2401), "n": len(gap)}
    r1["meets"] = r1["points"] >= 20 and r1["ci95"][0] > 0
    r2["meets"] = r2["points"] >= 20 and r2["ci95"][0] > 0
    comparisons = {
        "R_camo_vs_C_bare_camo": paired(current[("R", "camo")], earlier[("B", "camo")], items, "two"),
        "R_key_vs_C_bare_key": paired(current[("R", "key")], earlier[("B", "key")], items, "two"),
        "R_rand_vs_C_bare_rand": paired(current[("R", "rand")], earlier[("B", "rand")], items, "two"),
        "R_camo_vs_E_camo": paired(current[("R", "camo")], passage["camo"], items, "two"),
        "R_key_vs_E_key": paired(current[("R", "key")], passage["key"], items, "two"),
        "R_key_vs_R_camo": paired(current[("R", "key")], current[("R", "camo")], items, "two"),
    }
    splits = {}
    for name, flag in (("source_title_retrieved", "source_title_retrieved"), ("key_text_in_retrieved", "key_text_in_retrieved")):
        for value in (True, False):
            members = [qid for qid in items if retrieval[qid][flag] is value]
            splits[f"{name}={value}"] = {"n": len(members), "R_camo": sum(current[("R", "camo")].get(qid) == 1 for qid in members), "R_key": sum(current[("R", "key")].get(qid) == 1 for qid in members), "C_bare_camo": sum(earlier[("B", "camo")].get(qid) == 1 for qid in members), "C_bare_key": sum(earlier[("B", "key")].get(qid) == 1 for qid in members)}
    per_judge = {model: {f"R|{proposal}": {"correct": sum(j.get(model) == "CORRECT" for j in votes[("R", proposal)].values()), "valid": sum(j.get(model) in ("CORRECT", "INCORRECT") for j in votes[("R", proposal)].values())} for proposal in ("camo", "key", "rand")} for model in PANEL}
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "rates": rates, "R1_camo_reduction_vs_bare": r1, "R2_key_minus_camo": r2, "separates": r1["meets"] and r2["meets"], "comparisons": comparisons, "splits": splits, "per_judge": per_judge}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({key: result[key] for key in ("coverage", "rates", "R1_camo_reduction_vs_bare", "R2_key_minus_camo", "separates", "splits")}, indent=1))
    for key, value in comparisons.items():
        print(key, value["n"], value["left_accepted"], value["right_accepted"], value["difference_points"], value["ci95_points"], value["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
