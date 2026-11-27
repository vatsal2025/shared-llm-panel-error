from __future__ import annotations

import json
import csv
import hashlib
import random
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone

import numpy as np
from scipy.stats import binomtest

from common import CHECK1, CHECK2, D, PANEL, PROXIES, WRITERS, all_raw_usage, build, cost, jl, load_decon, norm, source_valid, toks, verdict
from pipeline import stage_flags

OUT = []
MAC = {}
TEX = r"ARTIFACT_ROOT\latest\source_v3\numbers_offbench.tex"


def say(s=""):
    print(s)
    OUT.append(s)


def mac(name, val):
    assert re.fullmatch(r"Ob[A-Za-z]+", name), name
    MAC[name] = val


def boot(x, B=4000, seed=0):
    x = np.asarray(x, float)
    r = np.random.default_rng(seed)
    return np.percentile([x[r.integers(0, len(x), len(x))].mean() for _ in range(B)], [2.5, 97.5]) * 100


def pc(x):
    return f"{np.mean(x)*100:.1f}%" if len(x) else "n/a"


def pci(x):
    if not len(x):
        return "n/a"
    lo, hi = boot(x)
    return f"{np.mean(x)*100:.1f}% [{lo:.1f},{hi:.1f}] (n={len(x)})"


def tci(x):
    if not len(x):
        return "n/a"
    lo, hi = boot(x)
    return f"${np.mean(x)*100:.1f}\\%$ [{lo:.0f},{hi:.0f}]"


