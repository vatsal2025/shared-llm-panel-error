import hashlib
import importlib.util
import json
import re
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


def original_key_verdicts(items):
    verdicts = {}
    with (ROOT / "eval/v2/r6_offbench/data/raw.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            parts = row["key"].split("|")
            if parts[0] != "pv" or parts[1] not in items or parts[2] != items[parts[1]]["key"]:
                continue
            verdicts.setdefault(parts[1], {})[parts[3]] = parsed_verdict(row.get("text"))
    return {qid: operational([votes.get(model) for model in PANEL]) for qid, votes in verdicts.items()}


def main():
    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    requests = json.loads((DATA / "main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(DATA / "collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        verdict = parsed_verdict(response_text(response)) if status == 200 and response else None
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = verdict
    accepted = {proposal: {qid: operational([judges.get(model) for model in PANEL]) for qid, judges in table.items()} for proposal, table in votes.items()}
    key = original_key_verdicts(items)
    result = {"script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "status": "post hoc, after the frozen analysis; key verdicts from the original collection", "key_available": sum(value is not None for value in key.values()), "by_stratum": {}}
    for stratum in (1, 2, 3):
        members = [qid for qid in sorted(items) if items[qid]["stratum"] == stratum]
        known = [qid for qid in members if key.get(qid) is not None]
        key_accepted = [qid for qid in known if key[qid] == 1]
        result["by_stratum"][str(stratum)] = {
            "n": len(members),
            "key_verified": len(known),
            "key_accepted": len(key_accepted),
            "key_acceptance_percent": round(100 * len(key_accepted) / len(known), 1) if known else None,
            "shared_vs_unchosen_when_key_accepted": paired(accepted["shared"], accepted["unchosen"], key_accepted, "greater"),
        }
    (DATA / "post_hoc_knowledge.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print("key verdicts available", result["key_available"])
    for stratum, value in result["by_stratum"].items():
        item = value["shared_vs_unchosen_when_key_accepted"]
        print(stratum, value["n"], value["key_verified"], value["key_acceptance_percent"], item["n"], item["left_accepted"], item["right_accepted"], item["difference_points"], item["ci95_points"], item["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
