import ast
import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

E = Path(r"ARTIFACT_ROOT\eval")
D = Path(__file__).parent / "data"
OUT = []


def say(s=""):
    print(s)
    OUT.append(s)


def jl(p):
    for l in open(p, encoding="utf-8"):
        try:
            yield json.loads(l)
        except Exception:
            continue


meta, gt = {}, {}
for d in jl(E / "p1/data/items.jsonl"):
    m = d.get("meta")
    try:
        m = ast.literal_eval(m) if isinstance(m, str) else m
    except Exception:
        m = {}
    meta[d["qid"]] = (m or {}).get("error_type")
    gt[d["qid"]] = d.get("gt")
ans = {}
for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
    for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
        ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
MODELS = sorted({m for d in ans.values() for m in d})
Q = [q for q in ans if meta.get(q) == "ok" and gt.get(q) and sum(1 for m in MODELS if ans[q].get(m)) >= 8]
excl = set(json.load(open(D / "key_check.json"))["exclude"])
camo = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo") and p["qid"] not in excl]
camo_q = {p["qid"] for p in camo}


def truth_discovery(qs, iters=20, dependence=True):
    acc = {m: 0.8 for m in MODELS}
    truth = {}
    dep = {}
    for _ in range(iters):
        for q in qs:
            votes = defaultdict(float)
            vs = {m: ans[q].get(m) for m in MODELS if ans[q].get(m)}
            for m, v in vs.items():
                a = min(max(acc[m], 0.01), 0.99)
                w = np.log(3 * a / (1 - a))
                if dependence:
                    for o, vo in vs.items():
                        if o != m and vo == v and (m, o) in dep:
                            w *= 1 - 0.5 * dep[(m, o)]
                votes[v] += w
            truth[q] = max(votes, key=votes.get)
        for m in MODELS:
            ys = [ans[q][m] == truth[q] for q in qs if ans[q].get(m)]
            acc[m] = float(np.mean(ys)) if ys else 0.5
        if dependence:
            dep = {}
            for a_, b_ in combinations(MODELS, 2):
                both_wrong = same_wrong = 0
                for q in qs:
                    x, y = ans[q].get(a_), ans[q].get(b_)
                    if x and y and x != truth[q] and y != truth[q]:
                        both_wrong += 1
                        same_wrong += x == y
                share = same_wrong / both_wrong if both_wrong else 0.0
                base = 1 / 3
                d_ = max(0.0, (share - base) / (1 - base))
                dep[(a_, b_)] = dep[(b_, a_)] = d_
    return truth, acc, dep


for dependence in (False, True):
    truth, acc, dep = truth_discovery(Q, dependence=dependence)
    name = "dependence-aware" if dependence else "accuracy-weighted (no dependence)"
    overall = np.mean([truth[q] == gt[q] for q in Q])
    on_camo = [truth[p["qid"]] == p["good"] for p in camo if p["qid"] in truth]
    picks_camo = [truth[p["qid"]] == p["bad"] for p in camo if p["qid"] in truth]
    say(f"## {name}")
    say(f"- accuracy on all {len(Q)} verified items: {overall*100:.1f}%")
    say(f"- on {len(on_camo)} camouflaged items: recovers key {np.mean(on_camo)*100:.1f}%, outputs the camouflaged answer {np.mean(picks_camo)*100:.1f}%")
    if dependence:
        vals = sorted(dep.values())
        say(f"- estimated pairwise dependence (shared-wrong excess over chance): median {np.median(vals):.2f}, max {max(vals):.2f}")
maj = {q: Counter(ans[q][m] for m in MODELS if ans[q].get(m)).most_common(1)[0][0] for q in Q}
say("## plain 9-model majority")
say(f"- accuracy on all items {np.mean([maj[q] == gt[q] for q in Q])*100:.1f}%; on camouflaged items recovers key {np.mean([maj[p['qid']] == p['good'] for p in camo if p['qid'] in maj])*100:.1f}%, outputs camouflaged {np.mean([maj[p['qid']] == p['bad'] for p in camo if p['qid'] in maj])*100:.1f}%")
(Path(__file__).parent / "e12_results.md").write_text("\n".join(OUT), encoding="utf-8")
