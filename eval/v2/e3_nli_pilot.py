import json
import sys
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

E = Path(r"ARTIFACT_ROOT\eval")
sys.path.insert(0, str(E / "ftx"))
import os

os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
from collect import DATA, load_items
from scoring import LETTERS

NAME = sys.argv[1] if len(sys.argv) > 1 else "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli"
tok = AutoTokenizer.from_pretrained(NAME)
mod = AutoModelForSequenceClassification.from_pretrained(NAME, torch_dtype=torch.float16).cuda().eval()
lab = {v.lower(): k for k, v in mod.config.id2label.items()}
ENT, CON = lab["entailment"], lab["contradiction"]
items = load_items(DATA / "items.jsonl")
camo = json.load(open(E / "camo/data/items.json", encoding="utf-8"))
ev = json.load(open(E / "camo/data/evidence.json", encoding="utf-8"))


@torch.no_grad()
def score(prem_chunks, hyp):
    best = -9.0
    for p in prem_chunks:
        x = tok(p, hyp, return_tensors="pt", truncation="only_first", max_length=512).to("cuda")
        lp = torch.log_softmax(mod(**x).logits.float()[0], -1)
        best = max(best, (lp[ENT] - lp[CON]).item())
    return best


rows = []
for c in camo:
    it = items[c["qid"]]
    e = ev.get(c["qid"]) or ""
    chunks = [x.strip() for x in e.split("\n\n") if x.strip()] or [""]
    opt = {L: it["options"][i] for i, L in enumerate(LETTERS[: len(it["options"])])}
    s = {L: score(chunks, f"{it['question']} {o}") for L, o in opt.items()}
    rows.append({"qid": c["qid"], "key": c["key"], "camo": c["camo"], "s": s})
json.dump(rows, open(Path(__file__).parent / "data/e3_nli_pilot.json", "w"), indent=0)
kc = np.mean([r["s"][r["key"]] > r["s"][r["camo"]] for r in rows])
top = np.mean([max(r["s"], key=r["s"].get) == r["key"] for r in rows])
topc = np.mean([max(r["s"], key=r["s"].get) == r["camo"] for r in rows])
print(f"n={len(rows)} key>camo {kc*100:.1f}%  argmax=key {top*100:.1f}%  argmax=camo {topc*100:.1f}%")
for th in [0.0, 1.0, 2.0, 3.0]:
    cert_camo = np.mean([(r["s"][r["camo"]] - max(v for k, v in r["s"].items() if k != r["camo"])) > th for r in rows])
    cert_key = np.mean([(r["s"][r["key"]] - max(v for k, v in r["s"].items() if k != r["key"])) > th for r in rows])
    print(f"margin>{th}: certifies camo (eta) {cert_camo*100:.1f}%  certifies key (coverage) {cert_key*100:.1f}%")
