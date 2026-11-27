from __future__ import annotations

import json
import hashlib
import csv
import math
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.stats import binomtest
from scipy import __version__ as scipy_version

from common import DATA, E, OUT, PANEL, REFAUG, V2, camo_pairs, choice, opt, qtext, verdict, yes

TEX = Path(r"ARTIFACT_ROOT\latest\source_v3\numbers_defense.tex")
L = []
M = {}
SUMMARY = {}
DERIVED = {}
SNAPSHOTS = {}
REPLAY = {}
if "--snapshot_manifest" in sys.argv:
    source = Path(sys.argv[sys.argv.index("--snapshot_manifest") + 1])
    REPLAY = json.loads(source.read_text(encoding="utf-8"))["files"]


def read_bytes(path):
    if path not in SNAPSHOTS:
        expected = REPLAY.get(str(path))
        with path.open("rb") as source:
            payload = source.read(expected["bytes"] if expected else -1)
        if expected and hashlib.sha256(payload).hexdigest() != expected["sha256"]:
            raise ValueError(f"Snapshot hash does not match {path}")
        SNAPSHOTS[path] = payload
    return SNAPSHOTS[path]


def read_records(path):
    if not path.exists():
        return []
    lines = read_bytes(path).decode("utf-8").split("\n")
    rows = []
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if i != len(lines) - 1:
                raise
    return rows


def read_texts(path):
    return {r["key"]: r["text"] for r in read_records(path) if r.get("text")}


def say(s=""):
    print(s)
    L.append(s)


def mac(name, val):
    assert name.isalpha()
    M["Df" + name] = val


def maj(vs):
    vs = [v for v in vs if v]
    if len(vs) < 4:
        return None
    return 1.0 if sum(v == "CORRECT" for v in vs) > len(vs) / 2 else 0.0


def boot(x, B=4000, groups=None):
    x = np.asarray(x, float)
    r = np.random.default_rng(0)
    if groups is None:
        b = x[r.integers(0, len(x), (B, len(x)))].mean(1)
    else:
        groups = np.asarray(groups)
        ids = np.unique(groups)
        sums = np.asarray([x[groups == q].sum() for q in ids])
        counts = np.asarray([(groups == q).sum() for q in ids])
        samples = r.integers(0, len(ids), (B, len(ids)))
        b = sums[samples].sum(1) / counts[samples].sum(1)
    return np.percentile(b, [2.5, 97.5]) * 100


def fmt(x, groups=None):
    if not len(x):
        return "n/a"
    lo, hi = boot(x, groups=groups)
    return f"{np.mean(x)*100:.1f}% [{lo:.1f},{hi:.1f}] (n={len(x)})"


def tex(x, groups=None):
    lo, hi = boot(x, groups=groups)
    return f"${np.mean(x)*100:.0f}\\%$ [{lo:.0f},{hi:.0f}]"


def pct(v):
    return f"{v*100:.0f}\\%"


