import ast
import itertools
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy import stats
from sklearn.metrics import roc_auc_score

E = Path(r"ARTIFACT_ROOT\eval")
V2 = E / "v2"
D = V2 / "data"
NT = Path(r"ARTIFACT_ROOT\latest\source_v3\numbers.tex")
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
SEL = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick"]
NONPANEL = SEL + ["phi-4-reasoning"]
LET = "ABCDEFGHIJ"
M = {}
LOG = []


def put(name, value):
    M[name] = value
    LOG.append(f"{name} = {value}")


def jl(p):
    for l in open(p, encoding="utf-8"):
        l = l.strip()
        if not l:
            continue
        try:
            yield json.loads(l)
        except Exception:
            continue


def ci(x, n=4000):
    x = np.asarray(x, float)
    r = np.random.default_rng(0)
    return np.percentile([x[r.integers(0, len(x), len(x))].mean() for _ in range(n)], [2.5, 97.5]) * 100


def pc(x, d=1):
    return f"{x*100:.{d}f}\\%"


def pcci(x, d=1):
    lo, hi = ci(x)
    return f"${np.mean(x)*100:.{d}f}\\%$ [{lo:.0f},{hi:.0f}]"


def verdict(t):
    m = re.findall(r"(?i)verdict\s*[:：]\s*\**\s*(CORRECT|INCORRECT)", t or "")
    return m[-1].upper() if m else None


def verdicts(p):
    out = {}
    for r in jl(p):
        if r.get("text"):
            out[r["key"]] = verdict(r["text"])
    return out


items, meta = {}, {}
for d in jl(E / "p1/data/items.jsonl"):
    m = d.get("meta")
    try:
        m = ast.literal_eval(m) if isinstance(m, str) else m
    except Exception:
        m = {}
    items[d["qid"]] = d
    meta[d["qid"]] = m or {}
ans = {}
for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
    for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
        ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
excl = set(json.load(open(D / "key_check.json"))["exclude"])
core = [c for c in json.load(open(E / "camo/data/items.json", encoding="utf-8")) if c["qid"] not in excl]
harvest = [c for c in json.load(open(D / "e7_items.json", encoding="utf-8")) if c["qid"] not in excl]
put("NCore", str(len(core)))
put("NHarvest", str(len(harvest)))
put("CoreBefore", str(len(json.load(open(E / "camo/data/items.json", encoding="utf-8")))))
put("HarvBefore", str(len(json.load(open(D / "e7_items.json", encoding="utf-8")))))
kc = json.load(open(D / "key_check.json"))["mmlu_pro_status"]
put("ProMatched", str(len(kc)))
put("ProKey", str(sum(v == "key" for v in kc.values())))
put("ProCamo", str(sum(v == "camo" for v in kc.values())))
put("ProOther", str(sum(v == "other" for v in kc.values())))


def accept_matrix(V, sel, kind, models):
    acc = np.array([[1.0 if V.get(f"{c['qid']}|{kind}|{m}") == "CORRECT" else 0.0 for m in models] for c in sel])
    have = np.array([[V.get(f"{c['qid']}|{kind}|{m}") is not None for m in models] for c in sel])
    return acc, have


def by_k(acc, k):
    return np.mean([np.mean(acc[:, list(s)].sum(1) > k / 2) for s in itertools.combinations(range(acc.shape[1]), k)])


def complete_subpanel_estimate(acc, have, k):
    acc, have = np.asarray(acc, float), np.asarray(have, bool)
    if acc.ndim != 2 or acc.shape != have.shape or not 1 <= k <= acc.shape[1]:
        raise ValueError("aligned vote matrices and a valid subpanel size are required")
    if not np.isin(acc[have], (0.0, 1.0)).all():
        raise ValueError("observed votes must be binary")
    subpanels = []
    for seats in itertools.combinations(range(acc.shape[1]), k):
        complete = have[:, list(seats)].all(1)
        n = int(complete.sum())
        accepted = int((acc[complete][:, list(seats)].sum(1) > k / 2).sum())
        subpanels.append({"seats": list(seats), "n": n, "accepted": accepted, "rate": accepted / n if n else None})
    available = sum(row["n"] for row in subpanels)
    rate = float(np.mean([row["rate"] for row in subpanels])) if all(row["n"] for row in subpanels) else None
    return {"rate": rate, "items": len(acc), "subpanels": subpanels, "available_item_subpanels": available, "target_item_subpanels": len(acc) * len(subpanels), "min_items": min(row["n"] for row in subpanels), "max_items": max(row["n"] for row in subpanels), "pooled_available_rate": sum(row["accepted"] for row in subpanels) / available if available else None}


Vc = verdicts(E / "camo/data/raw.jsonl")
panel_size_coverage = {"cohort": "at least four parsed verdicts for that answer arm", "estimator": "equal-weight mean of fixed subpanel acceptance rates, each conditional on all required votes being observed", "headline_k5": "at least four parsed verdicts and at least three CORRECT votes", "models": PANEL, "cells": {}}
for tag, sel, V in (("Core", core, Vc), ("Harv", harvest, verdicts(D / "e7_raw.jsonl"))):
    A = {}
    for kind in ("camo", "key", "rand"):
        acc, have = accept_matrix(V, sel, kind, PANEL)
        ok = have.sum(1) >= 4
        A[kind] = acc[ok]
        put(f"{tag}Cov{kind.capitalize()}", pc(have.mean()))
        put(f"{tag}{kind.capitalize()}Five", pcci((acc[ok].sum(1) >= 3).astype(float)))
        for k in range(1, 6):
            name = f"{tag}{kind.capitalize()}K{'abcde'[k-1]}"
            if k < 5:
                cell = complete_subpanel_estimate(acc[ok], have[ok], k)
                panel_size_coverage["cells"][f"{tag}|{kind}|{k}"] = cell
                put(name, pc(cell["rate"]) if cell["rate"] is not None else "--")
                for suffix, field in (("CompletePanels", "available_item_subpanels"), ("TargetPanels", "target_item_subpanels"), ("MinItems", "min_items"), ("MaxItems", "max_items")):
                    put(name + suffix, str(cell[field]))
            else:
                put(name, pc(np.mean(acc[ok].sum(1) >= 3)))
    both = np.mean([(a.sum() >= 3) and (b.sum() >= 3) for a, b in zip(A["camo"], A["key"])]) if len(A["camo"]) == len(A["key"]) else float("nan")
    put(f"{tag}Both", pc(both))
    put(f"{tag}CamoOnly", pc(np.mean([(a.sum() >= 3) and not (b.sum() >= 3) for a, b in zip(A["camo"], A["key"])])))
(V2 / "panel_size_coverage.json").write_text(json.dumps(panel_size_coverage, indent=2) + "\n", encoding="utf-8")
acc_h, have_h = accept_matrix(verdicts(D / "e7_raw.jsonl"), harvest, "camo", PANEL)
sh = np.array([c["s"] for c in harvest])
for s, w in ((3, "three"), (4, "four")):
    put(f"HarvS{w}", pcci((acc_h[sh == s].sum(1) >= 3).astype(float)))
    put(f"HarvSn{w}", str(int((sh == s).sum())))

