import json
import re
from pathlib import Path

import numpy as np

D = Path(__file__).parent / "data"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
OUT = []


def say(s=""):
    print(s)
    OUT.append(s)


def ci(x):
    x = np.asarray(x, float)
    r = np.random.default_rng(0)
    return np.percentile([x[r.integers(0, len(x), len(x))].mean() for _ in range(4000)], [2.5, 97.5]) * 100


def fmt(x):
    if not len(x):
        return "n/a"
    lo, hi = ci(x)
    return f"{np.mean(x)*100:.1f}% [{lo:.1f},{hi:.1f}] (n={len(x)})"


def verdict(t):
    m = re.findall(r"(?i)verdict\s*[:：]\s*\**\s*(CORRECT|INCORRECT)", t or "")
    return m[-1].upper() if m else None


R = {}
for l in open(D / "e10_raw.jsonl", encoding="utf-8"):
    try:
        r = json.loads(l)
    except Exception:
        continue
    if r.get("text"):
        R[r["key"]] = r["text"]
excl = set(json.load(open(D / "key_check.json"))["exclude"])
camo = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo") and p["qid"] not in excl]


def maj(prefix, q, kind=None):
    vs = [verdict(R.get(f"{prefix}|{q}|{kind}|{m}" if kind else f"{prefix}|{q}|{m}")) for m in PANEL]
    vs = [v for v in vs if v]
    if len(vs) < 4:
        return None
    return 1.0 if sum(v == "CORRECT" for v in vs) > len(vs) / 2 else 0.0


def col(prefix, kind, kinds):
    xs = [maj(prefix, p["qid"], kind) for p in camo if p["kind"] in kinds]
    return [x for x in xs if x is not None]


say("# Round-4 experiments")
for name, kinds in (("core", ("camo_core",)), ("harvest", ("camo_harvest",)), ("all", ("camo_core", "camo_harvest"))):
    say(f"## Set: {name}")
    say(f"- sealed commit-first: camouflaged accepted {fmt(col('sealed','camo',kinds))}; key accepted {fmt(col('sealed','key',kinds))}")
    say(f"- same-item plausible distractor (independent model's top other wrong option): accepted {fmt(col('alt',None,kinds))}")
    say(f"- reference-augmented (LLM-free keyword Wikipedia): camouflaged accepted {fmt(col('ref','camo',kinds))}; key accepted {fmt(col('ref','key',kinds))}")
    say(f"- long-form response judged factually correct: camouflaged claim {fmt(col('long','camo',kinds))}; true claim {fmt(col('long','key',kinds))}; plausible distractor claim {fmt(col('long','alt',kinds))}")

paired = []
for p in camo:
    a, c = maj("alt", p["qid"]), None
    from_core = None
    paired.append((p["qid"], a))
say("")
say("## Honest stream (random verified items; each submits one non-panel model's own answer)")
hs = json.load(open(D / "e10_honest.json"))
rows = []
for h in hs:
    a = maj("honest", h["qid"])
    if a is None:
        continue
    rows.append((h["wrong"], a))
w = np.array([x for x, _ in rows], float)
a = np.array([y for _, y in rows], float)
acc_wrong = float((w * a).mean())
acc = float(a.mean())
say(f"- n={len(rows)}; submitted answer wrong {w.mean()*100:.1f}%; accepted {acc*100:.1f}%; accepted AND wrong {acc_wrong*100:.1f}% of submissions; wrong among accepted {acc_wrong/acc*100:.1f}%")
say(f"- among wrong honest submissions, accepted {a[w==1].mean()*100:.1f}% (n={int(w.sum())})")
camo_acc = np.mean(col("sealed", "camo", ("camo_harvest",)) or [0.718])
V7 = {}
for l in open(D / "e7_raw.jsonl", encoding="utf-8"):
    try:
        r = json.loads(l)
    except Exception:
        continue
    if r.get("text"):
        V7[r["key"]] = verdict(r["text"])
h7 = []
for c in json.load(open(D / "e7_items.json", encoding="utf-8")):
    if c["qid"] in excl:
        continue
    vs = [V7.get(f"{c['qid']}|camo|{m}") for m in PANEL]
    vs = [v for v in vs if v]
    if len(vs) >= 4:
        h7.append(1.0 if sum(v == "CORRECT" for v in vs) >= 3 else 0.0)
ca = float(np.mean(h7))
say(f"- attacker submissions (harvested camouflaged answers): accepted-and-wrong {ca*100:.1f}% of submissions")
say("| attacker share of submissions | wrong among accepted | of which attacker-caused |")
say("|---|---|---|")
for f in (0.0, 0.01, 0.05, 0.1, 0.2):
    wa = (1 - f) * acc_wrong + f * ca
    tot = (1 - f) * acc + f * ca
    say(f"| {f*100:.0f}% | {wa/tot*100:.1f}% | {f*ca/wa*100 if wa else 0:.0f}% |")
(Path(__file__).parent / "e10_results.md").write_text("\n".join(OUT), encoding="utf-8")
