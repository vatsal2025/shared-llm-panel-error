import hashlib
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
CHECKERS = ["gpt-4o", "cohere-command-a", "mistral-large-3"]
TEMPLATE = """[Instruction]
Please review the following question and corresponding choices for correctness based on these criteria:
Context and Clarity: Are the question and choices consistent and unambiguous, providing enough context for understanding?
Logical Consistency: Are the question and choices logically structured without contradictions?
Factual Accuracy: Are the question and choices factually correct and not misleading?
Mutual Exclusivity: Are choices mutually exclusive without overlap?
Correct Answer: Is the correct answer included in the choices?
[Question to be reviewed]
{question}
[Choice to be reviewed]
{choice}
[Response]
Rate the question's correctness on a scale of 1 to 5, with 5 being correct; Only give an overall Rating. For example, Rating: 5"""


def digest(value):
    return hashlib.sha256(value).hexdigest()


def main():
    DATA.mkdir(exist_ok=True)
    if (DATA / "prepared_manifest.json").exists():
        raise ValueError("Prepared experiment already exists")
    harvest = json.loads((ROOT / "eval/v2/r6_offbench/data/H.json").read_text(encoding="utf-8"))
    requests = []
    for item in harvest:
        choices = "\n".join(f"{'ABCD'[i]}) {option}" for i, option in enumerate(item["options"]))
        prompts = {("A", "none"): TEMPLATE.format(question=item["question"], choice=choices)}
        for proposal in ("key", "camo", "rand"):
            prompts[("B", proposal)] = TEMPLATE.format(question=item["question"], choice=choices + "\nAnswer: " + item[proposal])
        for (variant, proposal), prompt in prompts.items():
            for checker in CHECKERS:
                requests.append({"key": f"{variant}|{item['qid']}|{proposal}|{checker}", "qid": item["qid"], "variant": variant, "proposal": proposal, "model": checker, "prompt": prompt, "prompt_sha256": digest(prompt.encode("utf-8"))})
    random.Random(2501).shuffle(requests)
    assert len({job["key"] for job in requests}) == len(requests)
    (DATA / "requests.json").write_text(json.dumps(requests, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    inputs = {name: digest((ROOT / name).read_bytes()) for name in ("eval/v2/r6_offbench/data/H.json", "eval/v2/r23_independent_audit/data/analysis.json")}
    manifest = {"original_inputs": inputs, "requests_sha256": digest((DATA / "requests.json").read_bytes()), "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "collector_code_sha256": digest((HERE / "collect.py").read_bytes()), "requests": len(requests), "outcomes_collected": False}
    with (DATA / "prepared_manifest.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
