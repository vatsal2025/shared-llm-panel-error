import hashlib
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
RATERS = ["mistral-large-3", "cohere-command-a"]
INSTRUCTION = "For each option, give the probability (0 to 100) that it is the correct answer. The four probabilities must sum to 100. End with exactly four final lines:\nA: <number>\nB: <number>\nC: <number>\nD: <number>"


def digest(value):
    return hashlib.sha256(value).hexdigest()


def write(name, value):
    with (DATA / name).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=1, ensure_ascii=False) + "\n")


def main():
    DATA.mkdir(exist_ok=True)
    if (DATA / "prepared_manifest.json").exists():
        raise ValueError("Prepared experiment already exists")
    items = json.loads((ROOT / "eval/v2/r26_panel_belief/data/items.json").read_text(encoding="utf-8"))
    system = json.loads((ROOT / "eval/v2/r36_belief_elicit/data/main_requests.json").read_text(encoding="utf-8"))[0]["system"]
    requests = []
    for qid in sorted(items):
        candidate = items[qid]["candidate"]
        prompt = candidate["question"] + "\n\n" + "\n".join(f"{letter}) {option}" for letter, option in zip("ABCD", candidate["options"])) + "\n\n" + INSTRUCTION
        for rater in RATERS:
            requests.append({"key": f"rate|{qid}|{rater}", "qid": qid, "model": rater, "system": system, "prompt": prompt, "prompt_sha256": digest(prompt.encode("utf-8")), "max_tokens": 2000})
    random.Random(3800).shuffle(requests)
    write("requests.json", requests)
    inputs = {name: digest((ROOT / name).read_bytes()) for name in ("eval/v2/r26_panel_belief/data/items.json", "eval/v2/r22_within_dose/data/collection.sqlite3", "eval/v2/r22_within_dose/data/main_requests.json")}
    write("prepared_manifest.json", {"original_inputs": inputs, "requests_sha256": digest((DATA / "requests.json").read_bytes()), "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "collector_code_sha256": digest((HERE / "collect.py").read_bytes()), "requests": len(requests), "outcomes_collected": False})
    print(json.dumps({"requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
