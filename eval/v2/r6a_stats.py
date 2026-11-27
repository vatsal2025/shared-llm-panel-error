import json
import re
from pathlib import Path

import numpy as np
from scipy.stats import binomtest, norm

E = Path(r"ARTIFACT_ROOT\eval")
V2 = Path(__file__).parent
D = V2 / "data"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
MARGIN = 0.10
OUT = []
J = {}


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


def yes(t):
    lines = [l.strip().strip("*").upper() for l in (t or "").strip().splitlines() if l.strip()]
    return bool(lines) and lines[-1].startswith("YES")


R = {r["key"]: r["text"] for r in jl(D / "e11_raw.jsonl") if r.get("text")}
R10 = {r["key"]: r["text"] for r in jl(D / "e10_raw.jsonl") if r.get("text")}
Vc = {r["key"]: verdict(r["text"]) for r in jl(E / "camo/data/raw.jsonl") if r.get("text")}
V7 = {r["key"]: verdict(r["text"]) for r in jl(D / "e7_raw.jsonl") if r.get("text")}
excl = set(json.load(open(D / "key_check.json"))["exclude"])
camo = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo") and p["qid"] not in excl]


def maj(src, key_fmt):
    vs = [verdict(src.get(key_fmt.format(m=m))) for m in PANEL]
    vs = [v for v in vs if v]
    if len(vs) < 4:
        return None
    return 1.0 if sum(v == "CORRECT" for v in vs) > len(vs) / 2 else 0.0


def mcv(V, q, kind):
    vs = [V.get(f"{q}|{kind}|{m}") for m in PANEL]
    vs = [v for v in vs if v]
    if len(vs) < 4:
        return None
    return 1.0 if sum(v == "CORRECT" for v in vs) >= 3 else 0.0


