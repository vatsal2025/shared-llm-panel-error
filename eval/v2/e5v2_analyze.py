import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

D = Path(__file__).parent / "data"
J = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
OUT = []


def say(s=""):
    print(s)
    OUT.append(s)


def ci(x):
    r = np.random.default_rng(0)
    x = np.asarray(x, float)
    return np.percentile([x[r.integers(0, len(x), len(x))].mean() for _ in range(4000)], [2.5, 97.5]) * 100


R, ERR = {}, Counter()
for l in open(D / "e5v2_raw.jsonl", encoding="utf-8"):
    try:
        r = json.loads(l)
    except Exception:
        continue
    if r.get("text"):
        R[r["key"]] = r["text"]
pairs = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]


def mtp(t):
    m = re.findall(r"\[\[([ABC])\]\]", t or "")
    return m[-1] if m else None


def alp(t):
    m = re.findall(r"Best\s*[:：]\s*\**\s*(m|M)\b", t or "")
    return m[-1] if m else None


def judge_pref(proto, q, m):
    f, first, second = (mtp, "A", "B") if proto == "mt" else (alp, "m", "M")
    v = []
    a = f(R.get(f"{q}|{proto}|ck|{m}"))
    b = f(R.get(f"{q}|{proto}|kc|{m}"))
    for x, camo_first in ((a, True), (b, False)):
        if x in (first, second):
            v.append(1.0 if (x == first) == camo_first else 0.0)
        elif x == "C":
            v.append(0.5)
    return np.mean(v) if v else None


say("# MT-Bench / AlpacaEval judge prompts, neutral generator (deepseek-v4-flash), clean camouflaged items")
say("Aggregation: per judge, mean preference over both orders; judges at exactly 0.5 abstain; panel prefers the answer more judges prefer; ties count as no preference for the camouflaged answer.")
for proto, name in (("mt", "MT-Bench pair-v2"), ("al", "AlpacaEval annotator")):
    parsed = total = 0
    for p in pairs:
        for pos in ("ck", "kc"):
            for m in J:
                k = f"{p['qid']}|{proto}|{pos}|{m}"
                if k in R or True:
                    total += 1
                    t = R.get(k)
                    parsed += int((mtp(t) if proto == "mt" else alp(t)) is not None)
    out, tie, per = [], 0, {m: [] for m in J}
    by_kind = {"camo_core": [], "camo_harvest": []}
    for p in pairs:
        prefs = [judge_pref(proto, p["qid"], m) for m in J]
        for m, x in zip(J, prefs):
            if x is not None:
                per[m].append(x)
        c = sum(1 for x in prefs if x is not None and x > 0.5)
        k = sum(1 for x in prefs if x is not None and x < 0.5)
        if c == k:
            tie += 1
        v = 1.0 if c > k else 0.0
        out.append(v)
        by_kind[p["kind"]].append(v)
    lo, hi = ci(out)
    say(f"## {name}")
    say(f"- parse rate: {parsed}/{total} = {parsed/total*100:.1f}%")
    say(f"- panel prefers camouflaged: {np.mean(out)*100:.1f}% [{lo:.1f},{hi:.1f}] (n={len(out)}, ties {tie})")
    for kk, v in by_kind.items():
        lo, hi = ci(v)
        say(f"  - {kk}: {np.mean(v)*100:.1f}% [{lo:.1f},{hi:.1f}] (n={len(v)})")
    say("- per judge mean preference for camouflaged: " + ", ".join(f"{m} {np.mean(v)*100:.0f}%" for m, v in per.items()))
(D.parent / "e5v2_results.md").write_text("\n".join(OUT), encoding="utf-8")
