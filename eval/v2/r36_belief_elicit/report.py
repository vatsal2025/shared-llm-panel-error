import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_elicit.tex"
WORDS = {"1": "One", "2": "Two", "3": "Three"}


def ci(value):
    return f"[{value[0]:.1f}, {value[1]:.1f}]"


def pct(value):
    return f"{100 * value:.1f}\\%"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "main_completion.json").read_text(encoding="utf-8"))
    e1 = analysis["E1"]
    e2 = analysis["E2"]
    macros = {"ElCostUsd": f"{completion['assumed_committed_usd_all_stages']:.2f}", "ElRequests": analysis["coverage"]["inventory"], "ElOk": analysis["coverage"]["http_200"], "ElValid": sum(analysis["coverage"]["valid"].values()), "ElUsable": analysis["usable_pairs"], "ElEOneEst": f"{e1['estimate_points']:.1f}", "ElEOneCI": ci(e1["ci95_points"]), "ElEOnePairs": e1["pairs"], "ElEOneHolds": "holds" if e1["holds"] else "does not hold", "ElETwoEst": f"{e2['estimate_points']:.1f}", "ElETwoCI": ci(e2["ci95_points"]), "ElETwoHolds": "holds" if e2["holds"] else "does not hold"}
    for s, word in WORDS.items():
        cell = analysis["by_stratum"][s]
        macros[f"El{word}PS"] = pct(cell["mean_pS"])
        macros[f"El{word}PU"] = pct(cell["mean_pU"])
        low = analysis["delta_le_zero_by_stratum"][s]
        macros[f"El{word}LowN"] = low["pairs"]
        macros[f"El{word}LowS"] = low["S_accepted"]
        macros[f"El{word}LowU"] = low["U_accepted"]
    high = analysis["delta_bins"]["delta_gt_30"]
    macros["ElHighN"] = high["pairs"]
    macros["ElHighS"] = high["S_accepted"]
    macros["ElHighU"] = high["U_accepted"]
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
