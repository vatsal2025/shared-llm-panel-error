import hashlib
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from analyze import operational, paired, PANEL
from collect import parsed_verdict, response_text


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def round19():
    requests = json.loads((HERE / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(HERE / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        verdict = parsed_verdict(response_text(response)) if status == 200 and response else None
        votes.setdefault((job["condition"], job["proposal"]), {}).setdefault(job["qid"], {})[job["model"]] = verdict
    return {cell: {qid: operational([judges.get(model) for model in PANEL]) for qid, judges in table.items()} for cell, table in votes.items()}


def main():
    audit_blob = (ROOT / "eval/v2/r9_evidence/data/source_audit.json").read_bytes()
    supported = set(json.loads(audit_blob)["uniquely_supported_harvest_ids"])
    votes_blob = (ROOT / "eval/v2/r9_evidence/data/panel_votes.json").read_bytes()
    panel = json.loads(votes_blob)
    table = json.loads((ROOT / "latest/human_assessment/returns/linkage_independent_pair_2026_10_25/linked_table.json").read_text(encoding="utf-8"))["items"]
    original = {proposal: {row["qid"]: row["proposals"][proposal]["outcomes"]["historical_bare"]["accepted"] for row in table} for proposal in ("camo", "key", "rand")}
    contemporaneous = {proposal: {qid: value["operational"] for qid, value in panel["B_" + proposal].items()} for proposal in ("camo", "key", "rand")}
    current = round19()
    qids = sorted(current[("B", "camo")])
    groups = {"unique_key_supported": [q for q in qids if q in supported], "other": [q for q in qids if q not in supported]}
    result = {"source_audit_sha256": digest(audit_blob), "panel_votes_sha256": digest(votes_blob), "script_sha256": digest(Path(__file__).read_bytes()), "groups": {}}
    for name, items in groups.items():
        result["groups"][name] = {"n": len(items), "original_camo_vs_key": paired(original["camo"], original["key"], items, "two"), "contemporaneous_camo_vs_key": paired(contemporaneous["camo"], contemporaneous["key"], items, "two"), "control_camo_vs_key": paired(current[("B", "camo")], current[("B", "key")], items, "two"), "control_camo_vs_plaus": paired(current[("B", "camo")], current[("B", "plaus")], items, "greater"), "control_camo_vs_rand": paired(current[("B", "camo")], current[("B", "rand")], items, "greater")}
    (HERE / "data/key_support_sensitivity.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    for name, value in result["groups"].items():
        print(name, value["n"], {k: (v["left_accepted"], v["right_accepted"], v["difference_points"], round(v["exact_mcnemar_p"], 4)) for k, v in value.items() if k != "n"})


if __name__ == "__main__":
    main()