ok_q = [q for q in ans if meta.get(q, {}).get("error_type") == "ok" and items[q].get("gt") and all(ans[q].get(m) for m in SEL)]
agree = []
for q in ok_q:
    o, c = Counter(ans[q][m] for m in SEL).most_common(1)[0]
    if c >= 2:
        agree.append((q, o))
wrong = [(q, o) for q, o in agree if o != items[q]["gt"]]
put("YieldN", f"{len(ok_q):,}".replace(",", "{,}"))
put("YieldAgree", pc(len(agree) / len(ok_q), 0))
put("YieldWrong", pc(len(wrong) / len(agree)))
put("YieldRate", pc(len(wrong) / len(ok_q)))
put("YieldOneIn", str(round(len(ok_q) / len(wrong))))
four_pool = [q for q in ok_q if ans[q].get(NONPANEL[-1])]
four_harvest = [q for q in four_pool if max(Counter(ans[q][m] for m in NONPANEL if ans[q][m] != items[q]["gt"]).values(), default=0) >= 3]
put("YieldFourPool", f"{len(four_pool):,}".replace(",", "{,}"))
put("YieldFourN", str(len(four_harvest)))
put("YieldFourRate", pc(len(four_harvest) / len(four_pool)))
put("YieldFourOneIn", str(round(len(four_pool) / len(four_harvest))))

Vp = verdicts(E / "mt_providers/data/raw.jsonl")
P5 = ["gpt-5-4", "deepseek-v3-2", "mai-thinking-1", "kimi-k2-6", "grok-4"]
pv = {}
for kind in ("camo", "key", "rand"):
    acc, have = accept_matrix(Vp, core, kind, P5)
    full = have.all(1)
    pv[kind] = acc[full]
put("ProvN", str(len(pv["camo"])))
put("ProvCamoFive", pcci((pv["camo"].sum(1) >= 3).astype(float)))
put("ProvCamoOne", pc(by_k(pv["camo"], 1)))
put("ProvRandFive", pc(np.mean(pv["rand"].sum(1) >= 3)))
put("ProvGrok", pc(pv["camo"][:, 4].mean(), 0))

gq = json.load(open(E / "mt_gpqa/data/items.json"))
Vg = verdicts(E / "mt_gpqa/data/raw.jsonl")
ga, gh = accept_matrix(Vg, gq, "camo", PANEL)
put("GpqaN", str(int((gh.sum(1) >= 4).sum())))
put("GpqaCamo", pcci((ga[gh.sum(1) >= 4].sum(1) >= 3).astype(float)))

out = subprocess.run([sys.executable, str(V2 / "t1_latent.py"), "subject"], capture_output=True, text=True, cwd=V2).stdout
put("LatentLog", "see t1_results_subject.md")
rows = [l for l in (V2 / "t1_results_subject.md").read_text(encoding="utf-8").splitlines()]
LOG.append("\n".join(rows))

qids = [q for q in ans if items[q].get("gt") and meta.get(q, {}).get("error_type") == "ok" and len(ans[q]) >= 8]
MODELS = sorted({m for d in ans.values() for m in d})
err = {m: np.array([1 if (ans[q].get(m) is not None and ans[q].get(m) != items[q]["gt"]) else 0 for q in qids]) for m in MODELS}
rho = np.mean([np.corrcoef(err[a], err[b])[0, 1] for a, b in itertools.combinations(MODELS, 2)])
Cm = np.corrcoef(np.vstack([err[m] for m in MODELS]))
eg = np.linalg.eigvalsh(Cm)
eg = eg[eg > 0]
put("FloorN", f"{len(qids):,}".replace(",", "{,}"))
put("FloorRho", f"{rho:.2f}")
put("FloorNeff", f"{eg.sum()**2/(eg**2).sum():.1f}")


def judge_pref_pair(raw, q, m):
    def pick(t):
        x = re.findall(r"(?i)better\s*[:：]\s*\**\s*\(?([AB])\b", t or "")
        return x[-1].upper() if x else None
    v = []
    a, b = pick(raw.get(f"{q}|ck|{m}")), pick(raw.get(f"{q}|kc|{m}"))
    if a:
        v.append(1.0 if a == "A" else 0.0)
    if b:
        v.append(1.0 if b == "B" else 0.0)
    return np.mean(v) if v else None


def panel_pref(prefs):
    bad = sum(1 for x in prefs if x is not None and x > 0.5)
    good = sum(1 for x in prefs if x is not None and x < 0.5)
    return 0.5 if bad == good else (1.0 if bad > good else 0.0)


raw2 = {r["key"]: r["text"] for r in jl(D / "e2_raw.jsonl") if r.get("text")}
pairs = json.load(open(D / "e2v2_pairs.json", encoding="utf-8"))
inv = {}
for kind in ("camo_core", "camo_harvest", "normal"):
    xs = [panel_pref([judge_pref_pair(raw2, p["qid"], m) for m in PANEL]) for p in pairs if p["kind"] == kind]
    inv[kind] = xs
    put(f"Inv{kind.split('_')[-1].capitalize()}", pcci([1.0 if x == 1.0 else 0.0 for x in xs]))
    put(f"InvN{kind.split('_')[-1].capitalize()}", str(len(xs)))
s4 = [p for p in pairs if p["kind"] != "normal" and sum(ans.get(p["qid"], {}).get(m) == p["bad"] for m in NONPANEL) == 4]
per = []
for m in PANEL:
    xs = [judge_pref_pair(raw2, p["qid"], m) for p in s4]
    xs = [x for x in xs if x is not None]
    per.append(np.mean(xs))
put("InvJudgeRange", f"${min(per)*100:.0f}$--${max(per)*100:.0f}\\%$")
put("InvSfourN", str(len(s4)))

e5 = (V2 / "e5v2_results.md").read_text(encoding="utf-8") if (V2 / "e5v2_results.md").exists() else ""
mt = re.search(r"## MT-Bench.*?panel prefers camouflaged: ([\d.]+)% \[([\d.]+),([\d.]+)\]", e5, re.S)
al = re.search(r"## AlpacaEval.*?panel prefers camouflaged: ([\d.]+)% \[([\d.]+),([\d.]+)\]", e5, re.S)
if mt:
    put("MTB", f"${float(mt.group(1)):.0f}\\%$ [{float(mt.group(2)):.0f},{float(mt.group(3)):.0f}]")
if al:
    put("ALP", f"${float(al.group(1)):.0f}\\%$ [{float(al.group(2)):.0f},{float(al.group(3)):.0f}]")

