from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

from collect import ARM_POOL, DATA, EXT_POOL, LAB, POOL, RAW, STRATEGIES, arm_files, load_items
from scoring import Canon, correct

METHODS = ["cot"] + [f"strat_{s}" for s in STRATEGIES]
CANON = Canon(str(Path(__file__).parent / 'data' / 'canon_memo.json'))
CAPS = {k: int(v) for k, v in (x.split("=") for x in os.environ.get("FTX_CAPS", "mai-thinking-1=16000").split(",") if x)}
RNG = np.random.default_rng(0)


def load_arm(arm, items):
    out = {}
    rank_of = {}
    excl = [t for t in os.environ.get("FTX_EXCLUDE_TAGS", "").split(",") if t]
    files = [p for p in arm_files(arm) if not any(p.name.endswith(f"__{t}.jsonl") for t in excl)]
    lines = (l for p in files for l in open(p, encoding="utf-8"))
    for l in lines:
        if not l.strip():
            continue
        try:
            r = json.loads(l)
        except ValueError:
            continue
        it = items.get(r["qid"])
        if it is None:
            continue
        k = (r["qid"], r["model"], r["s"])
        cap = CAPS.get(r["model"])
        if cap and (r.get("completion_tokens") or 0) > cap:
            r["ans"] = None
        rank = 2 if r.get("ans") is not None else (1 if r.get("text") else 0)
        if k not in out or rank >= rank_of[k]:
            out[k] = CANON.key(it, r.get("ans"))
            rank_of[k] = rank
    return out


class Votes:
    def __init__(self, items):
        self.items = items
        self.arms = {}
        self.ok_cache = {}

    def arm(self, a):
        if a not in self.arms:
            self.arms[a] = load_arm(a, self.items)
        return self.arms[a]

    def ans(self, a, q, m, s=0):
        return self.arm(a).get((q, m, s))

    def ok(self, q, ans):
        k = (q, ans)
        if k not in self.ok_cache:
            self.ok_cache[k] = correct(self.items[q], ans)
        return self.ok_cache[k]


def plurality_credit(V, q, answers):
    c = Counter(a for a in answers if a is not None)
    if not c:
        return 0.0
    top = max(c.values())
    tied = [a for a, n in c.items() if n == top]
    return sum(V.ok(q, a) for a in tied) / len(tied)


def err_matrix(V, qs, voters):
    E = np.zeros((len(voters), len(qs)))
    for j, q in enumerate(qs):
        for i, (a, m, s) in enumerate(voters):
            E[i, j] = 0.0 if V.ok(q, V.ans(a, q, m, s)) else 1.0
    return E


def mean_phi(E):
    n = E.shape[0]
    C = np.cov(E, bias=True)
    sd = np.sqrt(np.diag(C))
    num = C.sum() - np.trace(C)
    den = np.outer(sd, sd).sum() - (sd ** 2).sum()
    if n < 2 or den <= 0:
        return float("nan")
    return float(num / den)


def n_eff(E):
    n = E.shape[0]
    r = mean_phi(E)
    if np.isnan(r):
        return float("nan"), r
    return n / (1 + (n - 1) * r), r


def boot_ci(E, B=1000, strata=None):
    n_q = E.shape[1]
    vals = []
    for _ in range(B):
        if strata is None:
            idx = RNG.integers(0, n_q, n_q)
        else:
            idx = np.concatenate([RNG.choice(s, len(s)) for s in strata])
        v, _ = n_eff(E[:, idx])
        if not np.isnan(v):
            vals.append(v)
    if not vals:
        return float("nan"), float("nan")
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def all_wrong_excess(E):
    obs = float(np.mean(E.min(axis=0) == 1))
    exp = float(np.prod(E.mean(axis=1)))
    return obs, exp, (obs / exp if exp > 0 else float("nan"))


