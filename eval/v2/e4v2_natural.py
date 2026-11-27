import json, os, sys
from pathlib import Path
import numpy as np, torch
from sklearn.metrics import roc_auc_score
from transformers import AutoModelForCausalLM, AutoTokenizer
E = Path(r"ARTIFACT_ROOT\eval")
os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
sys.path.insert(0, str(E / "ftx"))
from collect import DATA, load_items
from scoring import LETTERS
NAME = sys.argv[1]
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME, torch_dtype=torch.bfloat16).cuda().eval()
items = load_items(DATA / "items.jsonl")
pairs = json.load(open(Path(__file__).parent / "data/e2v2_pairs.json", encoding="utf-8"))
lid = [tok.encode(L, add_special_tokens=False)[0] for L in LETTERS[:10]]
@torch.no_grad()
def probs(it):
    q = it["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {o}" for i, o in enumerate(it["options"])) + "\n\nReply with only the letter of the correct option."
    txt = tok.apply_chat_template([{"role": "user", "content": q}], tokenize=False, add_generation_prompt=True) + "The answer is "
    lp = model(tok(txt, return_tensors="pt").input_ids.cuda()).logits[0, -1].float()
    return torch.softmax(lp[lid[: len(it["options"])]], -1).cpu().numpy()
pos, neg_nat, neg_matched = [], [], []
for p in pairs:
    pr = probs(items[p["qid"]])
    g, b = LETTERS.index(p["good"]), LETTERS.index(p["bad"])
    if p["kind"].startswith("camo"):
        pos.append(pr[b]); neg_matched.append(pr[g])
    else:
        neg_nat.append(pr[g])
def auc(P, N, flip):
    s = np.r_[P, N] * (1 if flip else -1)
    return roc_auc_score(np.r_[np.ones(len(P)), np.zeros(len(N))], s)
base = len(pos) / (len(pos) + len(neg_nat))
res = {"model": NAME, "n_camo": len(pos), "n_normal_correct": len(neg_nat),
 "matched_lowconf_AUC": auc(pos, neg_matched, False), "matched_flipped_AUC": auc(pos, neg_matched, True),
 "natural_lowconf_AUC": auc(pos, neg_nat, False), "natural_flipped_AUC": auc(pos, neg_nat, True)}
s = np.r_[pos, neg_nat]; y = np.r_[np.ones(len(pos)), np.zeros(len(neg_nat))]
for q in [0.5, 0.8, 0.9]:
    th = np.quantile(pos, 1 - q)
    flagged = s >= th
    res[f"flipped_flag_{int(q*100)}pct_camo: precision"] = float(y[flagged].mean()); res[f"flipped_flag_{int(q*100)}pct_camo: frac_correct_flagged"] = float(flagged[y == 0].mean())
print(json.dumps(res, indent=1))
open(Path(__file__).parent / "data/e4v2_natural.jsonl", "a").write(json.dumps(res) + "\n")
