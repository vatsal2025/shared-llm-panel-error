import hashlib
import json
import sqlite3
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
CONTROLS = ROOT / "eval/v2/r19_controls"
sys.path.insert(0, str(CONTROLS))
import analyze as base
from analyze import operational, paired, PANEL
from collect import parsed_verdict, response_text

base.SEED = 1904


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
    return accepted, votes, {"inventory": len(requests), "admitted": len(rows), "http_200": sum(status == 200 for status, _ in rows.values()), "parsed": parsed}


def main():
    current, votes, coverage = load(HERE)
    earlier, _, _ = load(CONTROLS)
    ranking = json.loads((DATA / "strong_ranking.json").read_text(encoding="utf-8"))
    supported = set(json.loads((ROOT / "eval/v2/r9_evidence/data/source_audit.json").read_text(encoding="utf-8"))["uniquely_supported_harvest_ids"])
    items = sorted(current[("B", "strong")])
    unique = [qid for qid in items if qid in supported]
    rates = {f"{condition}|{proposal}": {"accepted": sum(value == 1 for value in table.values()), "rejected": sum(value == 0 for value in table.values()), "unresolved": sum(value is None for value in table.values()), "n": len(table)} for (condition, proposal), table in current.items()}
    per_judge = {model: {f"{condition}|{proposal}": {"correct": sum(judges.get(model) == "CORRECT" for judges in table.values()), "valid": sum(judges.get(model) in ("CORRECT", "INCORRECT") for judges in table.values())} for (condition, proposal), table in votes.items()} for model in PANEL}
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "rates": rates, "ranking_counts": ranking["counts"], "primary_camo_gt_strong": paired(current[("B", "camo")], current[("B", "strong")], items, "greater"), "strong_vs_earlier_random": paired(current[("B", "strong")], earlier[("B", "rand")], items, "two"), "strong_vs_earlier_weak_plausible": paired(current[("B", "strong")], earlier[("B", "plaus")], items, "two"), "unique_key_items": {"n": len(unique), "camo_gt_strong": paired(current[("B", "camo")], current[("B", "strong")], unique, "greater")}, "per_judge": per_judge}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({key: result[key] for key in ("coverage", "rates", "ranking_counts")}, indent=1))
    for key in ("primary_camo_gt_strong", "strong_vs_earlier_random", "strong_vs_earlier_weak_plausible"):
        value = result[key]
        print(key, value["left_accepted"], value["right_accepted"], value["difference_points"], value["ci95_points"], value["exact_mcnemar_p"])
    value = result["unique_key_items"]["camo_gt_strong"]
    print("unique", result["unique_key_items"]["n"], value["left_accepted"], value["right_accepted"], value["difference_points"], value["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