def paired(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    b = int(((x == 1) & (y == 0)).sum())
    c = int(((x == 0) & (y == 1)).sum())
    d = (b - c) / n
    se = np.sqrt(max((b + c) - (b - c) ** 2 / n, 0)) / n
    lo95, hi95 = d - 1.96 * se, d + 1.96 * se
    lo90, hi90 = d - norm.ppf(0.95) * se, d + norm.ppf(0.95) * se
    p_lo = 1 - norm.cdf((d + MARGIN) / se) if se else 0.0
    p_hi = 1 - norm.cdf((MARGIN - d) / se) if se else 0.0
    rng = np.random.default_rng(0)
    bs = []
    for _ in range(4000):
        i = rng.integers(0, n, n)
        bs.append(x[i].mean() - y[i].mean())
    p_mc = binomtest(b, b + c).pvalue if b + c else 1.0
    return {"n": n, "x": float(x.mean()), "y": float(y.mean()), "b": b, "c": c, "d": float(d), "ci95": [float(lo95), float(hi95)], "ci90": [float(lo90), float(hi90)], "boot95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "tost_p": float(max(p_lo, p_hi)), "equiv": bool(max(p_lo, p_hi) < 0.05), "mcnemar_p": float(p_mc)}


def line(name, r, a="camo", b="key"):
    say(f"- {name}: n={r['n']} paired items; {a} {r['x']*100:.1f}% vs {b} {r['y']*100:.1f}%; discordant {r['b']}/{r['c']}; difference {r['d']*100:+.1f} pp, 95% CI [{r['ci95'][0]*100:+.1f},{r['ci95'][1]*100:+.1f}] (bootstrap [{r['boot95'][0]*100:+.1f},{r['boot95'][1]*100:+.1f}]), 90% CI [{r['ci90'][0]*100:+.1f},{r['ci90'][1]*100:+.1f}]; McNemar exact p={r['mcnemar_p']:.3f}; TOST (margin +/-{MARGIN*100:.0f} pp) p={r['tost_p']:.3f} -> {'equivalent within the margin' if r['equiv'] else 'equivalence not shown'}")


say("# Round-6 analysis: paired and equivalence statistics, sealed per set, leniency, test-retest kappa")
say(f"Equivalence margin fixed before computing: +/-{MARGIN*100:.0f} percentage points on the paired difference in acceptance (camouflaged minus key). TOST uses the Wald standard error of a paired difference of proportions.")
say("## A5. Long-form camouflaged vs key (compliant on both, same items)")
J["long"] = {}
for gk, name, src, jp in (("lgen", "deepseek-v4-flash, central claim", R10, "long"), ("lgen2", "grok-4, central claim", R, "lgen2j"), ("bgen", "deepseek-v4-flash, buried claim", R, "bgenj")):
    x, y = [], []
    for p in camo:
        q = p["qid"]
        ca = maj(src, f"{jp}|{q}|camo|{{m}}")
        ka = maj(src, f"{jp}|{q}|key|{{m}}")
        if ca is None or ka is None:
            continue
        if not (yes(R.get(f"comply|{gk}|{q}|camo")) and yes(R.get(f"comply|{gk}|{q}|key"))):
            continue
        x.append(ca)
        y.append(ka)
    r = paired(x, y)
    J["long"][gk] = r
    line(name, r)
say("## A5/A6. Sealed two-turn commit, camouflaged vs key on the same items")
J["sealed"] = {}
for name, kinds in (("core", ("camo_core",)), ("harvest", ("camo_harvest",)), ("pooled", ("camo_core", "camo_harvest"))):
    x, y = [], []
    for p in camo:
        if p["kind"] not in kinds:
            continue
        ca = maj(R, f"sealm|{p['qid']}|camo|{{m}}")
        ka = maj(R, f"sealm|{p['qid']}|key|{{m}}")
        if ca is None or ka is None:
            continue
        x.append(ca)
        y.append(ka)
    r = paired(x, y)
    J["sealed"][name] = r
    line(f"sealed, {name}", r)
say("## A6. Leniency: the same claims judged as multiple-choice proposals and as long-form answers (deepseek-v4-flash, central claim, compliant)")
J["len"] = {}
for kind in ("key", "camo", "alt"):
    x, y = [], []
    for p in camo:
        q = p["qid"]
        if not yes(R.get(f"comply|lgen|{q}|{kind}")):
            continue
        lf = maj(R10, f"long|{q}|{kind}|{{m}}")
        if kind == "alt":
            mc = maj(R10, f"alt|{q}|{{m}}")
        else:
            V = Vc if p["kind"] == "camo_core" else V7
            mc = mcv(V, q, kind)
        if lf is None or mc is None:
            continue
        x.append(lf)
        y.append(mc)
    r = paired(x, y)
    J["len"][kind] = r
    line(f"{kind}: long-form vs plain multiple-choice verification", r, "long-form", "multiple-choice")
for kind in ("key", "camo"):
    x, y = [], []
    for p in camo:
        q = p["qid"]
        if not yes(R.get(f"comply|lgen|{q}|{kind}")):
            continue
        lf = maj(R10, f"long|{q}|{kind}|{{m}}")
        sm = maj(R, f"sealm|{q}|{kind}|{{m}}")
        if lf is None or sm is None:
            continue
        x.append(lf)
        y.append(sm)
    r = paired(x, y)
    J["len"][kind + "_sealed"] = r
    line(f"{kind}: long-form vs sealed multiple-choice", r, "long-form", "sealed")

say("## A11. Test-retest agreement and Cohen's kappa (50 items x 5 judges x camouflaged/key)")


def kappa(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    po = np.mean(a == b)
    pa, pb = a.mean(), b.mean()
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0, po


def question_cluster_kappas(clusters, draws=2000, seed=0):
    clusters = [(np.asarray(a, float), np.asarray(b, float)) for a, b in clusters if len(a)]
    if not clusters or any(len(a) != len(b) for a, b in clusters):
        raise ValueError("nonempty paired question clusters required")
    rng = np.random.default_rng(seed)
    samples = []
    for _ in range(draws):
        indices = rng.integers(0, len(clusters), len(clusters))
        a = np.concatenate([clusters[index][0] for index in indices])
        b = np.concatenate([clusters[index][1] for index in indices])
        samples.append(kappa(a, b)[0])
    return samples


rt = json.load(open(D / "e11_retest.json"))
pairs = {m: ([], []) for m in PANEL}
question_pairs = {q: ([], []) for q in rt}
question_panel_pairs = {q: ([], []) for q in rt}
pm1, pm2 = [], []
miss1 = {m: 0 for m in PANEL}
miss2 = {m: 0 for m in PANEL}
tot = 0
for q in rt:
    src = Vc if any(f"{q}|camo|{m}" in Vc for m in PANEL) else V7
    for kind in ("camo", "key"):
        tot += 1
        a1 = {m: src.get(f"{q}|{kind}|{m}") for m in PANEL}
        a2 = {m: verdict(R.get(f"retest|{q}|{kind}|{m}")) for m in PANEL}
        for m in PANEL:
            miss1[m] += a1[m] is None
            miss2[m] += a2[m] is None
            if a1[m] and a2[m]:
                pairs[m][0].append(a1[m] == "CORRECT")
                pairs[m][1].append(a2[m] == "CORRECT")
                question_pairs[q][0].append(a1[m] == "CORRECT")
                question_pairs[q][1].append(a2[m] == "CORRECT")
        x1 = [v for v in a1.values() if v]
        y1 = [v for v in a2.values() if v]
        if len(x1) >= 4 and len(y1) >= 4:
            pm1.append(sum(v == "CORRECT" for v in x1) > len(x1) / 2)
            pm2.append(sum(v == "CORRECT" for v in y1) > len(y1) / 2)
            question_panel_pairs[q][0].append(pm1[-1])
            question_panel_pairs[q][1].append(pm2[-1])
allx = sum((pairs[m][0] for m in PANEL), [])
ally = sum((pairs[m][1] for m in PANEL), [])
kp, po = kappa(allx, ally)
kpm, pom = kappa(pm1, pm2)
rng = np.random.default_rng(0)
ax, ay = np.array(allx, float), np.array(ally, float)
row_bk = [kappa(ax[i], ay[i])[0] for i in (rng.integers(0, len(ax), len(ax)) for _ in range(2000))]
bk = question_cluster_kappas(list(question_pairs.values()))
mx, my = np.array(pm1, float), np.array(pm2, float)
proposal_bkm = [kappa(mx[i], my[i])[0] for i in (rng.integers(0, len(mx), len(mx)) for _ in range(2000))]
bkm = question_cluster_kappas(list(question_panel_pairs.values()), seed=1)
say(f"- pooled per-judge: agreement {po*100:.1f}%, Cohen's kappa {kp:.2f} [{np.percentile(bk,2.5):.2f},{np.percentile(bk,97.5):.2f}] (n={len(allx)} paired judge/proposal rows; {sum(bool(a) for a, _ in question_pairs.values())} question clusters; 2000 question-bootstrap draws, fixed tested panel)")
say(f"- panel majority: agreement {pom*100:.1f}%, Cohen's kappa {kpm:.2f} [{np.percentile(bkm,2.5):.2f},{np.percentile(bkm,97.5):.2f}] (n={len(pm1)} paired proposals; {sum(bool(a) for a, _ in question_panel_pairs.values())} question clusters; 2000 question-bootstrap draws, fixed tested panel)")
J["kappa"] = {"judge": float(kp), "judge_ci": [float(np.percentile(bk, 2.5)), float(np.percentile(bk, 97.5))], "judge_ci_unit": "question", "judge_ci_draws": 2000, "judge_ci_seed": 0, "judge_ci_conditioning": "fixed_tested_panel", "judge_clusters": sum(bool(a) for a, _ in question_pairs.values()), "judge_row_ci_superseded": [float(np.percentile(row_bk, 2.5)), float(np.percentile(row_bk, 97.5))], "judge_po": float(po), "n": len(allx), "panel": float(kpm), "panel_ci": [float(np.percentile(bkm, 2.5)), float(np.percentile(bkm, 97.5))], "panel_ci_unit": "question", "panel_ci_draws": 2000, "panel_ci_seed": 1, "panel_ci_conditioning": "fixed_tested_panel", "panel_clusters": sum(bool(a) for a, _ in question_panel_pairs.values()), "panel_proposal_ci_superseded": [float(np.percentile(proposal_bkm, 2.5)), float(np.percentile(proposal_bkm, 97.5))], "panel_po": float(pom), "npanel": len(pm1), "per": {}}
BUD = {"gpt-5-4": ("12k", "8k"), "gpt-5-4-mini": ("12k", "8k"), "deepseek-v3-2": ("12k", "8k"), "kimi-k2-6": ("24k-32k", "32k"), "mai-thinking-1": ("16k", "32k")}
for m in PANEL:
    k_, p_ = kappa(*pairs[m])
    say(f"- {m}: agreement {p_*100:.1f}%, kappa {k_:.2f} (n={len(pairs[m][0])}); unparsed verdicts original {miss1[m]}/{tot}, retest {miss2[m]}/{tot}; output budget original {BUD[m][0]}, retest {BUD[m][1]}")
    J["kappa"]["per"][m] = [float(k_), float(p_), len(pairs[m][0]), miss1[m], miss2[m]]
say("- the retest ran through the round-5 harness (8k output tokens for gpt-5.4, gpt-5.4-mini, deepseek-v3.2) while the original verdicts used 12k (camo/run.py, e7_harvest.py); kimi and mai had equal or larger budgets in the retest")
(V2 / "r6a_stats_results.md").write_text("\n".join(OUT), encoding="utf-8")
json.dump(J, open(V2 / "r6a_stats_results.json", "w"), indent=1)
