from __future__ import annotations

import argparse
import itertools
import math
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

from analyze import Votes, err_matrix, mean_phi, paired_boot, plurality_credit, strata_of
from collect import ARM_POOL, DATA, POOL, RAW, STRATEGIES, load_items

ARMS = ["cot"] + [f"strat_{s}" for s in STRATEGIES] + ["pot", "perm"]
SIMS = 4000
POINTS = []
RNG = np.random.default_rng(1)


def half_of(q):
    return int(q.split("_")[-1][:8], 16) % 2


def wrong_agreement(V, qs, voters):
    same = tot = 0
    for q in qs:
        wrong = [V.ans(a, q, m, s) for a, m, s in voters]
        wrong = [x for x in wrong if x is not None and not V.ok(q, x)]
        w = len(wrong)
        tot += w * (w - 1) // 2
        same += sum(c * (c - 1) // 2 for c in Counter(wrong).values())
    return (same / tot) if tot else 0.5


ESTIMATOR = "mm"


def rho_moment(E):
    n = E.shape[0]
    p = 1 - E.mean()
    if n < 2 or p <= 0 or p >= 1:
        return float("nan")
    C = np.cov(E, bias=True)
    return float((C.sum() - np.trace(C)) / (n * (n - 1) * p * (1 - p)))


def fit(V, qs, voters):
    E = err_matrix(V, qs, voters)
    p = float(1 - E.mean())
    rho = rho_moment(E) if ESTIMATOR == "mm" else mean_phi(E)
    if not np.isfinite(rho):
        rho = 0.0
    w = wrong_agreement(V, qs, voters)
    missing = float(np.mean([[V.ans(a, q, m, s) is None for q in qs] for a, m, s in voters]))
    return {"p": p, "rho": float(np.clip(rho, 1e-4, 0.999)), "w": float(np.clip(w, 1e-3, 1.0)), "missing": missing}


_crp = {}


def crp_max_dist(n, a, sims=6000):
    key = (n, round(a, 2))
    if key in _crp:
        return _crp[key]
    rng = np.random.default_rng(hash(key) % (2 ** 32))
    dist = np.zeros(n + 1)
    if n == 0:
        dist[0] = 1.0
        _crp[key] = dist
        return dist
    for _ in range(sims):
        counts = []
        for i in range(n):
            if not counts or rng.random() < a / (a + i):
                counts.append(1)
            else:
                r = rng.random() * i
                c = 0
                for j, x in enumerate(counts):
                    c += x
                    if r < c:
                        counts[j] += 1
                        break
        dist[max(counts)] += 1
    dist /= sims
    _crp[key] = dist
    return dist


_cache = {}


def predict(n, prm, sims=SIMS):
    key = (n, round(prm["p"], 3), round(prm["rho"], 3), round(prm["w"], 2))
    if key in _cache:
        return _cache[key]
    p = min(max(prm["p"], 1e-4), 1 - 1e-4)
    rho = prm["rho"]
    al = p * (1 - rho) / rho
    be = (1 - p) * (1 - rho) / rho
    a = 1.0 / prm["w"] - 1.0
    th = RNG.beta(al, be, sims)
    K = np.bincount(RNG.binomial(n, th), minlength=n + 1) / sims
    credit = 0.0
    for k in range(1, n + 1):
        if K[k] == 0:
            continue
        d = crp_max_dist(n - k, a, 3000 if n > 20 else 6000)
        win = d[: min(k, len(d))].sum()
        tie = d[k] if k < len(d) else 0.0
        credit += K[k] * (win + 0.5 * tie)
    _cache[key] = credit
    return credit


def ceiling(prm, sims=20000, sticks=1000):
    p = min(max(prm["p"], 1e-4), 1 - 1e-4)
    rho = prm["rho"]
    th = RNG.beta(p * (1 - rho) / rho, (1 - p) * (1 - rho) / rho, sims)
    a = max(1.0 / prm["w"] - 1.0, 1e-6)
    v = RNG.beta(1.0, a, (sims, sticks))
    rest = np.cumprod(1 - v, axis=1)
    w = v * np.concatenate([np.ones((sims, 1)), rest[:, :-1]], axis=1)
    m = w.max(axis=1)
    return float(np.mean(th > (1 - th) * m))


def by_bench(items, qs):
    d = defaultdict(list)
    for q in qs:
        d[items[q]["bench"]].append(q)
    return d


def observed(V, qs, voters):
    return float(np.mean([plurality_credit(V, q, [V.ans(a, q, m, s) for a, m, s in voters]) for q in qs]))


def complete(V, qs, voters):
    return [q for q in qs if all((q, m, s) in V.arm(a) for a, m, s in voters)]


def pools(V, models, qs_sub):
    out = {"labs×cot": [("cot", m, 0) for m in models]}
    for m in models:
        out[f"{m}×methods"] = [(a, m, 0) for a in ARMS if a != "perm"]
        if all((q, m, 4) in V.arm("cot") for q in qs_sub[:20]):
            out[f"{m}×samples"] = [("cot", m, s) for s in range(5)]
    out["all-configs"] = [(a, m, 0) for a in ARMS for m in models]
    return out


def validate_law(V, items, models, base_qs, out):
    rows = []
    out.append("## H7. Correlated-Condorcet law: fit on half A (pairs only), predict ensembles on half B\n")
    out.append("| pool | size | subsets | mean observed | mean predicted | MAE pp |")
    out.append("|---|---|---|---|---|---|")
    for name, voters in pools(V, models, base_qs).items():
        qs = complete(V, base_qs, voters)
        if len(qs) < 50:
            continue
        bb = by_bench(items, qs)
        sizes = range(3, len(voters) + 1) if len(voters) <= 10 else [s for s in (3, 5, 7, 10, 15, 20, 25, 30) if s < len(voters)] + [len(voters)]
        for size in sizes:
            if math.comb(len(voters), size) <= 30:
                subs = list(itertools.combinations(voters, size))
            else:
                seen = set()
                while len(seen) < 30:
                    seen.add(tuple(sorted(RNG.choice(len(voters), size, replace=False).tolist())))
                subs = [tuple(voters[i] for i in s) for s in sorted(seen)]
            errs, obs_l, pred_l = [], [], []
            for sub in subs:
                o_tot = p_tot = n_tot = 0.0
                for b, bq in bb.items():
                    A = [q for q in bq if half_of(q) == 0]
                    B = [q for q in bq if half_of(q) == 1]
                    if len(A) < 10 or len(B) < 10:
                        continue
                    prm = fit(V, A, list(sub))
                    o_tot += observed(V, B, list(sub)) * len(B)
                    p_tot += predict(size, prm) * len(B)
                    n_tot += len(B)
                if n_tot:
                    o, p = o_tot / n_tot, p_tot / n_tot
                    POINTS.append({"pool": name, "size": size, "observed": o, "predicted": p})
                    obs_l.append(o)
                    pred_l.append(p)
                    errs.append(abs(o - p))
            if errs:
                rows.append((name, size, len(errs), float(np.mean(obs_l)), float(np.mean(pred_l)), float(np.mean(errs))))
                out.append(f"| {name} | {size} | {len(errs)} | {np.mean(obs_l)*100:.2f} | {np.mean(pred_l)*100:.2f} | {np.mean(errs)*100:.2f} |")
    if rows:
        mae = np.average([r[5] for r in rows], weights=[r[2] for r in rows])
        out.append(f"\n**H7 overall MAE = {mae*100:.2f}pp** over {sum(r[2] for r in rows)} ensemble evaluations (bar ≤ 1.5pp)\n")
    return rows


def ceilings(V, items, models, base_qs, out):
    out.append("## Infinite-ensemble ceilings (law, full data), per benchmark\n")
    out.append("| benchmark | pool | N | p̄ | ρ | w | observed plurality | predicted N-plurality | ceiling A∞ | oracle (any correct) |")
    out.append("|---|---|---|---|---|---|---|---|---|---|")
    res = {}
    for name, voters in pools(V, models, base_qs).items():
        if name not in ("labs×cot", "all-configs") and not name.endswith("samples"):
            continue
        qs = complete(V, base_qs, voters)
        for b, bq in sorted(by_bench(items, qs).items()):
            if len(bq) < 20:
                continue
            prm = fit(V, bq, voters)
            ob = observed(V, bq, voters)
            pr = predict(len(voters), prm)
            ce = ceiling(prm)
            orc = float(np.mean([any(V.ok(q, V.ans(a, q, m, s)) for a, m, s in voters) for q in bq]))
            res[(name, b)] = {"n": len(bq), **prm, "observed": ob, "predicted": pr, "ceiling": ce, "oracle": orc}
            out.append(f"| {b} | {name} | {len(bq)} | {prm['p']*100:.1f} | {prm['rho']:.3f} | {prm['w']:.2f} | {ob*100:.1f} | {pr*100:.1f} | {ce*100:.1f} | {orc*100:.1f} |")
    out.append("")
    return res


def set_objective(V, items, qs_by_b, sel, weights):
    tot = 0.0
    for b, bq in qs_by_b.items():
        tot += predict(len(sel), fit(V, bq, sel), 1500) * weights[b]
    return tot


def greedy(V, items, qs, configs, k, mode):
    qs_by_b = {b: v for b, v in by_bench(items, qs).items() if len(v) >= 10}
    n = sum(len(v) for v in qs_by_b.values())
    weights = {b: len(v) / n for b, v in qs_by_b.items()}
    sel = []
    for _ in range(k):
        best, bv = None, -1
        for c in configs:
            if c in sel:
                continue
            cand = sel + [c]
            if mode == "law":
                v = set_objective(V, items, qs_by_b, cand, weights) if len(cand) > 1 else 1 - err_matrix(V, qs, cand).mean()
            else:
                v = observed(V, qs, cand)
            if v > bv:
                best, bv = c, v
        sel.append(best)
    return sel


def selection(V, items, models, base_qs, out, mode="law", per_bench=False):
    configs = [(a, m, 0) for a in ARMS if a != "perm" for m in models]
    qs = complete(V, base_qs, configs + [("cot", m, 0) for m in models])
    if len(qs) < 100:
        out.append(f"## H8 ({mode}) — insufficient complete questions ({len(qs)})\n")
        return None
    tag = f"H8 {'per-benchmark' if per_bench else 'global'} selection, objective={mode}"
    out.append(f"## {tag} — {len(qs)} questions, 2-fold cross-fitted\n")
    sel_s, base_s, order = [], [], []
    chosen = {}
    for h in (0, 1):
        A = [q for q in qs if half_of(q) == h]
        B = [q for q in qs if half_of(q) != h]
        groups = by_bench(items, A) if per_bench else {"all": A}
        for g, Aq in groups.items():
            sel = greedy(V, items, Aq, configs, 5, mode)
            chosen[f"fold{h}:{g}"] = sel
            Bq = [q for q in B if per_bench is False or items[q]["bench"] == g]
            for q in Bq:
                sel_s.append(plurality_credit(V, q, [V.ans(a, q, m, s) for a, m, s in sel]))
                base_s.append(plurality_credit(V, q, [V.ans("cot", q, m) for m in models]))
                order.append(q)
    d, lo, hi, p = paired_boot(sel_s, base_s, strata_of(order, items))
    for k, v in chosen.items():
        out.append(f"- {k}: " + ", ".join(f"{m}/{a}" for a, m, _ in v))
    out.append(f"\nselected {np.mean(sel_s)*100:.2f} vs 5-lab CoT plurality {np.mean(base_s)*100:.2f}: Δ = {d:+.2f}pp [{lo:+.2f}, {hi:+.2f}], p = {p:.4f}  (bar p<0.05, Δ≥+1.0)\n")
    return {"delta": d, "ci": [lo, hi], "p": p, "sel": float(np.mean(sel_s)), "base": float(np.mean(base_s)), "chosen": {k: [list(x) for x in v] for k, v in chosen.items()}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="")
    ap.add_argument("--out", default=str(DATA / "law_report"))
    ap.add_argument("--skip-law", action="store_true")
    ap.add_argument("--estimator", default="mm", choices=["mm", "phi"])
    a = ap.parse_args()
    global ESTIMATOR
    ESTIMATOR = a.estimator
    items = load_items(DATA / "items.jsonl")
    models = a.models.split(",") if a.models else ARM_POOL
    V = Votes(items)
    base = sorted(items)
    out = ["# FTX law + selection\n"]
    res = {}
    if not a.skip_law:
        res["law"] = validate_law(V, items, models, base, out)
        res["law_points"] = POINTS
        res["ceilings"] = {f"{k[0]}|{k[1]}": v for k, v in ceilings(V, items, models, base, out).items()}
    res["h8_primary"] = selection(V, items, models, base, out, "law", False)
    res["h8_per_bench"] = selection(V, items, models, base, out, "law", True)
    res["h8_empirical"] = selection(V, items, models, base, out, "empirical", False)
    Path(a.out + ".md").write_text("\n".join(out), encoding="utf-8")
    Path(a.out + ".json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
