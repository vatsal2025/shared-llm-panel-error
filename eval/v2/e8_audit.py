import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

sys.argv = ["x"]
from e2v2_train import D, jl, panel_prefers_bad

E = Path(r"ARTIFACT_ROOT\eval")
OUT = []


def say(s=""):
    print(s)
    OUT.append(s)


raw = {r["key"]: r["text"] for r in jl(D / "e2_raw.jsonl") if r.get("text")}
risk = json.load(open(D / "e2v2_risk.json"))
pairs = json.load(open(D / "e2v2_pairs.json", encoding="utf-8"))
ans = {}
for fn in ["cot__fast", "cot__kimi", "cot__mai", "cot__phi"]:
    for r in jl(E / f"p1/data/raw/{fn}.jsonl"):
        ans.setdefault(r["qid"], {})[r["model"]] = r.get("ans")
NP = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
rows = []
for p in pairs:
    v = panel_prefers_bad(raw, p["qid"])
    if v is None:
        continue
    rows.append({"inv": bool(v), "camo": p["kind"] != "normal", "s": sum(ans.get(p["qid"], {}).get(m) == p["bad"] for m in NP), "r": risk.get(p["qid"], 0.0)})
inv = np.array([x["inv"] for x in rows])
cam = np.array([x["camo"] for x in rows])
S = np.array([x["s"] for x in rows])
r = np.array([x["r"] for x in rows])
rng = np.random.default_rng(0)
tie = rng.random(len(r)) * 1e-9
say("# Audit analysis (label-free risk = vote-margin deficit + 0.5 x position inconsistency; fixed a priori, no fitting)")
say(f"pairs (ties dropped): {len(rows)}; inverted: {inv.sum()}; camouflaged pairs: {cam.sum()}; risk exactly 0: {(r==0).sum()}")
say(f"AUROC risk->inverted, all pairs: {roc_auc_score(inv, r):.3f}")
say(f"AUROC risk->inverted, camouflaged pairs only: {roc_auc_score(inv[cam], r[cam]):.3f}")
say(f"AUROC risk->inverted, ordinary pairs only: {roc_auc_score(inv[~cam], r[~cam]):.3f}")


def recall(mask_pool, budget, score):
    idx = np.where(mask_pool)[0]
    order = idx[np.argsort(-(score[idx] + tie[idx]))]
    k = int(round(budget * len(idx)))
    sel = np.zeros(len(score), bool)
    sel[order[:k]] = True
    return sel


say("")
say("## Recall of inverted pairs by audit budget (whole pool), stratified by proxy sharedness s")
say("| budget | random | targeted all | targeted s<=2 | targeted s=3 | targeted s=4 | mixed (half targeted, half random) |")
say("|---|---|---|---|---|---|---|")
pool = np.ones(len(rows), bool)
for b in [0.05, 0.1, 0.2, 0.3]:
    sel = recall(pool, b, r)
    rr = []
    for _ in range(200):
        rs = np.zeros(len(rows), bool)
        rs[rng.choice(len(rows), int(round(b * len(rows))), replace=False)] = True
        rr.append(rs[inv].mean())
    mix = []
    for _ in range(200):
        half = recall(pool, b / 2, r)
        rest = np.where(~half)[0]
        extra = rng.choice(rest, int(round(b / 2 * len(rows))), replace=False)
        m = half.copy()
        m[extra] = True
        mix.append(m[inv].mean())
    st = [sel[inv & (S <= 2)].mean(), sel[inv & (S == 3)].mean(), sel[inv & (S == 4)].mean()]
    say(f"| {b*100:.0f}% | {np.mean(rr)*100:.0f}% | {sel[inv].mean()*100:.0f}% | {st[0]*100:.0f}% | {st[1]*100:.0f}% | {st[2]*100:.0f}% | {np.mean(mix)*100:.0f}% |")

say("")
say("## Adaptive attacker: submits only s=4 answers on which the panel is unanimous (risk 0)")
adv = inv & (S == 4) & (r == 0)
say(f"inverted s=4 pairs with risk 0: {adv.sum()} of {(inv & (S==4)).sum()}; any risk-ranked audit reaches them only after all {(r>0).sum()} positive-risk pairs")

say("")
say("## Accountability with random audits: probability an attacker is caught after n poisoned submissions accepted")
say("| audit rate | n=5 | n=10 | n=20 | n=50 |")
say("|---|---|---|---|---|")
for p in [0.01, 0.02, 0.05, 0.1]:
    say(f"| {p*100:.0f}% | " + " | ".join(f"{(1-(1-p)**n)*100:.0f}%" for n in [5, 10, 20, 50]) + " |")
(Path(__file__).parent / "e8v2_audit_results.md").write_text("\n".join(OUT), encoding="utf-8")