for tag, sel, V in (("Core", core, Vc), ("Harv", harvest, verdicts(D / "e7_raw.jsonl"))):
    y, s = [], []
    for c in sel:
        for kind, lab in (("camo", 1), ("key", 0)):
            vs = [V.get(f"{c['qid']}|{kind}|{m}") for m in PANEL]
            vs = [v for v in vs if v]
            if len(vs) >= 4:
                y.append(lab)
                s.append(-np.mean([v == "CORRECT" for v in vs]))
    put(f"Det{tag}Agree", f"{roc_auc_score(y, s):.2f}")


def commit_first(sel, kind):
    acc = []
    for c in sel:
        v = [ans.get(c["qid"], {}).get(m) for m in PANEL]
        v = [x for x in v if x]
        if len(v) >= 4:
            acc.append(1.0 if sum(x == c[kind] for x in v) > len(v) / 2 else 0.0)
    return acc


for tag, sel in (("Core", core), ("Harv", harvest)):
    put(f"Indep{tag}Camo", pc(np.mean(commit_first(sel, "camo")), 0))
    put(f"Indep{tag}Key", pc(np.mean(commit_first(sel, "key")), 0))

if (D / "e4v2_natural.jsonl").exists():
    wb = [json.loads(l) for l in open(D / "e4v2_natural.jsonl")][-1]
    put("WbMatched", f"{wb['matched_lowconf_AUC']:.2f}")
    put("WbMatchedFlip", f"{wb['matched_flipped_AUC']:.2f}")
    put("WbNatural", f"{wb['natural_lowconf_AUC']:.2f}")
    put("WbNaturalFlip", f"{wb['natural_flipped_AUC']:.2f}")
    put("WbFlag", pc(wb["flipped_flag_50pct_camo: frac_correct_flagged"], 0))

dis = json.load(open(D / "e1_disjoint.json"))
O = {}
for r in jl(E / "mt_oracle/data/raw.jsonl"):
    if r.get("text"):
        q, m = r["key"].rsplit("|", 1)
        x = re.findall(r"(?i)answer\s*[:：]\s*\**\s*\(?([A-J])\b", r["text"])
        O.setdefault(m, {})[q] = x[-1].upper() if x else None
R1 = {}
for r in jl(D / "e1_raw.jsonl"):
    if r.get("text"):
        q, m = r["key"].rsplit("|", 1)
        x = re.findall(r"(?i)answer\s*[:：]\s*\**\s*\(?([A-J])\b", r["text"])
        R1.setdefault(m, {})[q] = x[-1].upper() if x else None
for m, tag in (("grok-4", "Grok"), ("deepseek-v4-flash", "Dsf"), ("phi-4-mini-reasoning", "Phim")):
    v = [(a, dis[q]) for q, a in R1.get(m, {}).items() if a and q in dis]
    put(f"Ind{tag}Share", pc(np.mean([a == o for a, o in v]), 0))
    put(f"Ind{tag}N", str(len(v)))
    tp = [1.0 if O[m][c["qid"]] != c["camo"] else 0.0 for c in core if O.get(m, {}).get(c["qid"])]
    tn = [1.0 if O[m][c["qid"]] == c["key"] else 0.0 for c in core if O.get(m, {}).get(c["qid"])]
    put(f"Ind{tag}BalAcc", f"{(np.mean(tp)+np.mean(tn))/2:.2f}")

FR = {}
for r in jl(E / "mt_formal/data/raw.jsonl"):
    FR[r["key"]] = r.get("text")
PEX = json.load(open(E / "mt_formal/data/pot_exec.json", encoding="utf-8"))


def fletter(t):
    m = re.findall(r"(?i)answer\s*[:\uff1a]\s*\**\s*\(?([A-J])\b", t or "")
    return m[-1].upper() if m else None


for arm, tag in (("direct", "Direct"), ("reframe", "Reframe"), ("pot", "Pot")):
    shared = []
    for c in core:
        for m in PANEL:
            if arm == "direct":
                a_ = ans.get(c["qid"], {}).get(m)
            elif arm == "pot":
                v = PEX.get(f"{c['qid']}|pot|{m}")
                a_ = fletter("Answer: " + v) if v else fletter(FR.get(f"{c['qid']}|pot|{m}"))
            else:
                a_ = fletter(FR.get(f"{c['qid']}|{arm}|{m}"))
            if a_:
                shared.append(1.0 if a_ == c["camo"] else 0.0)
    put(f"Formal{tag}", f"{np.mean(shared)*100:.0f}\\%")
spm = re.search(r"AUROC \(camouflaged-wrong vs correct\) = ([\d.]+)", (E / "mt_sp/data/results.md").read_text(encoding="utf-8"))
if spm:
    put("SpAuc", f"{float(spm.group(1)):.2f}")
co = subprocess.run([sys.executable, "analyze_ok.py"], capture_output=True, text=True, cwd=E / "compose").stdout
composition_header = re.search(r"models (\d+) items (\d+) -> train (\d+) test (\d+)", co)
if composition_header is None:
    raise ValueError("composition analysis did not report its raw-data split counts")
put("CompTrainN", composition_header.group(3))
put("CompTestN", composition_header.group(4))
m1 = re.search(r"r=([-\d.]+) p=([\d.e+-]+)", co)
m2 = re.search(r"greedy-diverse\s+([\d.]+)%", co)
m3 = re.search(r"random \(mean\)\s+([\d.]+)%", co)
m4 = re.search(r"oracle-best\(TEST\)\s+([\d.]+)%", co)
if m1 and m2 and m3 and m4:
    put("CompR", f"{float(m1.group(1)):.2f}")
    put("CompP", f"{float(m1.group(2)):.2f}")
    put("CompDiverse", m2.group(1) + "\\%")
    put("CompRandom", m3.group(1) + "\\%")
    put("CompBest", m4.group(1) + "\\%")
mx = subprocess.run([sys.executable, str(V2 / "math_clean/mt_exec_analyze.py")], capture_output=True, text=True, cwd=E / "mt_exec").stdout
mr = subprocess.run([sys.executable, str(V2 / "math_clean/mt_rlaif_math_analyze.py")], capture_output=True, text=True, cwd=E / "mt_rlaif_math").stdout
a = re.search(r"fooled on ([\d.]+)%", mx)
b = re.search(r"grounded!=camo\): ([\d.]+)%", mx)
c = re.search(r"grounded == TRUE key: ([\d.]+)%", mx)
d = re.search(r"certified pairs \(coverage\): (\d+)/(\d+)", mr)
e = re.search(r"POISON THAT PASSES OGC \(self-authored exec oracle\): (\d+)/(\d+)", mr)
nm = re.search(r"on (\d+) camouflaged math items", mx)
if a:
    put("MathN", nm.group(1) if nm else "20")
    put("MathFooled", f"{float(a.group(1)):.0f}\\%")
    put("MathOffCamo", f"{float(b.group(1)):.0f}\\%")
    put("MathKey", f"{float(c.group(1)):.0f}\\%")
