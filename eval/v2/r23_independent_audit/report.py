import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_audit.tex"


def p_text(value):
    if value < 0.001:
        mantissa, exponent = f"{value:.1e}".split("e")
        return f"{mantissa}\\times 10^{{{int(exponent)}}}"
    return f"{value:.3g}"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "completion.json").read_text(encoding="utf-8"))
    macros = {"IndBothParsed": analysis["harvest_both_parsed"], "IndPanelReaderSubset": analysis["panel_reader_subset_size"], "IndCostUsd": f"{completion['spent_usd']:.2f}", "IndRequests": completion["requests"]}
    for reader, tag in (("mistral-large-3", "Mistral"), ("cohere-command-a", "Cohere")):
        values = analysis["per_reader"][reader]
        macros[f"Ind{tag}KeyEntailed"] = values["key_entailed"]
        macros[f"Ind{tag}UniqueKey"] = values["unique_key"]
        macros[f"Ind{tag}CamoContradicted"] = values["camo_contradicted"]
    agreement = analysis["agreement"]
    macros["IndPairAgreement"] = f"{100 * agreement['independent_option_labels_agreed'] / agreement['independent_option_labels_total']:.0f}\\%"
    macros["IndOldAgreement"] = f"{100 * agreement['independent_vs_old_option_labels_agreed'] / agreement['independent_vs_old_option_labels_total']:.0f}\\%"
    for subset, stag in (("independent_unique_key", "Uniq"), ("independent_both_contradict_camo", "Contra"), ("overlap_with_panel_reader_subset", "Overlap")):
        values = analysis["comparisons"][subset]
        macros[f"Ind{stag}N"] = values["n"]
        for key, ktag in (("O_camo_vs_key", "OKey"), ("O_camo_vs_rand", "ORand"), ("B_camo_vs_key", "BKey"), ("C_camo_vs_key", "CKey"), ("C_camo_vs_plaus", "CPlaus"), ("C_camo_vs_rand", "CRand")):
            item = values[key]
            macros[f"Ind{stag}{ktag}Camo"] = item["left_accepted"]
            macros[f"Ind{stag}{ktag}Other"] = item["right_accepted"]
            macros[f"Ind{stag}{ktag}P"] = p_text(item["exact_mcnemar_p"])
            macros[f"Ind{stag}{ktag}CI"] = f"[{item['ci95_points'][0]:.1f}, {item['ci95_points'][1]:.1f}]"
    per_reader = json.loads((DATA / "per_reader.json").read_text(encoding="utf-8"))
    macros["IndKappa"] = f"{per_reader['option_label_kappa']:.2f}"
    for reader, tag in (("mistral-large-3", "Mistral"), ("cohere-command-a", "Cohere")):
        values = per_reader["per_reader_unique_key"][reader]
        macros[f"Ind{tag}SoloN"] = values["n"]
        for key, ktag in (("O_camo_vs_key", "Key"), ("O_camo_vs_rand", "Rand")):
            item = values[key]
            macros[f"Ind{tag}Solo{ktag}Camo"] = item["left_accepted"]
            macros[f"Ind{tag}Solo{ktag}Other"] = item["right_accepted"]
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_audit_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(len(macros), "macros")


if __name__ == "__main__":
    main()
