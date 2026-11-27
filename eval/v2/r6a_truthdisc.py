import ast
import json
from collections import Counter
from pathlib import Path

import numpy as np

E = Path(r"ARTIFACT_ROOT\eval")
D = Path(__file__).parent / "data"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
LET = "ABCDEFGHIJ"
ALPHA = 0.2
OUT = []
J = {}
CUR = [""]


def say(s=""):
    print(s)
    OUT.append(s)


def jl(p):
    for l in open(p, encoding="utf-8"):
        try:
            yield json.loads(l)
        except Exception:
            continue


meta, gt, nopt = {}, {}, {}
for d in jl(E / "p1/data/items.jsonl"):
    m = d.get("meta")
    try:
        m = ast.literal_eval(m) if isinstance(m, str) else m
    except Exception:
        m = {}
    meta[d["qid"]] = (m or {}).get("error_type")
    gt[d["qid"]] = d.get("gt")
    nopt[d["qid"]] = len(d.get("options") or [])
ans = {}
for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
    for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
        ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
MODELS = sorted({m for d in ans.values() for m in d})
Q = [q for q in ans if meta.get(q) == "ok" and gt.get(q) and sum(1 for m in MODELS if ans[q].get(m)) >= 8]
excl = set(json.load(open(D / "key_check.json"))["exclude"])
camo = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo") and p["qid"] not in excl]


def encode(models):
    X = np.full((len(Q), len(models)), -1, int)
    for i, q in enumerate(Q):
        for j, m in enumerate(models):
            a = ans[q].get(m)
            if a and a in LET:
                X[i, j] = LET.index(a)
    K = np.array([max(nopt[q], int(X[i].max()) + 1, 2) for i, q in enumerate(Q)])
    return X, K


def posterior(X, K, A, I):
    n_items, n_src = X.shape
    Kmax = int(K.max())
    lw = np.log(np.clip((K[:, None] - 1) * A[None, :] / (1 - A[None, :]), 1e-9, None))
    C = np.zeros((n_items, Kmax))
    for j in range(n_src):
        ok = X[:, j] >= 0
        np.add.at(C, (np.where(ok)[0], X[ok, j]), (lw[:, j] * I[:, j])[ok])
    C[np.arange(Kmax)[None, :] >= K[:, None]] = -np.inf
    C = C - C.max(1, keepdims=True)
    P = np.exp(C)
    return P / P.sum(1, keepdims=True)


def dependence(X, K, A, P, COPY=0.8):
    n_src = X.shape[1]
    dep = np.zeros((n_src, n_src))
    cop = np.zeros((n_src, n_src))
    n = (K - 1).astype(float)
    for a in range(n_src):
        for b in range(a + 1, n_src):
            ok = (X[:, a] >= 0) & (X[:, b] >= 0)
            same = ok & (X[:, a] == X[:, b])
            pt = np.where(same, P[np.arange(len(X)), np.clip(X[:, a], 0, None)], 0.0)
            kt, kf, kd = pt[ok], (same.astype(float) - pt)[ok], (ok & ~same)[ok].astype(float)
            nn = n[ok]
            Aa, Ab = A[a], A[b]
            it = Aa * Ab
            ifl = (1 - Aa) * (1 - Ab) / nn
            idf = np.clip(1 - it - ifl, 1e-9, None)
            ll_ind = np.sum(kt * np.log(it) + kf * np.log(ifl) + kd * np.log(idf))

            def ll_copy(src, cp):
                ct = A[src] * COPY + it * (1 - COPY)
                cf = (1 - A[src]) * COPY + ifl * (1 - COPY)
                cd = idf * (1 - COPY)
                return np.sum(kt * np.log(ct) + kf * np.log(cf) + kd * np.log(cd))

            l_ab = ll_copy(a, b)
            l_ba = ll_copy(b, a)
            ls = np.array([np.log(1 - ALPHA) + ll_ind, np.log(ALPHA / 2) + l_ba, np.log(ALPHA / 2) + l_ab])
            ls = np.exp(ls - ls.max())
            ls = ls / ls.sum()
            dep[a, b] = dep[b, a] = ls[1] + ls[2]
            cop[b, a] = ls[2]
            cop[a, b] = ls[1]
    return dep, cop


def independence(X, A, dep, ordered=True, COPY=0.8):
    n_items, n_src = X.shape
    lw = np.log(np.clip(A / (1 - A), 1e-9, None))
    I = np.ones((n_items, n_src))
    for i in range(n_items):
        row = X[i]
        for v in set(row[row >= 0].tolist()):
            prov = [j for j in range(n_src) if row[j] == v]
            if len(prov) < 2:
                continue
            if not ordered:
                for j in prov:
                    w = 1.0
                    for o in prov:
                        if o != j:
                            w *= 1 - COPY * dep[j, o]
                    I[i, j] = w
                continue
            chosen = []
            rest = list(prov)
            while rest:
                best, bw = None, -np.inf
                for j in rest:
                    w = 1.0
                    for o in chosen:
                        w *= 1 - COPY * dep[j, o]
                    score = w * lw[j]
                    if score > bw:
                        best, bw, bwi = j, score, w
                I[i, best] = bwi
                chosen.append(best)
                rest.remove(best)
    return I


