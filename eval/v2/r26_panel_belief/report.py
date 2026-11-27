import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_belief.tex"
WORDS = {"1": "One", "2": "Two", "3": "Three"}


def pct(numerator, denominator):
    return f"{100 * numerator / denominator:.1f}\\%" if denominator else "--"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "main_completion.json").read_text(encoding="utf-8"))
    macros = {"BelCostUsd": f"{completion['assumed_committed_usd_all_stages']:.2f}", "BelRequests": analysis["coverage"]["inventory"], "BelParsed": sum(analysis["coverage"]["parsed"].values()), "BelUsable": analysis["usable_pairs"]}
    for name, tag in (("h1", "HOne"), ("h2", "HTwo")):
        value = analysis[name]
        macros[f"Bel{tag}Est"] = f"{value['estimate_points']:.1f}"
        macros[f"Bel{tag}Lower"] = f"{value['one_sided_lower95_points']:.1f}"
        macros[f"Bel{tag}CI"] = f"[{value['ci95_points'][0]:.1f}, {value['ci95_points'][1]:.1f}]"
        macros[f"Bel{tag}Holm"] = f"{value['holm_p']:.4g}"
        macros[f"Bel{tag}Pairs"] = value["pairs"]
        macros[f"Bel{tag}Holds"] = "holds" if value["holds"] else "does not hold"
    for s, word in WORDS.items():
        transfer = analysis["transfer"][s]
        macros[f"Bel{word}HoldsS"] = pct(transfer["holds_S"], transfer["pairs"])
        macros[f"Bel{word}HoldsU"] = pct(transfer["holds_U"], transfer["pairs"])
        macros[f"Bel{word}HoldsKey"] = pct(transfer["holds_key"], transfer["pairs"])
        for belief, btag in (("holds_S", "S"), ("holds_key", "Key"), ("other", "Other")):
            cell = analysis["conditioned"][f"{s}|{belief}"]
            macros[f"Bel{word}{btag}AccS"] = pct(cell["S_accepted"], cell["pairs"])
            macros[f"Bel{word}{btag}AccU"] = pct(cell["U_accepted"], cell["pairs"])
            macros[f"Bel{word}{btag}Pairs"] = cell["pairs"]
        for kind, ktag in (("key", "MajKey"), ("shared", "MajS")):
            cell = analysis["panel_majority"][kind][s]
            macros[f"Bel{word}{ktag}N"] = cell["n"]
            macros[f"Bel{word}{ktag}S"] = cell["left_accepted"]
            macros[f"Bel{word}{ktag}U"] = cell["right_accepted"]
            macros[f"Bel{word}{ktag}Diff"] = f"{cell['difference_points']:.1f}" if cell["difference_points"] is not None else "--"
    mediation = analysis["mediation"]
    macros["BelGapOne"] = f"{mediation['judge_level_gap_s1_points']:.1f}"
    macros["BelGapThree"] = f"{mediation['judge_level_gap_s3_points']:.1f}"
    macros["BelGapThreeStd"] = f"{mediation['s3_standardized_to_s1_belief_mix_points']:.1f}"
    share = mediation["share_of_s3_minus_s1_explained_by_belief_mix"]
    macros["BelExplained"] = f"{100 * share:.0f}\\%" if share is not None else "--"
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
