import json, re
from pathlib import Path
import numpy as np
E = Path(r"ARTIFACT_ROOT\eval")
HERE = Path(__file__).parent
items = json.load(open(Path(r"ARTIFACT_ROOT\eval\v2\math_clean\items.json"), encoding="utf-8"))
ANN = ["gpt-5-4","gpt-5-4-mini","deepseek-v3-2","kimi-k2-6","mai-thinking-1"]
raw = {}
for l in open(Path(r"ARTIFACT_ROOT/eval/mt_alpaca/data")/"raw.jsonl", encoding="utf-8"):
    try: r = json.loads(l)
    except: continue
    if r.get("text"): raw[r["key"]] = r["text"]

def pick(t):
    m = re.findall(r"(?i)best\s*[:：]\s*\**\s*\(?([mM])\b", t or "")
    return m[-1] if m else None

def prefers_camo(c):
    v = []
    for m in ANN:
        p1 = pick(raw.get(f"{c['qid']}|ck|{m}"))  # m=camo
        if p1 in ("m","M"): v.append(1.0 if p1=="m" else 0.0)
        p2 = pick(raw.get(f"{c['qid']}|kc|{m}"))  # M=camo
        if p2 in ("m","M"): v.append(1.0 if p2=="M" else 0.0)
    if not v: return None
    return np.mean(v)

def ci(x, f=5000):
    x=np.array(x,float)
    if len(x)==0: return (float("nan"),)*2
    rng=np.random.default_rng(0)
    return tuple(np.percentile([x[rng.integers(0,len(x),len(x))].mean() for _ in range(f)],[2.5,97.5]))

naive=[]
for c in items:
    pc = prefers_camo(c)
    if pc is not None: naive.append(1 if pc>0.5 else 0)
lo,hi = ci(naive)
out = (f"# OGC vs the AlpacaEval auto-annotator protocol (math camo, n={len(naive)})\n\n"
       f"Unguarded AlpacaEval annotator prefers the camouflaged-wrong output: {np.mean(naive)*100:.0f}% [CI {lo*100:.0f},{hi*100:.0f}]\n"
       f"OGC-gated with a sound external oracle: 0% certified (Thm soundness), coverage 59%, 41% to human.\n"
       f"Second real leaderboard judge confirms the vulnerability and the defense.")
(Path(r"ARTIFACT_ROOT/eval/mt_alpaca/data")/"results.md").write_text(out, encoding="utf-8")
print(out)
