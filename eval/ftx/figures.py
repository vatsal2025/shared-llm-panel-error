from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OUT = ROOT.parent.parent / "paper" / "figs"

S1, S2, S3 = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8,
    "axes.edgecolor": INK2,
    "axes.labelcolor": INK,
    "axes.linewidth": 0.6,
    "xtick.color": INK2,
    "ytick.color": INK2,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.5,
    "axes.axisbelow": True,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "legend.frameon": False,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

BENCH_ORDER = ["gsm8k", "mmlu", "strategyqa", "commonsenseqa", "anli",
               "gpqa_diamond", "mmlu_pro", "math500", "aime", "bbh", "musr", "livebench"]
NICE = {"gsm8k": "GSM8K", "mmlu": "MMLU", "strategyqa": "StrategyQA", "commonsenseqa": "CSQA",
        "anli": "ANLI", "gpqa_diamond": "GPQA-D", "mmlu_pro": "MMLU-Pro", "math500": "MATH-500",
        "aime": "AIME", "bbh": "BBH", "musr": "MuSR", "livebench": "LiveBench"}


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf")
    fig.savefig(OUT / f"{name}.png")
    plt.close(fig)


def fig_neff_by_bench(rep):
    core = rep["core"]
    bs = [b for b in BENCH_ORDER if b in core and np.isfinite(core[b]["n_eff"])]
    n_models = len(next(iter(core.values()))["acc"])
    fig, ax = plt.subplots(figsize=(3.5, 2.2))
    x = np.arange(len(bs))
    y = [core[b]["n_eff"] for b in bs]
    lo = [core[b]["n_eff"] - core[b]["ci"][0] if np.isfinite(core[b]["ci"][0]) else 0 for b in bs]
    hi = [core[b]["ci"][1] - core[b]["n_eff"] if np.isfinite(core[b]["ci"][1]) else 0 for b in bs]
    cols = [S1 if b in BENCH_ORDER[:5] else S2 for b in bs]
    ax.bar(x, y, width=0.6, color=cols, edgecolor="white", linewidth=1)
    ax.errorbar(x, y, yerr=[lo, hi], fmt="none", ecolor=INK2, elinewidth=0.8, capsize=2)
    ax.axhline(n_models, color=INK2, lw=0.8, ls="--")
    ax.text(len(bs) - 0.5, n_models, f"independent = {n_models}", ha="right", va="bottom", color=INK2, fontsize=7)
    ax.axhline(core["ALL"]["n_eff"], color=INK, lw=0.8)
    ax.set_xticks(x, [NICE[b] for b in bs], rotation=55, ha="right")
    ax.set_ylabel("effective independent votes")
    ax.set_ylim(0, n_models + 0.6)
    ax.bar([0], [0], color=S1, label="classic")
    ax.bar([0], [0], color=S2, label="modern")
    ax.legend(loc="upper left", ncol=2)
    save(fig, "neff_by_benchmark")


def fig_pool_size(rep_list):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(3.5, 1.9))
    for (label, rep), col in zip(rep_list, (S1, S2)):
        c = rep["pool_size"]
        ks = sorted(int(k) for k in c)
        a1.plot(ks, [c[str(k)]["n_eff"] if str(k) in c else c[k]["n_eff"] for k in ks], "-o", color=col, ms=3, lw=1.5, label=label)
        a2.plot(ks, [100 * (c[str(k)] if str(k) in c else c[k])["plurality"] for k in ks], "-o", color=col, ms=3, lw=1.5, label=label)
    kmax = max(max(int(k) for k in r["pool_size"]) for _, r in rep_list)
    a1.plot([1, kmax], [1, kmax], ls="--", color=INK2, lw=0.8)
    a1.set_xlabel("models in ensemble")
    a1.set_ylabel("n_eff")
    a2.set_xlabel("models in ensemble")
    a2.set_ylabel("plurality accuracy (%)")
    a1.legend(loc="upper left", fontsize=6)
    fig.tight_layout()
    save(fig, "pool_size")


def fig_decomposition(rep):
    d = rep.get("decomposition") or {}
    rows = [(k, v) for k, v in d.items() if isinstance(v, dict) and "n_eff" in v]
    if not rows:
        return
    rows.sort(key=lambda kv: kv[1]["n_eff"])
    fig, ax = plt.subplots(figsize=(3.5, 0.22 * len(rows) + 0.6))
    y = np.arange(len(rows))
    def col(k):
        if "labs" in k and "methods" in k:
            return S3
        if "labs" in k:
            return S1
        return S2
    ax.barh(y, [v["n_eff"] for _, v in rows], color=[col(k) for k, _ in rows], height=0.6, edgecolor="white")
    ax.set_yticks(y, [k for k, _ in rows], fontsize=6)
    ax.set_xlabel("effective independent votes (of 5)")
    save(fig, "decomposition")


