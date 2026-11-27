import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_retrieval.tex"


def p_text(value):
    if value < 0.001:
        mantissa, exponent = f"{value:.1e}".split("e")
        return f"{mantissa}\\times 10^{{{int(exponent)}}}"
    return f"{value:.3g}"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "main_completion.json").read_text(encoding="utf-8"))
    retrieval = json.loads((DATA / "retrieval.json").read_text(encoding="utf-8"))["records"]
    macros = {"RetCalls": completion["attempted"], "RetHttpOk": completion["http_200"], "RetCostUsd": f"{completion['assumed_committed_usd_all_stages']:.2f}", "RetEmpty": sum(1 for r in retrieval.values() if not r["text"]), "RetSourceTitle": sum(r["source_title_retrieved"] for r in retrieval.values()), "RetKeyText": sum(r["key_text_in_retrieved"] for r in retrieval.values()), "RetCamoText": sum(r["camo_text_in_retrieved"] for r in retrieval.values())}
    for proposal, tag in (("camo", "Camo"), ("key", "Key"), ("rand", "Rand")):
        rate = analysis["rates"][f"R|{proposal}"]
        macros[f"Ret{tag}Acc"] = rate["accepted"]
        macros[f"Ret{tag}N"] = rate["n"] - rate["unresolved"]
        macros[f"Ret{tag}Rate"] = f"{100 * rate['accepted'] / (rate['n'] - rate['unresolved']):.1f}\\%"
    r1 = analysis["R1_camo_reduction_vs_bare"]
    r2 = analysis["R2_key_minus_camo"]
    macros.update({"RetROne": f"{r1['points']:.1f}", "RetROneCI": f"[{r1['ci95'][0]:.1f}, {r1['ci95'][1]:.1f}]", "RetRTwo": f"{r2['points']:.1f}", "RetRTwoCI": f"[{r2['ci95'][0]:.1f}, {r2['ci95'][1]:.1f}]"})
    for key, tag in (("R_key_vs_C_bare_key", "KeyBare"), ("R_camo_vs_C_bare_camo", "CamoBare"), ("R_key_vs_E_key", "KeyE")):
        item = analysis["comparisons"][key]
        macros[f"Ret{tag}Diff"] = f"{item['difference_points']:.1f}"
        macros[f"Ret{tag}CI"] = f"[{item['ci95_points'][0]:.1f}, {item['ci95_points'][1]:.1f}]"
        macros[f"Ret{tag}P"] = p_text(item["exact_mcnemar_p"])
    for split, tag in (("source_title_retrieved=True", "Hit"), ("source_title_retrieved=False", "Miss")):
        values = analysis["splits"][split]
        macros[f"Ret{tag}N"] = values["n"]
        macros[f"Ret{tag}Camo"] = values["R_camo"]
        macros[f"Ret{tag}Key"] = values["R_key"]
        macros[f"Ret{tag}BareCamo"] = values["C_bare_camo"]
        macros[f"Ret{tag}BareKey"] = values["C_bare_key"]
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_retrieval_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
