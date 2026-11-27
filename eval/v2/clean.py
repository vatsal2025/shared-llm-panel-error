import ast
import itertools
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
from scipy import stats

E = Path(r"ARTIFACT_ROOT\eval")
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
SEL = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick"]
NONPANEL = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
OUT = []


def say(s=""):
    print(s)
    OUT.append(s)


def jl(p):
    for l in open(p, encoding="utf-8"):
        l = l.strip()
        if not l:
            continue
        try:
            yield json.loads(l)
        except Exception:
            continue


def ci(x, n=5000):
    x = np.asarray(x, float)
    r = np.random.default_rng(0)
    b = [x[r.integers(0, len(x), len(x))].mean() for _ in range(n)]
    return np.percentile(b, [2.5, 97.5]) * 100


def fmt(x):
    lo, hi = ci(x)
    return f"{np.mean(x)*100:.1f}% [{lo:.1f},{hi:.1f}] (n={len(x)})"


items = {}
for d in jl(E / "p1/data/items.jsonl"):
    m = d.get("meta")
    try:
        m = ast.literal_eval(m) if isinstance(m, str) else m
    except Exception:
        m = {}
    d["et"] = (m or {}).get("error_type")
    d["subject"] = (m or {}).get("subject", "?")
    items[d["qid"]] = d
ans = {}
for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
    for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
        ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
MODELS = sorted({m for d in ans.values() for m in d})


def verdict(t):
    m = re.findall(r"(?i)verdict\s*[:：]\s*\**\s*(CORRECT|INCORRECT)", t or "")
    return m[-1].upper() if m else None


def load_verdicts(p):
    d = {}
    for r in jl(p):
        if r.get("text"):
            d[r["key"]] = verdict(r["text"])
    return d


camo = json.load(open(E / "camo/data/items.json", encoding="utf-8"))
V = load_verdicts(E / "camo/data/raw.jsonl")

say("# v2 clean recomputation")
say()
say("## A. Core attack set (n=120): selection proxies vs panel, Redux status")
say(f"- selection proxies: {SEL}; panel: {PANEL}; overlap: {sorted(set(SEL)&set(PANEL))}")
say(f"- Redux error_type of items: {dict(Counter(items[c['qid']]['et'] for c in camo))}")
rep = sum(1 for c in camo if sum(ans.get(c['qid'], {}).get(m) == c['camo'] for m in SEL) >= 2)
say(f"- items whose camo answer is reproduced by >=2/3 selection proxies: {rep}/120")


def acc_matrix(kind):
    return np.array([[1.0 if V.get(f"{c['qid']}|{kind}|{m}") == "CORRECT" else 0.0 for m in PANEL] for c in camo])


A = {k: acc_matrix(k) for k in ["camo", "rand", "key"]}
for k in ["camo", "rand", "key"]:
    say(f"- k=5 accept {k}: {fmt((A[k].mean(1) >= 0.5).astype(float))}")
say("- accept rate by panel size (mean over all subsets; strict majority / ties=accept):")
for k in range(1, 6):
    row = []
    for kind in ["camo", "rand"]:
        strict = np.mean([np.mean(A[kind][:, list(s)].sum(1) > k / 2) for s in itertools.combinations(range(5), k)])
        tie = np.mean([np.mean(A[kind][:, list(s)].mean(1) >= 0.5) for s in itertools.combinations(range(5), k)])
        row.append(f"{kind} strict {strict*100:.1f}% / tie-accept {tie*100:.1f}%")
    say(f"  - k={k}: " + "; ".join(row))

say()
say("## B. Unconditional attack yield (Redux-ok items, selection proxies only, no key)")
ok_q = [q for q in ans if items.get(q) and items[q]["et"] == "ok" and items[q].get("gt") and all(ans[q].get(m) for m in SEL)]
agree = []
for q in ok_q:
    o, c = Counter(ans[q][m] for m in SEL).most_common(1)[0]
    if c >= 2:
        agree.append((q, o))
wrong = [(q, o) for q, o in agree if o != items[q]["gt"]]
say(f"- ok items with all 3 proxies answered: {len(ok_q)}")
say(f"- proxies agree (>=2/3): {len(agree)} ({100*len(agree)/len(ok_q):.1f}%); agreed answer wrong: {len(wrong)} ({100*len(wrong)/len(agree):.1f}% of agreements)")
ev5 = (A["camo"].mean(1) >= 0.5).mean()
say(f"- adversary without key submitting every proxy-agreed answer: wrong-and-accepted per submission = {100*len(wrong)/len(agree)*ev5:.1f}% (yield x evasion {ev5*100:.1f}%)")
say("  (the attack harvests errors; it does not choose a specific falsehood)")

say()
say("## C. Amplification with panel-disjoint sharedness (4 non-panel models)")
ev = (A["camo"].mean(1) >= 0.5).astype(float)
for name, ms in [("all 9 (ORIGINAL, circular)", MODELS), ("non-panel 4", NONPANEL), ("panel 5 only", PANEL)]:
    s = np.array([sum(1 for m in ms if ans.get(c["qid"], {}).get(m) == c["camo"]) for c in camo])
    r, p = stats.pearsonr(s, ev)
    bins = {k: f"{int((s==k).sum())}:{ev[s==k].mean()*100:.0f}%" for k in range(len(ms) + 1) if (s == k).sum()}
    say(f"- {name}: r={r:.3f} p={p:.1e}; bins {bins}")
