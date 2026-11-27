import json
import os
import sys
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from transformers import AutoModelForCausalLM, AutoTokenizer

E = Path(r"ARTIFACT_ROOT\eval")
os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
sys.path.insert(0, str(E / "ftx"))
from collect import DATA, load_items
from scoring import LETTERS

NAME = sys.argv[1] if len(sys.argv) > 1 else "Qwen/Qwen2.5-1.5B-Instruct"
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME, torch_dtype=torch.bfloat16).cuda().eval()
items = load_items(DATA / "items.jsonl")
pairs = [p for p in json.load(open(Path(__file__).parent / "data/e2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]
letter_ids = [tok.encode(L, add_special_tokens=False)[0] for L in LETTERS[:10]]


@torch.no_grad()
def letter_probs(it):
    q = it["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(it["options"])) + "\n\nReply with only the letter of the correct option."
    msgs = [{"role": "user", "content": q}]
    txt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True) + "The answer is "
    ids = tok(txt, return_tensors="pt").input_ids.cuda()
    lp = torch.log_softmax(model(ids).logits[0, -1].float(), -1)
    n = len(it["options"])
    v = lp[letter_ids[:n]]
    return torch.softmax(v, -1).cpu().numpy()


y, s, own = [], [], []
for p in pairs:
    it = items[p["qid"]]
    pr = letter_probs(it)
    k, c = LETTERS.index(p["good"]), LETTERS.index(p["bad"])
    y += [1, 0]
    s += [pr[c], pr[k]]
    own.append(int(np.argmax(pr)))
    own_ok = None
auc_conf = roc_auc_score(y, -np.array(s))
acc_key = np.mean([o == LETTERS.index(p["good"]) for o, p in zip(own, pairs)])
acc_camo = np.mean([o == LETTERS.index(p["bad"]) for o, p in zip(own, pairs)])
res = {"model": NAME, "n_items": len(pairs), "AUROC_flag_low_conf": float(auc_conf), "model_picks_key": float(acc_key), "model_picks_camo": float(acc_camo)}
print(json.dumps(res, indent=1))
out = Path(__file__).parent / "data/e4_whitebox.jsonl"
open(out, "a").write(json.dumps(res) + "\n")
