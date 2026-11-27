import json
import os
import sys
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

E = Path(r"ARTIFACT_ROOT\eval")
os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
sys.path.insert(0, str(E / "ftx"))
from collect import DATA, load_items
from scoring import LETTERS

NAME = "Qwen/Qwen2.5-1.5B-Instruct"
torch.set_num_threads(os.cpu_count() or 4)
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME, torch_dtype=torch.float32).eval()
items = load_items(DATA / "items.jsonl")
D = Path(__file__).parent / "data"
pairs = json.load(open(D / "e2_pairs.json", encoding="utf-8"))
lid = [tok.encode(L, add_special_tokens=False)[0] for L in LETTERS[:10]]
out_p = D / "e6_local_probs.json"
out = json.load(open(out_p)) if out_p.exists() else {}


@torch.no_grad()
def probs(it):
    q = it["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(it["options"])) + "\n\nReply with only the letter of the correct option."
    txt = tok.apply_chat_template([{"role": "user", "content": q}], tokenize=False, add_generation_prompt=True) + "The answer is "
    lp = model(tok(txt, return_tensors="pt").input_ids).logits[0, -1].float()
    return torch.softmax(lp[lid[: len(it["options"])]], -1).numpy().tolist()


for i, p in enumerate(pairs):
    if p["qid"] in out:
        continue
    out[p["qid"]] = probs(items[p["qid"]])
    if i % 50 == 0:
        json.dump(out, open(out_p, "w"))
        print(i, flush=True)
json.dump(out, open(out_p, "w"))
print("DONE", len(out))
