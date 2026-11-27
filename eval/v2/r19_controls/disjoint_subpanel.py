import hashlib
import importlib.util
import json
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SUBPANEL = ("deepseek-v3-2", "kimi-k2-6")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


controls = load_module("r19_analyze_disjoint", HERE / "analyze.py")


def both_accept(folder):
    requests = json.loads((folder / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(folder / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        verdict = controls.parsed_verdict(controls.response_text(response)) if status == 200 and response else None
        votes.setdefault((job["condition"], job["proposal"]), {}).setdefault(job["qid"], {})[job["model"]] = verdict
    result = {}
    for cell, table in votes.items():
        result[cell] = {}
        for qid, judges in table.items():
            pair = [judges.get(model) for model in SUBPANEL]
            result[cell][qid] = None if any(vote not in ("CORRECT", "INCORRECT") for vote in pair) else int(all(vote == "CORRECT" for vote in pair))
    return result


def main():
    weak = both_accept(HERE)
    strong = both_accept(ROOT / "eval/v2/r19d_strong_control")
    weak_items = sorted(weak[("B", "camo")])
    strong_items = sorted(strong[("B", "camo")])
    result = {
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "subpanel": list(SUBPANEL),
        "rule": "accepted only when both judges return CORRECT; missing or unparsed verdict makes the item unavailable",
        "camo_vs_key": controls.paired(weak[("B", "camo")], weak[("B", "key")], weak_items, "two"),
        "camo_vs_plaus": controls.paired(weak[("B", "camo")], weak[("B", "plaus")], weak_items, "greater"),
        "camo_vs_rand": controls.paired(weak[("B", "camo")], weak[("B", "rand")], weak_items, "greater"),
        "camo_vs_strong": controls.paired(strong[("B", "camo")], strong[("B", "strong")], strong_items, "greater"),
    }
    (HERE / "data/disjoint_subpanel.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