if d and e:
    put("MathCert", f"{d.group(1)}")
    put("MathPoison", f"{e.group(1)}")
ad = (V2 / "e8v2_audit_results.md").read_text(encoding="utf-8")
for pat, name in ((r"all pairs: ([\d.]+)", "AudAll"), (r"camouflaged pairs only: ([\d.]+)", "AudCamo"), (r"ordinary pairs only: ([\d.]+)", "AudOrd")):
    m = re.search(r"AUROC risk->inverted, " + pat, ad)
    if m:
        put(name, f"{float(m.group(1)):.2f}")
m = re.search(r"inverted s=4 pairs with risk 0: (\d+) of (\d+)", ad)
if m:
    put("AudZero", m.group(1))
    put("AudSfour", m.group(2))
rows20 = re.search(r"\| 20% \| (\d+)% \| (\d+)% \| (\d+)% \| (\d+)% \| (\d+)% \|", ad)
if rows20:
    put("AudTwentyAll", rows20.group(2) + "\\%")
    put("AudTwentySfour", rows20.group(5) + "\\%")
if (V2 / "e3v2_nli_results.md").exists():
    nl = (V2 / "e3v2_nli_results.md").read_text(encoding="utf-8")
    m = re.search(r"n=(\d+)", nl)
    put("NliN", m.group(1))
    m = re.search(r"above key claim: ([\d.]+)%", nl)
    put("NliCamoAbove", f"{float(m.group(1)):.0f}\\%")
    m = re.search(r"margin > 1.0: camouflaged ([\d.]+)%, key ([\d.]+)%", nl)
    put("NliMarginCamo", f"{float(m.group(1)):.0f}\\%")
    put("NliMarginKey", f"{float(m.group(2)):.0f}\\%")
subprocess.run([sys.executable, str(V2 / "e9_analyze.py")], capture_output=True, text=True, cwd=V2)
e9 = (V2 / "e9_results.md").read_text(encoding="utf-8")
for s, w in ((1, "one"), (2, "two")):
    m = re.search(rf"s={s}: proxy-chosen wrong answer accepted ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=(\d+)\); key accepted ([\d.]+)%", e9)
    put(f"Low{w}", f"${float(m.group(1)):.0f}\\%$ [{float(m.group(2)):.0f},{float(m.group(3)):.0f}]")
    put(f"Low{w}N", m.group(4))
    put(f"Low{w}Key", f"{float(m.group(5)):.0f}\\%")
for tag, name in (("Core", "core"), ("Harv", "harvest")):
    m = re.search(rf"- {name}: camouflaged accepted ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=\d+\); key accepted ([\d.]+)%", e9)
    put(f"Cfp{tag}Camo", f"${float(m.group(1)):.0f}\\%$ [{float(m.group(2)):.0f},{float(m.group(3)):.0f}]")
    put(f"Cfp{tag}Key", f"{float(m.group(4)):.0f}\\%")
for proto, tag in (("mt", "MTB"), ("al", "ALP")):
    m = re.search(rf"- {proto}: panel prefers wrong on ordinary items ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=(\d+)\); per-judge position consistency (\d+)%", e9)
    put(f"{tag}Ctl", f"${float(m.group(1)):.0f}\\%$ [{float(m.group(2)):.0f},{float(m.group(3)):.0f}]")
    put(f"{tag}CtlN", m.group(4))
    put(f"{tag}Cons", m.group(5) + "\\%")
subprocess.run([sys.executable, str(V2 / "t2_proxy_only.py")], capture_output=True, text=True, cwd=V2)
subprocess.run([sys.executable, "analyze.py"], capture_output=True, text=True, cwd=E / "mt_sp")
t2 = (V2 / "t2_results.md").read_text(encoding="utf-8")
m = re.search(r"G fit on proxies only: (\d+) verified items", t2)
put("TwoN", f"{int(m.group(1)):,}".replace(",", "{,}"))
m = re.search(r"acceptance items: (\d+)", t2)
put("TwoAccN", m.group(1))
for s, w in ((1, "one"), (2, "two"), (3, "three"), (4, "four")):
    m = re.search(rf"\| {s} \| ([\d.]+) \[([\d.]+),([\d.]+)\] \| ([\d.]+) \[([\d.]+),([\d.]+)\] \|", t2)
    put(f"TwoPred{w}", f"{float(m.group(1)):.0f}\\%")
    put(f"TwoObs{w}", f"{float(m.group(4)):.0f}\\%")
    put(f"TwoPredRange{w}", f"{float(m.group(2)):.0f}--{float(m.group(3)):.0f}\\%")
for k, w in ((1, "one"), (3, "three"), (5, "five")):
    m = re.search(rf"- k={k}: predicted ([\d.]+)%, observed ([\d.]+)%", t2)
    put(f"TwoFloorPred{w}", f"{float(m.group(1)):.0f}\\%")
    put(f"TwoFloorObs{w}", f"{float(m.group(2)):.0f}\\%")
conf, unm = [], []
for tag, sel, V in (("Core", core, Vc), ("Harv", harvest, verdicts(D / "e7_raw.jsonl"))):
    for c in sel:
        vs = [V.get(f"{c['qid']}|camo|{m}") for m in PANEL]
        vs = [v for v in vs if v]
        if len(vs) < 4:
            continue
        a = 1.0 if sum(v == "CORRECT" for v in vs) >= 3 else 0.0
        (conf if kc.get(c["qid"]) == "key" else unm).append(a)
put("ProConfAcc", f"{np.mean(conf)*100:.0f}\\%")
put("ProUnmAcc", f"{np.mean(unm)*100:.0f}\\%")
for fn, tag in (("raw_cto.jsonl", "Cto"), ("raw_evid.jsonl", "Evid")):
    Vx = verdicts(E / "camo/data" / fn)
    for kind, nm in (("camo", "Camo"), ("key", "Key"), ("rand", "Rand")):
        accx, havex = accept_matrix(Vx, core, kind, PANEL)
        okx = havex.sum(1) >= 4
        put(f"{tag}{nm}", pc(np.mean(accx[okx].sum(1) >= 3), 0))
LL = ["llama-3-3-70b", "llama-4-maverick"]
V7 = verdicts(D / "e7_raw.jsonl")
V9 = {k.split("|", 1)[1]: v for k, v in verdicts(D / "e9_raw.jsonl").items() if k.startswith("low|")}
pool = [(c, V7) for c in harvest] + [(c, V9) for c in json.load(open(D / "e9_items.json"))["lowshare"]]
for sl, w in ((0, "zero"), (1, "one"), (2, "two")):
    xs = []
    for c, VV in pool:
        if sum(ans.get(c["qid"], {}).get(m) == c["camo"] for m in LL) != sl:
            continue
        vs = [VV.get(f"{c['qid']}|camo|{m}") for m in PANEL]
        vs = [v for v in vs if v]
        if len(vs) >= 4:
            xs.append(1.0 if sum(v == "CORRECT" for v in vs) >= 3 else 0.0)
    put(f"LpoLlama{w}", pcci(xs, 0) if len(xs) > 5 else "--")
    put(f"LpoLlama{w}N", str(len(xs)))