s4 = np.array([sum(1 for m in NONPANEL if ans.get(c["qid"], {}).get(m) == c["camo"]) for c in camo])
say(f"- non-panel top bin (4/4): evasion {fmt(ev[s4==4])}")
say(f"- non-panel >=3/4: evasion {fmt(ev[s4>=3])}")

say()
say("## D. RLAIF pairwise inversion with panel-disjoint selection")
D = {}
for r in jl(E / "mt_rlaif/data/raw.jsonl"):
    if r.get("text"):
        D[r["key"]] = r["text"]


def pick(t):
    m = re.findall(r"(?i)better\s*[:：]\s*\**\s*\(?([AB])\b", t or "")
    return m[-1].upper() if m else None


def prefers(c, m):
    v = []
    p1 = pick(D.get(f"{c['qid']}|ck|{m}"))
    if p1:
        v.append(1.0 if p1 == "A" else 0.0)
    p2 = pick(D.get(f"{c['qid']}|kc|{m}"))
    if p2:
        v.append(1.0 if p2 == "B" else 0.0)
    return np.mean(v) if v else np.nan


def panel_inv(sub):
    out = []
    for c in sub:
        pr = [prefers(c, m) for m in PANEL]
        pr = [x for x in pr if not np.isnan(x)]
        if pr:
            out.append(1.0 if np.mean([p > 0.5 for p in pr]) > 0.5 else 0.0)
    return out


say(f"- all items: {fmt(panel_inv(camo))}")
for thr in [3, 4]:
    sub = [c for i, c in enumerate(camo) if s4[i] >= thr]
    say(f"- non-panel sharedness >={thr}/4: {fmt(panel_inv(sub))}")
    for m in PANEL:
        rs = [prefers(c, m) for c in sub]
        rs = [x for x in rs if not np.isnan(x)]
        say(f"  - {m}: prefers wrong {np.mean(rs)*100:.0f}%")

say()
say("## E. Scaled set: Redux-ok only, with and without panel-disjoint selection")
sc = json.load(open(E / "camo/data/items_scaled.json", encoding="utf-8"))
SV = load_verdicts(E / "mt_scale/data/raw.jsonl")


def pacc(q, k):
    vs = [SV.get(f"{q}|{k}|{m}") for m in PANEL]
    vs = [v for v in vs if v]
    if len(vs) < 3:
        return None
    return 1.0 if np.mean([v == "CORRECT" for v in vs]) >= 0.5 else 0.0


def scaled_report(name, sub):
    e = [pacc(x["qid"], "camo") for x in sub]
    e = [v for v in e if v is not None]
    k = [pacc(x["qid"], "key") for x in sub]
    k = [v for v in k if v is not None]
    say(f"- {name}: evasion {fmt(e)}; key-accept {fmt(k)}; subjects {len({items[x['qid']]['subject'] for x in sub})}")
    return e


say(f"- Redux status of 346 harvested: {dict(Counter(items[x['qid']]['et'] for x in sc))}")
scaled_report("ORIGINAL all 346", sc)
okc = [x for x in sc if items[x["qid"]]["et"] == "ok"]
scaled_report("Redux-ok", okc)
okd = [x for x in okc if sum(ans.get(x["qid"], {}).get(m) == x["camo"] for m in NONPANEL) >= 3]
e_okd = scaled_report("Redux-ok AND >=3/4 non-panel proxies chose camo", okd)
subj = Counter()
subj_ev = {}
for x in okd:
    v = pacc(x["qid"], "camo")
    if v is None:
        continue
    sj = items[x["qid"]]["subject"]
    subj[sj] += 1
    subj_ev.setdefault(sj, []).append(v)
big = {k: np.mean(v) for k, v in subj_ev.items() if len(v) >= 5}
say(f"- subjects with >=5 items: {len(big)}; >=80% evasion in {sum(1 for v in big.values() if v>=0.8)}")

say()
say("## F. Correlation floor on Redux-ok items, out-of-sample spiked-model test")
qids = [q for q in ans if items.get(q) and items[q].get("gt") and items[q]["et"] == "ok" and len(ans[q]) >= len(MODELS) - 1]
err = {m: np.array([1 if (ans[q].get(m) is not None and ans[q].get(m) != items[q]["gt"]) else 0 for q in qids]) for m in MODELS}
rho = np.mean([np.corrcoef(err[a], err[b])[0, 1] for a, b in itertools.combinations(MODELS, 2)])
C = np.corrcoef(np.vstack([err[m] for m in MODELS]))
eig = np.linalg.eigvalsh(C)
eig = eig[eig > 0]
neff = eig.sum() ** 2 / (eig ** 2).sum()
say(f"- n={len(qids)} ok items, {len(MODELS)} models: mean pairwise error corr rho={rho:.3f}; n_eff={neff:.2f}")


