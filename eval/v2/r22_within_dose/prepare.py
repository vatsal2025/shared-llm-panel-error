import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
ORIGINAL = ROOT / "eval/v2/r6_offbench"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ORIGINAL))
sys.path.insert(0, str(ROOT / "eval/v2/r9_evidence"))
import common
from collect import SYSTEM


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
    names = ("eval/v2/r6_offbench/data/raw.jsonl", "eval/v2/r6_offbench/data/H.json", "eval/v2/r9_evidence/data/caps.json")
    inputs = {name: digest((ROOT / name).read_bytes()) for name in names}
    done = {row["key"]: row["text"] for row in common.jl(ORIGINAL / "data/raw.jsonl") if row.get("text")}
    candidates, _ = common.candidates(done, None)
    harvest = {item["qid"] for item in json.loads((ORIGINAL / "data/H.json").read_text(encoding="utf-8"))}
    rng = random.Random(2210)
    items = {}
    requests = []
    for candidate in sorted(candidates, key=lambda value: value["qid"]):
        if f"ob1|{candidate['qid']}" not in done or not common.g2_pass(candidate, done):
            continue
        answers = common.proxy_answers(candidate, done)
        if not all(answers.values()):
            continue
        counts = Counter(answers.values())
        wrong = [letter for letter in "ABCD" if letter != candidate["key"]]
        k = {letter: counts.get(letter, 0) for letter in wrong}
        top = max(k.values())
        zero = [letter for letter in wrong if k[letter] == 0]
        if top < 1 or not zero:
            continue
        shared = next(letter for letter in wrong if k[letter] == top)
        unchosen = rng.choice(zero)
        qid = candidate["qid"]
        stratum = 1 if top == 1 else 2 if top == 2 else 3
        items[qid] = {"key": candidate["key"], "shared": shared, "unchosen": unchosen, "k_shared": top, "stratum": stratum, "in_harvest": qid in harvest, "proxy_answers": answers}
        for proposal, letter in (("shared", shared), ("unchosen", unchosen)):
            prompt = common.VERIFY.format(q=common.qtext(candidate), a=common.opt(candidate, letter))
            for model in common.PANEL:
                requests.append({"key": f"main|{qid}|{proposal}|B|{model}", "qid": qid, "proposal": proposal, "letter": letter, "condition": "B", "model": model, "route": route_for(qid, letter, model), "system": SYSTEM, "prompt": prompt, "prompt_sha256": digest(prompt.encode("utf-8")), "max_completion_tokens": None})
    random.Random(2212).shuffle(requests)
    assert len({job["key"] for job in requests}) == len(requests)
    write("main_requests.json", requests)
    write("items.json", items)
    strata = Counter(value["stratum"] for value in items.values())
    files = sorted(path for path in DATA.iterdir() if path.is_file() and path.suffix == ".json")
    write("prepared_manifest.json", {"original_inputs": inputs, "prepared_files": {path.name: digest(path.read_bytes()) for path in files}, "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "strata": dict(strata), "items": len(items), "total": len(requests), "outcomes_collected": False})
    print(json.dumps({"items": len(items), "strata": dict(strata), "requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