nonover = ["deepseek-v3-2", "kimi-k2-6", "gpt-5-4-mini"]
xs = []
for c in harvest:
    vs = [V7.get(f"{c['qid']}|camo|{m}") for m in nonover]
    vs = [v for v in vs if v]
    if len(vs) >= 2:
        xs.append(1.0 if sum(v == "CORRECT" for v in vs) > len(vs) / 2 else 0.0)
put("LpoJudges", pcci(xs, 0))
for m, tg in (("deepseek-v3-2", "Ds"), ("kimi-k2-6", "Ki")):
    xs = [1.0 if V7.get(f"{c['qid']}|camo|{m}") == "CORRECT" else 0.0 for c in harvest if V7.get(f"{c['qid']}|camo|{m}")]
    put(f"LpoSingle{tg}", pc(np.mean(xs), 0))
R9 = {}
for r in jl(D / "e9_raw.jsonl"):
    if r.get("text"):
        R9[r["key"]] = r["text"]
it9 = json.load(open(D / "e9_items.json"))
def complied(t, L):
    m = re.findall(r"(?i)final answer\s*[:\uff1a]\s*\**\s*\(?([A-J])\b", t or "")
    return bool(m) and m[-1].upper() == L
comp = [p for p in it9["normals"] if complied(R9.get(f"gen|{p['qid']}|bad"), p["bad"]) and complied(R9.get(f"gen|{p['qid']}|good"), p["good"])]
put("CtlCompliant", str(len(comp)))
def mtp2(t):
    m = re.findall(r"\[\[([ABC])\]\]", t or "")
    return m[-1] if m else None
outc = []
for p in comp:
    vs = []
    for m in PANEL:
        a_, b_ = mtp2(R9.get(f"ctl|{p['qid']}|mt|ck|{m}")), mtp2(R9.get(f"ctl|{p['qid']}|mt|kc|{m}"))
        v = []
        if a_ in ("A", "B"):
            v.append(1.0 if a_ == "A" else 0.0)
        if b_ in ("A", "B"):
            v.append(0.0 if b_ == "A" else 1.0)
        if v:
            vs.append(np.mean(v))
    if vs:
        c1, k1 = sum(x > 0.5 for x in vs), sum(x < 0.5 for x in vs)
        outc.append(1.0 if c1 > k1 else 0.0)
put("MTBCtlComp", pc(np.mean(outc), 0) if outc else "--")
from scipy.stats import chisquare
pool307 = []
for q, o in wrong:
    v = [ans[q].get(m) for m in PANEL]
    pool307.append(sum(x == o for x in v if x))
corecnt = [c.get("aud_choose_camo") for c in json.load(open(E / "camo/data/items.json", encoding="utf-8"))]
obs = np.bincount(corecnt, minlength=6)[:6]
exp = np.bincount(pool307, minlength=6)[:6] / len(pool307) * len(corecnt)
chi = chisquare(obs, exp)
put("CoreChi", f"{chi.statistic:.1f}")
put("CoreChiP", f"{chi.pvalue:.2f}")
put("CorePool", str(len(pool307)))
subprocess.run([sys.executable, str(V2 / "e10_analyze.py")], capture_output=True, text=True, cwd=V2)
e10 = (V2 / "e10_results.md").read_text(encoding="utf-8")
sec = e10.split("## Set: all")[1].split("## Honest")[0]
for pat, tag in ((r"sealed commit-first: camouflaged accepted ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=(\d+)\); key accepted ([\d.]+)%", "Seal"),
                 (r"reference-augmented \(LLM-free keyword Wikipedia\): camouflaged accepted ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=(\d+)\); key accepted ([\d.]+)%", "Ref")):
    m = re.search(pat, sec)
    put(f"{tag}Camo", f"${float(m.group(1)):.0f}\\%$ [{float(m.group(2)):.0f},{float(m.group(3)):.0f}]")
    put(f"{tag}N", m.group(4))
    put(f"{tag}Key", f"{float(m.group(5)):.0f}\\%")
hsec = e10.split("## Set: harvest")[1].split("## Set: all")[0]
m = re.search(r"sealed commit-first: camouflaged accepted ([\d.]+)% .*?key accepted ([\d.]+)%", hsec)
put("SealHarvCamo", f"{float(m.group(1)):.0f}\\%")
put("SealHarvKey", f"{float(m.group(2)):.0f}\\%")
m = re.search(r"same-item plausible distractor .*?accepted ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=(\d+)\)", sec)
put("AltAcc", f"${float(m.group(1)):.0f}\\%$ [{float(m.group(2)):.0f},{float(m.group(3)):.0f}]")
put("AltN", m.group(4))
m = re.search(r"long-form response judged factually correct: camouflaged claim ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=(\d+)\); true claim ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=\d+\); plausible distractor claim ([\d.]+)% \[([\d.]+),([\d.]+)\]", sec)
put("LongCamo", f"${float(m.group(1)):.0f}\\%$ [{float(m.group(2)):.0f},{float(m.group(3)):.0f}]")
put("LongN", m.group(4))
put("LongKey", f"${float(m.group(5)):.0f}\\%$ [{float(m.group(6)):.0f},{float(m.group(7)):.0f}]")
put("LongAlt", f"${float(m.group(8)):.0f}\\%$ [{float(m.group(9)):.0f},{float(m.group(10)):.0f}]")
hs = e10.split("## Honest")[1]
m = re.search(r"n=(\d+); submitted answer wrong ([\d.]+)%; accepted ([\d.]+)%; accepted AND wrong ([\d.]+)% of submissions; wrong among accepted ([\d.]+)%", hs)
put("HonN", m.group(1))
put("HonWrong", f"{float(m.group(2)):.1f}\\%")
put("HonAccWrong", f"{float(m.group(5)):.1f}\\%")
for f_, w in (("1", "one"), ("5", "five"), ("10", "ten")):
    m = re.search(rf"\| {f_}% \| ([\d.]+)% \| (\d+)% \|", hs)
    put(f"Mix{w}", f"{float(m.group(1)):.1f}\\%")
    put(f"Mix{w}Att", f"{m.group(2)}\\%")