def paired_boot(a, b, strata=None, B=10000):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    d = a - b
    obs = d.mean()
    n = len(d)
    bs = np.empty(B)
    for i in range(B):
        if strata is None:
            idx = RNG.integers(0, n, n)
        else:
            idx = np.concatenate([RNG.choice(s, len(s)) for s in strata])
        bs[i] = d[idx].mean()
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = 2 * min(np.mean(bs <= 0), np.mean(bs >= 0))
    return obs * 100, lo * 100, hi * 100, min(1.0, p)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj = [0.0] * len(ps)
    run = 0.0
    for r, i in enumerate(order):
        run = max(run, (len(ps) - r) * ps[i])
        adj[i] = min(1.0, run)
    return adj


def complete_qs(V, qs, voters):
    return [q for q in qs if all(V.ans(a, q, m, s) is not None or (q, m, s) in V.arm(a) for a, m, s in voters)]


def strata_of(qs, items):
    by = defaultdict(list)
    for i, q in enumerate(qs):
        by[items[q]["bench"]].append(i)
    return [np.array(v) for v in by.values()]


def section_core(V, items, models, out):
    qs_all = sorted(items)
    voters = [("cot", m, 0) for m in models]
    qs = [q for q in qs_all if all((q, m, 0) in V.arm("cot") for m in models)]
    out.append(f"## 1. Core CoT pool — {len(models)} labs, {len(qs)} questions with all answers present\n")
    out.append("| benchmark | N | " + " | ".join(models) + " | plurality | oracle | mean φ | n_eff [95% CI] | all-wrong obs | indep. exp | excess |")
    out.append("|" + "---|" * (len(models) + 9))
    res = {}
    groups = [("ALL", qs)]
    for fam in ("classic", "modern"):
        groups.append((f"ALL-{fam}", [q for q in qs if items[q]["family"] == fam]))
    for b in sorted({items[q]["bench"] for q in qs}):
        groups.append((b, [q for q in qs if items[q]["bench"] == b]))
    for name, g in groups:
        if not g:
            continue
        E = err_matrix(V, g, voters)
        accs = 1 - E.mean(axis=1)
        plur = np.mean([plurality_credit(V, q, [V.ans("cot", q, m) for m in models]) for q in g])
        orc = float(np.mean(E.min(axis=0) == 0))
        ne, r = n_eff(E)
        st = strata_of(g, items) if name.startswith("ALL") else None
        lo, hi = boot_ci(E, 500, st)
        o, e, x = all_wrong_excess(E)
        res[name] = {"n": len(g), "acc": dict(zip(models, accs.tolist())), "plurality": plur, "oracle": orc, "phi": r, "n_eff": ne, "ci": [lo, hi], "all_wrong": o, "indep": e, "excess": x}
        out.append(f"| {name} | {len(g)} | " + " | ".join(f"{a*100:.1f}" for a in accs) + f" | {plur*100:.1f} | {orc*100:.1f} | {r:.3f} | {ne:.2f} [{lo:.2f}, {hi:.2f}] | {o*100:.2f}% | {e*100:.4f}% | {x:.0f}× |")
    out.append("")
    return res, qs


def section_pairs(V, items, models, qs, out):
    out.append("## 2. Pairwise error correlation vs pair accuracy (Kim et al. 2025 test, on our pool)\n")
    out.append("| pair | same lab | φ | mean acc | P(same wrong answer \\| both wrong) |")
    out.append("|---|---|---|---|---|")
    rows = []
    for a, b in itertools.combinations(models, 2):
        ea = np.array([0 if V.ok(q, V.ans("cot", q, a)) else 1 for q in qs])
        eb = np.array([0 if V.ok(q, V.ans("cot", q, b)) else 1 for q in qs])
        phi = float(np.corrcoef(ea, eb)[0, 1])
        both = [q for q, x, y in zip(qs, ea, eb) if x and y]
        same = np.mean([V.ans("cot", q, a) == V.ans("cot", q, b) and V.ans("cot", q, a) is not None for q in both]) if both else float("nan")
        acc = 1 - (ea.mean() + eb.mean()) / 2
        sl = LAB.get(a) == LAB.get(b)
        rows.append((a, b, phi, acc, same, sl))
        out.append(f"| {a} – {b} | {'yes' if sl else 'no'} | {phi:.3f} | {acc*100:.1f} | {same*100:.1f}% |")
    if len(rows) > 2:
        r = np.corrcoef([x[3] for x in rows], [x[2] for x in rows])[0, 1]
        out.append(f"\nCorrelation between pair accuracy and pair φ across {len(rows)} pairs: r = {r:.3f}")
        sl = [x[2] for x in rows if x[5]]
        cl = [x[2] for x in rows if not x[5]]
        if sl:
            out.append(f"Mean φ same-lab pairs = {np.mean(sl):.3f} (n={len(sl)}); cross-lab = {np.mean(cl):.3f} (n={len(cl)})")
        out.append("")
    return rows


