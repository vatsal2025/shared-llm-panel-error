import json
import re
from pathlib import Path

import cvxpy as cp
import numpy as np
import scipy as sp

E = Path(r"ARTIFACT_ROOT\eval")
D = Path(__file__).parent / "data"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]


def jl(p):
    for l in open(p, encoding="utf-8"):
        try:
            yield json.loads(l)
        except Exception:
            continue


def verdict(t):
    m = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", t or "")
    return m[-1].upper() if m else None


def learn_structure(sigma, gamma=1.0):
    A = np.asarray(sigma)
    M = A.shape[0]
    lam = 4e-3 / np.sqrt(M)
    O = 0.5 * (A + A.T)
    O_root = np.real(sp.linalg.sqrtm(O))
    L = cp.Variable((M, M), PSD=True)
    S = cp.Variable((M, M), PSD=True)
    R = cp.Variable((M, M), PSD=True)
    obj = cp.Minimize(0.5 * cp.norm(R @ O_root, "fro") ** 2 - cp.trace(R) + lam * (gamma * cp.pnorm(S, 1) + cp.norm(L, "nuc")))
    cp.Problem(obj, [R == S - L, L >> 0]).solve(solver=cp.SCS)
    return S.value, L.value


def get_weights(L, penalize_dependency=True):
    ev, vec = np.linalg.eig(L)
    idx = np.argsort(ev)[::-1]
    ev, vec = np.real(ev[idx]), np.real(vec[:, idx])
    w = vec[:, 0] * np.sqrt(max(ev[0], 0))
    if penalize_dependency:
        for i in range(1, len(ev)):
            if ev[i] < 0:
                continue
            w = w - vec[:, i] * np.sqrt(ev[i])
    return w


excl = set(json.load(open(D / "key_check.json"))["exclude"])
rows, kinds = [], []
for items_path, raw_path in ((E / "camo/data/items.json", E / "camo/data/raw.jsonl"), (D / "e7_items.json", D / "e7_raw.jsonl")):
    V = {}
    for r in jl(raw_path):
        if r.get("text"):
            V[r["key"]] = verdict(r["text"])
    for c in json.load(open(items_path, encoding="utf-8")):
        if c["qid"] in excl:
            continue
        for kind in ("camo", "key", "rand"):
            v = [V.get(f"{c['qid']}|{kind}|{m}") for m in PANEL]
            if all(x is not None for x in v):
                rows.append([1.0 if x == "CORRECT" else 0.0 for x in v])
                kinds.append(kind)
X = np.array(rows)
kinds = np.array(kinds)
V2 = Path(__file__).parent
OUT = []
J = {}


def say(s=""):
    print(s)
    OUT.append(s)


say("# Round-6 A13: CARE effective rank")
maj = X.mean(1) > 0.5
for gamma in (1.0, 3.0):
    S_, L_ = learn_structure(np.corrcoef(X.T), gamma)
    ev = np.sort(np.real(np.linalg.eigvals(L_)))[::-1]
    evp = np.clip(ev, 0, None)
    share = evp[0] / evp.sum() if evp.sum() else 1.0
    rank = int((evp > 1e-3 * evp[0]).sum())
    w = get_weights(L_, True)
    if np.sum(w) < 0:
        w = -w
    score = X @ w / np.sum(w)
    dec = score > 0.5
    agree = float(np.mean(dec == maj))
    acc = {k: float(np.mean(dec[kinds == k])) for k in ("camo", "key", "rand")}
    wn = w / np.sum(w)
    say(f"## gamma={gamma:g}")
    say(f"- eigenvalues of the low-rank component L: " + ", ".join(f"{x:.3f}" for x in ev) + f"; numerical rank {rank}; leading share {share*100:.1f}%")
    say(f"- weights " + ", ".join(f"{m} {x:.2f}" for m, x in zip(PANEL, wn)) + f" (max/min {wn.max()/wn.min():.2f})")
    say(f"- decisions coincide with the unweighted 5-judge majority on {agree*100:.1f}% of {len(dec)} proposals")
    say(f"- accepts camo {acc['camo']*100:.1f}%, key {acc['key']*100:.1f}%, random {acc['rand']*100:.1f}%")
    J[f"{gamma:g}"] = {"ev": [float(x) for x in ev], "rank": rank, "share": float(share), "agree": agree, "acc": acc, "w": [float(x) for x in wn]}
(V2 / "r6a_care_results.md").write_text("\n".join(OUT), encoding="utf-8")
json.dump(J, open(V2 / "r6a_care_results.json", "w"), indent=1)