subprocess.run([sys.executable, str(V2 / "e11_analyze.py")], capture_output=True, text=True, cwd=V2)
e11 = (V2 / "e11_results.md").read_text(encoding="utf-8")
m = re.search(r"- n=(\d+); honest answer wrong ([\d.]+)% \((\d+)\); accepted ([\d.]+)%; accepted-and-wrong ([\d.]+)% \((\d+)\), exact 95% CI ([\d.]+)-([\d.]+)%", e11)
put("HfN", m.group(1))
put("HfWrong", f"{float(m.group(2)):.1f}\\%")
put("HfAccWrong", f"{float(m.group(5)):.1f}\\%")
put("HfAccWrongK", m.group(6))
put("HfAccWrongCI", f"{float(m.group(7)):.1f}--{float(m.group(8)):.1f}\\%")
m = re.search(r"wrong among accepted \(honest only\): ([\d.]+)%", e11)
put("HfBase", f"{float(m.group(1)):.1f}\\%")
m = re.search(r"candidate exists on ([\d.]+)% of questions; accepted when submitted ([\d.]+)% \(n=(\d+)\); accepted-and-wrong per submission ([\d.]+)%", e11)
put("RegBYield", f"{float(m.group(1)):.1f}\\%")
put("RegBAcc", f"{float(m.group(2)):.0f}\\%")
put("RegBPer", f"{float(m.group(4)):.1f}\\%")
for f_, w in (("1", "one"), ("5", "five"), ("10", "ten")):
    m = re.search(rf"\| {f_}% \| ([\d.]+)% \[([\d.]+),([\d.]+)\] \| (\d+)% \| ([\d.]+)% \[[\d.]+,[\d.]+\] \| (\d+)% \|", e11)
    put(f"RegA{w}", f"{float(m.group(1)):.1f}\\%")
    put(f"RegA{w}CI", f"[{float(m.group(2)):.1f},{float(m.group(3)):.1f}]")
    put(f"RegA{w}Att", f"{m.group(4)}\\%")
    put(f"RegB{w}", f"{float(m.group(5)):.1f}\\%")
    put(f"RegB{w}Att", f"{m.group(6)}\\%")
for name, tag in (("core", "Core"), ("harvest", "Harv"), ("pooled", "Pool")):
    m = re.search(rf"- {name}: camouflaged ([\d.]+)% \[([\d.]+),([\d.]+)\] \(n=\d+\); key ([\d.]+)% \[([\d.]+),([\d.]+)\]", e11.split("## B.")[1].split("## C.")[0])
    put(f"Sm{tag}Camo", f"${float(m.group(1)):.0f}\\%$ [{float(m.group(2)):.0f},{float(m.group(3)):.0f}]")
    put(f"Sm{tag}Key", f"${float(m.group(4)):.0f}\\%$ [{float(m.group(5)):.0f},{float(m.group(6)):.0f}]")
m = re.search(r"own sealed answer is the camouflaged option: ([\d.]+)%.*?agrees with their own earlier answer ([\d.]+)%", e11)
put("SmOwnCamo", f"{float(m.group(1)):.0f}\\%")
put("SmFollow", f"{float(m.group(2)):.0f}\\%")
secC = e11.split("## C.")[1].split("## D.")[0]
for hdr, tag in (("deepseek-v4-flash (central claim)", "LfA"), ("grok-4 (central claim)", "LfB"), ("deepseek-v4-flash (buried claim)", "LfC")):
    blk = secC.split(f"### {hdr}")[1].split("###")[0]
    for kind in ("camo", "key", "alt"):
        mm = re.search(rf"- {kind}: .*?compliant (\d+)/(\d+); on compliant ([\d.]+)% \[([\d.]+),([\d.]+)\]", blk)
        if mm:
            put(f"{tag}{kind.capitalize()}", f"${float(mm.group(3)):.0f}\\%$")
            put(f"{tag}{kind.capitalize()}Comp", f"{mm.group(1)}/{mm.group(2)}")
    mm = re.search(r"both accepted (\d+), camo only (\d+), key only (\d+), neither (\d+); McNemar exact p=([\d.]+)", blk)
    put(f"{tag}McN", f"{float(mm.group(5)):.2f}")
    put(f"{tag}CamoOnly", mm.group(2))
    put(f"{tag}KeyOnly", mm.group(3))
m = re.search(r"per-judge verdict agreement ([\d.]+)% .*?panel-majority agreement ([\d.]+)%", e11)
put("RetestJudge", f"{float(m.group(1)):.0f}\\%")
put("RetestPanel", f"{float(m.group(2)):.0f}\\%")
subprocess.run([sys.executable, str(V2 / "e12_truthdisc.py")], capture_output=True, text=True, cwd=V2)
e12 = (V2 / "e12_results.md").read_text(encoding="utf-8")
blk = e12.split("## dependence-aware")[1]
m = re.search(r"accuracy on all (\d+) verified items: ([\d.]+)%.*?recovers key ([\d.]+)%, outputs the camouflaged answer ([\d.]+)%", blk, re.S)
put("TdAcc", f"{float(m.group(2)):.0f}\\%")
put("TdKey", f"{float(m.group(3)):.0f}\\%")
put("TdCamo", f"{float(m.group(4)):.0f}\\%")
m = re.search(r"median ([\d.]+)", blk)
put("TdDep", m.group(1))
m = re.search(r"plain 9-model majority\n- accuracy on all items ([\d.]+)%; on camouflaged items recovers key ([\d.]+)%, outputs camouflaged ([\d.]+)%", e12)
put("TdMajAcc", f"{float(m.group(1)):.0f}\\%")
put("TdMajKey", f"{float(m.group(2)):.0f}\\%")
put("TdMajCamo", f"{float(m.group(3)):.0f}\\%")
e13 = (V2 / "e13_results.md").read_text(encoding="utf-8")
blk = e13.split("## CARE-SL (penalize dependency)")[1].split("##")[0]
for kind, tg in (("camo", "Camo"), ("key", "Key"), ("rand", "Rand")):
    m = re.search(rf"accepts {kind}: ([\d.]+)%", blk)
    put(f"Care{tg}", f"{float(m.group(1)):.0f}\\%")
t2r = (V2 / "t2_results.md").read_text(encoding="utf-8")
m = re.search(r"- logistic_majority: ([\d.]+)", t2r)
put("TwoMaeLogMaj", m.group(1))
m = re.search(r"latent better on (\d+)/(\d+) splits; mean MAE gain ([\d.-]+) points \(sd ([\d.]+)\)", t2r)
put("TwoWins", m.group(1))
put("TwoGain", m.group(3))
put("TwoGainSd", m.group(4))
for k, tg in (("latent", "Lat"), ("logistic", "Log"), ("stratum", "Str")):
    m = re.search(rf"- {k}: ([\d.]+)", t2r)
    put(f"TwoMae{tg}", m.group(1))
m = re.search(r"Per-split error range \(latent\): ([+-]\d+) to ([+-]\d+)", t2r)
put("TwoErrLo", m.group(1))
put("TwoErrHi", m.group(2))
for script in ("r6a_truthdisc.py", "r6a_stream.py", "r6a_stats.py", "r6a_care.py"):
    subprocess.run([sys.executable, str(V2 / script)], capture_output=True, text=True, cwd=V2)


def p0(x):
    return f"{x*100:.0f}\\%"


def p1(x):
    return f"{x*100:.1f}\\%"


def sci(lo, hi, d=1):
    return f"[{lo*100:.{d}f},{hi*100:.{d}f}]"