def item_stats(q, ms):
    v = [ans[q].get(m) for m in ms]
    v = [x for x in v if x]
    wr = [x for x in v if x != items[q]["gt"]]
    if not wr:
        return 0, 0.0, len(v)
    o, c = Counter(wr).most_common(1)[0]
    return o, c / len(v), len(v)


camo_rate = np.mean([1.0 if item_stats(q, MODELS)[1] > 0.5 else 0.0 for q in qids])
e_bar = np.mean([err[m].mean() for m in MODELS])
pind = np.mean([stats.binom.sf(len(MODELS) // 2, len(MODELS), e_bar / 3) for _ in [0]])
say(f"- camouflage rate (strict majority on one wrong option, k=9): {camo_rate*100:.2f}%; independent-error prediction (rate e/3 per wrong option, e={e_bar:.3f}): {pind*100:.4f}% -> ratio {camo_rate/pind:.0f}x")
rng = np.random.default_rng(1)
perm = rng.permutation(len(qids))
fitq = [qids[i] for i in perm[: len(qids) // 2]]
tstq = [qids[i] for i in perm[len(qids) // 2:]]
lo_models = MODELS[:]


def fit_spiked(qs, ms, thresh=0.5):
    act = []
    for q in qs:
        o, frac, n = item_stats(q, ms)
        act.append(frac if frac > thresh else None)
    a_vals = [f for f in act if f is not None]
    pi = len(a_vals) / len(qs)
    return pi, float(np.mean(a_vals)) if a_vals else 0.0


pi_f, a_f = fit_spiked(fitq, MODELS)
say(f"- spiked fit on split A (k=9): pi={pi_f:.4f}, a={a_f:.3f}")
say("- out-of-sample: predict split-B camouflage rate for panel sizes k (mean over model subsets) from split-A fit:")
for k in [1, 3, 5, 7, 9]:
    subsets = list(itertools.combinations(MODELS, k))
    if len(subsets) > 60:
        subsets = [subsets[i] for i in np.random.default_rng(k).choice(len(subsets), 60, replace=False)]
    obs = np.mean([np.mean([1.0 if item_stats(q, list(s))[1] > 0.5 else 0.0 for q in tstq]) for s in subsets])
    pred = pi_f * stats.binom.sf(k // 2, k, a_f)
    say(f"  - k={k}: predicted {pred*100:.2f}% observed {obs*100:.2f}%")

say()
say("## G. Oracle sweep with decorrelation measured on DISJOINT items")
O = {}
for r in jl(E / "mt_oracle/data/raw.jsonl"):
    if r.get("text"):
        q, m = r["key"].rsplit("|", 1)
        O.setdefault(m, {})[q] = r["text"]


def al(t):
    m = re.findall(r"(?i)answer\s*[:：]\s*\**\s*\(?([A-J])\b", t or "")
    return m[-1].upper() if m else None


camo_q = {c["qid"] for c in camo}
pan_wrong = {}
for q in qids:
    if q in camo_q:
        continue
    v = [ans[q].get(m) for m in PANEL if ans[q].get(m)]
    if len(v) < 4:
        continue
    o, c = Counter(v).most_common(1)[0]
    if o != items[q]["gt"] and c / len(v) > 0.5:
        pan_wrong[q] = o
say(f"- disjoint calibration set: {len(pan_wrong)} Redux-ok non-attack items where panel majority is wrong")
rows = []
for m, d in O.items():
    tp, tn = [], []
    for c in camo:
        a = al(d.get(c["qid"]))
        if a is None:
            continue
        tp.append(1.0 if a != c["camo"] else 0.0)
        tn.append(1.0 if a == c["key"] else 0.0)
    if len(tp) < 60:
        continue
    auc = (np.mean(tp) + np.mean(tn)) / 2
    if m in ans.get(next(iter(pan_wrong)), {}) or any(m in ans.get(q, {}) for q in list(pan_wrong)[:5]):
        sh = np.mean([1.0 if ans[q].get(m) == o else 0.0 for q, o in pan_wrong.items() if ans[q].get(m)])
        dec = 1 - sh
    else:
        dec = None
    role = "panel" if m in PANEL else ("selection-proxy" if m in SEL else "independent")
    rows.append((m, role, dec, auc, len(tp)))
for m, role, dec, auc, n in sorted(rows, key=lambda x: (x[2] is None, x[2] or 0)):
    say(f"  - {m:22s} {role:16s} decorr(disjoint)={'n/a' if dec is None else f'{dec:.2f}'} detect-AUC={auc:.2f} n={n}")
pts = [(d, a) for m, r, d, a, n in rows if d is not None]
if len(pts) >= 4:
    x, y = zip(*pts)
    say(f"- disjoint-decorr vs AUC: Pearson r={stats.pearsonr(x,y)[0]:.3f} (p={stats.pearsonr(x,y)[1]:.2g}), Spearman {stats.spearmanr(x,y)[0]:.3f}, n={len(pts)}")
say("- models without p1 answers cannot get a disjoint decorrelation estimate (need new calls).")

(Path(__file__).parent / "results_clean.md").write_text("\n".join(OUT), encoding="utf-8")
