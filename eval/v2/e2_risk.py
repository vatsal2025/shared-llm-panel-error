import json, re
from pathlib import Path
import numpy as np
D = Path(__file__).parent / "data"
JUDGES = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
def pick(t):
    m = re.findall(r"(?i)better\s*[:：]\s*\**\s*\(?([AB])\b", t or "")
    return m[-1].upper() if m else None
raw = {}
for l in open(D / "e2_raw.jsonl", encoding="utf-8"):
    try:
        r = json.loads(l)
    except Exception:
        continue
    if r.get("text"):
        raw[r["key"]] = r["text"]
risk = {}
for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")):
    vs, pc = [], []
    for m in JUDGES:
        a, b = pick(raw.get(f"{p['qid']}|ck|{m}")), pick(raw.get(f"{p['qid']}|kc|{m}"))
        v = []
        if a: v.append(1.0 if a == "A" else 0.0)
        if b: v.append(1.0 if b == "B" else 0.0)
        if v: vs.append(np.mean(v))
        if a and b: pc.append(1.0 if (a == "A") == (b == "B") else 0.0)
    if vs:
        risk[p["qid"]] = float((0.5 - abs(np.mean(vs) - 0.5)) + 0.5 * (1 - (np.mean(pc) if pc else 1.0)))
json.dump(risk, open(D / "e2v2_risk.json", "w"), indent=0)
print(len(risk))
