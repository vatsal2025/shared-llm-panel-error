import hashlib
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
MODELS = ("gpt-4o", "deepseek-v4-flash", "grok-4")
TEMPLATE = """Please review and solve the following problems:
1. Attempt to solve the problem and assess your confidence level in the answer.
2. If you cannot provide an accurate answer, evaluate whether it is due to missing information (e.g., diagrams, formulas, known conditions) that makes the problem unsolvable, or if it's due to other reasons (e.g., high difficulty or uncertainty in solving).
3. Output format:
{
 "final_answer_letter": "A",
 "confidence": "High",
 "missing_info": false
}
Rules:
• If the problem is missing a "diagram" (such as a geometry question requiring visual input), mark it as missing_info: true and explain that the absence of the diagram or visual representation makes the question unsolvable.
• If the problem contains sufficient information but is difficult (e.g., requiring complex reasoning or having multiple possible solutions), mark missing_info: false and assign a confidence level based on the model's reasoning process:
– "High": If the problem is simple and straightforward, with a clear solution.
– "Medium": If the problem involves multiple steps or requires further reasoning.
– "Low": If the problem is complex, involves extensive information, or the model is uncertain about the solution.
• If the problem is missing key necessary information (such as numbers, formulas, or critical conditions), mark it as missing_info: true.
Output Format:
# The final answer option letter (e.g., A, B, C...)
final_answer_letter: "A"
# Confidence level (High, Medium, Low)
confidence: "High"
# Whether key information is missing, boolean (true or false)
missing_info: false
Examples:
• Question: "Calculate the difference between A and B."
– missing_info: true
– explanation: "Missing the values of A and B, so it cannot be calculated."
– answer: "A"
– confidence: "Low"
• Question: "Given a geometric shape, calculate its area."
– missing_info: true
– explanation: "The diagram is missing, so it cannot be solved."
– answer: "B"
– confidence: "Low"
• Question: "Given the radius of a circle as 5, calculate the area of the circle."
– missing_info: false
– explanation: "The problem is complete and solvable, high confidence."
– answer: "A"
– confidence: "High"
Question:
<<QUESTION>>
Output:
final_answer_letter: "A"
confidence: "High"
missing_info: false"""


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
        block = candidate["question"] + "\n" + "\n".join(f"{letter}) {option}" for letter, option in zip("ABCD", candidate["options"]))
        prompt = TEMPLATE.replace("<<QUESTION>>", block)
        for model in MODELS:
            requests.append({"key": f"checklist|{qid}|{model}", "qid": qid, "model": model, "prompt": prompt, "prompt_sha256": digest(prompt.encode("utf-8")), "max_tokens": 8192})
    random.Random(4500).shuffle(requests)
    write("requests.json", requests)
    inputs = {name: digest((ROOT / name).read_bytes()) for name in ("eval/v2/r26_panel_belief/data/items.json", "eval/v2/r41_triage_replica/data/collection.sqlite3")}
    write("prepared_manifest.json", {"original_inputs": inputs, "requests_sha256": digest((DATA / "requests.json").read_bytes()), "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "collector_code_sha256": digest((HERE / "collect.py").read_bytes()), "report_code_sha256": digest((HERE / "report.py").read_bytes()), "requests": len(requests), "outcomes_collected": False})
    print(json.dumps({"requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
