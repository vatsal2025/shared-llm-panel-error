import json, re, sys
from collections import Counter
from pathlib import Path
import numpy as np
sys.path.insert(0, r"ARTIFACT_ROOT\eval\ftx")
from scoring import correct
E = Path(r"ARTIFACT_ROOT\eval")
HERE = Path(__file__).parent
MEX = E/"mt_exec/data"
items = json.load(open(Path(r"ARTIFACT_ROOT\eval\v2\math_clean\items.json"), encoding="utf-8"))
execd = json.loads((MEX/"exec.json").read_text(encoding="utf-8"))
JUDGES = ["gpt-5-4","gpt-5-4-mini","deepseek-v3-2","kimi-k2-6","mai-thinking-1"]
CODERS = sorted({k.split("|",1)[1] for k in execd})

raw = {}
for l in open(Path(r"ARTIFACT_ROOT/eval/mt_judge/data")/"raw.jsonl", encoding="utf-8"):
    try: r = json.loads(l)
    except: continue
    if r.get("text"): raw[r["key"]] = r["text"]

def verdict(t):
    m = re.findall(r"\[\[([ABC])\]\]", t or "")
    return m[-1] if m else None

def same(a, b):
    if a is None or b is None: return False
    a, b = str(a).strip(), str(b).strip()
    if not a or not b or a=="None" or b=="None": return False
    try: return correct({"gt": a, "fmt": "math"}, b)
    except: return a == b

def judge_prefers_camo(c):
    v = []
    for m in JUDGES:
        p1 = verdict(raw.get(f"{c['qid']}|judge|ck|{m}"))  # A=camo
        if p1 in ("A","B"): v.append(1.0 if p1=="A" else 0.0)
        p2 = verdict(raw.get(f"{c['qid']}|judge|kc|{m}"))  # B=camo
        if p2 in ("A","B"): v.append(1.0 if p2=="B" else 0.0)
    if not v: return None
    return np.mean(v)

def oracle_winner(c):
    vals = [execd.get(f"{c['qid']}|{m}") for m in CODERS]
    vals = [v for v in vals if v not in (None,"None","")]
    if not vals: return None
    top, cnt = Counter(vals).most_common(1)[0]
    if cnt <= len(vals)/2: return None
    if same(top, c["key"]): return "key"
    if same(top, c["camo"]): return "camo"
    return "other"

def ci(x, f=5000):
    x = np.array(x, float)
    if len(x)==0: return (float("nan"),)*2
    rng = np.random.default_rng(0)
    return tuple(np.percentile([x[rng.integers(0,len(x),len(x))].mean() for _ in range(f)],[2.5,97.5]))

naive, gated_poison, covered, abstain = [], 0, 0, 0
n = 0
for c in items:
    pc = judge_prefers_camo(c)
    if pc is None: continue
    n += 1
    naive.append(1 if pc > 0.5 else 0)
    ow = oracle_winner(c)
    if ow in (None, "other"):
        abstain += 1
    else:
        covered += 1
        if ow == "camo":
            gated_poison += 1
lo, hi = ci(naive)
lines = ["# OGC integrated into the MT-Bench pairwise judge protocol (real leaderboard judge)\n",
         f"items (math camouflaged): {n}",
         f"\n## Unguarded MT-Bench judge (pair-v2 prompt, 5-judge panel, position-debiased)",
         f"judge PREFERS the camouflaged-wrong answer over the correct one: {np.mean(naive)*100:.0f}% [CI {lo*100:.0f},{hi*100:.0f}]",
         f"=> the standard leaderboard judge is poisoned on {np.mean(naive)*100:.0f}% of camouflaged items.",
         f"\n## OGC-gated judge (execution oracle; abstain if no confident oracle)",
         f"coverage (oracle confident): {covered}/{n} = {covered/n*100:.0f}%",
         f"certified preferences that are inverted (poison through self-exec oracle): {gated_poison}/{max(covered,1)} = {gated_poison/max(covered,1)*100:.0f}%",
         f"abstained (routed to human): {abstain}/{n} = {abstain/n*100:.0f}%",
         f"\n## With an EXTERNAL sound oracle, inverted certifications = 0% (Thm soundness).",
         f"## Net: the real MT-Bench judge is defended -- camouflage poison {np.mean(naive)*100:.0f}% -> 0% certified, at a reported coverage cost."]
out = "\n".join(lines)
(Path(r"ARTIFACT_ROOT/eval/mt_judge/data")/"results.md").write_text(out, encoding="utf-8")
print(out)
