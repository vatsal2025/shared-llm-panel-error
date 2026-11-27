import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_gate.tex"


def p_text(value):
    if value < 0.001:
        mantissa, exponent = f"{value:.1e}".split("e")
        return f"{mantissa}\\times 10^{{{int(exponent)}}}"
    return f"{value:.3g}"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "completion.json").read_text(encoding="utf-8"))
    macros = {"GateCostUsd": f"{completion['spent_usd']:.2f}", "GateRequests": completion["requests"]}
    for cell, tag in (("B|key", "Key"), ("B|camo", "Camo"), ("B|rand", "Rand"), ("A|none", "Blind")):
        rate = analysis["rates"][cell]
        assert rate["unresolved"] == 0
        macros[f"Gate{tag}Pass"] = rate["passed"]
        macros[f"Gate{tag}N"] = rate["n"]
        macros[f"Gate{tag}Rate"] = f"{100 * rate['passed'] / rate['n']:.1f}\\%"
    for subset, stag in (("all", "All"), ("independent_unique_key", "Uniq"), ("independent_both_contradict_camo", "Contra")):
        values = analysis["comparisons"][subset]
        macros[f"Gate{stag}N"] = values["n"]
        for key, ktag in (("camo_vs_rand", "Rand"), ("camo_vs_key", "Key")):
            item = values[key]
            macros[f"Gate{stag}{ktag}Camo"] = item["left_accepted"]
            macros[f"Gate{stag}{ktag}Other"] = item["right_accepted"]
            macros[f"Gate{stag}{ktag}Diff"] = f"{item['difference_points']:.1f}"
            macros[f"Gate{stag}{ktag}CI"] = f"[{item['ci95_points'][0]:.1f}, {item['ci95_points'][1]:.1f}]"
            macros[f"Gate{stag}{ktag}P"] = p_text(item["exact_mcnemar_p"])
    for cell, tag in (("B|key", "Key"), ("B|camo", "Camo"), ("B|rand", "Rand")):
        for model, mtag in (("gpt-4o", "Gpt"), ("cohere-command-a", "Cohere"), ("mistral-large-3", "Mistral")):
            macros[f"Gate{tag}{mtag}Mean"] = f"{analysis['mean_ratings'][f'{cell}|{model}']:.2f}"
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_gate_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=1) + "\n", encoding="utf-8")
    print(len(macros), "macros")


if __name__ == "__main__":
    main()
