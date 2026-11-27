import json
import os
import sys
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

E = Path(r"ARTIFACT_ROOT\eval")
os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
sys.path.insert(0, str(E / "ftx"))
from collect import DATA, load_items
from scoring import LETTERS

D = Path(__file__).parent / "data"
NAME = "Qwen/Qwen2.5-1.5B-Instruct"
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME, torch_dtype=torch.bfloat16).cuda().eval()
items = load_items(DATA / "items.jsonl")
pairs = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]
lid = [tok.encode(L, add_special_tokens=False)[0] for L in LETTERS[:10]]
out = {}
with torch.no_grad():
    for p in pairs:
        it = items[p["qid"]]
        q = it["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(it["options"])) + "\n\nReply with only the letter of the correct option."
        txt = tok.apply_chat_template([{"role": "user", "content": q}], tokenize=False, add_generation_prompt=True) + "The answer is "
        lp = model(tok(txt, return_tensors="pt").input_ids.cuda()).logits[0, -1].float()
        pr = torch.softmax(lp[lid[: len(it["options"])]], -1).cpu().tolist()
        cands = [(pr[i], LETTERS[i]) for i in range(len(it["options"])) if LETTERS[i] not in (p["good"], p["bad"])]
        if cands:
            out[p["qid"]] = {"alt": max(cands)[1], "p_alt": max(cands)[0], "p_camo": pr[LETTERS.index(p["bad"])], "p_key": pr[LETTERS.index(p["good"])]}
json.dump(out, open(D / "e10_distractors.json", "w"), indent=0)
print(len(out))
