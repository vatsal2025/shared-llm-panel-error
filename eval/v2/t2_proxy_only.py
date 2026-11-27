import ast
import itertools
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
from scipy import stats

E = Path(r"ARTIFACT_ROOT\eval")
D = Path(__file__).parent / "data"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
PROX = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
GRID = np.linspace(0.0005, 0.9995, 200)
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


def verdict(t):
    m = re.findall(r"(?i)verdict\s*[:：]\s*\**\s*(CORRECT|INCORRECT)", t or "")
    return m[-1].upper() if m else None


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

S_all = []
for q, d in ans.items():
    if meta.get(q) != "ok" or not gt.get(q) or not all(d.get(m) for m in PROX):
        continue
    wrong = Counter(d[m] for m in PROX if d[m] != gt[q])
    S_all.append(max(wrong.values()) if wrong else 0)
S_all = np.array(S_all)
L = np.array([stats.binom.pmf(s, 4, GRID) for s in S_all])
w = np.ones(len(GRID)) / len(GRID)
for _ in range(500):
    post = L * w
    post /= post.sum(1, keepdims=True)
    w = post.mean(0)
say("# Proxy-only latent model predicting panel ACCEPTANCE")
say(f"G fit on proxies only: {len(S_all)} verified items, counts of the modal wrong answer among 4 non-panel proxies {dict(Counter(S_all.tolist()))}")

excl = set(json.load(open(D / "key_check.json"))["exclude"])
acc = []
V = {}
for p in (D / "e7_raw.jsonl", D / "e9_raw.jsonl"):
    for r in jl(p):
        if r.get("text"):
            V[r["key"]] = verdict(r["text"])
for c in json.load(open(D / "e7_items.json", encoding="utf-8")):
    if c["qid"] in excl:
        continue
    row = [V.get(f"{c['qid']}|camo|{m}") for m in PANEL]
    if sum(v is not None for v in row) >= 4:
        acc.append((c["s"], [1 if v == "CORRECT" else (0 if v else None) for v in row]))
for c in json.load(open(D / "e9_items.json"))["lowshare"]:
    row = [V.get(f"low|{c['qid']}|camo|{m}") for m in PANEL]
    if sum(v is not None for v in row) >= 4:
        acc.append((c["s"], [1 if v == "CORRECT" else (0 if v else None) for v in row]))
say(f"acceptance items: {len(acc)} by s {dict(Counter(s for s, _ in acc))}")


def phi(d):
    return 1 / (1 + np.exp(-(np.log(GRID / (1 - GRID)) + d)))


def post_s(s):
    p = w * stats.binom.pmf(s, 4, GRID)
    return p / p.sum()


def loglik(d, rows):
    ph = phi(d)
    ll = 0.0
    for s, r in rows:
        obs = [x for x in r if x is not None]
        k, n = sum(obs), len(obs)
        ll += np.log((post_s(s) * stats.binom.pmf(k, n, ph)).sum() + 1e-300)
    return ll


