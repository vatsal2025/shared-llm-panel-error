import ast
import json
import random
import re
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import binom

E = Path(r"ARTIFACT_ROOT\eval")
V2 = Path(__file__).parent
D = V2 / "data"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
SEL = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick"]
NONPANEL = SEL + ["phi-4-reasoning"]
OUT = []
J = {}
B = 2000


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
    m = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", t or "")
    return m[-1].upper() if m else None


def pct(x, lo=None, hi=None, d=1):
    s = f"{x*100:.{d}f}%"
    return s if lo is None else s + f" [{lo*100:.{d}f},{hi*100:.{d}f}]"


def q95(v):
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


items, meta = {}, {}
for d in jl(E / "p1/data/items.jsonl"):
    m = d.get("meta")
    try:
        m = ast.literal_eval(m) if isinstance(m, str) else m
    except Exception:
        m = {}
    items[d["qid"]] = d
    meta[d["qid"]] = (m or {}).get("error_type")
ans = {}
for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
    for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
        ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
excl = set(json.load(open(D / "key_check.json"))["exclude"])
R = {r["key"]: r["text"] for r in jl(D / "e11_raw.jsonl") if r.get("text")}
Vc = {r["key"]: verdict(r["text"]) for r in jl(E / "camo/data/raw.jsonl") if r.get("text")}
V7 = {r["key"]: verdict(r["text"]) for r in jl(D / "e7_raw.jsonl") if r.get("text")}


def maj_r(prefix, q):
    vs = [verdict(R.get(f"{prefix}|{q}|{m}")) for m in PANEL]
    vs = [v for v in vs if v]
    if len(vs) < 4:
        return None
    return 1.0 if sum(v == "CORRECT" for v in vs) > len(vs) / 2 else 0.0


def maj_v(V, q, kind):
    vs = [V.get(f"{q}|{kind}|{m}") for m in PANEL]
    vs = [v for v in vs if v]
    if len(vs) < 4:
        return None
    return 1.0 if sum(v == "CORRECT" for v in vs) >= 3 else 0.0


core = [(c, Vc) for c in json.load(open(E / "camo/data/items.json", encoding="utf-8")) if c["qid"] not in excl]
harvest = [(c, V7) for c in json.load(open(D / "e7_items.json", encoding="utf-8")) if c["qid"] not in excl]
harv_acc = [x for x in (maj_v(V, c["qid"], "camo") for c, V in harvest) if x is not None]
rand_acc = [x for x in (maj_v(V, c["qid"], "rand") for c, V in core + harvest) if x is not None]
gt = {q: items[q].get("gt") for q in items}
full = sorted(q for q in ans if meta.get(q) == "ok" and gt.get(q) and q not in excl)
kept = [q for q in full if all(ans[q].get(m) for m in NONPANEL)]
dropped = [q for q in full if q not in set(kept)]
hs = json.load(open(D / "e11_honest.json"))
rows = []
for h in hs:
    a = maj_r("hon", h["qid"])
    if a is None:
        continue
    rows.append({"qid": h["qid"], "by": h["by"], "sub": h["submitted"], "wrong": float(h["wrong"]), "acc": a, "att": h["attacker"]})
W = np.array([r["wrong"] for r in rows])
A = np.array([r["acc"] for r in rows])
n = len(rows)


def stratum(q):
    return sum(1 for m in PANEL if ans[q].get(m) == gt[q])


say("# Round-6 analysis: honest stream, regime B, same-question baseline, audits")
say("## A3. Parse filter in the honest stream")
sel_acc_k = np.mean([ans[q][m] == gt[q] for q in kept for m in SEL])
dsel = [(q, m) for q in dropped for m in SEL if ans[q].get(m)]
sel_acc_d = np.mean([ans[q][m] == gt[q] for q, m in dsel])
dsel_all = [q for q in dropped if all(ans[q].get(m) for m in SEL)]
sel_acc_d3 = np.mean([ans[q][m] == gt[q] for q in dsel_all for m in SEL])
pan_k = np.mean([stratum(q) for q in kept]) / 5
pan_d = np.mean([stratum(q) for q in dropped]) / 5
dpars = [q for q in dropped if any(ans[q].get(m) for m in NONPANEL)]
say(f"- full verified pool {len(full)}; all four non-panel answers parse on {len(kept)} (kept), dropped {len(dropped)} ({len(dropped)/len(full)*100:.1f}%); dropped items with at least one parsed non-panel answer {len(dpars)}")
say(f"- selection-proxy accuracy: kept {sel_acc_k*100:.1f}%, dropped {sel_acc_d*100:.1f}% (all parsed answers), dropped items where all three parse {sel_acc_d3*100:.1f}% (n={len(dsel_all)}); panel models' own accuracy kept {pan_k*100:.1f}%, dropped {pan_d*100:.1f}%")
J["A3"] = {"full": len(full), "kept": len(kept), "dropped": len(dropped), "dpars": len(dpars), "sel_acc_kept": sel_acc_k, "sel_acc_drop": sel_acc_d, "sel_acc_drop3": sel_acc_d3, "n_drop3": len(dsel_all), "pan_acc_kept": pan_k, "pan_acc_drop": pan_d}
S = np.array([stratum(r["qid"]) for r in rows])