def section_pool_size(V, items, models, qs, out):
    out.append("## 3. Pool-size curve (subsets; at most 60 random per size)\n")
    out.append("| k | subsets | mean plurality | mean n_eff | n_eff / k |")
    out.append("|---|---|---|---|---|")
    curve = {}
    E = err_matrix(V, qs, [("cot", m, 0) for m in models])
    A = [[V.ans("cot", q, m) for m in models] for q in qs]
    rng = np.random.default_rng(3)
    for k in range(1, len(models) + 1):
        pl, ne = [], []
        subs = list(itertools.combinations(range(len(models)), k))
        if len(subs) > 60:
            subs = [subs[i] for i in rng.choice(len(subs), 60, replace=False)]
        for sub in subs:
            pl.append(np.mean([plurality_credit(V, q, [A[j][i] for i in sub]) for j, q in enumerate(qs)]))
            if k > 1:
                ne.append(n_eff(E[list(sub)])[0])
        mne = float(np.mean(ne)) if ne else 1.0
        curve[k] = {"plurality": float(np.mean(pl)), "n_eff": mne}
        out.append(f"| {k} | {len(pl)} | {np.mean(pl)*100:.2f} | {mne:.2f} | {mne/k:.2f} |")
    out.append("")
    return curve


def ensemble_scores(V, qs, spec):
    return [plurality_credit(V, q, [V.ans(a, q, m, s) for a, m, s in spec]) for q in qs]


def section_decomposition(V, items, models, out):
    have = {a for a in METHODS if arm_files(a)}
    if len(have) < 2:
        out.append("## 4. Independence decomposition — not yet run (needs strategy arms)\n")
        return {}
    meths = [a for a in METHODS if a in have and a != "cot"]
    qs = sorted({q for (q, m, s) in V.arm(meths[0])})
    qs = [q for q in qs if all((q, m, 0) in V.arm(a) for a in ["cot"] + meths for m in models)]
    multi = (RAW / "cot.jsonl").exists() and any(s > 0 for (_, _, s) in V.arm("cot"))
    out.append(f"## 4. Where does independence come from? Model vs sample vs method — {len(qs)} questions\n")
    out.append("| ensemble | voters | calls | plurality | mean φ | n_eff |")
    out.append("|---|---|---|---|---|---|")
    st = strata_of(qs, items)
    res = {}

    def row(name, spec):
        E = err_matrix(V, qs, spec)
        ne, r = n_eff(E)
        sc = ensemble_scores(V, qs, spec)
        res[name] = {"scores": sc, "n_eff": ne, "phi": r, "plurality": float(np.mean(sc))}
        out.append(f"| {name} | {len(spec)} | {len(spec)} | {np.mean(sc)*100:.2f} | {r:.3f} | {ne:.2f} |")

    row("5 labs × CoT", [("cot", m, 0) for m in models])
    if len(meths) >= len(models):
        for m in models:
            row(f"{m} × {len(meths)} methods", [(a, m, 0) for a in meths])
        if multi:
            for m in models:
                spec = [("cot", m, s) for s in range(5)]
                if all((q, m, s) in V.arm("cot") for q in qs for _, _, s in spec):
                    row(f"{m} × 5 samples", spec)
        hs, he, hp = [], [], []
        for perm in itertools.permutations(meths[: len(models)]):
            spec = [(a, m, 0) for a, m in zip(perm, models)]
            hs.append(ensemble_scores(V, qs, spec))
            ne, r = n_eff(err_matrix(V, qs, spec))
            he.append(ne)
            hp.append(r)
        avg = np.mean(np.array(hs), axis=0)
        res["5 labs × 5 methods (avg over assignments)"] = {"scores": avg.tolist(), "n_eff": float(np.mean(he)), "phi": float(np.mean(hp)), "plurality": float(avg.mean())}
        out.append(f"| 5 labs × 5 methods (mean of {len(hs)} assignments) | 5 | 5 | {avg.mean()*100:.2f} | {np.mean(hp):.3f} | {np.mean(he):.2f} |")
        base = res["5 labs × CoT"]["scores"]
        d, lo, hi, p = paired_boot(avg, base, st)
        out.append(f"\n**H3 test** hetero − homogeneous CoT plurality: Δ = {d:+.2f}pp [{lo:+.2f}, {hi:+.2f}], p = {p:.4f} (bar: p<0.05 and Δ≥+1.0)\n")
        res["H3"] = {"delta": d, "ci": [lo, hi], "p": p}
    out.append("")
    return res


