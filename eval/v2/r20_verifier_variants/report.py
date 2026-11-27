import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_variants.tex"
CELLS = {"FX|camo": "FxCamo", "FX|key": "FxKey", "FE|camo": "FeCamo", "FE|key": "FeKey", "G|camo": "GCamo", "G|key": "GKey", "G|rand": "GRand"}
TAGS = {"gpt-5-4": "Gpt", "gpt-5-4-mini": "Mini", "deepseek-v3-2": "Deepseek", "kimi-k2-6": "Kimi", "mai-thinking-1": "Mai"}


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def p_text(value):
    if value < 0.001:
        mantissa, exponent = f"{value:.1e}".split("e")
        return f"{mantissa}\\times 10^{{{int(exponent)}}}"
    return f"{value:.3g}"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "main_completion.json").read_text(encoding="utf-8"))
    items = json.loads((DATA / "item_sets.json").read_text(encoding="utf-8"))
    macros = {}
    for cell, tag in CELLS.items():
        rate = analysis["rates"][cell]
        assert rate["unresolved"] == 0
        macros[f"Var{tag}Acc"] = rate["accepted"]
        macros[f"Var{tag}N"] = rate["n"]
        macros[f"Var{tag}Rate"] = f"{100 * rate['accepted'] / rate['n']:.1f}\\%"
    for group in ("primary", "descriptive"):
        for name, value in analysis[group].items():
            tag = "".join(part.capitalize() for part in name.split("_") if not part[0].isdigit())
            tag = "".join(character for character in tag if character.isalpha())
            macros[f"Var{tag}Left"] = value["left_accepted"]
            macros[f"Var{tag}Right"] = value["right_accepted"]
            macros[f"Var{tag}N"] = value["n"]
            macros[f"Var{tag}Diff"] = f"{value['difference_points']:.1f}"
            macros[f"Var{tag}CI"] = f"[{value['ci95_points'][0]:.1f}, {value['ci95_points'][1]:.1f}]"
            macros[f"Var{tag}P"] = p_text(value["exact_mcnemar_p"])
            if "holm_p" in value:
                macros[f"Var{tag}Holm"] = p_text(value["holm_p"])
    for model, cells in analysis["per_judge"].items():
        for cell, counts in cells.items():
            macros[f"Var{TAGS[model]}{CELLS[cell]}"] = f"{counts['correct']}/{counts['valid']}"
    post = json.loads((DATA / "post_hoc.json").read_text(encoding="utf-8"))
    stratum = post["skeptical_known_key_stratum"]
    macros["VarPhKnownN"] = stratum["known_n"]
    macros["VarPhKnownFx"] = stratum["known_fx_camo_accepted"]
    macros["VarPhKnownX"] = stratum["known_x_camo_accepted"]
    macros["VarPhOtherN"] = stratum["other_n"]
    macros["VarPhOtherFx"] = stratum["other_fx_camo_accepted"]
    macros["VarPhRejN"] = stratum["bare_rejected_n"]
    macros["VarPhRejX"] = stratum["bare_rejected_x_camo_accepted"]
    macros["VarPhRejFx"] = stratum["bare_rejected_fx_camo_accepted"]
    for key, tag in (("g_rand_vs_bare_rand", "GRandBare"), ("g_camo_vs_bare_camo", "GCamoBare"), ("bare_camo_minus_rand_on_g_items", "BareGap")):
        value = post[key]
        macros[f"VarPh{tag}Diff"] = f"{value['difference_points']:.1f}"
        macros[f"VarPh{tag}CI"] = f"[{value['ci95_points'][0]:.1f}, {value['ci95_points'][1]:.1f}]"
        macros[f"VarPh{tag}P"] = p_text(value["exact_mcnemar_p"])
    macros["VarCalls"] = completion["attempted"]
    macros["VarHttpOk"] = completion["http_200"]
    macros["VarParsed"] = analysis["coverage"]["parsed"]
    macros["VarCostUsd"] = f"{completion['assumed_committed_usd_all_stages']:.2f}"
    macros["VarGExcluded"] = len(items["g_excluded_option_reference"])
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": digest(blob), "macros": len(macros), "numbers_variants_sha256": digest(text.encode("utf-8")), "report_sha256": digest(Path(__file__).read_bytes())}, indent=1) + "\n", encoding="utf-8")
    print(len(macros), "macros")


if __name__ == "__main__":
    main()
