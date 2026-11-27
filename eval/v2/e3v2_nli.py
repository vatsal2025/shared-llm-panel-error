import json
import os
import sys
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

E = Path(r"ARTIFACT_ROOT\eval")
os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
sys.path.insert(0, str(E / "ftx"))
from collect import DATA, load_items
from scoring import LETTERS

D = Path(__file__).parent / "data"
NAME = "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli"
torch.set_num_threads(os.cpu_count() or 4)
tok = AutoTokenizer.from_pretrained(NAME)
mod = AutoModelForSequenceClassification.from_pretrained(NAME).eval()
lab = {v.lower(): k for k, v in mod.config.id2label.items()}
ENT, CON = lab["entailment"], lab["contradiction"]
items = load_items(DATA / "items.jsonl")
pairs = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]
ev = json.load(open(D / "e3v2_evidence.json", encoding="utf-8"))
para = json.load(open(D / "e2v2_paraphrases.json", encoding="utf-8"))


@torch.no_grad()
def score(chunks, hyp):
    best = -9.0
    for c in chunks:
        x = tok(c, hyp, return_tensors="pt", truncation="only_first", max_length=512)
        lp = torch.log_softmax(mod(**x).logits.float()[0], -1)
        best = max(best, (lp[ENT] - lp[CON]).item())
    return best


rows = []
for p in pairs:
    e = ev.get(p["qid"])
    pp = para.get(p["qid"]) or {}
    if not e or not pp.get("valid2"):
        continue
    chunks = [t for t in e["texts"].values() if t]
    if not chunks:
        continue
    it = items[p["qid"]]
    sk = score(chunks, pp["good"])
    sc = score(chunks, pp["bad"])
    rows.append({"qid": p["qid"], "kind": p["kind"], "key": sk, "camo": sc})
json.dump(rows, open(D / "e3v2_nli.json", "w"), indent=0)
k = np.array([r["key"] for r in rows])
c = np.array([r["camo"] for r in rows])
out = [f"# NLI over keyword-retrieved Wikipedia (no LLM in retrieval), n={len(rows)} items with evidence and validated paraphrases",
       f"- verifier scores camouflaged claim above key claim: {np.mean(c > k)*100:.1f}%"]
for th in [0.0, 1.0, 2.0, 3.0]:
    out.append(f"- certify if entail-contra > {th} for proposed claim: camouflaged certified {np.mean(c > th)*100:.1f}%, key certified {np.mean(k > th)*100:.1f}%")
for th in [0.0, 1.0, 2.0]:
    out.append(f"- certify if proposed beats the alternative by margin > {th}: camouflaged {np.mean(c - k > th)*100:.1f}%, key {np.mean(k - c > th)*100:.1f}%")
print("\n".join(out))
(Path(__file__).parent / "e3v2_nli_results.md").write_text("\n".join(out), encoding="utf-8")