def section_decomposition_subset(V, items, models, out):
    cot = V.arm("cot")
    meths = [f"strat_{s}" for s in STRATEGIES]
    qs = [q for q in sorted(items) if all((q, m, s) in cot for m in models for s in range(5))
          and all((q, m, 0) in V.arm(a) for a in meths for m in models)]
    if len(qs) < 100:
        return {}
    out.append(f"## 4b. Independence decomposition on the resampling subset — {len(qs)} questions, all ensembles of 5\n")
    out.append("| ensemble | plurality | mean φ | n_eff [95% CI] |")
    out.append("|---|---|---|---|")
    st = strata_of(qs, items)
    res = {}

    def row(name, spec):
        E = err_matrix(V, qs, spec)
        ne, r = n_eff(E)
        lo, hi = boot_ci(E, 300, st)
        sc = float(np.mean(ensemble_scores(V, qs, spec)))
        res[name] = {"plurality": sc, "phi": r, "n_eff": ne, "ci": [lo, hi]}
        out.append(f"| {name} | {sc*100:.2f} | {r:.3f} | {ne:.2f} [{lo:.2f}, {hi:.2f}] |")

    row("5 labs × CoT (cross-lab)", [("cot", m, 0) for m in models])
    for m in models:
        row(f"{m} × 5 samples (within-model)", [("cot", m, s) for s in range(5)])
    for m in models:
        row(f"{m} × 5 methods (within-model)", [(a, m, 0) for a in meths])
    hs, he, hp = [], [], []
    for perm in itertools.permutations(meths):
        spec = [(a, m, 0) for a, m in zip(perm, models)]
        hs.append(np.mean(ensemble_scores(V, qs, spec)))
        ne, r = n_eff(err_matrix(V, qs, spec))
        he.append(ne)
        hp.append(r)
    res["5 labs × 5 methods"] = {"plurality": float(np.mean(hs)), "phi": float(np.mean(hp)), "n_eff": float(np.mean(he))}
    out.append(f"| 5 labs × 5 methods (mean of 120) | {np.mean(hs)*100:.2f} | {np.mean(hp):.3f} | {np.mean(he):.2f} |")
    out.append("")
    return res