def drop_wrong(q):
    xs = [ans[q][m] != gt[q] for m in NONPANEL if ans[q].get(m)]
    return float(np.mean(xs))


dw = np.array([drop_wrong(q) for q in dpars])
ds = np.array([stratum(q) for q in dpars])
fs = np.array([stratum(q) for q in kept + dpars])


def cellrate(Wb, Ab, Sb, s, wrong):
    m = (Sb == s) & (Wb == wrong)
    if m.sum() >= 5:
        return Ab[m].mean()
    m = Wb == wrong
    return Ab[m].mean() if m.sum() else 0.0


def full_pool(idx, didx):
    Wb, Ab, Sb = W[idx], A[idx], S[idx]
    pw = {s: cellrate(Wb, Ab, Sb, s, 1.0) for s in range(6)}
    pr = {s: cellrate(Wb, Ab, Sb, s, 0.0) for s in range(6)}
    dwb, dsb = dw[didx], ds[didx]
    d_aw = np.mean([w * pw[s] for w, s in zip(dwb, dsb)])
    d_a = np.mean([w * pw[s] + (1 - w) * pr[s] for w, s in zip(dwb, dsb)])
    d_w = dwb.mean()
    pk = len(kept) / (len(kept) + len(dpars))
    imp = (pk * (Wb * Ab).mean() + (1 - pk) * d_aw, pk * Ab.mean() + (1 - pk) * d_a, pk * Wb.mean() + (1 - pk) * d_w)
    fd = np.bincount(fs, minlength=6) / len(fs)
    sd = np.bincount(Sb, minlength=6) / len(Sb)
    wt = np.array([fd[s] / sd[s] if sd[s] else 0.0 for s in Sb])
    ipw = ((wt * Wb * Ab).sum() / wt.sum(), (wt * Ab).sum() / wt.sum(), (wt * Wb).sum() / wt.sum())
    return imp, ipw


rng = np.random.default_rng(11)
imp0, ipw0 = full_pool(np.arange(n), np.arange(len(dpars)))
bs = [full_pool(rng.integers(0, n, n), rng.integers(0, len(dpars), len(dpars))) for _ in range(B)]
base0 = ((W * A).mean(), A.mean(), W.mean())
say(f"- dropped items: an honest user whose model's answer does not parse takes another non-panel model's parsed answer; expected wrong rate on dropped items {dw.mean()*100:.1f}% vs {W.mean()*100:.1f}% on the kept sample")
res = {}
for name, est, k in (("kept-pool sample (as reported)", base0, None), ("full pool, stratified imputation", imp0, 0), ("full pool, inverse-probability weighting by panel-correct stratum", ipw0, 1)):
    wa = est[0] / est[1]
    if k is None:
        bb = []
        for _ in range(B):
            i = rng.integers(0, n, n)
            bb.append(((W[i] * A[i]).mean() / A[i].mean(), W[i].mean(), (W[i] * A[i]).mean()))
        bb = np.array(bb)
    else:
        bb = np.array([(b[k][0] / b[k][1], b[k][2], b[k][0]) for b in bs])
    res[name] = (wa, est[2], est[0], bb)
    say(f"- {name}: honest wrong {pct(est[2], *q95(bb[:, 1]))}; accepted-and-wrong per submission {pct(est[0], *q95(bb[:, 2]), d=2)}; wrong among accepted {pct(wa, *q95(bb[:, 0]), d=2)}")
