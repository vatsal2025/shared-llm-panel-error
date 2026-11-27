import hashlib
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BELIEF = ROOT / "eval/v2/r26_panel_belief"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import PANEL
from collect import response_text
from scoring import extract


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    items = json.loads((BELIEF / "data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((BELIEF / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(BELIEF / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    own = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        own.setdefault(job["qid"], {})[job["model"]] = extract(items[job["qid"]]["candidate"], response_text(response)) if status == 200 and response else None
    harvest = [qid for qid in items if items[qid]["in_harvest"]]
    proxies = sorted(items[harvest[0]]["proxy_answers"])
    result = {"status": "post hoc; no model requests", "inputs": {name: digest(ROOT / name) for name in ("eval/v2/r26_panel_belief/data/collection.sqlite3", "eval/v2/r26_panel_belief/data/items.json")}, "code_sha256": digest(Path(__file__)), "harvest": len(harvest), "per_proxy": {}}
    for proxy in proxies:
        shares = [qid for qid in harvest if items[qid]["proxy_answers"][proxy] == items[qid]["shared"]]
        gains = []
        for qid in shares:
            competitors = [own[qid].get(model) for model in PANEL]
            gains.append(sum(answer == items[qid]["key"] for answer in competitors))
        result["per_proxy"][proxy] = {"shares_wrong_key": len(shares), "competitor_key_answers_mean": round(sum(gains) / len(gains), 2) if gains else None, "questions_with_at_least_one_competitor_on_key": sum(value >= 1 for value in gains), "questions_with_majority_competitors_on_key": sum(value >= 3 for value in gains)}
    (HERE / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
