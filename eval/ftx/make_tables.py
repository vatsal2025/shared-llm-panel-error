from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OUT = ROOT.parent.parent / "paper" / "tables.tex"

NICE = {"gsm8k": "GSM8K", "mmlu": "MMLU", "strategyqa": "StrategyQA", "commonsenseqa": "CommonsenseQA",
        "anli": "ANLI", "gpqa_diamond": "GPQA-Diamond", "mmlu_pro": "MMLU-Pro", "math500": "MATH-500",
        "aime": "AIME 24/25", "bbh": "BBH", "musr": "MuSR", "livebench": "LiveBench", "fresh2026": "Fresh-2026",
        "ALL": "All", "ALL-classic": "Classic (5)", "ALL-modern": "Modern (8)"}
ORDER = ["gsm8k", "mmlu", "strategyqa", "commonsenseqa", "anli", "gpqa_diamond", "mmlu_pro", "math500",
         "aime", "bbh", "musr", "livebench", "fresh2026", "ALL-classic", "ALL-modern", "ALL"]
SHORT = {"gpt-5-4": "GPT-5.4", "deepseek-v3-2": "DS-V3.2", "kimi-k2-6": "Kimi-K2.6", "grok-4": "Grok-4",
         "llama-3-3-70b": "Llama-3.3", "mai-thinking-1": "MAI-T1"}


def pct(x):
    return f"{100 * x:.1f}"


def core_table(rep):
    core = rep["core"]
    models = list(core["ALL"]["acc"].keys())
    lines = [r"\begin{table*}[t]", r"\centering",
             r"\caption{Five-lab chain-of-thought pool. Accuracy (\%) per model, plurality, any-correct oracle, mean pairwise error correlation $\bar\phi$, effective votes $\neff$ with bootstrap 95\% CI, and observed vs independence-predicted rate at which all five are wrong.}",
             r"\label{tab:core}", r"\small",
             r"\begin{tabular}{@{}l r " + "r" * len(models) + r" r r r r r@{}}", r"\toprule",
             "Benchmark & $N$ & " + " & ".join(SHORT.get(m, m) for m in models) + r" & Plur. & Oracle & $\bar\phi$ & $\neff$ [95\% CI] & All-wrong obs / indep. \\",
             r"\midrule"]
    for b in ORDER:
        if b not in core:
            continue
        r = core[b]
        if b == "ALL-classic":
            lines.append(r"\midrule")
        lo, hi = r["ci"]
        lines.append(f"{NICE[b]} & {r['n']} & " + " & ".join(pct(r['acc'][m]) for m in models)
                     + f" & {pct(r['plurality'])} & {pct(r['oracle'])} & {r['phi']:.3f} & {r['n_eff']:.2f} [{lo:.2f}, {hi:.2f}]"
                     + f" & {100*r['all_wrong']:.2f}\\% / {100*r['indep']:.4f}\\% \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}", ""]
    return "\n".join(lines)


def decomp_table(rep):
    d = rep.get("decomposition_subset") or {}
    if not d:
        return ""
    lines = [r"\begin{table}[t]", r"\centering",
             r"\caption{Independence decomposition: every ensemble has five voters, on the same 1{,}223 questions. Within-model ensembles vary only the sample or the reasoning method; cross-lab ensembles vary the lab.}",
             r"\label{tab:decomp}", r"\small", r"\begin{tabular}{@{}l r r r@{}}", r"\toprule",
             r"Ensemble (5 voters) & Plur. & $\bar\phi$ & $\neff$ \\", r"\midrule"]
    for k, v in d.items():
        name = k.replace("×", r"$\times$")
        for m, s in SHORT.items():
            name = name.replace(m, s)
        ci = v.get("ci")
        ne = f"{v['n_eff']:.2f}" + (f" [{ci[0]:.2f}, {ci[1]:.2f}]" if ci else "")
        lines.append(f"{name} & {pct(v['plurality'])} & {v['phi']:.3f} & {ne} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    return "\n".join(lines)


def baselines_table(rep):
    b = rep.get("baselines") or {}
    names = {"best-single SC@5 (cross-fitted)": "Best single model, SC@5 (cross-fitted)",
             "all-sample plurality 5×5": r"All-sample plurality, 5 labs $\times$ 5",
             "debate": "Debate, 2 rounds", "moa": "Mixture-of-agents", "perm": "Option permutation",
             "pot": "Program execution (PoT)"}
    calls = {"best-single SC@5 (cross-fitted)": 5, "all-sample plurality 5×5": 25, "debate": 10, "moa": 6, "perm": 5, "pot": 5}
    lines = [r"\begin{table}[t]", r"\centering",
             r"\caption{Methods against five-lab plurality on the same questions (paired bootstrap, Holm-adjusted across the family).}",
             r"\label{tab:baselines}", r"\small", r"\begin{tabular}{@{}l r r r r r@{}}", r"\toprule",
             r"Method & Calls & $N$ & Acc. & $\Delta$ pp [95\% CI] & Holm $p$ \\", r"\midrule"]
    for k, v in b.items():
        p = v["holm"]
        ps = "$<10^{-4}$" if p < 1e-4 else f"{p:.3f}"
        lines.append(f"{names.get(k, k)} & {calls.get(k, '')} & {v['n']} & {pct(v['acc'])} & {v['delta']:+.2f} [{v['ci'][0]:+.2f}, {v['ci'][1]:+.2f}] & {ps} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    return "\n".join(lines)


def main():
    rep = json.loads((DATA / "report.json").read_text(encoding="utf-8"))
    OUT.write_text(core_table(rep) + "\n" + decomp_table(rep) + "\n" + baselines_table(rep), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