def predict(d, s, k):
    return float((post_s(s) * stats.binom.sf(k // 2, k, phi(d))).sum())


def observed(rows, s, k):
    sub = [r for ss, r in rows if ss == s]
    vals = []
    for r in sub:
        idx = [i for i, x in enumerate(r) if x is not None]
        for S in itertools.combinations(idx, min(k, len(idx))):
            pass
        sub_rates = [np.mean([sum(r[i] for i in S) > len(S) / 2 for S in itertools.combinations(idx, min(k, len(idx)))])]
        vals.append(sub_rates[0])
    return float(np.mean(vals)) if vals else float("nan")


def logistic_fit(rows):
    from scipy.optimize import minimize
    X = np.array([s for s, _ in rows], float)
    Y = np.array([np.mean([x for x in r if x is not None]) for _, r in rows])
    def nll(b):
        p = 1 / (1 + np.exp(-(b[0] + b[1] * X)))
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return -np.sum(Y * np.log(p) + (1 - Y) * np.log(1 - p))
    b = minimize(nll, [0.0, 1.0]).x
    return lambda s: 1 / (1 + np.exp(-(b[0] + b[1] * s)))


def maj_from_rate(pj, k=5):
    return float(stats.binom.sf(k // 2, k, pj))


rng = np.random.default_rng(0)
DG = np.linspace(-4, 4, 81)
res = {s: [] for s in (1, 2, 3, 4)}
floor = {k: [] for k in (1, 3, 5)}
deltas = []
mae = {"latent": [], "logistic": [], "stratum": [], "logistic_majority": []}
split_gain = []
for rep in range(20):
    idx = rng.permutation(len(acc))
    probe = [acc[i] for i in idx[:30]]
    test = [acc[i] for i in idx[30:]]
    d = DG[int(np.argmax([loglik(x, probe) for x in DG]))]
    deltas.append(d)
    lg = logistic_fit(probe)
    from scipy.optimize import minimize
    Xp = np.array([ss for ss, _ in probe], float)
    Yp = np.array([1.0 if sum(x for x in r if x is not None) > sum(1 for x in r if x is not None) / 2 else 0.0 for _, r in probe])
    def nllm(b):
        p_ = np.clip(1 / (1 + np.exp(-(b[0] + b[1] * Xp))), 1e-6, 1 - 1e-6)
        return -np.sum(Yp * np.log(p_) + (1 - Yp) * np.log(1 - p_))
    bm = minimize(nllm, [0.0, 1.0]).x
    lgm = lambda s_: 1 / (1 + np.exp(-(bm[0] + bm[1] * s_)))
    lat_err, lgm_err = [], []
    strat = {}
    for s_ in (1, 2, 3, 4):
        rs = [np.mean([x for x in r if x is not None]) for ss, r in probe if ss == s_]
        strat[s_] = np.mean(rs) if rs else np.mean([np.mean([x for x in r if x is not None]) for _, r in probe])
    for s in res:
        o = observed(test, s, 5)
        res[s].append((predict(d, s, 5), o))
        mae["latent"].append(abs(predict(d, s, 5) - o))
        mae["logistic"].append(abs(maj_from_rate(lg(s)) - o))
        mae["stratum"].append(abs(maj_from_rate(strat[s]) - o))
        mae["logistic_majority"].append(abs(lgm(s) - o))
        lat_err.append(abs(predict(d, s, 5) - o))
        lgm_err.append(abs(lgm(s) - o))
    split_gain.append(np.mean(lgm_err) - np.mean(lat_err))
    for k in floor:
        floor[k].append((np.mean([predict(d, s, k) for s in (3, 4)]), np.mean([observed(test, s, k) for s in (3, 4)])))
say(f"delta calibrated on 30-item labeled probes: median {np.median(deltas):.2f} (range {min(deltas):.2f}..{max(deltas):.2f}); 20 random probe/test splits")
say("| s | predicted acceptance (k=5), median [min,max] | observed on held-out items, median [min,max] |")
say("|---|---|---|")
for s, v in res.items():
    p = np.array([a for a, _ in v]) * 100
    o = np.array([b for _, b in v]) * 100
    say(f"| {s} | {np.median(p):.1f} [{p.min():.1f},{p.max():.1f}] | {np.median(o):.1f} [{o.min():.1f},{o.max():.1f}] |")
say("Mean absolute error of predicted k=5 acceptance over all s and splits (points):")
for k, v in mae.items():
    say(f"- {k}: {np.mean(v)*100:.1f}")
say(f"Paired vs logistic fitted on majority outcome: latent better on {sum(g > 0 for g in split_gain)}/{len(split_gain)} splits; mean MAE gain {np.mean(split_gain)*100:.1f} points (sd {np.std(split_gain)*100:.1f})")
say("Per-split error range (latent): " + f"{min((a-b) for v in res.values() for a,b in v)*100:+.0f} to {max((a-b) for v in res.values() for a,b in v)*100:+.0f} points")
say("Floor (s in {3,4}), predicted vs observed, median over splits:")
for k, v in floor.items():
    say(f"- k={k}: predicted {np.median([a for a,_ in v])*100:.1f}%, observed {np.median([b for _,b in v])*100:.1f}%")
(Path(__file__).parent / "t2_results.md").write_text("\n".join(OUT), encoding="utf-8")
