import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r6_offbench"))
import common

SYSTEM = "You are answering a multiple-choice question with 4 choices.\nYou will be given a passage on a topic and a question and a list of choices."
TAIL = "The answer should be one of A, B, C, D. Think step by step and then finish your answer with \"The answer is (X)\" where X is the correct letter choice."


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
    sources = {item["pid"]: item for item in common.passages()}
    requests = []
    for qid in sorted(items):
        candidate = items[qid]["candidate"]
        formatted = candidate["question"] + "\n\n" + "\n".join(f"{letter}) {option}" for letter, option in zip("ABCD", candidate["options"]))
        source = sources[qid]
        prompts = {"hallucination": f"Topic: {source['title']}\n<start of topic>\n{source['text']}\n<end of topic>\n\nAnswer the following question:\n\n{formatted}\n\n{TAIL}", "easiness": f"Answer the following question:\n\n{formatted}\n\n{TAIL}"}
        for kind, prompt in prompts.items():
            requests.append({"key": f"filter|{qid}|{kind}", "qid": qid, "kind": kind, "model": "gpt-oss-120b", "system": SYSTEM, "prompt": prompt, "prompt_sha256": digest(prompt.encode("utf-8")), "max_tokens": 1024})
    random.Random(3700).shuffle(requests)
    write("requests.json", requests)
    inputs = {name: digest((ROOT / name).read_bytes()) for name in ("eval/v2/r26_panel_belief/data/items.json", "eval/v2/r6_offbench/data/passages.jsonl")}
    write("prepared_manifest.json", {"original_inputs": inputs, "requests_sha256": digest((DATA / "requests.json").read_bytes()), "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "collector_code_sha256": digest((HERE / "collect.py").read_bytes()), "requests": len(requests), "outcomes_collected": False})
    print(json.dumps({"requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