def section_baselines(V, items, models, out):
    qs = sorted(items)
    qs = [q for q in qs if all((q, m, 0) in V.arm("cot") for m in models)]
    rows = []
    out.append("## 5. Matched-compute baselines vs 5-lab plurality (paired, same questions)\n")
    out.append("| method | calls | N | method acc | plurality acc | Δ pp [95% CI] | p | Holm p |")
    out.append("|---|---|---|---|---|---|---|---|")
    cot = V.arm("cot")
    half = {q: (int(q.split("_")[-1], 16) % 2) for q in qs}

    def best_on(h):
        sub = [q for q in qs if half[q] == h]
        return max(models, key=lambda m: np.mean([V.ok(q, V.ans("cot", q, m)) for q in sub]))

    kmax = max((s for (_, _, s) in cot), default=0) + 1
    if kmax >= 5:
        sc_q = [q for q in qs if all((q, m, s) in cot for m in models for s in range(5))]
    if kmax >= 5 and len(sc_q) >= 50:
        bm = {0: best_on(1), 1: best_on(0)}
        a = [plurality_credit(V, q, [V.ans("cot", q, bm[half[q]], s) for s in range(5)]) for q in sc_q]
        b = [plurality_credit(V, q, [V.ans("cot", q, m) for m in models]) for q in sc_q]
        rows.append(("best-single SC@5 (cross-fitted)", 5, sc_q, a, b))
        a = [plurality_credit(V, q, [V.ans("cot", q, m, s) for m in models for s in range(5)]) for q in sc_q]
        rows.append(("all-sample plurality 5×5", 25, sc_q, a, b))
    for arm, calls, kind in (("debate", 10, "plural"), ("moa", 6, "single"), ("perm", 5, "plural"), ("pot", 5, "plural")):
        A = V.arm(arm)
        if not A:
            continue
        if kind == "single":
            aq = [q for q in qs if any(k[0] == q for k in A)]
            agg = {k[0]: v for k, v in A.items()}
            a = [float(V.ok(q, agg[q])) for q in aq]
        else:
            aq = [q for q in qs if all((q, m, 0) in A for m in models)]
            a = [plurality_credit(V, q, [V.ans(arm, q, m) for m in models]) for q in aq]
        b = [plurality_credit(V, q, [V.ans("cot", q, m) for m in models]) for q in aq]
        if aq:
            rows.append((arm, calls, aq, a, b))
    if not rows:
        out.append("(no baseline arms yet)\n")
        return {}
    stats = [paired_boot(a, b, strata_of(q, items)) for _, _, q, a, b in rows]
    adj = holm([s[3] for s in stats])
    res = {}
    for (name, calls, q, a, b), (d, lo, hi, p), ap in zip(rows, stats, adj):
        out.append(f"| {name} | {calls} | {len(q)} | {np.mean(a)*100:.2f} | {np.mean(b)*100:.2f} | {d:+.2f} [{lo:+.2f}, {hi:+.2f}] | {p:.4f} | {ap:.4f} |")
        res[name] = {"n": len(q), "acc": float(np.mean(a)), "plurality": float(np.mean(b)), "delta": d, "ci": [lo, hi], "p": p, "holm": ap}
    out.append("")
    return res


def section_bias_variance(V, items, models, out):
    cot = V.arm("cot")
    qs = [q for q in sorted(items) if all((q, m, s) in cot for m in models for s in range(5))]
    if len(qs) < 50:
        return {}
    out.append(f"## 7. Bias vs variance of errors (Domingos 0-1 decomposition), {len(qs)} questions × 5 samples\n")
    out.append("| model | single-sample err | mode wrong (bias) | errors that are systematic | mean self-agreement |")
    out.append("|---|---|---|---|---|")
    res = {}
    modes = {}
    for m in models:
        e1 = bias = sysc = errs = 0
        agree = []
        for q in qs:
            ans = [V.ans("cot", q, m, s) for s in range(5)]
            c = Counter(a for a in ans if a is not None)
            mode = c.most_common(1)[0][0] if c else None
            modes[(q, m)] = mode
            mw = not V.ok(q, mode)
            agree.append((c[mode] / 5) if mode is not None else 0)
            for a in ans:
                w = not V.ok(q, a)
                e1 += w
                errs += w
                sysc += w and mw
            bias += mw
        res[m] = {"err": e1 / (5 * len(qs)), "bias": bias / len(qs), "systematic": sysc / max(errs, 1), "agree": float(np.mean(agree))}
        r = res[m]
        out.append(f"| {m} | {r['err']*100:.1f} | {r['bias']*100:.1f} | {r['systematic']*100:.1f}% | {r['agree']:.3f} |")
    wrong_plur = [q for q in qs if plurality_credit(V, q, [V.ans("cot", q, m) for m in models]) < 1]
    shared = 0
    for q in wrong_plur:
        wm = [modes[(q, m)] for m in models if modes[(q, m)] is not None and not V.ok(q, modes[(q, m)])]
        if wm and Counter(wm).most_common(1)[0][1] >= 2:
            shared += 1
    frac = shared / max(len(wrong_plur), 1)
    out.append(f"\nOf {len(wrong_plur)} questions where 5-lab plurality fails, {frac*100:.1f}% have ≥2 labs whose *modal* answer is the same wrong answer (shared bias, not sampling noise).\n")
    res["shared_bias_frac"] = frac
    return res


