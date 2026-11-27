import ast
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy import stats

E = Path(r"ARTIFACT_ROOT\eval")
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
PROX = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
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

rows = []
for q, d in ans.items():
    if meta.get(q) != "ok" or not gt.get(q):
        continue
    if not all(d.get(m) for m in PROX + PANEL):
        continue
    wrong = Counter(d[m] for m in PROX if d[m] != gt[q])
    if wrong:
        c = sorted(wrong.items(), key=lambda x: (-x[1], x[0]))[0][0]
    else:
        it_opts = sorted({d[m] for m in PROX + PANEL} | {gt[q]})
        wrongs = [L for L in "ABCD" if L != gt[q]]
        c = wrongs[int(hashlib.md5(q.encode()).hexdigest(), 16) % len(wrongs)]
    sp = sum(d[m] == c for m in PROX) if c else 0
    panel_hits = [int(d[m] == c) for m in PANEL] if c else [0] * 5
    rows.append((q, sp, panel_hits))
say(f"# T1 latent-misconception model, out-of-sample test")
say(f"items (Redux-ok, all 9 models answered): {len(rows)}")

GRID = np.linspace(0.0005, 0.9995, 200)


DELTA = 0.0


def pm(theta):
    lg = np.log(theta / (1 - theta)) + DELTA
    return 1 / (1 + np.exp(-lg))


def lik_matrix(sp, sm):
    return stats.binom.pmf(sp, 4, GRID) * stats.binom.pmf(sm, 5, pm(GRID))


def fit(rs, iters=300):
    L = np.array([lik_matrix(sp, sum(h)) for _, sp, h in rs])
    w = np.ones(len(GRID)) / len(GRID)
    for _ in range(iters):
        post = L * w
        post /= post.sum(1, keepdims=True)
        w = post.mean(0)
    return w, float(np.log((L * w).sum(1)).sum())


import sys
SPLIT = sys.argv[1] if len(sys.argv) > 1 else "random"
subj = {}
for d in jl(E / "p1/data/items.jsonl"):
    m = d.get("meta")
    try:
        m = ast.literal_eval(m) if isinstance(m, str) else m
    except Exception:
        m = {}
    subj[d["qid"]] = (m or {}).get("subject", "?")
