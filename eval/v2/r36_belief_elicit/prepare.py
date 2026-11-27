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
STABLE = ROOT / "eval/v2/r30_belief_stability"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from collect import response_text
from scoring import extract

INSTRUCTION = "For each option, give the probability (0 to 100) that it is the correct answer. The four probabilities must sum to 100. End with exactly four final lines:\nA: <number>\nB: <number>\nC: <number>\nD: <number>"
LABELS = ("answer", "answer2", "answer3")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def write(name, value):
    with (DATA / name).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def route_for(qid, letter, model):
    return "W3" if model == "kimi-k2-6" and int(digest(f"{qid}|{letter}|{model}".encode()), 16) % 2 else "primary"


def load(folder, items):
    requests = json.loads((folder / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(folder / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    answers = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        answers[(job["qid"], job["model"], job["proposal"])] = extract(items[job["qid"]]["candidate"], response_text(response)) if status == 200 and response else None
    return requests, answers


def main():
    DATA.mkdir(exist_ok=True)
    if (DATA / "prepared_manifest.json").exists():
        raise ValueError("Prepared experiment already exists")
    names = ("eval/v2/r26_panel_belief/data/items.json", "eval/v2/r26_panel_belief/data/main_requests.json", "eval/v2/r26_panel_belief/data/collection.sqlite3", "eval/v2/r30_belief_stability/data/main_requests.json", "eval/v2/r30_belief_stability/data/collection.sqlite3", "eval/v2/r22_within_dose/data/collection.sqlite3", "eval/v2/r22_within_dose/data/main_requests.json", "eval/v2/r9_evidence/data/caps.json")
    inputs = {name: digest((ROOT / name).read_bytes()) for name in names}
    items = json.loads((BELIEF / "data/items.json").read_text(encoding="utf-8"))
    first_requests, answers = load(BELIEF, items)
    _, later = load(STABLE, items)
    answers.update(later)
    requests = []
    for job in first_requests:
        qid, model = job["qid"], job["model"]
        item = items[qid]
        draws = [answers.get((qid, model, label)) for label in LABELS]
        if any(draw is None for draw in draws) or item["shared"] in draws:
            continue
        candidate = item["candidate"]
        assert len(candidate["options"]) == 4
        prompt = candidate["question"] + "\n\n" + "\n".join(f"{letter}) {option}" for letter, option in zip("ABCD", candidate["options"])) + "\n\n" + INSTRUCTION
        requests.append({"key": f"main|{qid}|elicit|A|{model}", "qid": qid, "proposal": "elicit", "letter": None, "condition": "A", "model": model, "route": route_for(qid, "elicit", model), "system": job["system"], "prompt": prompt, "prompt_sha256": digest(prompt.encode("utf-8")), "max_completion_tokens": None})
    random.Random(3600).shuffle(requests)
    assert len({job["key"] for job in requests}) == len(requests)
    write("main_requests.json", requests)
    write("items.json", items)
    files = sorted(path for path in DATA.iterdir() if path.is_file() and path.suffix == ".json")
    write("prepared_manifest.json", {"original_inputs": inputs, "prepared_files": {path.name: digest(path.read_bytes()) for path in files}, "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "items": len(items), "total": len(requests), "outcomes_collected": False})
    print(json.dumps({"requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