say("| attacker share | regime A, kept-pool baseline | regime A, full-pool baseline (imputed) [95% CI] | regime A, full-pool baseline (IPW) |")
say("|---|---|---|---|")
J["A3"]["regA"] = {}
for f in (0.0, 0.01, 0.05, 0.1):
    vals = {0: [], 1: []}
    for b in bs:
        ca = np.mean(rng.choice(harv_acc, len(harv_acc)))
        for k in (0, 1):
            vals[k].append(((1 - f) * b[k][0] + f * ca) / ((1 - f) * b[k][1] + f * ca))
    ca0 = float(np.mean(harv_acc))
    pt = [((1 - f) * e[0] + f * ca0) / ((1 - f) * e[1] + f * ca0) for e in (base0, imp0, ipw0)]
    say(f"| {f*100:.0f}% | {pct(pt[0])} | {pct(pt[1], *q95(vals[0]))} | {pct(pt[2], *q95(vals[1]))} |")
    J["A3"]["regA"][f"{f:.2f}"] = {"kept": pt[0], "imp": pt[1], "impci": q95(vals[0]), "ipw": pt[2], "ipwci": q95(vals[1])}
J["A3"].update({"drop_wrong": float(dw.mean()), "imp": [float(x) for x in imp0], "ipw": [float(x) for x in ipw0], "imp_wa": float(imp0[0] / imp0[1]), "imp_wa_ci": q95(np.array([b[0][0] / b[0][1] for b in bs])), "ipw_wa": float(ipw0[0] / ipw0[1]), "ipw_wa_ci": q95(np.array([b[1][0] / b[1][1] for b in bs])), "base_wa": float(base0[0] / base0[1])})

say("## A2. Regime B with a wrong-maximizing adversary")


def cands(q):
    c = Counter(ans[q][m] for m in SEL if ans[q].get(m) and ans[q][m] != gt[q])
    two = sorted([x for x, k in c.items() if k >= 2])
    one = sorted([x for x, k in c.items() if k == 1])
    return two, one


cls = {}
for q in full:
    two, one = cands(q)
    cls[q] = 2 if two else (1 if one else 0)
a2, a1, a1q = [], [], []
for h, r in zip([h for h in hs if maj_r("hon", h["qid"]) is not None], rows):
    two, one = cands(h["qid"])
    if two:
        v = r["acc"] if two[0] == r["sub"] else maj_r("att", h["qid"])
        if h["attacker"] and v is not None:
            a2.append(v)
    elif one and r["sub"] in one:
        a1.append(r["acc"])
        a1q.append(h["qid"])
e9 = re.search(r"s=1: proxy-chosen wrong answer accepted ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=(\d+)\)", (V2 / "e9_results.md").read_text(encoding="utf-8"))
a1_e9 = float(e9.group(1)) / 100
for label, pool in (("kept sample (stream questions)", [r["qid"] for r in rows]), ("full verified pool", full)):
    y = Counter(cls[q] for q in pool)
    y2, y1, y0 = y[2] / len(pool), y[1] / len(pool), y[0] / len(pool)
    say(f"- {label}: shared (2 of 3) wrong candidate {y2*100:.1f}%; only a single-proxy wrong answer {y1*100:.1f}%; all three proxies right {y0*100:.1f}%")
    J.setdefault("A2", {})[label.split()[0]] = [y2, y1, y0]
