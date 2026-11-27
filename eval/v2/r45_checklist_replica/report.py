import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_checklist.tex"
LABELS = {"key": "Key", "shared": "S", "unchosen": "U"}
SCOPES = {"all": "All", "harvest": "Harv", "stratum_1": "One", "stratum_2": "Two", "stratum_3": "Three"}
RULES = {"majority": "", "unanimous": "Unan", "any": "Any", "high_any": "High"}
MODELS = {"gpt-4o": "Gpt", "deepseek-v4-flash": "Ds", "grok-4": "Grok"}


def sci(value):
    if value >= 0.001:
        return f"{value:.2g}"
    mantissa, exponent = f"{value:.1e}".split("e")
    return f"{mantissa}\\times 10^{{{int(exponent)}}}"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "completion.json").read_text(encoding="utf-8"))
    macros = {"CkCostUsd": f"{completion['spent_usd']:.2f}", "CkRequests": completion["requests"]}
    for model, tag in MODELS.items():
        macros[f"CkParsed{tag}"] = analysis["coverage"][model]
    t1 = analysis["C1"]
    macros.update({"CkCOneDiff": f"{t1['difference_points']:.1f}", "CkCOneCI": f"[{t1['ci95_points'][0]:.1f}, {t1['ci95_points'][1]:.1f}]", "CkCOneHolm": sci(t1["holm_p"]), "CkCOneHolds": "holds" if t1["holds"] else "does not hold", "CkN": t1["n"]})
    t2 = analysis["C2"]
    macros.update({"CkCTwoSlope": f"{t2['slope_points']:.1f}", "CkCTwoLower": f"{t2['one_sided_lower95_points']:.1f}", "CkCTwoHolm": sci(t2["holm_p"]), "CkCTwoHolds": "holds" if t2["holds"] else "does not hold"})
    for rule, rtag in RULES.items():
        for scope, stag in SCOPES.items():
            cell = analysis["escape_counts"][f"{rule}|{scope}"]
            for label, ltag in LABELS.items():
                macros[f"Ck{rtag}Esc{ltag}{stag}"] = f"{100 * cell[label] / cell['n']:.1f}\\%"
            if rule == "majority":
                macros[f"CkN{stag}"] = cell["n"]
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
