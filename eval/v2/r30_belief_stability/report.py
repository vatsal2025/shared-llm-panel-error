import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_stable.tex"
WORDS = {"1": "One", "2": "Two", "3": "Three"}


def pct(numerator, denominator):
    return f"{100 * numerator / denominator:.1f}\\%" if denominator else "--"


def ci(value):
    return f"[{value[0]:.1f}, {value[1]:.1f}]"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "main_completion.json").read_text(encoding="utf-8"))
    coverage = analysis["coverage"]
    macros = {"StCostUsd": f"{completion['assumed_committed_usd_all_stages']:.2f}", "StRequests": coverage["inventory"], "StOk": coverage["http_200"], "StPairs": coverage["redrawn_pairs"], "StComplete": coverage["complete_pairs"]}
    for name, tag in (("R1", "ROne"), ("R2", "RTwo")):
        value = analysis[name]
        macros[f"St{tag}Est"] = f"{value['estimate_points']:.1f}"
        macros[f"St{tag}CI"] = ci(value["ci95_points"])
        macros[f"St{tag}Lower"] = f"{value['one_sided_lower95_points']:.1f}"
        macros[f"St{tag}Holm"] = f"{value['holm_p']:.4g}"
        macros[f"St{tag}Pairs"] = value["pairs"]
        macros[f"St{tag}Holds"] = "holds" if value["holds"] else "does not hold"
    for name, tag in (("R1", "ROne"), ("R2", "RTwo")):
        value = analysis["sensitivity_modal"][name]
        macros[f"StModal{tag}Est"] = f"{value['estimate_points']:.1f}"
        macros[f"StModal{tag}CI"] = ci(value["ci95_points"])
    for s, word in WORDS.items():
        cell = analysis["misclassification"][f"{s}|first_key"]
        macros[f"St{word}FlipRate"] = pct(cell["later_s"], cell["pairs"])
        for kind, ktag in (("stable_key", "Key"), ("stable_not_s", "NotS")):
            cell = analysis["conditioned"][f"{s}|{kind}"]
            macros[f"St{word}{ktag}AccS"] = pct(cell["S_accepted"], cell["pairs"])
            macros[f"St{word}{ktag}AccU"] = pct(cell["U_accepted"], cell["pairs"])
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