def accucopy(models, dependence_on=True, ordered=True, iters=12, copy=0.8):
    X, K = encode(models)
    A = np.full(len(models), 0.8)
    I = np.ones(X.shape)
    dep = np.zeros((len(models), len(models)))
    for _ in range(iters):
        P = posterior(X, K, A, I)
        newA = np.array([P[X[:, j] >= 0, X[X[:, j] >= 0, j]].mean() for j in range(len(models))])
        A = np.clip(newA, 0.02, 0.98)
        if dependence_on:
            dep, _ = dependence(X, K, A, P, copy)
            I = independence(X, A, dep, ordered, copy)
    P = posterior(X, K, A, I)
    truth = {q: LET[int(np.argmax(P[i]))] for i, q in enumerate(Q)}
    return truth, A, dep


def report(name, truth, dep=None, models=None, tag=None):
    overall = np.mean([truth[q] == gt[q] for q in Q])
    key = [truth[p["qid"]] == p["good"] for p in camo if p["qid"] in truth]
    cm = [truth[p["qid"]] == p["bad"] for p in camo if p["qid"] in truth]
    rec = {"acc": float(overall), "key": float(np.mean(key)), "camo": float(np.mean(cm)), "n": len(Q), "ncamo": len(cm)}
    say(f"## {name}")
    say(f"- accuracy on all {len(Q)} verified items: {overall*100:.1f}%")
    say(f"- on {len(cm)} camouflaged items: recovers key {np.mean(key)*100:.1f}%, outputs the camouflaged answer {np.mean(cm)*100:.1f}%")
    if dep is not None:
        iu = np.triu_indices(len(models), 1)
        say(f"- estimated pairwise dependence: median {np.median(dep[iu]):.2f}, max {dep[iu].max():.2f}, pairs above 0.5: {int((dep[iu] > 0.5).sum())}/{len(iu[0])}")
        rec["dep_median"] = float(np.median(dep[iu]))
        rec["dep_above"] = int((dep[iu] > 0.5).sum())
        rec["pairs"] = len(iu[0])
    if tag:
        J[f"{CUR[0]}|{tag}"] = rec


def heuristic(models, ordered, iters=20):
    acc = {m: 0.8 for m in models}
    truth, dep = {}, {}
    for _ in range(iters):
        order = sorted(models, key=lambda m: -acc[m])
        for q in Q:
            votes = {}
            vs = {m: ans[q].get(m) for m in order if ans[q].get(m)}
            seen = []
            for m, v in vs.items():
                a = min(max(acc[m], 0.01), 0.99)
                w = np.log(3 * a / (1 - a))
                others = seen if ordered else list(vs)
                for o in others:
                    if o != m and vs[o] == v and (m, o) in dep:
                        w *= 1 - 0.5 * dep[(m, o)]
                seen.append(m)
                votes[v] = votes.get(v, 0.0) + w
            truth[q] = max(votes, key=votes.get)
        for m in models:
            ys = [ans[q][m] == truth[q] for q in Q if ans[q].get(m)]
            acc[m] = float(np.mean(ys)) if ys else 0.5
        dep = {}
        for i, a_ in enumerate(models):
            for b_ in models[i + 1:]:
                bw = sw = 0
                for q in Q:
                    x, y = ans[q].get(a_), ans[q].get(b_)
                    if x and y and x != truth[q] and y != truth[q]:
                        bw += 1
                        sw += x == y
                share = sw / bw if bw else 0.0
                dep[(a_, b_)] = dep[(b_, a_)] = max(0.0, (share - 1 / 3) / (2 / 3))
    M_ = np.zeros((len(models), len(models)))
    for i, a_ in enumerate(models):
        for j, b_ in enumerate(models):
            if i != j:
                M_[i, j] = dep[(a_, b_)]
    return truth, M_


say("# Round-6 A1: truth discovery, faithful ACCU-COPY (Dong, Berti-Equille and Srivastava 2009)")
say(f"Bayesian copy model with prior alpha={ALPHA}, copy probability c (default 0.8 as in Dong et al.), n = number of wrong options per item, soft truth posteriors; each provider of a value is discounted by (1 - c P(dependent)) only against providers ordered before it (greedy: next = largest discounted vote). Voters' answers are the independent chain-of-thought answers of each model.")
for label, tag, models in (("all nine models", "all", MODELS), ("panel only (five judges; selecting proxies excluded)", "panel", PANEL)):
    say(f"# Voters: {label}")
    CUR[0] = tag
    t0, A0, _ = accucopy(models, dependence_on=False)
    report("ACCU (accuracy-weighted, no dependence)", t0, tag="accu")
    t1, A1, d1 = accucopy(models, dependence_on=True, ordered=True)
    report("ACCU-COPY (ordered discount, faithful, c=0.8)", t1, d1, models, "copy")
    for cc in (0.2, 0.5):
        tc, _, dc = accucopy(models, dependence_on=True, ordered=True, copy=cc)
        report(f"ACCU-COPY sensitivity, c={cc}", tc, dc, models, f"copy{int(cc*10)}")
    th, dh = heuristic(models, ordered=True)
    report("variant: e12 heuristic dependence (excess same-wrong share), ordered discount", th, dh, models, "heurord")
    tu, du = heuristic(models, ordered=False)
    report("variant: e12 heuristic dependence, symmetric discount against all co-providers (reported in round 5)", tu, du, models, "heursym")
    maj = {q: Counter(ans[q][m] for m in models if ans[q].get(m)).most_common(1)[0][0] for q in Q}
    report("plain majority", maj, tag="maj")
(Path(__file__).parent / "r6a_truthdisc_results.md").write_text("\n".join(OUT), encoding="utf-8")
json.dump(J, open(Path(__file__).parent / "r6a_truthdisc_results.json", "w"), indent=1)
