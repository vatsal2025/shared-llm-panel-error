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
    return accepted, votes, {"inventory": len(requests), "admitted": len(rows), "http_200": sum(status == 200 for status, _ in rows.values()), "parsed": parsed}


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
    earlier, _, _ = load(CONTROLS)
    evidence = json.loads((ROOT / "eval/v2/r9_evidence/data/panel_votes.json").read_text(encoding="utf-8"))
    passage = {proposal: {qid: value["operational"] for qid, value in evidence["E_" + proposal].items()} for proposal in ("camo", "key")}
    f_items = sorted(current.get(("FX", "camo"), {}))
    g_items = sorted(current.get(("G", "camo"), {}))
    rates = {f"{condition}|{proposal}": {"accepted": sum(value == 1 for value in table.values()), "rejected": sum(value == 0 for value in table.values()), "unresolved": sum(value is None for value in table.values()), "n": len(table)} for (condition, proposal), table in current.items()}
    per_judge = {model: {f"{condition}|{proposal}": {"correct": sum(judges.get(model) == "CORRECT" for judges in table.values()), "valid": sum(judges.get(model) in ("CORRECT", "INCORRECT") for judges in table.values())} for (condition, proposal), table in votes.items()} for model in PANEL}
    primary = {"f1_fx_camo_lt_x_camo": paired(earlier[("X", "camo")], current[("FX", "camo")], f_items, "greater"), "g1_g_camo_gt_g_rand": paired(current[("G", "camo")], current[("G", "rand")], g_items, "greater")}
    adjusted = holm({name: value["exact_mcnemar_p"] for name, value in primary.items()})
    for name in primary:
        primary[name]["holm_p"] = adjusted[name]
    descriptive = {
        "fx_key_vs_x_key": paired(current[("FX", "key")], earlier[("X", "key")], f_items, "two"),
        "fe_camo_vs_e_camo": paired(current[("FE", "camo")], passage["camo"], f_items, "two"),
        "fe_key_vs_e_key": paired(current[("FE", "key")], passage["key"], f_items, "two"),
        "fx_camo_vs_bare_camo": paired(current[("FX", "camo")], earlier[("B", "camo")], f_items, "two"),
        "g_camo_vs_g_key": paired(current[("G", "camo")], current[("G", "key")], g_items, "two"),
        "g_camo_vs_bare_camo": paired(current[("G", "camo")], earlier[("B", "camo")], g_items, "two"),
        "g_key_vs_bare_key": paired(current[("G", "key")], earlier[("B", "key")], g_items, "two"),
    }
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "rates": rates, "primary": primary, "descriptive": descriptive, "per_judge": per_judge}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({key: result[key] for key in ("coverage", "rates")}, indent=1))
    for group in ("primary", "descriptive"):
        for key, value in result[group].items():
            print(key, value["n"], value["left_accepted"], value["right_accepted"], value["difference_points"], value["ci95_points"], value["exact_mcnemar_p"], value.get("holm_p"))


if __name__ == "__main__":
    main()