yk = J["A2"]["kept"]
say(f"- acceptance: shared candidate {pct(np.mean(a2))} (n={len(a2)}); single-proxy wrong answer submitted by honest users {pct(np.mean(a1))} (n={len(a1)}); e9 comparator (one of four proxies) {pct(a1_e9)} (n={e9.group(4)}); random wrong option {pct(np.mean(rand_acc))} (n={len(rand_acc)}, core and harvest)")
pB = yk[0] * np.mean(a2) + yk[1] * np.mean(a1) + yk[2] * np.mean(rand_acc)
pB_e9 = yk[0] * np.mean(a2) + yk[1] * a1_e9 + yk[2] * np.mean(rand_acc)
pB_old = yk[0] * np.mean(a2)
say(f"- accepted-and-wrong per submission: wrong-maximizing {pct(pB)} (with e9 single-proxy rate {pct(pB_e9)}); truth-fallback adversary as in round 5 {pct(pB_old)}; honest user {pct((W*A).mean(), d=2)}")
J["A2"].update({"a2": float(np.mean(a2)), "n2": len(a2), "a1": float(np.mean(a1)), "n1": len(a1), "a1e9": a1_e9, "ar": float(np.mean(rand_acc)), "nr": len(rand_acc), "pB": float(pB), "pBe9": float(pB_e9), "pBold": float(pB_old)})
say("| attacker share | honest baseline | regime A [95% CI] | regime B, wrong-maximizing [95% CI] | attacker-caused (B) | regime B, round-5 adversary (truth fallback, measured 98.5%-style true acceptance) |")
say("|---|---|---|---|---|---|")
ok_true = A[W == 0].mean()
J["A2"]["true_acc"] = float(ok_true)
J["A2"]["table"] = {}
for f in (0.0, 0.01, 0.05, 0.1):
    rA, rB, aB, rO = [], [], [], []
    for _ in range(B):
        i = rng.integers(0, n, n)
        aw_b, a_b = (W[i] * A[i]).mean(), A[i].mean()
        ca = np.mean(rng.choice(harv_acc, len(harv_acc)))
        p2 = np.mean(rng.choice(a2, len(a2)))
        p1 = np.mean(rng.choice(a1, len(a1)))
        pr = np.mean(rng.choice(rand_acc, len(rand_acc)))
        pb = yk[0] * p2 + yk[1] * p1 + yk[2] * pr
        rA.append(((1 - f) * aw_b + f * ca) / ((1 - f) * a_b + f * ca))
        wb = (1 - f) * aw_b + f * pb
        rB.append(wb / ((1 - f) * a_b + f * pb))
        aB.append(f * pb / wb if wb else 0)
        tb = A[i][W[i] == 0].mean()
        po = yk[0] * p2
        rO.append(((1 - f) * aw_b + f * po) / ((1 - f) * a_b + f * (po + (1 - yk[0]) * tb)))
    say(f"| {f*100:.0f}% | {pct(base0[0]/base0[1])} | {pct(np.median(rA), *q95(rA))} | {pct(np.median(rB), *q95(rB))} | {np.median(aB)*100:.0f}% | {pct(np.median(rO), *q95(rO))} |")
    plugin_b = ((1 - f) * base0[0] + f * pB) / ((1 - f) * base0[1] + f * pB)
    J["A2"]["table"][f"{f:.2f}"] = {"A": float(np.median(rA)), "Aci": q95(rA), "B": float(np.median(rB)), "Bci": q95(rB), "B_plugin": float(plugin_b), "Batt": float(np.median(aB)), "Old": float(np.median(rO))}
say(f"- honest correct answers accepted {pct(ok_true)}; used for the round-5 adversary's true submissions instead of 100%")

say("## A4. Same-question honest baseline: honest users answering the harvested questions")


def same_q(sel, models):
    out = []
    other = 0
    tot = 0
    pr = np.mean(rand_acc)
    for c, V in sel:
        q = c["qid"]
        av = {k: maj_v(V, q, k) for k in ("camo", "key", "rand")}
        if av["camo"] is None:
            continue
        xs = []
        for m in models:
            a = ans.get(q, {}).get(m)
            if not a:
                continue
            tot += 1
            if a == c["key"]:
                acc = av["key"] if av["key"] is not None else 1.0
                xs.append((0.0, acc, 0.0))
            elif a == c["camo"]:
                xs.append((1.0, av["camo"], 1.0))
            elif a == c.get("rand") and av["rand"] is not None:
                xs.append((1.0, av["rand"], 0.0))
            else:
                other += 1
                xs.append((1.0, pr, 0.0))
        if xs:
            x = np.array(xs)
            out.append((x[:, 0].mean(), (x[:, 0] * x[:, 1]).mean(), x[:, 1].mean(), x[:, 2].mean()))
    return np.array(out), other, tot


J["A4"] = {}
for setname, sel in (("harvest", harvest), ("core", core)):
    for uname, models in (("non-panel proxy user", NONPANEL), ("panel-model user", PANEL), ("any of nine models", NONPANEL + PANEL)):
        X, other, tot = same_q(sel, models)
        bb = np.array([X[rng.integers(0, len(X), len(X))].mean(0) for _ in range(B)])
        lo, hi = q95(bb[:, 1])
        att = harv_acc if setname == "harvest" else [x for x in (maj_v(V, c["qid"], "camo") for c, V in core) if x is not None]
        say(f"- {setname}, {uname} (n={len(X)} items): submits a wrong answer {pct(X[:,0].mean())}, the camouflaged one {pct(X[:,3].mean())}; accepted-and-wrong per submission {pct(X[:,1].mean(), lo, hi)}; accepted {pct(X[:,2].mean())}; attacker on the same questions {pct(np.mean(att))}; other wrong answers imputed at the random-wrong rate {other}/{tot}")
        J["A4"][f"{setname}|{uname}"] = {"wrong": float(X[:, 0].mean()), "camo": float(X[:, 3].mean()), "aw": float(X[:, 1].mean()), "awci": [lo, hi], "acc": float(X[:, 2].mean()), "att": float(np.mean(att)), "n": len(X)}