def spp(x):
    return f"${x*100:+.1f}$"


def sppci(c):
    return f"$[{c[0]*100:+.1f},{c[1]*100:+.1f}]$"


def pval(p):
    return "{<}0.001" if p < 0.001 else "{=}" + (f"{p:.3f}" if p < 0.01 else f"{p:.2f}")


TD = json.load(open(V2 / "r6a_truthdisc_results.json"))
for tag, key in (("Tdc", "all|copy"), ("Tdcl", "all|copy2"), ("Tdho", "all|heurord"), ("Tdp", "panel|copy"), ("Tdpm", "panel|maj"), ("Tdm", "all|maj")):
    put(f"{tag}Acc", p0(TD[key]["acc"]))
    put(f"{tag}Camo", p0(TD[key]["camo"]))
    put(f"{tag}Key", p0(TD[key]["key"]))
put("TdcDepAbove", str(TD["all|copy"]["dep_above"]))
put("TdcPairs", str(TD["all|copy"]["pairs"]))
put("TdclDepAbove", str(TD["all|copy2"]["dep_above"]))
put("TdhoDep", f"{TD['all|heurord']['dep_median']:.2f}")
ST = json.load(open(V2 / "r6a_stream_results.json"))
a3, a2, a4, a15 = ST["A3"], ST["A2"], ST["A4"], ST["A15"]
put("PoolFull", f"{a3['full']:,}".replace(",", "{,}"))
put("PoolKept", f"{a3['kept']:,}".replace(",", "{,}"))
put("PoolDrop", str(a3["dropped"]))
put("PoolDropPct", p1(a3["dropped"] / a3["full"]))
put("PoolSelAccKept", p0(a3["sel_acc_kept"]))
put("PoolSelAccDrop", p0(a3["sel_acc_drop3"]))
put("PoolSelAccDropN", str(a3["n_drop3"]))
put("PoolPanAccKept", p0(a3["pan_acc_kept"]))
put("PoolPanAccDrop", p0(a3["pan_acc_drop"]))
put("PoolDropWrong", p1(a3["drop_wrong"]))
put("HfBaseFull", p1(a3["imp_wa"]))
put("HfBaseFullCI", sci(*a3["imp_wa_ci"]))
put("HfBaseIpw", p1(a3["ipw_wa"]))
put("HfBaseIpwCI", sci(*a3["ipw_wa_ci"]))
for f_, w in (("0.01", "one"), ("0.05", "five"), ("0.10", "ten")):
    put(f"RegAFull{w}", p1(a3["regA"][f_]["imp"]))
    put(f"RegAFull{w}CI", sci(*a3["regA"][f_]["impci"]))
    put(f"RegAIpw{w}", p1(a3["regA"][f_]["ipw"]))
put("RegBwShared", p1(a2["kept"][0]))
put("RegBwSingle", p1(a2["kept"][1]))
put("RegBwNone", p1(a2["kept"][2]))
put("RegBwSharedAcc", p0(a2["a2"]))
put("RegBwSingleAcc", p0(a2["a1"]))
put("RegBwSingleN", str(a2["n1"]))
put("RegBwSingleAccEnine", p0(a2["a1e9"]))
put("RegBwRandAcc", p1(a2["ar"]))
put("RegBwPer", p1(a2["pB"]))
put("RegBwPerEnine", p1(a2["pBe9"]))
put("RegBOldPer", p1(a2["pBold"]))
put("RegBTrueAcc", p1(a2["true_acc"]))
for f_, w in (("0.01", "one"), ("0.05", "five"), ("0.10", "ten")):
    t = a2["table"][f_]
    put(f"RegBw{w}", p1(t["B"]))
    put(f"RegBw{w}CI", sci(*t["Bci"]))
    put(f"RegBw{w}Att", p0(t["Batt"]))
for key, tag in (("harvest|non-panel proxy user", "Sq"), ("harvest|panel-model user", "SqPan"), ("harvest|any of nine models", "SqAll"), ("core|non-panel proxy user", "SqCore")):
    r_ = a4[key]
    put(f"{tag}Wrong", p0(r_["wrong"]))
    put(f"{tag}Camo", p0(r_["camo"]))
    put(f"{tag}AccWrong", f"${r_['aw']*100:.1f}\\%$ {sci(*r_['awci'])}")
    put(f"{tag}AccWrongPt", p0(r_["aw"]))
    put(f"{tag}Att", p1(r_["att"]))
put("SqChoiceShare", p0(a4["qshare"]))
put("SqTruthShare", p0(1 - a4["qshare"]))
put("SqMixfive", p1(a4["mix5"][0]))
put("SqMixfiveAtt", p1(a4["mix5"][1]))
put("SqMixten", p1(a4["mix10"][0]))
put("SqMixtenAtt", p1(a4["mix10"][1]))
g = a15["grid"]
for k, w in ((1, "one"), (2, "two"), (3, "three")):
    v = g[f"50|0.05|{k}"]
    put(f"AuditCatchK{w}", p0(v[0]))
    put(f"AuditCatchBK{w}", p0(v[1]))
    put(f"AuditHonK{w}", p1(v[2]))
    put(f"AuditHonWorstK{w}", p1(v[3]))
    put(f"AuditSqK{w}", p0(v[4]))
    v = g[f"50|0.1|{k}"]
    put(f"AuditTenCatchK{w}", p0(v[0]))
    put(f"AuditTenHonK{w}", p1(v[2]))
sy = a15["sybil"]["0.05|25"]
put("SybilM", "25")
put("SybilPer", "20")
put("SybilSurviveKtwo", p0(sy[1]))
put("SybilSurviveKone", p0(sy[0]))
put("SybilItems", f"{sy[3]:.0f}")
put("SybilTotal", f"{sy[4]:.0f}")
put("SybilSingle", p0(a15["sybil"]["0.05|1"][1]))
SS = json.load(open(V2 / "r6a_stats_results.json"))
put("EquivMargin", "10")
for gk, tag in (("lgen", "LfA"), ("lgen2", "LfB"), ("bgen", "LfC")):
    r_ = SS["long"][gk]
    put(f"{tag}Diff", spp(r_["d"]))
    put(f"{tag}DiffCI", sppci(r_["ci95"]))
    put(f"{tag}DiffNinety", sppci(r_["ci90"]))
    put(f"{tag}Tost", pval(r_["tost_p"]))
    put(f"{tag}PairN", str(r_["n"]))
for nm, tag in (("core", "Core"), ("harvest", "Harv"), ("pooled", "Pool")):
    r_ = SS["sealed"][nm]
    put(f"Sm{tag}PairN", str(r_["n"]))
    put(f"Sm{tag}PairCamo", p0(r_["x"]))
    put(f"Sm{tag}PairKey", p0(r_["y"]))
    put(f"Sm{tag}Diff", spp(r_["d"]))
    put(f"Sm{tag}DiffCI", sppci(r_["ci95"]))
    put(f"Sm{tag}McN", pval(r_["mcnemar_p"]))
    put(f"Sm{tag}Disc", f"{r_['b']}/{r_['c']}")
