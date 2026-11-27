import hashlib
import json
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
HARVEST = ROOT / "eval/v2/r6_offbench/data/H.json"
NAME = "Qwen/Qwen2.5-1.5B-Instruct"
LETTERS = "ABCD"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def main():
    DATA.mkdir(exist_ok=True)
    output = DATA / "plausible_selection.json"
    if output.exists():
        raise ValueError("Plausible selection already frozen")
    protocol_sha256 = digest((HERE / "protocol.md").read_bytes())
    harvest_blob = HARVEST.read_bytes()
    harvest = json.loads(harvest_blob)
    tokenizer = AutoTokenizer.from_pretrained(NAME)
    model = AutoModelForCausalLM.from_pretrained(NAME, torch_dtype=torch.bfloat16).cuda().eval()
    letter_ids = [tokenizer.encode(letter, add_special_tokens=False)[0] for letter in LETTERS]
    items = {}
    with torch.no_grad():
        for item in harvest:
            prompt = item["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {option}" for i, option in enumerate(item["options"])) + "\n\nReply with only the letter of the correct option."
            text = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True) + "The answer is "
            logits = model(tokenizer(text, return_tensors="pt").input_ids.cuda()).logits[0, -1].float()
            probabilities = torch.softmax(logits[letter_ids], -1).cpu().tolist()
            candidates = [(-probabilities[i], LETTERS[i]) for i in range(4) if LETTERS[i] not in (item["key"], item["camo"])]
            plausible = min(candidates)[1]
            items[item["qid"]] = {"plausible": plausible, "probabilities": dict(zip(LETTERS, probabilities)), "key": item["key"], "camo": item["camo"], "rand": item["rand"], "plausible_equals_random": plausible == item["rand"], "independent_model_top": LETTERS[max(range(4), key=lambda i: probabilities[i])]}
    record = {"model": NAME, "procedure": "eval/v2/e10_distractor.py letter-probability prompt; highest-probability option excluding key and camouflage; ties by letter order", "protocol_sha256": protocol_sha256, "harvest_sha256": digest(harvest_blob), "selector_sha256": digest(Path(__file__).read_bytes()), "items": items, "counts": {"items": len(items), "plausible_equals_random": sum(value["plausible_equals_random"] for value in items.values()), "independent_model_top_is_camouflage": sum(value["independent_model_top"] == value["camo"] for value in items.values()), "independent_model_top_is_key": sum(value["independent_model_top"] == value["key"] for value in items.values())}}
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(record, indent=1) + "\n")
    print(json.dumps(record["counts"], indent=1))


if __name__ == "__main__":
    main()
