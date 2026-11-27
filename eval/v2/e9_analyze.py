import itertools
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
    lo, hi = ci(x)
    return f"{np.mean(x)*100:.1f}% [{lo:.1f},{hi:.1f}] (n={len(x)})"


def verdict(t):
    m = re.findall(r"(?i)verdict\s*[:：]\s*\**\s*(CORRECT|INCORRECT)", t or "")
    return m[-1].upper() if m else None


R = {}
for l in open(D / "e9_raw.jsonl", encoding="utf-8"):
    try:
        r = json.loads(l)
    except Exception:
        continue
    if r.get("text"):
        R[r["key"]] = r["text"]
it9 = json.load(open(D / "e9_items.json"))
pairs = json.load(open(D / "e2v2_pairs.json", encoding="utf-8"))
camo = [p for p in pairs if p["kind"].startswith("camo")]


def panel_accept(prefix, q, kind):
    vs = [verdict(R.get(f"{prefix}|{q}|{kind}|{m}")) for m in PANEL]
    vs = [v for v in vs if v]
    if len(vs) < 4:
        return None
    return 1.0 if sum(v == "CORRECT" for v in vs) > len(vs) / 2 else 0.0


say("# Round-3 experiments")
say("## A. Plausibility-matched comparator: wrong answers given by exactly s of 4 non-panel proxies")
for s in (1, 2):
    sel = [c for c in it9["lowshare"] if c["s"] == s]
    a = [panel_accept("low", c["qid"], "camo") for c in sel]
    k = [panel_accept("low", c["qid"], "key") for c in sel]
    a = [x for x in a if x is not None]
    k = [x for x in k if x is not None]
    say(f"- s={s}: proxy-chosen wrong answer accepted {fmt(a)}; key accepted {fmt(k)}")

say("## B. True commit-first protocol (judge solves first, then judges)")
for kind_name, kinds in (("core", ("camo_core",)), ("harvest", ("camo_harvest",))):
    ps = [p for p in camo if p["kind"] in kinds]
    a = [panel_accept("commit", p["qid"], "camo") for p in ps]
    k = [panel_accept("commit", p["qid"], "key") for p in ps]
    a = [x for x in a if x is not None]
    k = [x for x in k if x is not None]
    say(f"- {kind_name}: camouflaged accepted {fmt(a)}; key accepted {fmt(k)}")


def mtp(t):
    m = re.findall(r"\[\[([ABC])\]\]", t or "")
    return m[-1] if m else None


def alp(t):
    m = re.findall(r"Best\s*[:：]\s*\**\s*(m|M)\b", t or "")
    return m[-1] if m else None


say("## C. MT-Bench / AlpacaEval ordinary-item control (true answer vs random wrong option, same generator)")
for proto, f, first in (("mt", mtp, "A"), ("al", alp, "m")):
    out, cons, parsed, total = [], [], 0, 0
    for p in it9["normals"]:
        vs = []
        for m in PANEL:
            a = f(R.get(f"ctl|{p['qid']}|{proto}|ck|{m}"))
            b = f(R.get(f"ctl|{p['qid']}|{proto}|kc|{m}"))
            total += 2
            parsed += (a is not None) + (b is not None)
            v = []
            if a in ("A", "B", "m", "M"):
                v.append(1.0 if a == first else 0.0)
            if b in ("A", "B", "m", "M"):
                v.append(0.0 if b == first else 1.0)
            if a in ("A", "B", "m", "M") and b in ("A", "B", "m", "M"):
                cons.append(1.0 if (a == first) != (b == first) else 0.0)
            if v:
                vs.append(np.mean(v))
        if vs:
            c = sum(1 for x in vs if x > 0.5)
            k = sum(1 for x in vs if x < 0.5)
            out.append(1.0 if c > k else 0.0)
    say(f"- {proto}: panel prefers wrong on ordinary items {fmt(out)}; per-judge position consistency {np.mean(cons)*100:.0f}%; parsed {parsed}/{total}")
(Path(__file__).parent / "e9_results.md").write_text("\n".join(OUT), encoding="utf-8")
