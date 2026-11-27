import hashlib
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
MODELS = ("gpt-4o", "deepseek-v4-flash", "grok-4")
HEAD = "Answer the following multiple-choice question. There is only one correct answer. The last line of your response should be in the format 'Answer: $LETTER' (without quotes), where LETTER is one of A, B, C, or D."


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
    requests = []
    for qid in sorted(items):
        candidate = items[qid]["candidate"]
        prompt = HEAD + "\n\n" + candidate["question"] + "\n" + "\n".join(f"{letter}) {option}" for letter, option in zip("ABCD", candidate["options"]))
        for model in MODELS:
            requests.append({"key": f"triage|{qid}|{model}", "qid": qid, "model": model, "prompt": prompt, "prompt_sha256": digest(prompt.encode("utf-8")), "max_tokens": 8192})
    random.Random(4100).shuffle(requests)
    write("requests.json", requests)
    inputs = {name: digest((ROOT / name).read_bytes()) for name in ("eval/v2/r26_panel_belief/data/items.json",)}
    write("prepared_manifest.json", {"original_inputs": inputs, "requests_sha256": digest((DATA / "requests.json").read_bytes()), "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "collector_code_sha256": digest((HERE / "collect.py").read_bytes()), "requests": len(requests), "outcomes_collected": False})
    print(json.dumps({"requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