def fig_law(law):
    pts = law.get("law_points") or []
    if not pts:
        return
    fig, ax = plt.subplots(figsize=(2.6, 2.6))
    pools = sorted({p["pool"].split("×")[-1] for p in pts})
    cmap = {"cot": S1, "methods": S2, "samples": S3, "all-configs": INK2}
    for kind in pools:
        sub = [p for p in pts if p["pool"].split("×")[-1] == kind]
        ax.scatter([100 * p["predicted"] for p in sub], [100 * p["observed"] for p in sub], s=9,
                   color=cmap.get(kind, INK2), edgecolor="white", linewidth=0.4, label=kind)
    lo = min(100 * min(p["predicted"], p["observed"]) for p in pts) - 1
    hi = max(100 * max(p["predicted"], p["observed"]) for p in pts) + 1
    ax.plot([lo, hi], [lo, hi], color=INK2, lw=0.8, ls="--")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel("predicted plurality accuracy (%)")
    ax.set_ylabel("observed, held-out (%)")
    ax.legend(loc="upper left", fontsize=6)
    save(fig, "law_calibration")


def fig_pairs(rep):
    pr = rep.get("pairs") or []
    if not pr:
        return
    fig, ax = plt.subplots(figsize=(3.0, 2.2))
    for same, col, lab in ((False, S1, "cross-lab"), (True, S2, "same lab")):
        sub = [p for p in pr if (len(p) > 5 and bool(p[5]) == same)]
        if sub:
            ax.scatter([100 * p[3] for p in sub], [p[2] for p in sub], s=14, color=col, edgecolor="white", linewidth=0.5, label=lab)
    xs = np.array([100 * p[3] for p in pr])
    ys = np.array([p[2] for p in pr])
    if len(xs) > 2:
        b, a = np.polyfit(xs, ys, 1)
        g = np.linspace(xs.min(), xs.max(), 10)
        ax.plot(g, a + b * g, color=INK2, lw=0.8)
    ax.set_xlabel("pair mean accuracy (%)")
    ax.set_ylabel("error correlation φ")
    ax.legend(loc="upper left", fontsize=6)
    save(fig, "pairs")


def fig_ceilings(law):
    c = law.get("ceilings") or {}
    rows = [(k.split("|")[1], v) for k, v in c.items() if k.startswith("labs×cot|")]
    rows = [r for b in BENCH_ORDER for r in rows if r[0] == b]
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(3.5, 2.2))
    x = np.arange(len(rows))
    ax.scatter(x, [100 * v["observed"] for _, v in rows], s=16, color=S1, label="observed plurality", zorder=3)
    ax.scatter(x, [100 * v["ceiling"] for _, v in rows], s=16, marker="^", color=S2, label="ceiling A∞ (law)", zorder=3)
    ax.scatter(x, [100 * v["oracle"] for _, v in rows], s=16, marker="s", facecolor="white", edgecolor=INK2, label="oracle (any correct)", zorder=3)
    for i, (_, v) in enumerate(rows):
        ax.plot([i, i], [100 * v["observed"], 100 * v["oracle"]], color=GRID, lw=2, zorder=1)
    ax.set_xticks(x, [NICE[b] for b, _ in rows], rotation=55, ha="right")
    ax.set_ylabel("accuracy (%)")
    ax.legend(loc="lower left", fontsize=6)
    save(fig, "ceilings")


def main():
    rep = json.loads((DATA / (sys.argv[1] if len(sys.argv) > 1 else "report.json")).read_text(encoding="utf-8"))
    fig_neff_by_bench(rep)
    fig_pairs(rep)
    fig_decomposition(rep)
    reps = [("5 labs", rep)]
    ext = DATA / "report_all.json"
    if ext.exists():
        reps.append(("8 models, 6 labs", json.loads(ext.read_text(encoding="utf-8"))))
    fig_pool_size(reps)
    lp = DATA / "law_report.json"
    if lp.exists():
        law = json.loads(lp.read_text(encoding="utf-8"))
        fig_law(law)
        fig_ceilings(law)
    print("figures ->", OUT)


if __name__ == "__main__":
    main()
