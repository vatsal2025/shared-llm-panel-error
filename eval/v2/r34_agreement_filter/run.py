import hashlib
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BELIEF = ROOT / "eval/v2/r26_panel_belief"
AUDIT = ROOT / "eval/v2/r32_dose_audit/data/analysis.json"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import PANEL
from collect import response_text
from scoring import extract

THRESHOLD = 0.5
STRATA = (1, 2, 3)
LABELS = ("key", "shared", "unchosen")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    items = json.loads((BELIEF / "data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((BELIEF / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(BELIEF / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    answers = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        answers.setdefault(job["qid"], {})[job["model"]] = extract(items[job["qid"]]["candidate"], response_text(response)) if status == 200 and response else None
    kept = {}
    for qid, item in items.items():
        votes = [answers.get(qid, {}).get(model) for model in PANEL]
        for label in LABELS:
            ratio = sum(vote == item[label] for vote in votes) / len(PANEL)
            kept[(qid, label)] = ratio >= THRESHOLD
    table = {}
    for s in STRATA:
        members = [qid for qid in items if items[qid]["stratum"] == s]
        table[str(s)] = {"n": len(members), **{label: sum(kept[(qid, label)] for qid in members) for label in LABELS}}
    total = {"n": len(items), **{label: sum(kept[(qid, label)] for qid in items) for label in LABELS}}
    harvest = [qid for qid in items if items[qid]["in_harvest"]]
    harvest_table = {"n": len(harvest), **{label: sum(kept[(qid, label)] for qid in harvest) for label in LABELS}}
    result = {"status": "post hoc; no model requests; applies the default agreement-filter rule of a released benchmark-building tool (keep a labeled item when at least half of the filter models' own answers match the label) to the frozen r26 own answers of the five panel judges", "rule": {"threshold": THRESHOLD, "denominator": "all configured models, unparsed answers count as non-matching", "models": PANEL}, "inputs": {name: digest(ROOT / name) for name in ("eval/v2/r26_panel_belief/data/collection.sqlite3", "eval/v2/r26_panel_belief/data/items.json")}, "code_sha256": digest(Path(__file__)), "by_stratum": table, "all": total, "harvest": harvest_table}
    if AUDIT.exists():
        result["note"] = "clear-key subset not recomputed here"
    (HERE / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
