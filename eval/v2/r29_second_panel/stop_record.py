import hashlib
import json
import sqlite3
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def main():
    database = sqlite3.connect(DATA / "collection.sqlite3")
    meta = dict(database.execute("SELECT key, value FROM metadata"))
    start = float(json.loads(meta["start:main"]))
    deadline = start + json.loads(meta["execution_config"])["seconds"]["main"]
    if time.time() < deadline:
        raise ValueError("Deadline has not elapsed")
    models = {}
    for model, admitted, ok, last in database.execute("SELECT model, COUNT(*), SUM(http_status = 200), MAX(admitted) FROM requests GROUP BY model"):
        models[model] = {"admitted": admitted, "http_200": ok, "last_admitted_at": last}
    record = {
        "stage": "main",
        "started_at": start,
        "deadline": deadline,
        "recorded_at": time.time(),
        "last_admission_at": max(value["last_admitted_at"] for value in models.values()),
        "reason": "collector process terminated by the host for low memory before the deadline; not restarted before the frozen deadline elapsed; protocol stopping rule applies and missing outcomes stay missing",
        "inventory": len(json.loads((DATA / "main_requests.json").read_text(encoding="utf-8"))),
        "per_model": models,
        "assumed_committed_usd": database.execute("SELECT COALESCE(SUM(charged), 0) FROM requests").fetchone()[0],
        "collection_sha256": hashlib.sha256((DATA / "collection.sqlite3").read_bytes()).hexdigest(),
    }
    with (DATA / "stop_record.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(record, indent=1) + "\n")
    print(json.dumps(record, indent=1))


if __name__ == "__main__":
    main()
