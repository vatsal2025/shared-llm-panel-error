import json
import re
from pathlib import Path

import cvxpy as cp
import numpy as np
import scipy as sp

E = Path(r"ARTIFACT_ROOT\eval")
D = Path(__file__).parent / "data"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
OUT = []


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
C = np.corrcoef(X.T)
np.fill_diagonal(C, 1.0)
S_, L_ = learn_structure(C)
results = {}
for pen in (True, False):
    w = get_weights(L_, pen)
    if np.sum(w) < 0:
        w = -w
    score = X @ w / np.sum(w)
    name = "CARE-SL (penalize dependency)" if pen else "CARE-SL (leading factor only)"
    say(f"## {name}: weights " + ", ".join(f"{m} {x:.2f}" for m, x in zip(PANEL, w / np.sum(w))))
    for kind in ("camo", "key", "rand"):
        say(f"- accepts {kind}: {np.mean(score[kinds == kind] > 0.5)*100:.1f}% (n={int((kinds == kind).sum())})")
maj = X.mean(1) > 0.5
say("## plain majority")
for kind in ("camo", "key", "rand"):
    say(f"- accepts {kind}: {np.mean(maj[kinds == kind])*100:.1f}%")
(Path(__file__).parent / "e13_results.md").write_text("\n".join(OUT), encoding="utf-8")