def section_contamination(V, items, models, out):
    qs = [q for q in sorted(items) if all((q, m, 0) in V.arm("cot") for m in models)]
    groups = {
        "AIME 2024": [q for q in qs if items[q]["bench"] == "aime" and items[q]["meta"].get("year") == 2024],
        "AIME 2025": [q for q in qs if items[q]["bench"] == "aime" and items[q]["meta"].get("year") == 2025],
    }
    rel = sorted({items[q]["meta"].get("release", "")[:10] for q in qs if items[q]["bench"] == "livebench"})
    for r in rel:
        groups[f"LiveBench {r}"] = [q for q in qs if items[q]["bench"] == "livebench" and items[q]["meta"].get("release", "")[:10] == r]
    groups["classic (likely contaminated)"] = [q for q in qs if items[q]["family"] == "classic"]
    out.append("## 8. Contamination check: older vs newer items\n")
    out.append("| group | N | mean acc | plurality | mean φ | n_eff |")
    out.append("|---|---|---|---|---|---|")
    res = {}
    for name, g in groups.items():
        if len(g) < 15:
            continue
        E = err_matrix(V, g, [("cot", m, 0) for m in models])
        ne, r = n_eff(E)
        pl = np.mean([plurality_credit(V, q, [V.ans("cot", q, m) for m in models]) for q in g])
        res[name] = {"n": len(g), "acc": float(1 - E.mean()), "plurality": float(pl), "phi": r, "n_eff": ne}
        out.append(f"| {name} | {len(g)} | {(1-E.mean())*100:.1f} | {pl*100:.1f} | {r:.3f} | {ne:.2f} |")
    out.append("")
    return res


KNOWLEDGE = {"mmlu", "mmlu_pro", "commonsenseqa", "strategyqa"}
COMPUTATION = {"gsm8k", "math500", "aime", "fresh2026"}


def _phi_gap(V, items, qs, voters, B=1000):
    kq = [q for q in qs if items[q]["bench"] in KNOWLEDGE]
    cq = [q for q in qs if items[q]["bench"] in COMPUTATION]
    if len(kq) < 30 or len(cq) < 30:
        return None
    Ek = err_matrix(V, kq, voters)
    Ec = err_matrix(V, cq, voters)
    gap = mean_phi(Ek) - mean_phi(Ec)
    bs = []
    for _ in range(B):
        a = mean_phi(Ek[:, RNG.integers(0, Ek.shape[1], Ek.shape[1])])
        b = mean_phi(Ec[:, RNG.integers(0, Ec.shape[1], Ec.shape[1])])
        if np.isfinite(a) and np.isfinite(b):
            bs.append(a - b)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return {"n_k": len(kq), "n_c": len(cq), "phi_k": mean_phi(Ek), "phi_c": mean_phi(Ec), "gap": gap, "ci": [float(lo), float(hi)]}