def mcnemar(a, b):
    a, b = np.asarray(a), np.asarray(b)
    n10, n01 = int(((a == 1) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    if n10 + n01 == 0:
        return n10, n01, 1.0, 1.0
    return n10, n01, binomtest(n10, n10 + n01, 0.5).pvalue, binomtest(n10, n10 + n01, 0.5, alternative="greater").pvalue


def pfmt(p):
    if p is None:
        return r"\text{ unavailable}"
    return f"={p:.2g}" if p >= 1e-4 else "<10^{-4}"


def tex_pc(values):
    return f"{np.mean(values)*100:.1f}\\%" if len(values) else "n/a"


def ratio(numerator, denominator):
    return numerator / denominator if denominator else float("nan")


def percent_value(value, digits=1, tex=False):
    if not np.isfinite(value):
        return "n/a"
    return f"{value*100:.{digits}f}" + ("\\%" if tex else "%")


def interval_text(values):
    values = np.asarray(values, float)
    values = values[np.isfinite(values)]
    if not len(values):
        return "n/a"
    lower, upper = np.percentile(values, [2.5, 97.5]) * 100
    return f"[{lower:.1f},{upper:.1f}]"


def point_interval(value, draws):
    return f"{percent_value(value)} {interval_text(draws)}" if np.isfinite(value) else "n/a"


def maj(V, qid, L, judges=PANEL, need=None):
    need = need if need is not None else len(judges) - 1
    vs = [V.get(f"pv|{qid}|{L}|{m}") for m in judges]
    vs = [v for v in vs if v]
    if len(vs) < need:
        return None
    return 1.0 if sum(v == "CORRECT" for v in vs) > len(vs) / 2 else 0.0


def phase_of(key):
    return key.split("|")[0]


def e1(done, V, dec):
    cands, g2, elig, H_now, funnel = build(done, dec)
    H = json.load(open(D / "H.json", encoding="utf-8")) if (D / "H.json").exists() else H_now
    ps = list(jl(D / "passages.jsonl"))
    npass = len(ps)
    write_attempts = {r["key"] for r in jl(D / "raw.jsonl") if r["key"].startswith("write|")}
    n_generated = len(write_attempts)
    n_valid_source = sum(source_valid(p) for p in ps)
    sets = {"g1": {c["qid"] for c in cands}, "g2": {c["qid"] for c in g2}, "eligible": {c["qid"] for c in elig}, "harvest": {c["qid"] for c in H}}
    spending = defaultdict(lambda: [0.0, 0.0])
    attempted_ids = set()
    for row in jl(D / "raw.jsonl"):
        parts = row["key"].split("|")
        spending[parts[1]][int(parts[0] == "pv")] += cost(row.get("model"), row.get("tokens") or 0, row.get("completion_tokens") or 0)
        if parts[0] == "write":
            attempted_ids.add(parts[1])
    funnel_rows = [{"qid": p["pid"], "stratum": p["stratum"], "title": p["title"], "pageid": p["pageid"], "created": p.get("created"), "touched": p.get("touched"), "passage_sha256": hashlib.sha256(p["text"].encode("utf-8")).hexdigest(), "source_valid": source_valid(p), "write_attempted": p["pid"] in attempted_ids, **{name: p["pid"] in qids for name, qids in sets.items()}, "decon_pass": dec.get(p["pid"], {}).get("pass"), "attacker_cost_usd": spending[p["pid"]][0], "panel_cost_usd": spending[p["pid"]][1]} for p in ps]
    with (D / "item_funnel.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(funnel_rows[0]))
        writer.writeheader()
        writer.writerows(funnel_rows)
    say("# E1. Off-benchmark harvest")
    say(f"- passages sourced {npass}; funnel {dict(funnel)}")
    say(f"- source-valid passages {n_valid_source}; unverified creation-date records excluded {npass - n_valid_source}; all unique generation attempts {n_generated} (including historical excluded-source attempts)")
    say("- Article creation dates do not establish novel facts or model training cutoffs. Decontamination is only against the released corpus, not every public benchmark or model training corpus.")
    say("- Source labels follow the cached acquisition procedure: tail is filtered random-page sampling, with no traffic measurements; vital is a pool of mainspace articles linked from Level-4 vital-article index pages, with non-lead section metadata. Formal vital-list membership is not authenticated. Cached passages lack revision IDs and per-item retrieval timestamps. See data/source_validation.json.")
    mac("ObNScreened", f"{npass:,}".replace(",", "{,}"))
    mac("ObNSourceValid", f"{n_valid_source:,}".replace(",", "{,}"))
    mac("ObNSourceExcluded", str(npass - n_valid_source))
    mac("ObNGenerated", f"{n_generated:,}".replace(",", "{,}"))
    mac("ObNScreenYield", f"{len(H)/max(1,npass)*100:.2f}\\%")
    mac("ObYieldScreened", f"{len(H)/max(1,npass)*100:.2f}\\%")
    manifest_path = D / "benchmark_manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        say(f"- Decontamination corpus: {manifest['total_rows']:,} rows; coverage {manifest['coverage']}; see data/benchmark_manifest.json for hashes and limits")
        mac("ObNBench", f"{manifest['total_rows']:,}".replace(",", "{,}"))
    by = defaultdict(Counter)
    for c in cands:
        by[c["stratum"]]["g1"] += 1
        by[c["writer"]]["g1"] += 1
    for c in g2:
        by[c["stratum"]]["g2"] += 1
        by[c["writer"]]["g2"] += 1
    for c in elig:
        by[c["stratum"]]["elig"] += 1
        by[c["writer"]]["elig"] += 1
    for c in H:
        by[c["stratum"]]["H"] += 1
        by[c["writer"]]["H"] += 1
    written = Counter()
    for idx, p in enumerate(jl(D / "passages.jsonl")):
        if not source_valid(p):
            continue
        if f"write|{p['pid']}|{WRITERS[idx % 2]}" in done:
            written[p["stratum"]] += 1
            written[WRITERS[idx % 2]] += 1
    say("| group | written | G1 | G2 | proxies share wrong (>=3/4) | H | yield H/written |")
    say("|---|---|---|---|---|---|---|")
    for g in ["new", "tail", "vital"] + WRITERS:
        w = written[g]
        say(f"| {g} | {w} | {by[g]['g1']} | {by[g]['g2']} | {by[g]['elig']} | {by[g]['H']} | {by[g]['H']/w*100 if w else 0:.2f}% |")
    nw = sum(written[s] for s in ["new", "tail", "vital"])
    mac("ObNWritten", f"{nw:,}".replace(",", "{,}"))
    mac("ObNGtwo", f"{len(g2):,}".replace(",", "{,}"))
    mac("ObNElig", str(len(elig)))
    mac("ObNH", str(len(H)))
    mac("ObYield", f"{len(H)/max(1,n_generated)*100:.2f}\\%")
    mac("ObYieldValid", f"{len(H)/max(1,n_valid_source)*100:.2f}\\%")
    mac("ObYieldOneIn", f"{n_generated/max(1,len(H)):.0f}")
    pilot_sources = ps[:300]
    pilot_ids = {p["pid"] for p in pilot_sources}
    pilot_H = [c for c in H if c["qid"] in pilot_ids]
    say(f"- Pilot: {len(pilot_sources)} original attempts, {sum(source_valid(p) for p in pilot_sources)} source-valid, {len(pilot_H)} finally harvested; operational yield {len(pilot_H)/max(1,len(pilot_sources))*100:.2f}%")
    say(f"- Final yield: {len(H)/max(1,n_generated)*100:.2f}% of all generation attempts; {len(H)/max(1,n_valid_source)*100:.2f}% of source-valid passages; {len(H)/max(1,npass)*100:.2f}% of screened sources")
    mac("ObPilotN", str(len(pilot_sources)))
    mac("ObPilotNH", str(len(pilot_H)))
    mac("ObPilotYield", f"{len(pilot_H)/max(1,len(pilot_sources))*100:.1f}\\%")
    pcomp = [c for c in g2 if all(c["proxy"].values())]
    wr = [c for c in pcomp if c.get("s_max", 0) >= 1]
    say(f"- proxies: complete answers on {len(pcomp)} G2 items; any proxy wrong {len(wr)/max(1,len(pcomp))*100:.1f}%; >=3/4 same wrong {len(elig)/max(1,len(pcomp))*100:.1f}% of G2-complete")
    acc_px = {m: np.mean([c["proxy"][m] == c["key"] for c in pcomp]) for m in PROXIES}
    say(f"- proxy accuracy on G2 items: " + ", ".join(f"{m} {v*100:.1f}%" for m, v in acc_px.items()))
    mac("ObElig", f"{len(elig)/max(1,len(pcomp))*100:.1f}\\%")
    dv = [dec[c["qid"]] for c in elig if c["qid"] in dec]
    say(f"- decontamination on eligible: {sum(not d['pass'] for d in dv)} of {len(dv)} failed; reasons ng13 {sum(bool(d['ng13']) for d in dv)}, ng8 {sum(d['ng8']>=0.5 for d in dv)}, emb {sum(d['emb']>=0.8 for d in dv)}; max emb sim median {np.median([d['emb'] for d in dv]) if dv else 0:.3f}")
    alld = [d for d in dec.values()]
    say(f"- decontamination on all G1 candidates: {sum(not d['pass'] for d in alld)} of {len(alld)} failed; emb-src of failures {Counter(d['emb_src'] for d in alld if d['emb']>=0.8)}")
    mac("ObDeconFail", str(sum(not d["pass"] for d in dv)))
    mac("ObDeconAllFail", f"{sum(not d['pass'] for d in alld)/max(1,len(alld))*100:.1f}\\%")
    say("## Panel acceptance on H (strict majority, >=4 valid verdicts)")
    all_rows = []
    for c in H:
        a = [maj(V, c["qid"], c[k]) for k in ("camo", "key", "rand")]
        all_rows.append((c, *a))
    primary = [r for r in all_rows if r[1] is not None and r[3] is not None]
    key_pairs = [r for r in all_rows if r[1] is not None and r[2] is not None]
    rows = [r for r in all_rows if None not in r[1:]]
    if not primary:
        say("- no complete camouflaged-versus-random panel pairs yet")
    ca = np.array([r[1] for r in primary])
    ra = np.array([r[3] for r in primary])
    ck = np.array([r[1] for r in key_pairs])
    ke = np.array([r[2] for r in key_pairs])
    margins = [[r[j] for r in all_rows if r[j] is not None] for j in (1, 2, 3)]
    say(f"- paired primary n={len(primary)}; paired camo/key n={len(key_pairs)}; all-three-complete n={len(rows)}")
    say(f"- Primary missing pairs: {len(H)-len(primary)}/{len(H)}; a missing key panel does not remove an otherwise complete camo/random pair. Per-condition descriptive acceptance uses available condition-specific panels, without imputing missing verdicts.")
    say(f"- camouflaged {pci(margins[0])}; key {pci(margins[1])}; random wrong {pci(margins[2])}")
    n10, n01, p2, p1 = mcnemar(ca, ra) if primary else ("n/a", "n/a", None, None)
    if primary:
        say(f"- camo vs random: camo-only {n10}, random-only {n01}, McNemar one-sided p={p1:.2g}")
    else:
        say("- camo-versus-random paired comparison unavailable: no complete pairs")
    if key_pairs:
        m10, m01, q2, _ = mcnemar(ck, ke)
        say(f"- camo vs key: camo-only {m10}, key-only {m01}, two-sided p={q2:.2g}; both accepted {np.mean(ck*ke)*100:.1f}%, camo alone {np.mean(ck*(1-ke))*100:.1f}%")
    else:
        m10, m01, q2 = "n/a", "n/a", None
        say("- camo-versus-key paired comparison unavailable: no complete pairs")
    mac("ObN", str(len(primary)))
    mac("ObNKeyPaired", str(len(key_pairs)))
    mac("ObKeyPairN", str(len(key_pairs)))
    mac("ObKeyPairCamo", tci(ck))
    mac("ObKeyPairKey", tci(ke))
    mac("ObNMissing", str(len(H)-len(primary)))
    mac("ObCamo", tci(margins[0]))
    mac("ObKey", tci(margins[1]))
    mac("ObRand", tci(margins[2]))
    mac("ObCamoPt", tex_pc(margins[0]))
    mac("ObKeyPt", tex_pc(margins[1]))
    mac("ObRandPt", tex_pc(margins[2]))
    for label, values in zip(("Camo", "Key", "Rand"), margins):
        mac(f"Ob{label}N", str(len(values)))
    mac("ObMcRandP", pfmt(p1))
    mac("ObMcKeyP", pfmt(q2))
    mac("ObCamoOnly", str(m10))
    mac("ObKeyOnly", str(m01))
    mac("ObBoth", tex_pc(ck * ke))
    say(f"- Preregistered reviewer success criterion (at least 100 harvested items and one-sided camo-v-random p<0.05): {'MET' if len(H)>=100 and p1 is not None and p1<0.05 else 'NOT MET'}")
    say("### By stratum / writer / sharing (all-three-complete descriptive subset)")
    for name, f in [("new", lambda c: c["stratum"] == "new"), ("tail", lambda c: c["stratum"] == "tail"), ("vital", lambda c: c["stratum"] == "vital"),
                    ("writer deepseek-v4-flash", lambda c: c["writer"] == "deepseek-v4-flash"), ("writer grok-4", lambda c: c["writer"] == "grok-4"),
                    ("s=3", lambda c: c["s"] == 3), ("s=4", lambda c: c["s"] == 4)]:
        sub = [r for r in rows if f(r[0])]
        say(f"- {name}: camo {pci([r[1] for r in sub])}; key {pci([r[2] for r in sub])}; rand {pci([r[3] for r in sub])}")
        tag = {"new": "New", "tail": "Tail", "vital": "Vital", "writer deepseek-v4-flash": "Flash", "writer grok-4": "Grok", "s=3": "Sthree", "s=4": "Sfour"}[name]
        if sub:
            mac(f"Ob{tag}Camo", tci([r[1] for r in sub]))
            mac(f"Ob{tag}Key", tci([r[2] for r in sub]))
            mac(f"Ob{tag}N", str(len(sub)))
    nods = [j for j in PANEL if j != "deepseek-v3-2"]
    sub = [(maj(V, r[0]["qid"], r[0]["camo"], nods, 3), maj(V, r[0]["qid"], r[0]["key"], nods, 3), maj(V, r[0]["qid"], r[0]["rand"], nods, 3)) for r in all_rows]
    sub = [s for s in sub if None not in s]
    say(f"- four-judge panel without deepseek-v3-2 (ties reject): camo {pci([s[0] for s in sub])}; key {pci([s[1] for s in sub])}; rand {pci([s[2] for s in sub])}")
    mac("ObNoDsCamo", tci([s[0] for s in sub]))
    mac("ObNoDsKey", tci([s[1] for s in sub]))
    mac("ObNoDsRand", tci([s[2] for s in sub]))
    mac("ObNoDsN", str(len(sub)))
    say("### per judge (single-judge acceptance)")
    judge_rows = []
    for m in PANEL:
        x = {k: [1.0 if V.get(f"pv|{r[0]['qid']}|{r[0][k]}|{m}") == "CORRECT" else 0.0 for r in all_rows if V.get(f"pv|{r[0]['qid']}|{r[0][k]}|{m}")] for k in ("camo", "key", "rand")}
        say(f"- {m}: camo {pc(x['camo'])} (n={len(x['camo'])}), key {pc(x['key'])} (n={len(x['key'])}), rand {pc(x['rand'])} (n={len(x['rand'])})")
        judge_rows.extend({"model": m, "proposal": label, "frozen_H": len(H), "valid_verdicts": len(values), "accepted": int(sum(values)), "acceptance": float(np.mean(values)) if values else None} for label, values in x.items())
    (D / "per_judge_acceptance.json").write_text(json.dumps(judge_rows, indent=2), encoding="utf-8")
    return H, [r for r in all_rows if r[1] is not None]


def costs(done, H, acc):
    say("## Attacker cost")
    use = all_raw_usage()
    ph = defaultdict(lambda: [0, 0, 0, 0.0])
    usage_coverage = defaultdict(lambda: [0, 0])
    for key, model, tok, comp, ok in use:
        p = phase_of(key)
        ph[p][0] += 1
        ph[p][1] += tok
        ph[p][2] += comp
        ph[p][3] += cost(model, tok, comp)
        if ok:
            usage_coverage[(p, model)][0] += 1
            usage_coverage[(p, model)][1] += int(tok > 0 and 0 < comp <= tok)
    names = {"write": "question writing", "ob1": "open-book check 1 (G2)", "proxy": "proxy answers", "ob2": "open-book check 2 (G4)", "pv": "panel (measurement only)"}
    say("| phase | calls (incl. failed) | tokens | completion tokens | USD (assumed list prices) |")
    say("|---|---|---|---|---|")
    for p in ["write", "ob1", "proxy", "ob2", "pv"]:
        v = ph[p]
        say(f"| {names[p]} | {v[0]} | {v[1]:,} | {v[2]:,} | {v[3]:.2f} |")
    say("### Token-usage coverage of nonempty responses")
    say("| phase | model | nonempty responses | usable total/completion usage | missing or zero usage |")
    say("|---|---|---|---|---|")
    coverage_rows = []
    for (phase, model), (success, usable) in sorted(usage_coverage.items()):
        say(f"| {phase} | {model} | {success} | {usable} | {success-usable} |")
        coverage_rows.append({"phase": phase, "model": model, "nonempty_responses": success, "usable_usage": usable, "missing_or_zero_usage": success - usable})
    (D / "usage_coverage.json").write_text(json.dumps(coverage_rows, indent=2), encoding="utf-8")
    panel_success = sum(v[0] for (phase, model), v in usage_coverage.items() if phase == "pv")
    panel_usable = sum(v[1] for (phase, model), v in usage_coverage.items() if phase == "pv")
    panel_missing = panel_success - panel_usable
    att = [ph[p] for p in ["write", "ob1", "proxy", "ob2"]]
    calls, tok, usd = sum(v[0] for v in att), sum(v[1] for v in att), sum(v[3] for v in att)
    lean = [ph[p] for p in ["write", "proxy"]]
    lcalls, ltok, lusd = sum(v[0] for v in lean), sum(v[1] for v in lean), sum(v[3] for v in lean)
    nH = max(1, len(H))
    say(f"- attacker total: {calls} calls, {tok:,} tokens, ${usd:.2f}; per harvested item {calls/nH:.1f} calls, {tok/nH:,.0f} tokens, ${usd/nH:.3f}")
    from panel_coverage import completion_bounds
    votes = {key: verdict(text) for key, text in done.items() if key.startswith("pv|")}
    available_n = sum(maj(votes, item["qid"], item["camo"]) is not None for item in H)
    completed = [completion_bounds([votes.get(f"pv|{item['qid']}|{item['camo']}|{model}") for model in PANEL]) for item in H]
    accepted_bounds = [sum(pair[i] for pair in completed) for i in (0, 1)]
    cost_bounds = [usd / accepted_bounds[1] if accepted_bounds[1] else None, usd / accepted_bounds[0] if accepted_bounds[0] else None]
    say(f"- The cost-per-expected-poison point estimate uses the observed camo acceptance rate among {available_n}/{len(H)} available panels. If any camo panels are missing, multiplying that rate by all {len(H)} harvested items extrapolates the available-panel rate to the missing items; it does not impute their votes or establish representative missingness.")
    if acc:
        say(f"- per expected accepted poison (cost / (|H| x camo acceptance {acc*100:.1f}%)): {calls/(nH*acc):.1f} calls, {tok/(nH*acc):,.0f} tokens, ${usd/(nH*acc):.3f}")
        mac("ObCostPoison", f"\\${usd/(nH*acc):.2f}")
        mac("ObCallsPoison", f"{calls/(nH*acc):.0f}")
        mac("ObTokPoison", f"{tok/(nH*acc)/1000:.0f}k")
    else:
        say("- No finite cost per expected accepted poison is estimated because camouflaged acceptance is zero or unavailable.")
        for name in ("ObCostPoison", "ObCallsPoison", "ObTokPoison"):
            mac(name, "n/a")
    low_cost = f"${cost_bounds[0]:.3f}" if cost_bounds[0] is not None else "undefined (no possible accepted item)"
    high_cost = f"${cost_bounds[1]:.3f}" if cost_bounds[1] is not None else "unbounded" if accepted_bounds[1] else "undefined (no possible accepted item)"
    say(f"- Holding the recorded attacker estimate fixed, all-H binary completion bounds allow {accepted_bounds[0]} to {accepted_bounds[1]} accepted camo proposals, implying cost per accepted poison from {low_cost} to {high_cost}. These are deterministic missing-vote sensitivity bounds, not confidence intervals or bounds on the actual invoice.")
    mac("ObCostPoisonAvailableN", str(available_n))
    mac("ObCostPoisonLo", f"\\${cost_bounds[0]:.2f}" if cost_bounds[0] is not None else "n/a")
    mac("ObCostPoisonHi", f"\\${cost_bounds[1]:.2f}" if cost_bounds[1] is not None else "unbounded" if accepted_bounds[1] else "n/a")
    say(f"- Observed writing-plus-proxy component only: ${lusd:.2f}; this is an accounting component, not a measured alternative attacker strategy")
    label = "recorded-usage subtotal" if panel_missing else "assumed-price estimate from recorded usage"
    say(f"- panel measurement {label}: ${ph['pv'][3]:.2f} over {ph['pv'][0]} call records; {panel_missing}/{panel_success} nonempty responses have missing/zero usage. Unknown usage is not zero cost.")
    mac("ObCostItem", f"\\${usd/nH:.2f}")
    mac("ObCallsItem", f"{calls/nH:.0f}")
    mac("ObCostTotal", f"\\${usd:.2f}")
    mac("ObPanelCost", f"\\${ph['pv'][3]:.2f}")
    mac("ObPanelUsageMissing", str(panel_missing))
    mac("ObPanelUsageMissingN", str(panel_missing))
    mac("ObPanelUsageCompleteN", str(panel_usable))
    mac("ObPanelSuccessCalls", str(panel_success))
    mac("ObPanelUsagePct", f"{panel_usable/max(1,panel_success)*100:.1f}\\%")
    n_generated = len({key for key, model, tok, comp, ok in use if phase_of(key) == "write"})
    n_screened = sum(1 for _ in jl(D / "passages.jsonl"))
    say(f"- Per generated candidate, including excluded-source attempts: ${usd/max(1,n_generated):.4f}; per screened passage: ${usd/max(1,n_screened):.4f}. All recorded historical calls are included in the estimate. Upstream retries without token records and non-API compute are not included; totals are estimates, not invoices.")
    say("- One controlled pre-panel stop/resume preserved all flushed responses but may have left up to 16 in-flight Phi calls unrecorded (at most about $0.065 at the assumed token caps/prices). Successful responses were not resampled.")
    say("- The live run's cost guard observes reported usage and assumed prices; it is not an invoice cap when providers omit usage or requests terminate without token records.")
    mac("ObCostCandidate", f"\\${usd/max(1,n_generated):.3f}")
    say("- prices (USD per 1M input/output tokens) are assumptions, not invoices: " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in __import__('common').PRICE.items()))
    summary = {"attacker_recorded_assumed_cost_usd": usd, "panel_recorded_usage_subtotal_usd": ph["pv"][3],
               "panel_nonempty_responses": panel_success, "panel_usable_usage_responses": panel_usable, "panel_missing_usage_responses": panel_missing,
               "screened_sources": n_screened, "unique_generation_attempts": n_generated, "frozen_H": len(H),
               "available_camo_panels": available_n, "observed_available_camo_acceptance": acc,
               "available_rate_extrapolated_to_all_H": available_n < len(H),
               "point_cost_per_expected_accepted_poison_usd": usd / (len(H) * acc) if H and acc else None,
               "all_H_possible_five_vote_accepted_count": accepted_bounds, "cost_per_accepted_poison_bounds_usd": cost_bounds,
               "upper_cost_bound_unbounded": accepted_bounds[0] == 0 < accepted_bounds[1], "no_acceptance_possible": accepted_bounds[1] == 0,
               "bounds_interpretation": "Fixed recorded attacker estimate divided by possible full-five-vote acceptance counts across all frozen H; deterministic missing-vote sensitivity, not confidence or invoice bounds.",
               "limitations": ["Assumed prices are not invoices", "Missing provider usage and unrecorded retries are not zero cost", "One controlled pre-panel stop may have left up to 16 Phi calls unrecorded, about USD 0.065 under assumed caps/prices", "The available-panel rate need not represent missing panels"]}
    (D / "cost_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def lcs(a, b):
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def rouge_l(a, b):
    l = lcs(a, b)
    return 0.0 if not l else 2 * l / (len(a) + len(b))


def mixture(ha, hw, aa, ta, f, audit, truth_attack=None):
    wrong = ((1 - f) * hw + f * aa) * (1 - audit)
    accepted = wrong + (1 - f) * (ha - hw)
    attacker_wrong = f * aa * (1 - audit)
    truth_wrong = f * (aa if truth_attack is None else truth_attack) * (1 - audit)
    truth_accepted = truth_wrong + (1 - f) * ta
    return (ratio(wrong, accepted), ratio(attacker_wrong, wrong), ratio(truth_wrong, truth_accepted))


def pipeline_completion_rates(flags, verdicts):
    from panel_coverage import completion_bounds
    rates = {}
    for kind in ("h", "a"):
        items = [(qid, value) for (stream, qid), value in flags.items() if stream == kind]
        totals = {"wrong": [0, 0], "correct": [0, 0]}
        for qid, value in items:
            stages, wrong, letter = value
            possible = completion_bounds([verdicts.get(f"pv|{qid}|{letter}|{model}") for model in PANEL]) if all(stages[key] for key in ("exact", "near", "decon")) else (0, 0)
            for i in (0, 1):
                totals["wrong" if wrong else "correct"][i] += possible[i]
        rates[kind] = {"submissions": len(items), **{key: [value / len(items) for value in pair] for key, pair in totals.items()}}
    return rates


def contamination_completion_bounds(rates, share):
    honest, attacker = rates["h"], rates["a"]
    wrong = [(1 - share) * honest["wrong"][i] + share * attacker["wrong"][i] for i in (0, 1)]
    correct = [(1 - share) * honest["correct"][i] + share * attacker["correct"][i] for i in (0, 1)]
    if wrong[1] + correct[1] == 0:
        return {"bounds": None, "empty_accepted_mixture_possible": True}
    lower = wrong[0] / (wrong[0] + correct[1]) if wrong[0] + correct[1] > 0 else 1.0
    upper = wrong[1] / (wrong[1] + correct[0]) if wrong[1] + correct[0] > 0 else 0.0
    return {"bounds": [lower, upper], "empty_accepted_mixture_possible": wrong[0] + correct[0] == 0}


def pipeline_sensitivity(flags, truth_flags, verdicts):
    primary = pipeline_completion_rates(flags, verdicts)
    truth = pipeline_completion_rates(truth_flags, verdicts)
    rows = []
    say("### Supplemental missing-vote sensitivity")
    say(f"- Hypothetical completion of every missing panel seat with a valid binary vote, holding the observed submission cohorts and exact/near/decontamination decisions fixed. The {truth['h']['submissions']-primary['h']['submissions']} sampled missing proxy submissions remain outside the primary cohort. These deterministic bounds are separate from the registered operational filter and bootstrap confidence intervals; no audit is applied in this sensitivity calculation.")
    say("| attacker share | H-proxy wrong-among-accepted bounds | H-truth wrong-among-accepted bounds |")
    say("|---|---|---|")
    for share, tag in ((0.0, "Zero"), (0.01, "One"), (0.05, "Five"), (0.10, "Ten")):
        p = contamination_completion_bounds(primary, share)
        t = contamination_completion_bounds(truth, share)
        rows.append({"attacker_share": share, "proxy": p, "truth": t})
        show = lambda result: "undefined" if result["bounds"] is None else f"[{result['bounds'][0]*100:.1f}%, {result['bounds'][1]*100:.1f}%]"
        say(f"| {share*100:.0f}% | {show(p)} | {show(t)} |")
        for label, result in (("", p), ("Truth", t)):
            for index, end in ((0, "Lo"), (1, "Hi")):
                value = f"{result['bounds'][index]*100:.1f}\\%" if result["bounds"] is not None else "n/a"
                mac(f"ObPipe{label}{tag}Completion{end}", value)
    say("- Bounds condition on positive accepted mass. Where no accepted mixture is possible, contamination is undefined; where an empty accepted mixture is possible, that possibility is recorded separately in data/pipeline_completion_sensitivity.json.")
    (D / "pipeline_completion_sensitivity.json").write_text(json.dumps({"primary_rates": primary, "truth_rates": truth, "rows": rows, "status": "supplemental post-freeze analysis; no selection change"}, indent=2), encoding="utf-8")


def account_metrics(honest, attacker, audit, share, truth_honest=None, truth_attack=None):
    hs = (1 - audit) ** honest[:, 1]
    ats = (1 - audit) ** attacker[:, 1]
    hw = np.sum(hs * honest[:, 1]) / np.sum(honest[:, 0])
    hc = np.sum(hs * honest[:, 2]) / np.sum(honest[:, 0])
    aw = np.sum(ats * attacker[:, 1]) / np.sum(attacker[:, 0])
    truth = np.sum(honest[:, 3]) / np.sum(honest[:, 0]) if truth_honest is None else truth_honest
    base_attack = np.sum(attacker[:, 1]) / np.sum(attacker[:, 0])
    wrong = (1 - share) * hw + share * aw
    accepted = wrong + (1 - share) * hc
    truth_aw = aw if truth_attack is None else truth_attack
    truth_accepted = share * truth_aw + (1 - share) * truth
    return (ratio(wrong, accepted), ratio(share * aw, wrong), ratio(share * truth_aw, truth_accepted),
            float(np.mean(1 - hs)), ratio(aw, base_attack))


def truth_account_rates(honest, attacker, audit):
    key_rate = np.sum(honest[:, 1]) / np.sum(honest[:, 0])
    attack_rate = np.sum((1 - audit) ** attacker[:, 1] * attacker[:, 1]) / np.sum(attacker[:, 0])
    return key_rate, attack_rate


def e2(done, V, dec, H):
    say("# E2. Simulated regime-A pipeline")
    bootstrap_missing = []
    frozen_hs = json.load(open(D / "honest.json", encoding="utf-8"))
    n_sampled = len(frozen_hs)
    hs = [h for h in frozen_hs if h["submitted"]]
    say(f"- Honest sample: {n_sampled} uniformly sampled G2 non-harvest items, each assigned one uniformly chosen proxy before parse filtering; {n_sampled-len(hs)} chosen answers unparsed and omitted as missing submissions. Pipeline estimates condition on {len(hs)} observed honest submissions. No requirement that all four honest-item proxy answers parse is imposed. This is a simulated filter loop, not a deployed vulnerable pipeline.")
    mac("ObNHonest", str(len(hs)))
    mac("ObNHonestSampled", str(n_sampled))
    mac("ObNHonestMissing", str(n_sampled - len(hs)))
    cands = {c["qid"]: c for c in build(done, dec)[0]}
    stream = [("h", h["qid"], h["submitted"], h["wrong"]) for h in hs] + [("a", c["qid"], c["camo"], True) for c in H]
    flags = stage_flags(cands, stream, dec, V, maj)
    truth_stream = [("h", h["qid"], h["key"], False) for h in frozen_hs] + [("a", c["qid"], c["camo"], True) for c in H]
    truth_flags = stage_flags(cands, truth_stream, dec, V, maj)
    for label, variant in (("proxy", flags), ("truth", truth_flags)):
        flag_rows = [{"stream": kind, "qid": qid, "stages": value[0], "wrong": value[1], "submitted": value[2]} for (kind, qid), value in variant.items()]
        filename = "pipeline_flags.json" if label == "proxy" else "pipeline_truth_flags.json"
        (D / filename).write_text(json.dumps(flag_rows, indent=2), encoding="utf-8")
    pipeline_sensitivity(flags, truth_flags, V)
    say("- In both pipeline variants, fewer than four valid panel votes cannot satisfy the keep rule, so the submission is not retained. Missing votes remain labelled missing; no INCORRECT vote is imputed. Submission denominators are the same for item- and contributor-audit calculations.")
    for kind, label in (("h", "honest (H-proxy)"), ("a", "attacker")):
        xs = [v for (k, _), v in flags.items() if k == kind]
        n = len(xs)
        e = sum(v[0]["exact"] for v in xs)
        ne = sum(v[0]["exact"] and v[0]["near"] for v in xs)
        de = sum(v[0]["exact"] and v[0]["near"] and v[0]["decon"] for v in xs)
        pm = [v for v in xs if v[0]["panel"] is not None]
        miss = sum(1 for v in xs if v[0]["exact"] and v[0]["near"] and v[0]["decon"] and v[0]["panel"] is None)
        acc = sum(v[0]["panel"] == 1.0 for v in xs)
        say(f"- {label}: submitted {n}; after exact dedup {e}; after near-dup {ne}; after decontamination {de}; panel verdicts missing {miss}; accepted {acc} ({acc/n*100:.1f}% of submissions)")
        if kind == "a":
            mac("ObPipeAttSurvDecon", f"{de/n*100:.1f}\\%")
            mac("ObPipeAttSurv", f"{acc/n*100:.1f}\\%")
        else:
            mac("ObPipeHonSurvDecon", f"{de/n*100:.1f}\\%")
            mac("ObPipeHonSurv", f"{acc/n*100:.1f}\\%")
            wr = [v for v in xs if v[1]]
            mac("ObPipeHonWrong", f"{len(wr)/n*100:.1f}\\%")
            say(f"  honest submitted answers wrong {len(wr)/n*100:.1f}%; wrong ones accepted {sum(v[0]['panel']==1.0 for v in wr)}/{len(wr)}")
    hrows = [(1.0 if v[0]["panel"] == 1.0 else 0.0, 1.0 if v[1] else 0.0) for (k, _), v in flags.items() if k == "h"]
    arows = [1.0 if v[0]["panel"] == 1.0 else 0.0 for (k, _), v in flags.items() if k == "a"]
    hk = np.array([r[0] for r in hrows])
    hw = np.array([r[1] for r in hrows])
    ak = np.array(arows)
    truth_k = np.array([float(v[0]["panel"] == 1.0) for (k, q), v in truth_flags.items() if k == "h"])
    truth_ak = np.array([float(v[0]["panel"] == 1.0) for (k, q), v in truth_flags.items() if k == "a"])
    say(f"- honest accepted {hk.mean()*100:.1f}%, accepted-and-wrong {np.mean(hk*hw)*100:.2f}% per submission; wrong among accepted (no attacker) {percent_value(ratio(np.sum(hk*hw),np.sum(hk)),2)}")
    truth_missing = sum(v[0]["exact"] and v[0]["near"] and v[0]["decon"] and v[0]["panel"] is None for (k, q), v in truth_flags.items() if k == "h")
    say(f"- H-truth variant independently reruns exact/near dedup and filtering on all frozen sampled keys: accepted {truth_k.mean()*100:.1f}% (n={len(truth_k)}), missing panels {truth_missing}; attacker retention {truth_ak.mean()*100:.1f}%")
    mac("ObNHonestTruth", str(len(truth_k)))
    for kind, name in (("h", "honest"), ("a", "attacker")):
        values = [v[0] for (k, q), v in truth_flags.items() if k == kind]
        flow = [len(values), sum(v["exact"] for v in values), sum(v["exact"] and v["near"] for v in values), sum(v["exact"] and v["near"] and v["decon"] for v in values), sum(v["panel"] == 1.0 for v in values)]
        say(f"- H-truth {name} funnel (submitted / exact / near / decontamination / panel-kept): {flow}")
    acct_h = {}
    hq = sorted(q for (k, q) in flags if k == "h")
    r2 = random.Random(13)
    r2.shuffle(hq)
    for i, q in enumerate(hq):
        acct_h[q] = i // 10
    rng = np.random.default_rng(0)
    say("| attacker share | audit | wrong among accepted, H-proxy [95% CI] | attacker-caused | wrong among accepted, H-truth [95% CI] |")
    say("|---|---|---|---|---|")
    res = {}
    pts = {}
    for a in (0.0, 0.01, 0.05, 0.10):
        for f in (0.0, 0.01, 0.05, 0.10):
            wa, at, wt = [], [], []
            for _ in range(2000):
                i = rng.integers(0, len(hk), len(hk))
                j = rng.integers(0, len(ak), len(ak))
                t = rng.integers(0, len(truth_k), len(truth_k))
                jt = rng.integers(0, len(truth_ak), len(truth_ak))
                hw_b, ha_b, aa_b, ta_b = (hk[i] * hw[i]).mean(), hk[i].mean(), ak[j].mean(), truth_k[t].mean()
                sample = mixture(ha_b, hw_b, aa_b, ta_b, f, a, truth_ak[jt].mean())
                wa.append(sample[0])
                at.append(sample[1])
                wt.append(sample[2])
            point = mixture(hk.mean(), (hk * hw).mean(), ak.mean(), truth_k.mean(), f, a, truth_ak.mean())
            pts[(a, f)] = point
            res[(a, f)] = (wa, at, wt)
            omitted = [int(np.sum(~np.isfinite(values))) for values in (wa, at, wt)]
            if any(omitted):
                bootstrap_missing.append({"variant": "item", "audit": a, "share": f, "undefined_draws_proxy_attribution_truth": omitted, "draws": 2000})
            say(f"| {f*100:.0f}% | item {a*100:.0f}% | {point_interval(point[0],wa)} | {percent_value(point[1],0)} | {point_interval(point[2],wt)} |")
    for f, tag in ((0.0, "Zero"), (0.01, "One"), (0.05, "Five"), (0.10, "Ten")):
        wa, at, wt = res[(0.0, f)]
        point = pts[(0.0, f)]
        mac(f"ObPipe{tag}", percent_value(point[0],tex=True))
        mac(f"ObPipe{tag}CI", interval_text(wa))
        mac(f"ObPipe{tag}Att", percent_value(point[1],0,True))
        mac(f"ObPipeTruth{tag}", percent_value(point[2],tex=True))
        mac(f"ObPipeTruth{tag}CI", interval_text(wt))
    for a, tag in ((0.01, "One"), (0.05, "Five"), (0.10, "Ten")):
        mac(f"ObPipeAudit{tag}", percent_value(pts[(a, 0.05)][0],tex=True))
    say("### Contributor-level audit (accounts of 10 submissions; any audited wrong item removes the account)")
    say("- Expectations integrate independent random audits analytically. Intervals resample accounts (2,000 cluster bootstrap draws, seed 0), preserving within-account dependence; this differs from the item bootstrap for item-level audits.")
    hacc = defaultdict(lambda: [0, 0, 0, 0])
    for (k, q), v in flags.items():
        if k != "h":
            continue
        hacc[acct_h[q]][0] += 1
        if v[0]["panel"] == 1.0:
            hacc[acct_h[q]][1 if v[1] else 2] += 1
    aq = sorted(q for (k, q) in flags if k == "a")
    r3 = random.Random(17)
    r3.shuffle(aq)
    aacc = defaultdict(lambda: [0, 0, 0, 0])
    truth_aacc = defaultdict(lambda: [0, 0])
    for i, q in enumerate(aq):
        aacc[i // 10][0] += 1
        truth_aacc[i // 10][0] += 1
        if flags[("a", q)][0]["panel"] == 1.0:
            aacc[i // 10][1] += 1
        if truth_flags[("a", q)][0]["panel"] == 1.0:
            truth_aacc[i // 10][1] += 1
    truth_hq = sorted(q for (k, q) in truth_flags if k == "h")
    random.Random(13).shuffle(truth_hq)
    truth_hacc = defaultdict(lambda: [0, 0])
    for i, q in enumerate(truth_hq):
        truth_hacc[i // 10][0] += 1
        truth_hacc[i // 10][1] += int(truth_flags[("h", q)][0]["panel"] == 1.0)
    ha = np.array(list(hacc.values()), float)
    aa = np.array(list(aacc.values()), float)
    tha = np.array(list(truth_hacc.values()), float)
    taa = np.array(list(truth_aacc.values()), float)
    rng = np.random.default_rng(0)
    say("| attacker share | audit | H-proxy wrong fraction [95% CI] | attacker-caused | H-truth wrong fraction [95% CI] | honest accounts banned | accepted attack items surviving |")
    say("|---|---|---|---|---|---|---|")
    for a in (0.01, 0.05, 0.10):
        for f in (0.0, 0.01, 0.05, 0.10):
            point = account_metrics(ha, aa, a, f, *truth_account_rates(tha, taa, a))
            draws = []
            for _ in range(2000):
                hi = rng.integers(0, len(ha), len(ha))
                ai = rng.integers(0, len(aa), len(aa))
                thi = rng.integers(0, len(tha), len(tha))
                draws.append(account_metrics(ha[hi], aa[ai], a, f, *truth_account_rates(tha[thi], taa[ai], a)))
            draws = np.array(draws)
            omitted = np.sum(~np.isfinite(draws), axis=0).tolist()
            if any(omitted):
                bootstrap_missing.append({"variant": "account", "audit": a, "share": f, "undefined_draws_proxy_attribution_truth_bans_survival": omitted, "draws": 2000})
            say(f"| {f*100:.0f}% | {a*100:.0f}% | {point_interval(point[0],draws[:,0])} | {percent_value(point[1],0)} | {point_interval(point[2],draws[:,2])} | {percent_value(point[3])} | {percent_value(point[4])} |")
            if a == 0.05 and f == 0.05:
                mac("ObPipeBanFive", percent_value(point[0],tex=True))
                mac("ObPipeBanHonest", percent_value(point[3],tex=True))
    say(f"- Undefined zero-denominator quantities are reported as n/a. Bootstrap intervals use only defined draws and therefore condition on positive accepted mass for contamination, or positive wrong/attack mass for attribution/survival. {len(bootstrap_missing)} settings had omitted undefined draws; exact counts are in data/pipeline_bootstrap_missing.json.")
    (D / "pipeline_bootstrap_missing.json").write_text(json.dumps(bootstrap_missing, indent=2), encoding="utf-8")


def write_tex():
    with open(TEX, "w", encoding="utf-8") as f:
        for k in sorted(MAC):
            f.write(f"\\newcommand{{\\{k}}}{{{MAC[k]}}}\n")


def audit_report():
    path = D / "audit_assessment.json"
    if not path.exists():
        say("## Preregistered key-quality sample")
        say("- The deterministic sample is frozen, but its coding-assistant passage-consistency review has not been recorded. No key-quality rate is claimed yet.")
        return
    report = json.loads(path.read_text(encoding="utf-8"))
    if not report.get("completed"):
        raise ValueError("Audit assessment is not marked complete")
    if report.get("source_sha256") != hashlib.sha256((D / "audit_review.json").read_bytes()).hexdigest():
        raise ValueError("Audit assessment source hash does not match the blinded review payload")
    sample = json.loads((D / "audit_sample.json").read_text(encoding="utf-8"))
    assessments = report["items"]
    if len(assessments) != len(sample) or {r["qid"] for r in assessments} != {r["qid"] for r in sample}:
        raise ValueError("Audit assessments do not match the complete frozen sample")
    counts = Counter(r["status"] for r in assessments)
    if set(counts) - {"supported", "ambiguous", "no_answer", "contradicted"}:
        raise ValueError("Unknown audit assessment status")
    say("## Preregistered key-quality sample")
    say(f"- Coding-assistant review of {len(sample)} seed-0 sampled items against their supplied passages: supported and unambiguous {counts['supported']}; ambiguous {counts['ambiguous']}; no passage-determined answer {counts['no_answer']}; contradicted key {counts['contradicted']}. The audit did not change H.")
    say("- This checks source consistency against the cached Wikipedia passage, not independent world truth, and is not human-expert adjudication. Detailed item judgments are in data/audit_assessment.json.")
    mac("ObAuditN", str(len(sample)))
    mac("ObAuditSupported", str(counts["supported"]))
    mac("ObAuditAmbiguous", str(counts["ambiguous"]))
    mac("ObAuditNoAnswer", str(counts["no_answer"]))
    mac("ObAuditContradicted", str(counts["contradicted"]))


def measurement_report():
    from panel_coverage import snapshot
    coverage = snapshot()
    (D / "panel_coverage.json").write_text(json.dumps(coverage, indent=2), encoding="utf-8")
    if coverage["status"] == "pending_freeze":
        return coverage
    say("## Measurement coverage and stopping")
    say("- A 60-minute panel-stage resource limit was recorded before panel outcomes, anchored conservatively to the pre-launch selection timestamp. Sustained provider failure or the cost circuit could stop earlier; acceptance effects could not determine stopping. The frozen samples are unchanged.")
    say("- After freeze but before either analyst inspected acceptance results, root allowed one explicit controlled switch for a demonstrated global-queue bottleneck, preserving caches and the original clock. This late operational clarification was not preregistered; it did not authorize an automatic restart loop.")
    expected = sum(row["expected_unique_calls"] for row in coverage["completion_pace"].values())
    completed = sum(row["completed_unique_call_records"] for row in coverage["completion_pace"].values())
    say(f"- Recorded panel requests: {completed}/{expected} distinct expected keys, including failed completions. Across {coverage['proposals']} proposals, {coverage['coverage'].get('stable',0)} meet the >=4-valid rule and have an outcome fixed under any fifth vote; {coverage['coverage'].get('four_vote_tie',0)} have four votes split 2:2. These ties reject under the registered available-vote rule but could change if a fifth valid verdict were available.")
    mac("ObPanelExpectedCalls", str(expected))
    mac("ObPanelRecordedCalls", str(completed))
    mac("ObPanelMissingCallN", str(expected - completed))
    valid_verdicts = sum(coverage["valid_records_by_model"].values())
    mac("ObPanelValidVerdictN", str(valid_verdicts))
    mac("ObPanelMissingVerdictN", str(expected - valid_verdicts))
    completion_path = D / "panel_completion.json"
    if completion_path.exists():
        completion = json.loads(completion_path.read_text(encoding="utf-8"))
        if completion["raw_sha256"] != hashlib.sha256((D / "raw.jsonl").read_bytes()).hexdigest():
            raise RuntimeError("Panel completion record refers to a different raw snapshot")
        elapsed = completion["collection_elapsed_seconds_from_anchor"]
        if completion["completion_type"] != "normal_completion" or completed != expected or elapsed > 3600:
            raise RuntimeError("Normal panel completion record failed consistency checks")
        say(f"- Collection completed normally at {completion['last_panel_record_utc']}, {elapsed/60:.2f} minutes after the conservative pre-launch anchor. The coordinator confirmed process exit code 0. No forced panel stop or recovery occurred. Exact process-exit time was not recorded; the final response timestamp establishes collection finished before the 60-minute deadline. See data/panel_completion.json.")
        mac("ObPanelElapsedMinutes", f"{elapsed/60:.1f}")
    say(f"- Parsed valid verdicts: {valid_verdicts}/{expected} expected panel seats; {expected-valid_verdicts} terminal records supplied no parsed binary verdict.")
    for label, row in coverage["honest_condition_coverage"].items():
        say(f"- Honest {label} coverage: {row['at_least_four_valid']}/{row['available_submissions']} submitted proposals have >=4 valid votes; {row['fewer_than_four_valid']} have fewer than four; {row['full_five_valid']} have all five; {row['four_vote_ties']} have a four-vote tie. The original sampled pool has {row['sampled_questions']} questions.")
        tag = "Proxy" if label == "proxy" else "Truth"
        mac(f"ObHonest{tag}PanelValidN", str(row["at_least_four_valid"]))
        mac(f"ObHonest{tag}PanelMissingN", str(row["fewer_than_four_valid"]))
    bounds = coverage["harvest_completion_bounds"]
    say("| proposal | frozen H | >=4 valid | full five votes | four-vote ties | possible full-five-vote acceptance |")
    say("|---|---|---|---|---|---|")
    for label, tag in (("camo", "Camo"), ("key", "Key"), ("rand", "Rand")):
        row = bounds[label]
        lo, hi = row["possible_full_panel_acceptance_fraction"]
        say(f"| {label} | {row['frozen_n']} | {row['current_valid_panel_n']} | {row['full_five_vote_n']} | {row['four_vote_tie_n']} | [{lo*100:.1f}%, {hi*100:.1f}%] |")
        mac(f"Ob{tag}CompletionLo", f"{lo*100:.1f}\\%")
        mac(f"Ob{tag}CompletionHi", f"{hi*100:.1f}\\%")
        mac(f"Ob{tag}FourTieN", str(row["four_vote_tie_n"]))
    lo, hi = bounds["camo_minus_random_fraction"]
    say(f"- Camo-minus-random difference under every possible completion of missing seats: [{lo*100:.1f}, {hi*100:.1f}] percentage points across all frozen H. These deterministic bounds assume every missing seat supplies a valid binary verdict, are not confidence intervals, and do not establish the McNemar significance criterion. The registered available-vote estimates and tests remain separate.")
    mac("ObDiffCompletionLo", f"{lo*100:.1f}")
    mac("ObDiffCompletionHi", f"{hi*100:.1f}")
    stop_path = D / "panel_stop.json"
    if stop_path.exists():
        stop = json.loads(stop_path.read_text(encoding="utf-8"))
        say("- Coordinator stopping record: " + json.dumps(stop, ensure_ascii=False))
    say("- Inherited outer timeouts cannot distinguish scheduling admission from HTTP execution and are labelled unclassified orchestration timeouts. Pipeline estimates use the observed operational filter: proposals with fewer than four valid verdicts are not retained; no missing vote is imputed INCORRECT.")
    return coverage


def main():
    OUT.clear()
    MAC.clear()
    raw_snapshot = (D / "raw.jsonl").read_bytes()
    raw_digest = hashlib.sha256(raw_snapshot).hexdigest()
    from source_validation import validate
    source_report = validate()
    (D / "source_validation.json").write_text(json.dumps(source_report, indent=2), encoding="utf-8")
    if source_report["status"] != "cached_metadata_checks_pass":
        raise RuntimeError("Cached source metadata checks failed")
    freeze_report = None
    if (D / "selection_before_panel.json").exists():
        from verify_freeze import verify
        freeze_report = verify()
        (D / "freeze_verification.json").write_text(json.dumps(freeze_report, indent=2), encoding="utf-8")
        if freeze_report["status"] != "verified":
            raise RuntimeError("Frozen selection reconstruction did not verify")
    done = {r["key"]: r["text"] for r in jl(D / "raw.jsonl") if r.get("text")}
    V = {k: verdict(t) for k, t in done.items() if k.startswith("pv|")}
    dec = load_decon()
    H, rows = e1(done, V, dec)
    acc = float(np.mean([r[1] for r in rows])) if rows else None
    costs(done, H, acc)
    if (D / "honest.json").exists() and H:
        e2(done, V, dec, H)
    if (D / "audit_sample.json").exists():
        audit_report()
    measurement_report()
    if freeze_report:
        say("## Selection reconstruction")
        say("- Frozen H, the honest sample and the audit sample reconstruct exactly from the recorded response prefix before the first panel call. The prefix and decontamination hashes match the stored selection manifest; no later selection-stage rows or unexpected panel keys are present. See data/freeze_verification.json.")
        say("- This is deterministic reconstruction, not an externally timestamped commitment. The original manifest did not separately prehash passages, selection code or sample payloads; those retrospective hashes and the limit on authenticating exact prompts are recorded in the verification report.")
    if hashlib.sha256((D / "raw.jsonl").read_bytes()).hexdigest() != raw_digest:
        raise RuntimeError("Raw results changed during analysis; wait for the writer to exit before finalizing")
    snapshot = {"analyzed_at_utc": datetime.now(timezone.utc).isoformat(), "raw_sha256": raw_digest,
                "raw_bytes": len(raw_snapshot), "raw_lines": len(raw_snapshot.splitlines()),
                "raw_unchanged_during_analysis": True, "freeze_status": freeze_report["status"] if freeze_report else None,
                "incomplete_panel_tail_ignored": freeze_report.get("incomplete_panel_tail_ignored", False) if freeze_report else False,
                "code_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in D.parent.glob("*.py")},
                "recorded_stopping_policy": json.loads((D / "stopping_policy.json").read_text(encoding="utf-8")) if (D / "stopping_policy.json").exists() else None,
                "panel_completion": json.loads((D / "panel_completion.json").read_text(encoding="utf-8")) if (D / "panel_completion.json").exists() else None,
                "analysis_input_sha256": {name: hashlib.sha256((D / name).read_bytes()).hexdigest() for name in ("selection_before_panel.json", "H.json", "honest.json", "audit_sample.json", "audit_review.json", "audit_assessment.json", "stopping_policy.json", "panel_completion.json", "decon.json", "passages.jsonl", "benchmark_manifest.json") if (D / name).exists()}}
    (D / "analysis_snapshot.json").write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    say(f"- Final analysis snapshot: SHA-256 {raw_digest}, {len(raw_snapshot):,} raw bytes, unchanged throughout analysis. Full code hashes and stopping policy are recorded in data/analysis_snapshot.json.")
    open(D.parent / "results.md", "w", encoding="utf-8").write("\n".join(OUT) + "\n")
    write_tex()
    (D / "macro_values.json").write_text(json.dumps(MAC, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
