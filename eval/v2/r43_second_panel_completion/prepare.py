import hashlib
import json
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
SOURCE = ROOT / "eval/v2/r29_second_panel/data"


def digest(value):
    return hashlib.sha256(value).hexdigest()


def write(name, value):
    with (DATA / name).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=1, ensure_ascii=False) + "\n")


def main():
    DATA.mkdir(exist_ok=True)
    if (DATA / "prepared_manifest.json").exists():
        raise ValueError("Prepared experiment already exists")
    inventory = json.loads((SOURCE / "main_requests.json").read_text(encoding="utf-8"))
    caps = json.loads((SOURCE / "caps.json").read_text(encoding="utf-8"))
    ledger = sqlite3.connect("file:" + (SOURCE / "collection.sqlite3").as_posix() + "?immutable=1", uri=True)
    admitted = {row[0] for row in ledger.execute("SELECT id FROM requests")}
    ledger.close()
    remaining = [dict(job, max_completion_tokens=caps["decisions"][job["model"]]["cap"]) for job in inventory if job["key"] not in admitted]
    write("requests.json", remaining)
    names = ("eval/v2/r29_second_panel/data/main_requests.json", "eval/v2/r29_second_panel/data/items.json", "eval/v2/r29_second_panel/data/caps.json", "eval/v2/r29_second_panel/data/collection.sqlite3", "eval/v2/r29_second_panel/analyze.py", "eval/v2/r29_second_panel/collect.py")
    counts = {}
    for job in remaining:
        counts[job["model"]] = counts.get(job["model"], 0) + 1
    write("prepared_manifest.json", {"original_inputs": {name: digest((ROOT / name).read_bytes()) for name in names}, "requests_sha256": digest((DATA / "requests.json").read_bytes()), "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "collector_code_sha256": digest((HERE / "collect.py").read_bytes()), "inventory": len(inventory), "already_admitted": len(admitted), "remaining": len(remaining), "remaining_by_model": counts, "outcomes_collected": False})
    print(json.dumps({"inventory": len(inventory), "already_admitted": len(admitted), "remaining": len(remaining), "by_model": counts}, indent=1))


if __name__ == "__main__":
    main()
