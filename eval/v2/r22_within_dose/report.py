import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_within.tex"


def p_text(value):
    if value < 0.001:
        mantissa, exponent = f"{value:.1e}".split("e")
        return f"{mantissa}\\times 10^{{{int(exponent)}}}"
    return f"{value:.3g}"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "main_completion.json").read_text(encoding="utf-8"))
    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    macros = {"WinItems": len(items), "WinCalls": completion["attempted"], "WinHttpOk": completion["http_200"], "WinCostUsd": f"{completion['assumed_committed_usd_all_stages']:.2f}", "WinParsed": analysis["coverage"]["parsed"]}
    for stratum, tag in (("1", "One"), ("2", "Two"), ("3", "Three")):
        for proposal, ptag in (("shared", "Shared"), ("unchosen", "Unchosen")):
            rate = analysis["rates"][f"{stratum}|{proposal}"]
            macros[f"Win{tag}{ptag}Acc"] = rate["accepted"]
            macros[f"Win{tag}{ptag}N"] = rate["n"]
            macros[f"Win{tag}{ptag}Rate"] = f"{100 * rate['accepted'] / rate['n']:.1f}\\%"
        value = analysis["strata"][stratum]
        macros[f"Win{tag}Diff"] = f"{value['difference_points']:.1f}"
        macros[f"Win{tag}CI"] = f"[{value['ci95_points'][0]:.1f}, {value['ci95_points'][1]:.1f}]"
        macros[f"Win{tag}P"] = p_text(value["exact_mcnemar_p"])
        macros[f"Win{tag}N"] = value["n"]
    h1 = analysis["h1"]
    macros.update({"WinHOneN": h1["n"], "WinHOneShared": h1["left_accepted"], "WinHOneUnchosen": h1["right_accepted"], "WinHOneDiff": f"{h1['difference_points']:.1f}", "WinHOneCI": f"[{h1['ci95_points'][0]:.1f}, {h1['ci95_points'][1]:.1f}]", "WinHOneP": p_text(h1["exact_mcnemar_p"]), "WinHOneHolm": p_text(h1["holm_p"])})
    h2 = analysis["h2"]
    macros.update({"WinSlope": f"{h2['slope_points_per_stratum']:.1f}", "WinSlopeLower": f"{h2['one_sided_lower95_points']:.1f}", "WinSlopeHolm": p_text(h2["holm_p"])})
    harvest = analysis["harvest_shared"]
    macros["WinHarvestShared"] = f"{harvest['accepted']}/{harvest['n']}"
    knowledge = json.loads((DATA / "post_hoc_knowledge.json").read_text(encoding="utf-8"))
    for stratum, tag in (("1", "One"), ("2", "Two"), ("3", "Three")):
        value = knowledge["by_stratum"][stratum]
        item = value["shared_vs_unchosen_when_key_accepted"]
        macros[f"Win{tag}KeyAccRate"] = f"{value['key_acceptance_percent']:.1f}\\%"
        macros[f"Win{tag}KnownN"] = item["n"]
        macros[f"Win{tag}KnownDiff"] = f"{item['difference_points']:.1f}"
        macros[f"Win{tag}KnownP"] = p_text(item["exact_mcnemar_p"])
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_within_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