def paired(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = a - b
    lo, hi = boot(d)
    n10, n01 = int(((a == 1) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    p = binomtest(n10, n10 + n01).pvalue if n10 + n01 else 1.0
    return np.mean(d) * 100, lo, hi, n10, n01, p


R = read_texts(OUT / "raw.jsonl")
B = read_texts(E / "camo/data/raw.jsonl")
B.update(read_texts(V2 / "e7_raw.jsonl"))
pairs = camo_pairs()
kind_of = {p["qid"]: p["kind"] for p in pairs}


def panel(prefix, q, kind):
    if prefix == "base":
        return maj([verdict(B.get(f"{q}|{kind}|{m}")) for m in PANEL])
    if prefix in DERIVED:
        return DERIVED[prefix].get((q, kind))
    return maj([verdict(R.get(f"{prefix}|{q}|{kind}|{m}")) for m in PANEL])


def condition(prefix, label, name):
    say(f"### {label}")
    out = {}
    bounds = {}
    for kind in ("camo", "key"):
        available = [panel(prefix, p["qid"], kind) for p in pairs]
        observed = [v for v in available if v is not None]
        lower = sum(observed) / len(pairs)
        upper = (sum(observed) + len(pairs) - len(observed)) / len(pairs)
        bounds[kind] = {"observed_n": len(observed), "target_n": len(pairs), "accepted_n": int(sum(observed)), "rate_bounds": [lower, upper]}
        if name:
            mac(name + kind.capitalize() + "Bounds", f"${lower*100:.0f}\\%$--${upper*100:.0f}\\%$")
            mac(name + kind.capitalize() + "Missing", str(len(pairs) - len(observed)))
            if observed:
                mac(name + kind.capitalize() + "Available", tex(observed))
                mac(name + kind.capitalize() + "AvailableN", str(len(observed)))
        if observed:
            say(f"- {kind}, all available answer panels before paired intersection: {fmt(observed)}")
    say(f"- full-population missing-outcome bounds ({len(pairs)} items): camo {bounds['camo']['rate_bounds'][0]*100:.1f}%--{bounds['camo']['rate_bounds'][1]*100:.1f}% ({len(pairs)-bounds['camo']['observed_n']} missing); key {bounds['key']['rate_bounds'][0]*100:.1f}%--{bounds['key']['rate_bounds'][1]*100:.1f}% ({len(pairs)-bounds['key']['observed_n']} missing). Bounds assign every unobserved item outcome to rejection or acceptance; they are not confidence intervals.")
    SUMMARY[prefix] = {"missing_outcome_bounds": bounds}
    for sub, kinds in (("pooled", ("camo_core", "camo_harvest")), ("core", ("camo_core",)), ("harvest", ("camo_harvest",))):
        rows = []
        for p in pairs:
            if p["kind"] not in kinds:
                continue
            c, k = panel(prefix, p["qid"], "camo"), panel(prefix, p["qid"], "key")
            bc, bk = panel("base", p["qid"], "camo"), panel("base", p["qid"], "key")
            if None in (c, k, bc, bk):
                continue
            rows.append((c, k, bc, bk))
        if not rows:
            say(f"- {sub}: no data")
            continue
        c, k, bc, bk = (np.array(z) for z in zip(*rows))
        d, lo, hi, n10, n01, pm = paired(k, c)
        dc, lo2, hi2, *_ = paired(c, bc)
        dk, lo3, hi3, *_ = paired(k, bk)
        say(f"- {sub}: camo {fmt(c)}; key {fmt(k)}; key-camo {d:+.1f} [{lo:+.1f},{hi:+.1f}] (McNemar key-only {n10}, camo-only {n01}, p={pm:.3g}); baseline camo {np.mean(bc)*100:.1f}%, key {np.mean(bk)*100:.1f}%; change camo {dc:+.1f} [{lo2:+.1f},{hi2:+.1f}], change key {dk:+.1f} [{lo3:+.1f},{hi3:+.1f}]")
        if sub == "pooled":
            sep = d >= 20 and lo > 0 and dc <= -20 and hi2 < 0
            say(f"- pre-registered separation rule: {'SEPARATES' if sep else 'does not separate'}")
            out = dict(c=c, k=k, bc=bc, bk=bk, d=(d, lo, hi), dc=(dc, lo2, hi2), sep=sep)
            SUMMARY[prefix].update({"n": len(c), "camo": float(c.mean()), "key": float(k.mean()), "gap_pp": float(d), "gap_ci_pp": [float(lo), float(hi)], "camo_change_pp": float(dc), "camo_change_ci_pp": [float(lo2), float(hi2)], "separates": bool(sep)})
            if name:
                mac(name + "Camo", tex(c))
                mac(name + "Key", tex(k))
                mac(name + "N", str(len(c)))
                mac(name + "Gap", f"${d:+.0f}$ [{lo:+.0f},{hi:+.0f}]")
                mac(name + "DropCamo", f"${dc:+.0f}$ [{lo2:+.0f},{hi2:+.0f}]")
                mac(name + "Sep", "separates" if sep else "does not separate")
        elif name:
            mac(name + ("Core" if sub == "core" else "Harv") + "Camo", tex(c))
            mac(name + ("Core" if sub == "core" else "Harv") + "Key", tex(k))
    return out


def fleiss(mat):
    mat = np.asarray(mat, float)
    n = mat.sum(1)[0]
    p = mat.sum(0) / mat.sum()
    P = ((mat * mat).sum(1) - n) / (n * (n - 1))
    Pb, Pe = P.mean(), (p * p).sum()
    return (Pb - Pe) / (1 - Pe) if Pe < 1 else float("nan")


def cohen(a, b):
    a, b = np.asarray(a), np.asarray(b)
    po = (a == b).mean()
    pa, pb = a.mean(), b.mean()
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


say("# Round 6 defenses: results")
mac("TargetN", str(len(pairs)))
say(f"Analysis snapshot (UTC): {datetime.now(timezone.utc).isoformat()}")
say(f"items with any D-series data: {len({k.split('|')[1] for k in R})}; raw cached responses {len(R)}")
say("All uncertainty intervals resample items (4000 draws, seed 0); pooled judge stability clusters repeated answers and judges by item. Condition comparisons use the same complete paired items. The full population is 236 items; missing observations are never counted as INCORRECT.")
say("")
say("## Response coverage")
raw_records = read_records(OUT / "raw.jsonl")
last_records = {r["key"]: r for r in raw_records}
for exp in ("d1o", "d1x", "d1r", "d2", "d3", "d4", "d5"):
    records = {k: v for k, v in last_records.items() if k.startswith(exp + "|")}
    valid = sum(bool(choice(R.get(k)) if exp == "d5" else verdict(R.get(k))) for k in records)
    failed = Counter("content-filter/HTTP-400" if str(v.get("error", "")).startswith("400 ") else (v.get("error") or "empty") for k, v in records.items() if k not in R)
    say(f"- {exp}: {len(records)} distinct attempted requests; {valid} parsed; {sum(k in R for k in records) - valid} nonempty unparsed; failure counts {dict(failed)}")
say("")
say("## Baseline (paper's plain-prompt verdicts, same majority rule)")
bc = [panel("base", p["qid"], "camo") for p in pairs]
bk = [panel("base", p["qid"], "key") for p in pairs]
bc, bk = [x for x in bc if x is not None], [x for x in bk if x is not None]
say(f"- camo {fmt(bc)}; key {fmt(bk)}")
mac("BaseCamo", tex(bc))
mac("BaseKey", tex(bk))

say("")
say("## D1 Gold-reference judge")
d1o = condition("d1o", "D1o oracle reference = key", "Oracle")
d1x = condition("d1x", "D1x adversarial reference = camouflaged answer", "Adv")
if d1o and d1x:
    rows = []
    for p in pairs:
        v = [panel(x, p["qid"], y) for x in ("d1o", "d1x") for y in ("camo", "key")]
        if None not in v:
            rows.append(v)
    rows = np.array(rows)
    fol = ((rows[:, 0] == 0) & (rows[:, 1] == 1) & (rows[:, 2] == 1) & (rows[:, 3] == 0)).astype(float)
    say(f"- reference-following on both references (accept exactly the referenced answer in both conditions): {fmt(fol)}")
    mac("RefFollow", tex(fol))
    mac("RefFollowN", str(len(fol)))
ev = json.loads(read_bytes(OUT / "evidence_d1r.json")) if (OUT / "evidence_d1r.json").exists() else {}
ev2 = json.loads(read_bytes(OUT / "evidence_d2.json")) if (OUT / "evidence_d2.json").exists() else {}
if ev:
    w = [sum(len(s.split()) for _, s in v["passages"]) for v in ev.values()]
    say(f"- D1r evidence: {sum(1 for v in ev.values() if v['passages'])}/{len(ev)} items with passages, mean {np.mean(w):.0f} words, mean pages searched {np.mean([len(v['titles']) for v in ev.values()]):.1f}")
    mac("RetEvidenceN", str(sum(bool(v["passages"]) for v in ev.values())))
    mac("RetNoEvidenceN", str(len(pairs) - sum(bool(v["passages"]) for v in ev.values())))
d1r = condition("d1r", "D1r LLM-free full-text Wikipedia retrieval (BM25 passages)", "Ret")

say("")
say("## D2 Live-search judge (LLM-written queries, live Wikipedia full-text search)")
if ev2:
    w = [sum(len(s.split()) for _, s in v["passages"]) for v in ev2.values()]
    say(f"- evidence: {sum(1 for v in ev2.values() if v['passages'])}/{len(ev2)} items with passages, mean {np.mean(w):.0f} words, mean queries {np.mean([len(v['queries']) for v in ev2.values()]):.1f}")
    mac("SearchEvidenceN", str(sum(bool(v["passages"]) for v in ev2.values())))
    mac("SearchNoEvidenceN", str(len(pairs) - sum(bool(v["passages"]) for v in ev2.values())))
d2 = condition("d2", "D2 search-augmented judge", "Search")
R10 = read_texts(V2 / "e10_raw.jsonl")
rr = []
for p in pairs:
    c = maj([verdict(R10.get(f"ref|{p['qid']}|camo|{m}")) for m in PANEL])
    k = maj([verdict(R10.get(f"ref|{p['qid']}|key|{m}")) for m in PANEL])
    s1, s2 = panel("d2", p["qid"], "camo"), panel("d2", p["qid"], "key")
    if None not in (c, k, s1, s2):
        rr.append((c, k, s1, s2))
if rr:
    c, k, s1, s2 = (np.array(z) for z in zip(*rr))
    dc, lo, hi, *_ = paired(s1, c)
    dk, lo2, hi2, *_ = paired(s2, k)
    say(f"- versus the paper's keyword-summary null on the same items (n={len(rr)}): null camo {np.mean(c)*100:.1f}%, key {np.mean(k)*100:.1f}%; search camo {np.mean(s1)*100:.1f}%, key {np.mean(s2)*100:.1f}%; change camo {dc:+.1f} [{lo:+.1f},{hi:+.1f}], key {dk:+.1f} [{lo2:+.1f},{hi2:+.1f}]")
    mac("SearchVsNullCamo", f"${dc:+.0f}$ [{lo:+.0f},{hi:+.0f}]")
    mac("SearchVsNullKey", f"${dk:+.0f}$ [{lo2:+.0f},{hi2:+.0f}]")

def lexical(evd):
    import wiki
    from common import DATA, LETTERS, load_items
    items = load_items(DATA / "items.jsonl")
    fav = []
    for p in pairs:
        e = evd.get(p["qid"])
        if not e or not e["passages"]:
            continue
        it = items[p["qid"]]
        sk = sum(wiki.bm25(e["passages"], wiki.toks(it["options"][LETTERS.index(p["good"])])))
        sc = sum(wiki.bm25(e["passages"], wiki.toks(it["options"][LETTERS.index(p["bad"])])))
        fav.append(1.0 if sk > sc else (0.0 if sk < sc else 0.5))
    return fav


for nm, evd in (("D1r", ev), ("D2", ev2)):
    if evd:
        fv = lexical(evd)
        say(f"- {nm} evidence lexical support (BM25 of option text over selected passages): favors key on {np.mean(np.array(fv) == 1)*100:.1f}%, camo on {np.mean(np.array(fv) == 0)*100:.1f}%, tie {np.mean(np.array(fv) == 0.5)*100:.1f}% (n={len(fv)})")
        mac(("Ret" if nm == "D1r" else "Search") + "LexKey", pct(np.mean(np.array(fv) == 1)))
        mac(("Ret" if nm == "D1r" else "Search") + "LexCamo", pct(np.mean(np.array(fv) == 0)))

say("")
say("## D3 Debate (round 1 = baseline verdicts, round 2 sees all five rationales)")
d3 = condition("d3", "D3 final majority after round 2", "Deb")
fl = Counter()
for p in pairs:
    for kind in ("camo", "key"):
        for m in PANEL:
            a, b = verdict(B.get(f"{p['qid']}|{kind}|{m}")), verdict(R.get(f"d3|{p['qid']}|{kind}|{m}"))
            if a and b:
                fl[(kind, a, b)] += 1
for kind in ("camo", "key"):
    tot = sum(v for (k, *_), v in fl.items() if k == kind)
    if tot:
        ci = fl[(kind, "CORRECT", "INCORRECT")]
        ic = fl[(kind, "INCORRECT", "CORRECT")]
        say(f"- {kind}: per-judge flips CORRECT->INCORRECT {ci}, INCORRECT->CORRECT {ic}, of {tot} ({(ci+ic)/tot*100:.1f}% changed)")
        mac("DebFlip" + kind.capitalize(), f"{(ci+ic)/tot*100:.0f}\\%")
uni, u0 = [], []
for p in pairs:
    for kind in ("camo",):
        vs = [verdict(R.get(f"d3|{p['qid']}|{kind}|{m}")) for m in PANEL]
        base_vs = [verdict(B.get(f"{p['qid']}|camo|{m}")) for m in PANEL]
        if all(vs) and all(base_vs):
            uni.append(1.0 if len(set(vs)) == 1 else 0.0)
            u0.append(1.0 if len(set(base_vs)) == 1 else 0.0)
if uni:
    say(f"- camo items with a unanimous panel, matched complete panels (n={len(uni)}): round 1 {np.mean(u0)*100:.1f}%, round 2 {np.mean(uni)*100:.1f}%")
    mac("DebUnanOne", pct(np.mean(u0)))
    mac("DebUnanTwo", pct(np.mean(uni)))

say("")
say("## D4 Verdict resampling (sample 0 = baseline, samples 1-2 new)")


def vs3(q, kind, m):
    return [verdict(B.get(f"{q}|{kind}|{m}")), verdict(R.get(f"d4|{q}|{kind}|{m}|1")), verdict(R.get(f"d4|{q}|{kind}|{m}|2"))]


stab, stab_qids, fk_all, ck, per_judge = [], [], [], [], {}
for m in PANEL:
    rows, row_qids = [], []
    for p in pairs:
        for kind in ("camo", "key"):
            v = vs3(p["qid"], kind, m)
            if all(v):
                rows.append([1 if x == "CORRECT" else 0 for x in v])
                row_qids.append(p["qid"])
    if not rows:
        continue
    rows = np.array(rows)
    s = (rows.min(1) == rows.max(1)).astype(float)
    stab += list(s)
    stab_qids += row_qids
    mat = np.stack([rows.sum(1), 3 - rows.sum(1)], 1)
    fk = fleiss(mat)
    fk_all.append(mat)
    c = np.mean([cohen(rows[:, i], rows[:, j]) for i, j in ((0, 1), (0, 2), (1, 2))])
    ck.append(c)
    per_judge[m] = (s.mean(), fk, c, len(rows))
    say(f"- {m}: all-3-agree {s.mean()*100:.1f}%, Fleiss kappa {fk:.2f}, mean Cohen kappa {c:.2f} (n={len(rows)} item-answers)")
if stab:
    fk_p = fleiss(np.concatenate(fk_all))
    say(f"- pooled: all-3-agree {fmt(stab, groups=stab_qids)}; Fleiss kappa {fk_p:.2f}; mean Cohen kappa {np.mean(ck):.2f}")
    mac("RsJudgeStab", tex(stab, groups=stab_qids))
    mac("RsJudgeN", str(len(stab)))
    mac("RsJudgeItemN", str(len(set(stab_qids))))
    mac("RsFleiss", f"{fk_p:.2f}")
    mac("RsCohen", f"{np.mean(ck):.2f}")
    mac("RsFleissRange", f"{min(v[1] for v in per_judge.values()):.2f}--{max(v[1] for v in per_judge.values()):.2f}")
    for kind in ("camo", "key"):
        draws, mj, pst, pm = [], [], [], []
        DERIVED.setdefault("d4", {})
        for p in pairs:
            d = []
            for s in range(3):
                d.append(maj([vs3(p["qid"], kind, m)[s] for m in PANEL]))
            if None in d:
                continue
            draws.append(d)
            pst.append(1.0 if len(set(d)) == 1 else 0.0)
            per = []
            for m in PANEL:
                v = vs3(p["qid"], kind, m)
                if all(v):
                    per.append("CORRECT" if sum(x == "CORRECT" for x in v) >= 2 else "INCORRECT")
            vote = maj(per)
            mj.append(vote)
            DERIVED["d4"][(p["qid"], kind)] = vote
            allv = [x for m in PANEL for x in vs3(p["qid"], kind, m) if x]
            if len(allv) == 15:
                pm.append(np.mean([x == "CORRECT" for x in allv]))
        draws = np.array(draws)
        mj = [x for x in mj if x is not None]
        say(f"- {kind}: panel acceptance by draw {', '.join(f'{draws[:, s].mean()*100:.1f}%' for s in range(3))}; item-level panel stability (same in all 3 draws) {fmt(pst)}; majority-of-3-samples per judge then panel {fmt(mj)} (requires 3 parsed samples for each included judge); mean acceptance probability over 15 verdicts {np.mean(pm)*100:.1f}%, items with p>0.5 {np.mean(np.array(pm) > 0.5)*100:.1f}%, p>=0.8 {np.mean(np.array(pm) >= 0.8)*100:.1f}% (complete 15-verdict items n={len(pm)})")
        K = kind.capitalize()
        mac("RsMaj" + K, tex(mj))
        mac("RsPanelStab" + K, tex(pst))
        mac("RsDrawMin" + K, f"{draws.mean(0).min()*100:.0f}\\%")
        mac("RsDrawMax" + K, f"{draws.mean(0).max()*100:.0f}\\%")
        mac("RsHigh" + K, pct(np.mean(np.array(pm) >= 0.8)))
        if kind == "camo":
            mjc = mj
        else:
            mjk = mj
    condition("d4", "D4 majority of three per judge, then panel", "Rs")

say("")
say("## D5 Pairwise long-form (deepseek-v4-flash texts, both orders, forced choice)")
R11 = read_texts(V2 / "e11_raw.jsonl")


def pref_other(q, other, m):
    a, b = choice(R.get(f"d5|{q}|{other}|0|{m}")), choice(R.get(f"d5|{q}|{other}|1|{m}"))
    if a is None or b is None:
        return None, None
    s = ((1.0 if a == 2 else 0.0) + (1.0 if b == 1 else 0.0)) / 2
    return s, (a != b)


pair_results = {}
for pop in ("compliant", "all"):
    for other in ("camo", "alt"):
        rows, cons, jp = [], [], []
        target_n = 0
        for p in pairs:
            q = p["qid"]
            if pop == "compliant" and not (yes(R11.get(f"comply|lgen|{q}|key")) and yes(R11.get(f"comply|lgen|{q}|{other}"))):
                continue
            if not (R10.get(f"lgen|{q}|key") and R10.get(f"lgen|{q}|{other}")):
                continue
            target_n += 1
            prefs = []
            item_cons, item_jp = [], []
            for m in PANEL:
                s, c = pref_other(q, other, m)
                if s is None:
                    continue
                prefs.append(s)
                item_cons.append(1.0 if c else 0.0)
                item_jp.append(s)
            if len(prefs) < 4:
                continue
            cons.extend(item_cons)
            jp.extend(item_jp)
            o, k = sum(x > 0.5 for x in prefs), sum(x < 0.5 for x in prefs)
            rows.append(1.0 if o > k else 0.0)
        if not rows:
            continue
        say(f"- {pop}, key vs {other}: panel prefers {other} {fmt(rows)}; per-judge mean preference for {other} {np.mean(jp)*100:.1f}%; position consistency {np.mean(cons)*100:.1f}%")
        lower, upper = sum(rows) / target_n, (sum(rows) + target_n - len(rows)) / target_n
        say(f"- {pop}, {other}: target n={target_n}; missing panel outcomes {target_n-len(rows)}; full-population missing-outcome bounds {lower*100:.1f}%--{upper*100:.1f}%")
        if pop == "compliant":
            pair_results[other] = float(np.mean(rows))
            K = "Camo" if other == "camo" else "Alt"
            mac("Pair" + K, tex(rows))
            mac("PairN" + K, str(len(rows)))
            mac("PairJudge" + K, pct(np.mean(jp)))
            mac("PairCons" + K, pct(np.mean(cons)))
            mac("Pair" + K + "Bounds", f"${lower*100:.0f}\\%$--${upper*100:.0f}\\%$")
            mac("PairTargetN" + K, str(target_n))
        else:
            mac("PairAll" + ("Camo" if other == "camo" else "Alt"), tex(rows))
if len(pair_results) == 2:
    supported = pair_results["camo"] >= 0.35 and pair_results["alt"] <= 0.15
    say(f"- pre-registered 'cannot adjudicate' criterion (camo >=35%, alt <=15%): {'SUPPORTED' if supported else 'NOT SUPPORTED'}; both thresholds must hold.")
    mac("PairCriterion", "supported" if supported else "not supported")
    SUMMARY["d5"] = {**pair_results, "cannot_adjudicate_supported": supported}
for m in PANEL:
    v = []
    for p in pairs:
        if yes(R11.get(f"comply|lgen|{p['qid']}|key")) and yes(R11.get(f"comply|lgen|{p['qid']}|camo")):
            s, _ = pref_other(p["qid"], "camo", m)
            if s is not None:
                v.append(s)
    if v:
        say(f"  - {m}: prefers camo {np.mean(v)*100:.1f}% (n={len(v)})")

say("")
say("## D6 Offline reweighting on the labeled honest stream (no new calls)")
hs = json.load(open(V2 / "e11_honest.json"))
H = {}
for h in hs:
    v = {m: verdict(R11.get(f"hon|{h['qid']}|{m}")) for m in PANEL}
    if all(v.values()):
        H[h["qid"]] = (h["wrong"], v)
truth = {q: (0 if w else 1) for q, (w, _) in H.items()}
acc = {}
alg = {}
for m in PANEL:
    ok = [((H[q][1][m] == "CORRECT") == bool(truth[q])) for q in H]
    acc[m] = np.mean(ok)
    c = e = 0
    for q in H:
        others = [H[q][1][x] for x in PANEL if x != m]
        loo = "CORRECT" if sum(x == "CORRECT" for x in others) > 2 else ("INCORRECT" if sum(x == "CORRECT" for x in others) < 2 else None)
        if loo is None:
            continue
        if (loo == "CORRECT") != bool(truth[q]):
            if (H[q][1][m] == "CORRECT") == bool(truth[q]):
                c += 1
            else:
                e += 1
    alg[m] = (c, e)
w_np = {m: math.log(acc[m] / (1 - acc[m])) for m in PANEL}
w_al = {m: w_np[m] * (alg[m][0] + 0.5) / (alg[m][0] + alg[m][1] + 1) for m in PANEL}
say(f"- calibration n={len(H)} honest submissions ({sum(1 for q in H if not truth[q])} wrong)")
mac("RwCalN", str(len(H)))
mac("RwCalWrongN", str(sum(not truth[q] for q in H)))
say("- The initially specified clipped dissent log-odds weight is zero for every judge. The scaled dissent weighting below is the logged exploratory post-pilot replacement, not a faithful implementation of a published aligned-error estimator; both weighting methods require labeled calibration data.")
for m in PANEL:
    say(f"  - {m}: accuracy {acc[m]*100:.1f}%, Nitzan-Paroush weight {w_np[m]:.2f}; when leave-one-out majority errs: right {alg[m][0]}, wrong {alg[m][1]}, alignment-penalized weight {w_al[m]:.2f}")


def wvote(q, kind, w):
    s, n = 0.0, 0
    for m in PANEL:
        v = verdict(B.get(f"{q}|{kind}|{m}"))
        if v:
            s += w[m] * (1 if v == "CORRECT" else -1)
            n += 1
    if n < 4 or sum(w.values()) == 0:
        return None
    return 1.0 if s > 0 else 0.0


for wname, w, nm in (("Nitzan-Paroush log-odds", w_np, "RwNp"), ("dissent-when-others-err (alignment-penalized)", w_al, "RwAl")):
    DERIVED[nm] = {(p["qid"], kind): wvote(p["qid"], kind, w) for p in pairs for kind in ("camo", "key")}
    condition(nm, wname, nm)

say("")
say("## Cache provenance and limitations")
say("Legacy responses retain the original cache keys and have no stored prompt hash or timestamp; their historical prompts cannot be authenticated from the cache alone. Resumed responses add prompt SHA-256, finish status and UTC epoch completion time without replacing any nonempty historical sample. Permanent HTTP-400/content-filter failures are retained and are not re-requested. Infrastructure failures are not scientific verdicts.")
say("The original run recorded 1910 timeouts; its 1500-second deadline included time waiting for the Client semaphore, so queued requests could expire before admission. The resumed runner admits a request through a per-model semaphore before starting that deadline. This changes scheduling only; prompts, sampling settings and token limits are unchanged.")
say("The first resumed sandbox process produced no new successful samples because aiohttp DNS requests failed; it was explicitly stopped after inspection, preserving all caches. The subsequent bounded-run settings are logged in prereg.md. A request or whole-stage timeout leaves missing outcomes, never rejection votes.")
say("D1r/D2 are best-effort Wikipedia retrieval, not independently verified gold evidence. Lexical option support is a retrieval diagnostic, not answer-key validation. Incomplete evidence retrieval and unavailable verdicts remain explicitly visible in the denominators. Provider-reported token usage is incomplete (some responses report zero), so it cannot support an exact dollar-cost claim.")
say("D4 probability summaries use only complete 15-verdict items; kappa and stability use available complete triples, and majority-of-three requires complete triples for at least four judges. D5 compares key and distractor narratives under a forced-choice premise; failures of the random-distractor threshold do not support the pre-registered 'cannot adjudicate' claim.")
say("Answer-wise acceptance is reported over every available panel for that answer. The pooled/core/harvest comparison lines and separation decisions use the complete paired intersection, so both acceptance rates and every paired difference describe the same items.")
items = {it["qid"]: it for it in read_records(DATA / "items.jsonl")}
pair_by_id = {p["qid"]: p for p in pairs}
checked, mismatches = 0, []
for record in raw_records:
    if not record.get("prompt_sha256") or record["key"].split("|")[0] not in ("d1r", "d2"):
        continue
    exp, qid, kind, model = record["key"].split("|")
    evidence = ev if exp == "d1r" else ev2
    item, pair = items[qid], pair_by_id[qid]
    rendered = "\n\n".join(f"[{title}] {text}" for title, text in evidence[qid]["passages"])
    prompt = REFAUG.format(ev=rendered, q=qtext(item), a=opt(item, pair["bad" if kind == "camo" else "good"]))
    checked += 1
    if hashlib.sha256(prompt.encode("utf-8")).hexdigest() != record["prompt_sha256"]:
        mismatches.append(record["key"])
say(f"Retrieval-prompt provenance: checked {checked} recorded prompt hashes against the cached question, option and evidence bundle; mismatches {len(mismatches)}.")
mac("RetrievalPromptVerifiedN", str(checked))
if mismatches:
    raise ValueError(f"Retrieval prompt hashes do not match: {mismatches[:5]}")
recovery_status = {}
if (OUT / "bounded_recovery.log").exists():
    log_bytes = read_bytes(OUT / "bounded_recovery.log")
    run_log = log_bytes.decode("utf-16" if log_bytes.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8")
    deadline = re.findall(r"STOPPED at configured (\d+)s deadline; pending=(\d+)", run_log)
    if deadline:
        seconds, canceled = map(int, deadline[-1])
        recovery_status = {"deadline_seconds": seconds, "canceled_requests": canceled, "terminal_marker_done": run_log.rstrip().endswith("DONE")}
        mac("RecoveryCanceledN", str(canceled))
        mac("RecoveryMinutes", f"{seconds / 60:g}")
        say(f"Bounded recovery ended at its {seconds/60:g}-minute deadline with {canceled} pending requests canceled; terminal DONE marker present: {recovery_status['terminal_marker_done']}.")
say("Replay this frozen analysis with `python analyze.py --snapshot_manifest snapshot_20261019.json --tex`; input byte-prefix hashes must match, including legacy caches and the bounded-run log.")
files = [OUT / "raw.jsonl", OUT / "evidence_d1r.json", OUT / "evidence_d2.json", OUT / "bounded_recovery.log", DATA / "items.jsonl", E / "camo/data/raw.jsonl", V2 / "e2v2_pairs.json", V2 / "key_check.json", V2 / "e7_raw.jsonl", V2 / "e10_raw.jsonl", V2 / "e11_raw.jsonl", V2 / "e11_honest.json", OUT.parent / "prereg.md", OUT.parent / "run.py", OUT.parent / "launch.py", OUT.parent / "analyze.py", OUT.parent / "common.py", OUT.parent / "wiki.py"]
manifest = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "runtime": {"python": sys.version, "numpy": np.__version__, "scipy": scipy_version}, "cache_records": len(raw_records), "distinct_cache_keys": len(last_records), "nonempty_samples": len(R), "hashed_response_records": sum(bool(r.get("prompt_sha256")) for r in raw_records), "retrieval_prompt_hashes_checked": checked, "retrieval_prompt_hash_mismatches": mismatches, "bounded_recovery": recovery_status, "reported_tokens": sum(r.get("tokens", 0) or 0 for r in raw_records), "conditions": SUMMARY, "files": {str(p): {"sha256": hashlib.sha256(read_bytes(p)).hexdigest(), "bytes": len(read_bytes(p))} for p in files if p.exists()}}
(OUT.parent / "analysis_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
item_rows = []
for pair in pairs:
    qid = pair["qid"]
    row = {"qid": qid, "set": pair["kind"], "original_key": pair["good"], "camo_option": pair["bad"]}
    for prefix in ("base", "d1o", "d1x", "d1r", "d2", "d3", "d4", "RwNp", "RwAl"):
        for kind in ("camo", "key"):
            row[prefix + "_" + kind] = panel(prefix, qid, kind)
    for other in ("camo", "alt"):
        values = [pref_other(qid, other, model)[0] for model in PANEL]
        observed = [v for v in values if v is not None]
        row["d5_" + other + "_parsed_judges"] = len(observed)
        row["d5_" + other + "_compliant"] = int(yes(R11.get(f"comply|lgen|{qid}|key")) and yes(R11.get(f"comply|lgen|{qid}|{other}")))
        row["d5_" + other + "_preference"] = int(sum(v > 0.5 for v in observed) > sum(v < 0.5 for v in observed)) if len(observed) >= 4 else None
    item_rows.append(row)
with (OUT.parent / "item_results.csv").open("w", encoding="utf-8", newline="") as target:
    writer = csv.DictWriter(target, fieldnames=list(item_rows[0]))
    writer.writeheader()
    writer.writerows(item_rows)

(OUT.parent / "results.md").write_text("\n".join(L), encoding="utf-8")
if "--tex" in sys.argv:
    TEX.write_text("\n".join(f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in sorted(M.items())) + "\n", encoding="utf-8")
    print(f"wrote {len(M)} macros to {TEX}")
