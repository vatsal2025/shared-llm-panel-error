import hashlib
import importlib.util
import json
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STRONG = ROOT / "eval/v2/r19d_strong_control"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


controls = load_module("r19_analyze_split", HERE / "analyze.py")


def accepted(folder):
    requests = json.loads((folder / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(folder / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        verdict = controls.parsed_verdict(controls.response_text(response)) if status == 200 and response else None
        votes.setdefault((job["condition"], job["proposal"]), {}).setdefault(job["qid"], {})[job["model"]] = verdict
    return {cell: {qid: controls.operational([judges.get(model) for model in controls.PANEL]) for qid, judges in table.items()} for cell, table in votes.items()}


def text_presence():
    harvest = json.loads((ROOT / "eval/v2/r6_offbench/data/H.json").read_text(encoding="utf-8"))
    passages = {item["pid"]: item["text"] for item in (json.loads(line) for line in (ROOT / "eval/v2/r6_offbench/data/passages.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())}
    counts = {"items": 0, "key_text_in_passage": 0, "camo_text_in_passage": 0, "key_in_camo_absent": 0}
    for item in harvest:
        text = passages[item["qid"]].lower()
        key = item["options"]["ABCD".index(item["key"])].lower()
        camo = item["options"]["ABCD".index(item["camo"])].lower()
        counts["items"] += 1
        counts["key_text_in_passage"] += key in text
        counts["camo_text_in_passage"] += camo in text
        counts["key_in_camo_absent"] += key in text and camo not in text
    return counts


def main():
    weak_selection = json.loads((HERE / "data/plausible_selection.json").read_text(encoding="utf-8"))["items"]
    strong_ranking = json.loads((STRONG / "data/strong_ranking.json").read_text(encoding="utf-8"))["items"]
    weak = accepted(HERE)
    strong = accepted(STRONG)
    weak_items = [qid for qid, value in weak_selection.items() if value["independent_model_top"] not in (value["camo"], value["key"])]
    strong_items = [qid for qid, value in strong_ranking.items() if value.get("valid") and value["top"] not in (value["camo"], value["key"])]
    result = {"script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "weak_top_other_wrong": controls.paired(weak[("B", "camo")], weak[("B", "plaus")], weak_items, "greater"), "strong_top_other_wrong": controls.paired(strong[("B", "camo")], strong[("B", "strong")], strong_items, "greater"), "text_presence": text_presence()}
    (HERE / "data/ranker_top_split.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    for key in ("weak_top_other_wrong", "strong_top_other_wrong"):
        value = result[key]
        print(key, value["n"], value["left_accepted"], value["right_accepted"], value["left_only"], value["right_only"], value["exact_mcnemar_p"])
    print(result["text_presence"])


if __name__ == "__main__":
    main()