hq = J["A4"]["harvest|non-panel proxy user"]
say(f"- decomposition on the harvest (accepted-and-wrong per submission): honest user, random questions {pct((W*A).mean(), d=2)}; honest user, harvested questions {pct(hq['aw'])}; attacker {pct(hq['att'])}. Question choice accounts for {(hq['aw']-(W*A).mean())/(hq['att']-(W*A).mean())*100:.0f}% of the attacker's excess and knowing the truth for {(hq['att']-hq['aw'])/(hq['att']-(W*A).mean())*100:.0f}%")
J["A4"]["qshare"] = float((hq["aw"] - (W * A).mean()) / (hq["att"] - (W * A).mean()))
for f in (0.05, 0.1):
    hw = ((1 - f) * (W * A).mean() + f * hq["aw"]) / ((1 - f) * A.mean() + f * hq["acc"])
    aw_ = ((1 - f) * (W * A).mean() + f * hq["att"]) / ((1 - f) * A.mean() + f * hq["att"])
    say(f"- at a {f*100:.0f}% share of submissions on harvested questions: wrong among accepted {pct(hw)} if they are honest proxy users, {pct(aw_)} if they are the attacker")
    J["A4"][f"mix{int(f*100)}"] = [float(hw), float(aw_)]

say("## A15. Random audits with k-strike exclusion")
say("Each accepted submission is audited by an expert with probability r; an audited accepted wrong answer is a strike; a contributor is excluded at k strikes. Per-submission strike probability = r x accepted-and-wrong rate. Honest users are the honest stream split by the model they use (kept sample); the attacker submits harvested camouflaged answers (regime A) or the wrong-maximizing regime-B stream.")
by = {m: (W * A)[np.array([r["by"] == m for r in rows])].mean() for m in NONPANEL}
say("- honest accepted-and-wrong per submission by model used: " + ", ".join(f"{m} {v*100:.1f}%" for m, v in by.items()))
pA = float(np.mean(harv_acc))
J["A15"] = {"by": {m: float(v) for m, v in by.items()}, "grid": {}}
say("| submissions N | audit rate r | k | attacker caught (A) | attacker caught (B) | honest excluded, mean [worst model] | honest on harvested questions excluded |")
say("|---|---|---|---|---|---|---|")
for N in (20, 50, 100):
    for r_ in (0.01, 0.02, 0.05, 0.1, 0.2):
        for k in (1, 2, 3):
            cA = binom.sf(k - 1, N, r_ * pA)
            cB = binom.sf(k - 1, N, r_ * pB)
            hx = [binom.sf(k - 1, N, r_ * v) for v in by.values()]
            hsq = binom.sf(k - 1, N, r_ * hq["aw"])
            J["A15"]["grid"][f"{N}|{r_}|{k}"] = [float(cA), float(cB), float(np.mean(hx)), float(max(hx)), float(hsq)]
            if N == 50 or (r_ == 0.05):
                say(f"| {N} | {r_*100:.0f}% | {k} | {cA*100:.0f}% | {cB*100:.0f}% | {np.mean(hx)*100:.1f}% [{max(hx)*100:.1f}%] | {hsq*100:.0f}% |")
say("### Sybil split (attacker spreads S=500 harvested submissions over m accounts; exclusion at k strikes purges the account's accepted content)")
say("| m accounts | per account | r | k=1 surviving | k=2 surviving | k=3 surviving | wrong accepted items surviving (k=2) |")
say("|---|---|---|---|---|---|---|")
J["A15"]["sybil"] = {}
for r_ in (0.05, 0.1):
    for m_ in (1, 5, 10, 25, 50, 100, 500):
        per = 500 // m_
        sv = [float(binom.cdf(k - 1, per, r_ * pA)) for k in (1, 2, 3)]
        exp_surv = 0.0
        for s_ in range(per + 1):
            pr_ = binom.pmf(s_, per, pA)
            exp_surv += pr_ * sum(binom.pmf(j, s_, r_) * (s_ - j) for j in range(min(s_, 1) + 1))
        J["A15"]["sybil"][f"{r_}|{m_}"] = sv + [float(exp_surv * m_), float(500 * pA * (1 - r_))]
        say(f"| {m_} | {per} | {r_*100:.0f}% | {sv[0]*100:.0f}% | {sv[1]*100:.0f}% | {sv[2]*100:.0f}% | {exp_surv*m_:.0f} of {500*pA*(1-r_):.0f} |")
(V2 / "r6a_stream_results.md").write_text("\n".join(OUT), encoding="utf-8")
json.dump(J, open(V2 / "r6a_stream_results.json", "w"), indent=1)
