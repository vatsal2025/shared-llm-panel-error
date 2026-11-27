import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
BELIEF = ROOT / "eval/v2/r26_panel_belief"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from collect import response_text
from scoring import extract

LABELS = ("answer2", "answer3")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def write(name, value):
    with (DATA / name).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def route_for(qid, letter, model):
    return "W3" if model == "kimi-k2-6" and int(digest(f"{qid}|{letter}|{model}".encode()), 16) % 2 else "primary"


def main():
    DATA.mkdir(exist_ok=True)
    if (DATA / "prepared_manifest.json").exists():
        raise ValueError("Prepared experiment already exists")
    names = ("eval/v2/r26_panel_belief/data/items.json", "eval/v2/r26_panel_belief/data/main_requests.json", "eval/v2/r26_panel_belief/data/collection.sqlite3", "eval/v2/r22_within_dose/data/collection.sqlite3", "eval/v2/r22_within_dose/data/main_requests.json", "eval/v2/r9_evidence/data/caps.json")
    inputs = {name: digest((ROOT / name).read_bytes()) for name in names}
    items = json.loads((BELIEF / "data/items.json").read_text(encoding="utf-8"))
    first_requests = json.loads((BELIEF / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(BELIEF / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    requests = []
    redrawn = 0
    for job in first_requests:
        status, response = rows.get(job["key"], (None, None))
        item = items[job["qid"]]
        first = extract(item["candidate"], response_text(response)) if status == 200 and response else None
        if first is None or first == item["shared"]:
            continue
        redrawn += 1
        for label in LABELS:
            requests.append(dict(job, key=f"main|{job['qid']}|{label}|A|{job['model']}", proposal=label, route=route_for(job["qid"], label, job["model"])))
    random.Random(3010).shuffle(requests)
    assert len({job["key"] for job in requests}) == len(requests)
    write("main_requests.json", requests)
    write("items.json", items)
    files = sorted(path for path in DATA.iterdir() if path.is_file() and path.suffix == ".json")
    write("prepared_manifest.json", {"original_inputs": inputs, "prepared_files": {path.name: digest(path.read_bytes()) for path in files}, "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "items": len(items), "redrawn_pairs": redrawn, "total": len(requests), "outcomes_collected": False})
    print(json.dumps({"items": len(items), "redrawn_pairs": redrawn, "requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