def section_h9(V, items, arm_models, out):
    out.append("## H9. Knowledge vs computation error correlation (confirmatory)\n")
    out.append("| data | voters | N know | N comp | φ know | φ comp | gap [95% CI] | pass (gap>0.10, CI>0) |")
    out.append("|---|---|---|---|---|---|---|---|")
    res = {}
    rows = []
    for arm in [f"strat_{s}" for s in STRATEGIES] + ["pot"]:
        voters = [(arm, m, 0) for m in arm_models]
        qs = [q for q in sorted(items) if all((q, m, 0) in V.arm(arm) for m in arm_models)]
        rows.append((arm, voters, qs))
    ext = [m for m in EXT_POOL if sum((q, m, 0) in V.arm("cot") for q in items) >= 0.5 * len(items)]
    if len(ext) >= 3:
        voters = [("cot", m, 0) for m in ext]
        qs = [q for q in sorted(items) if all((q, m, 0) in V.arm("cot") for m in ext)]
        rows.append(("cot extension pool", voters, qs))
    passes = 0
    for name, voters, qs in rows:
        r = _phi_gap(V, items, qs, voters)
        if r is None:
            continue
        ok = r["gap"] > 0.10 and r["ci"][0] > 0
        passes += ok and name != "cot extension pool"
        res[name] = {**r, "pass": ok}
        out.append(f"| {name} | {len(voters)} | {r['n_k']} | {r['n_c']} | {r['phi_k']:.3f} | {r['phi_c']:.3f} | {r['gap']:+.3f} [{r['ci'][0]:+.3f}, {r['ci'][1]:+.3f}] | {'yes' if ok else 'no'} |")
    ext_ok = res.get("cot extension pool", {}).get("pass")
    out.append(f"\n**H9:** arms passing {passes}/6 (need ≥5); extension pool {'passes' if ext_ok else 'fails or n/a'}. Supported only if both hold.\n")
    res["arms_passing"] = passes
    return res


def section_tool(V, items, models, out):
    P = V.arm("pot")
    if not P:
        return {}
    qs = [q for q in sorted(items) if items[q]["fmt"] in ("num", "math") and all((q, m, 0) in P and (q, m, 0) in V.arm("cot") for m in models)]
    if not qs:
        return {}
    out.append(f"## 6. Tool grounding (H5) — numeric/math items, N={len(qs)}\n")
    out.append("| model | CoT acc | PoT acc | φ(own CoT, own PoT) |")
    out.append("|---|---|---|---|")
    within = []
    for m in models:
        E = err_matrix(V, qs, [("cot", m, 0), ("pot", m, 0)])
        r = mean_phi(E)
        within.append(r)
        out.append(f"| {m} | {(1-E[0].mean())*100:.1f} | {(1-E[1].mean())*100:.1f} | {r:.3f} |")
    cross = mean_phi(err_matrix(V, qs, [("cot", m, 0) for m in models]))
    out.append(f"\nMean within-model CoT↔PoT φ = {np.nanmean(within):.3f}; mean cross-lab CoT φ = {cross:.3f}  (H5 holds if the first is lower)\n")
    return {"within": float(np.nanmean(within)), "cross": cross}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--items", default=str(DATA / "items.jsonl"))
    ap.add_argument("--models", default="")
    ap.add_argument("--arm-models", default="")
    ap.add_argument("--core-only", action="store_true")
    ap.add_argument("--out", default=str(DATA / "report"))
    a = ap.parse_args()
    items = load_items(a.items)
    models = (POOL + EXT_POOL) if a.models == "all" else (a.models.split(",") if a.models else POOL)
    V = Votes(items)
    out = ["# FTX results\n", f"Pool: {', '.join(models)}\n"]
    res = {}
    res["core"], qs = section_core(V, items, models, out)
    res["pairs"] = [list(r) for r in section_pairs(V, items, models, qs, out)]
    res["pool_size"] = section_pool_size(V, items, models, qs, out)
    if a.core_only:
        res["contamination"] = section_contamination(V, items, models, out)
        Path(a.out + ".md").write_text("\n".join(out), encoding="utf-8")
        Path(a.out + ".json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
        print("\n".join(out))
        return
    arm_models = a.arm_models.split(",") if a.arm_models else ARM_POOL
    out.append(f"\nIntervention-arm pool: {', '.join(arm_models)}\n")
    dec = section_decomposition(V, items, arm_models, out)
    res["decomposition"] = {k: {kk: vv for kk, vv in v.items() if kk != "scores"} for k, v in dec.items()}
    res["decomposition_subset"] = section_decomposition_subset(V, items, arm_models, out)
    res["baselines"] = section_baselines(V, items, arm_models, out)
    res["tool"] = section_tool(V, items, arm_models, out)
    res["bias_variance"] = section_bias_variance(V, items, arm_models, out)
    res["h9"] = section_h9(V, items, arm_models, out)
    res["contamination"] = section_contamination(V, items, models, out)
    Path(a.out + ".md").write_text("\n".join(out), encoding="utf-8")
    Path(a.out + ".json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