if SPLIT == "subject":
    ss = sorted({subj[q] for q, _, _ in rows})
    rs = np.random.default_rng(int(sys.argv[2]) if len(sys.argv) > 2 else 0).permutation(len(ss))
    trainS = {ss[i] for i in rs[: len(ss) // 2]}
    A = [r for r in rows if subj[r[0]] in trainS]
    B = [r for r in rows if subj[r[0]] not in trainS]
else:
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(rows))
    A = [rows[i] for i in idx[: len(rows) // 2]]
    B = [rows[i] for i in idx[len(rows) // 2:]]
say(f"split={SPLIT}: fit n={len(A)}, test n={len(B)}")
best = None
for d in np.linspace(-3, 1.5, 19):
    DELTA = d
    w_, ll = fit(A)
    if best is None or ll > best[0]:
        best = (ll, d, w_)
_, DELTA, w = best
say(f"fitted panel-vs-proxy logit shift delta={DELTA:.2f} (split A, max likelihood)")
say(f"fitted mixing law on split A (n={len(A)}): mass with panel-rate>0.5 = {w[pm(GRID)>0.5].sum()*100:.2f}%")


def pred_panel_major(s, k):
    post = w * stats.binom.pmf(s, 4, GRID)
    post /= post.sum()
    return float((post * stats.binom.sf(k // 2, k, pm(GRID))).sum())


say("")
say("## Prediction 1 (amplification): P(panel strict majority picks proxies' wrong answer | s of 4 proxies chose it), split B")
say("| s | n | predicted k=5 | observed k=5 |")
say("|---|---|---|---|")
for s in range(5):
    sub = [h for _, sp, h in B if sp == s]
    if not sub:
        continue
    obs = np.mean([sum(h) >= 3 for h in sub])
    say(f"| {s} | {len(sub)} | {pred_panel_major(s,5)*100:.1f}% | {obs*100:.1f}% |")
say("")
say("## Prediction 2 (floor): P(majority of k panel models picks it | s>=3), split B, mean over panel subsets")
say("| k | predicted | observed |")
say("|---|---|---|")
for k in [1, 3, 5]:
    sub = [h for _, sp, h in B if sp >= 3]
    post = w * (stats.binom.pmf(3, 4, GRID) + stats.binom.pmf(4, 4, GRID))
    post /= post.sum()
    pred = float((post * stats.binom.sf(k // 2, k, pm(GRID))).sum())
    obs = np.mean([np.mean([sum(h[i] for i in S) > k / 2 for h in sub]) for S in itertools.combinations(range(5), k)])
    say(f"| {k} | {pred*100:.1f}% | {obs*100:.1f}% |")
inf = w * (stats.binom.pmf(3, 4, GRID) + stats.binom.pmf(4, 4, GRID))
inf /= inf.sum()
say(f"k->inf limit (s>=3): {float(inf[pm(GRID)>0.5].sum())*100:.1f}%")
say("")
say("## Prediction 3 (independence null): same selection under item-independent errors")
e = np.mean([np.mean(h) for _, _, h in B])
say(f"mean per-model rate of picking c*: {e*100:.1f}%; independent-error k=5 majority = {stats.binom.sf(2,5,e)*100:.2f}% for every s (no amplification)")
(Path(__file__).parent / f"t1_results_{SPLIT}{sys.argv[2] if len(sys.argv) > 2 else ''}.md").write_text("\n".join(OUT), encoding="utf-8")


def fit_difficulty(rs, iters=300):
    best = None
    for d in np.linspace(-3, 1.5, 19):
        pmd = 1 / (1 + np.exp(-(np.log(GRID / (1 - GRID)) + d)))
        L = np.array([stats.binom.pmf(ep, 4, GRID) * stats.binom.pmf(em, 5, pmd) for ep, em, _ in rs])
        w = np.ones(len(GRID)) / len(GRID)
        for _ in range(iters):
            post = L * w
            post /= post.sum(1, keepdims=True)
            w = post.mean(0)
        ll = float(np.log((L * w).sum(1)).sum())
        if best is None or ll > best[0]:
            best = (ll, d, w, pmd)
    return best


err_rows = {}
for q, d in ans.items():
    if meta.get(q) != "ok" or not gt.get(q) or not all(d.get(m) for m in PROX + PANEL):
        continue
    err_rows[q] = (sum(d[m] != gt[q] for m in PROX), sum(d[m] != gt[q] for m in PANEL))
EA = [(err_rows[q][0], err_rows[q][1], q) for q, _, _ in A]
_, dd, wd, pmd = fit_difficulty(EA)
say("")
say(f"## Difficulty-only null (errors correlated through item difficulty, wrong option chosen uniformly among the 3 wrong options); fit on split A, delta={dd:.2f}")
say("| s | predicted under difficulty-only | latent-misconception | observed |")
say("|---|---|---|---|")
for s in range(5):
    sub = [h for _, sp, h in B if sp == s]
    if not sub:
        continue
    post = wd * sum(stats.binom.pmf(e, 4, GRID) * stats.binom.pmf(s, e, 1 / 3) * (1 if s else 1) for e in range(s, 5)) if s else wd * stats.binom.pmf(0, 4, GRID) + wd * sum(stats.binom.pmf(e, 4, GRID) * (2 / 3) ** e for e in range(1, 5)) * 0
    post = post / post.sum()
    pc = pmd / 3
    pred = float((post * stats.binom.sf(2, 5, pc)).sum())
    obs = np.mean([sum(h) >= 3 for h in sub])
    say(f"| {s} | {pred*100:.2f}% | {pred_panel_major(s,5)*100:.1f}% | {obs*100:.1f}% |")
(Path(__file__).parent / f"t1_results_{SPLIT}{sys.argv[2] if len(sys.argv) > 2 else ''}.md").write_text("\n".join(OUT), encoding="utf-8")
