import hashlib
import json
import random
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
ORIGINAL = ROOT / "eval/v2/r6_offbench"
WITHIN = ROOT / "eval/v2/r22_within_dose"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ORIGINAL))
import common
from collect import SYSTEM
from scoring import render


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
    names = ("eval/v2/r6_offbench/data/raw.jsonl", "eval/v2/r22_within_dose/data/items.json", "eval/v2/r22_within_dose/data/collection.sqlite3", "eval/v2/r22_within_dose/data/main_requests.json", "eval/v2/r9_evidence/data/caps.json")
    inputs = {name: digest((ROOT / name).read_bytes()) for name in names}
    within = json.loads((WITHIN / "data/items.json").read_text(encoding="utf-8"))
    done = {row["key"]: row["text"] for row in common.jl(ORIGINAL / "data/raw.jsonl") if row.get("text")}
    candidates, _ = common.candidates(done, None)
    by_qid = {candidate["qid"]: candidate for candidate in candidates}
    assert set(within) <= set(by_qid)
    items = {}
    requests = []
    for qid in sorted(within):
        candidate = by_qid[qid]
        assert candidate["key"] == within[qid]["key"]
        items[qid] = dict(within[qid], candidate={"question": candidate["question"], "options": candidate["options"], "fmt": candidate["fmt"], "meta": candidate.get("meta", {})})
        prompt = render(candidate)
        for model in common.PANEL:
            requests.append({"key": f"main|{qid}|answer|A|{model}", "qid": qid, "proposal": "answer", "letter": None, "condition": "A", "model": model, "route": route_for(qid, "answer", model), "system": SYSTEM, "prompt": prompt, "prompt_sha256": digest(prompt.encode("utf-8")), "max_completion_tokens": None})
    random.Random(2610).shuffle(requests)
    assert len({job["key"] for job in requests}) == len(requests)
    write("main_requests.json", requests)
    write("items.json", items)
    files = sorted(path for path in DATA.iterdir() if path.is_file() and path.suffix == ".json")
    write("prepared_manifest.json", {"original_inputs": inputs, "prepared_files": {path.name: digest(path.read_bytes()) for path in files}, "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "items": len(items), "total": len(requests), "outcomes_collected": False})
    print(json.dumps({"items": len(items), "requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