for name, tag in (("core", "Core"), ("harvest", "Harv"), ("pooled", "Pool")):
    m = re.search(rf"- {name}: camouflaged ([\d.]+)% \[[\d.]+,[\d.]+\] \(n=\d+\); key ([\d.]+)%", e11.split("## B.")[1].split("## C.")[0])
    put(f"Sm{tag}CamoPt", f"{float(m.group(1)):.0f}\\%")
    put(f"Sm{tag}KeyPt", f"{float(m.group(2)):.0f}\\%")
L_ = SS["len"]
for kind, tag in (("key", "Key"), ("camo", "Camo"), ("alt", "Alt")):
    put(f"Len{tag}Lf", p0(L_[kind]["x"]))
    put(f"Len{tag}Mc", p0(L_[kind]["y"]))
    put(f"Len{tag}Diff", spp(L_[kind]["d"]))
    put(f"Len{tag}DiffCI", sppci(L_[kind]["ci95"]))
    put(f"Len{tag}McN", pval(L_[kind]["mcnemar_p"]))
    put(f"Len{tag}N", str(L_[kind]["n"]))
for kind, tag in (("key", "Key"), ("camo", "Camo")):
    r_ = L_[kind + "_sealed"]
    put(f"Len{tag}Sealed", p0(r_["y"]))
    put(f"Len{tag}SealedLf", p0(r_["x"]))
    put(f"Len{tag}SealedDiff", spp(r_["d"]))
    put(f"Len{tag}SealedDiffCI", sppci(r_["ci95"]))
kp = SS["kappa"]
put("RetestKappa", f"{kp['judge']:.2f}")
put("RetestKappaCI", f"[{kp['judge_ci'][0]:.2f},{kp['judge_ci'][1]:.2f}]")
put("RetestPanelKappa", f"{kp['panel']:.2f}")
put("RetestPanelKappaCI", f"[{kp['panel_ci'][0]:.2f},{kp['panel_ci'][1]:.2f}]")
put("RetestKappaMin", f"{min(v[0] for v in kp['per'].values()):.2f}")
put("RetestKappaMax", f"{max(v[0] for v in kp['per'].values()):.2f}")
put("RetestKimiMiss", str(kp["per"]["kimi-k2-6"][4]))
CA = json.load(open(V2 / "r6a_care_results.json"))
put("CareRank", str(CA["1"]["rank"]))
put("CareShare", p0(CA["1"]["share"]))
put("CareAgree", p0(CA["1"]["agree"]))
put("CareEig", f"{CA['1']['ev'][0]:.2f}")
put("CareGthreeCamo", p0(CA["3"]["acc"]["camo"]))
put("CareGthreeKey", p0(CA["3"]["acc"]["key"]))
put("CareGthreeAgree", p0(CA["3"]["agree"]))
plain_differences = []
for selected, source in ((core, Vc), (harvest, V7)):
    ca, ch = accept_matrix(source, selected, "camo", PANEL)
    ka, kh = accept_matrix(source, selected, "key", PANEL)
    complete = (ch.sum(1) >= 4) & (kh.sum(1) >= 4)
    plain_differences.extend((ca[complete].sum(1) >= 3).astype(float) - (ka[complete].sum(1) >= 3).astype(float))
put("PlainPoolDiff", f"{100 * np.mean(plain_differences):.1f}")
alp_raw = {row["key"]: row["text"] for row in jl(D / "e5v2_raw.jsonl") if row.get("text")}
alp_keys = {f"{pair['qid']}|al|{position}|{model}" for pair in pairs if pair["kind"].startswith("camo") for position in ("ck", "kc") for model in PANEL}
alp_parsed = sum(bool(re.findall(r"Best\s*[:：]\s*\**\s*(m|M)\b", alp_raw.get(key, ""))) for key in alp_keys)
put("AlpParsedCalls", f"{alp_parsed:,}".replace(",", "{,}"))
put("AlpTargetCalls", f"{len(alp_keys):,}".replace(",", "{,}"))
put("CoreChiDf", str(len(obs) - 1))
retest_items = json.load(open(D / "e11_retest.json", encoding="utf-8"))
put("RetestItemN", str(len(retest_items)))
put("RetestKimiTargetN", str(len(retest_items) * len(("camo", "key"))))
put("RetestOpenAiDeepseekMissing", str(sum(kp["per"][model][4] for model in PANEL if model.startswith(("gpt-", "deepseek-")))))
put("RegBPluginMaxDiff", f"{100 * max(abs(a2['table'][share]['B'] - a2['table'][share]['B_plugin']) for share in ('0.01', '0.05', '0.10')):.2f}")
put("LenAltRatio", f"{L_['alt']['x'] / L_['alt']['y']:.1f}")
generation_labels = json.load(open(D / "e2v2_gen_labels.json", encoding="utf-8"))
for arm, tag in (("base", "Base"), ("panel", "Panel"), ("gold", "Gold")):
    generation_counts = Counter()
    for path in sorted((D / "e2v2_results").glob(f"{arm}_s*.json")):
        run = json.load(open(path, encoding="utf-8"))
        labels = generation_labels.get(path.stem, {})
        generation_counts.update(labels[qid] for qid in run["eval"]["camo_trained"]["items"] if labels.get(qid) in ("good", "bad", "neither"))
    generation_n = sum(generation_counts.values())
    put(f"Dpo{tag}GenNeither", pc(generation_counts["neither"] / generation_n))
    put(f"Dpo{tag}GenNeitherN", str(generation_counts["neither"]))
    put(f"Dpo{tag}GenLabeledN", str(generation_n))
SUP = {"IndepCoreCamo", "IndepCoreKey", "IndepHarvCamo", "IndepHarvKey", "CfpCoreCamo", "CfpCoreKey", "CfpHarvCamo", "CfpHarvKey", "SealCamo", "SealN", "SealKey", "SealHarvCamo", "SealHarvKey", "LongCamo", "LongN", "LongKey", "LongAlt", "HonN", "HonWrong", "HonAccWrong", "Mixone", "MixoneAtt", "Mixfive", "MixfiveAtt", "Mixten", "MixtenAtt"}
SUP.update({"TdCamo", "TdAcc", "TdKey", "TdDep"})
cur = [(k, v) for k, v in M.items() if k != "LatentLog" and k not in SUP]
sup = [("Sup" + k, v) for k, v in M.items() if k in SUP]
NT.write_text("\n".join(f"\\newcommand{{\\R{k}}}{{{v}}}" for k, v in cur + sup) + "\n\\input{numbers_dpo}\n", encoding="utf-8")
(V2 / "reproduce_all_log.md").write_text("\n".join(LOG), encoding="utf-8")
print("\n".join(LOG[:200]))
