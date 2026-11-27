import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "latest/source_v3_16_draft/numbers_posthoc.tex"


def ci(value):
    return f"[{value[0]:.1f}, {value[1]:.1f}]"


def main():
    draw = json.loads((HERE / "result.json").read_text(encoding="utf-8"))
    dose = json.loads((ROOT / "eval/v2/r31_dose_difficulty/result.json").read_text(encoding="utf-8"))
    key = draw["contrasts"]["camo_minus_key"]
    rand = draw["contrasts"]["camo_minus_rand"]
    singles = [value["estimate_points"] for value in key["single_collection"].values()]
    macros = {
        "DvKeyEst": f"{key['two_stage']['estimate_points']:.1f}",
        "DvKeyCI": ci(key["two_stage"]["ci95_points"]),
        "DvKeyLow": f"{min(singles):.1f}",
        "DvKeyHigh": f"{max(singles):.1f}",
        "DvRandEst": f"{rand['two_stage']['estimate_points']:.1f}",
        "DvRandCI": ci(rand["two_stage"]["ci95_points"]),
        "DvInflation": f"{max(key['width_inflation'], rand['width_inflation']):.2f}",
        "DdAdjEst": f"{dose['slope_adjusted_for_panel_key_count']['estimate_points']:.1f}",
        "DdAdjCI": ci(dose["slope_adjusted_for_panel_key_count"]["ci95_points"]),
        "DdRawEst": f"{dose['unadjusted_slope']['estimate_points']:.1f}",
        "DdNhAdjEst": f"{dose['non_harvest_slope_adjusted_for_panel_key_count']['estimate_points']:.1f}",
        "DdNhAdjCI": ci(dose["non_harvest_slope_adjusted_for_panel_key_count"]["ci95_points"]),
        "DdNhN": dose["non_harvest_slope_adjusted_for_panel_key_count"]["n"],
        "DdTopHarvest": dose["counts_by_stratum_and_harvest"]["3|harvest"],
        "DdTopN": dose["counts_by_stratum_and_harvest"]["3|harvest"] + dose["counts_by_stratum_and_harvest"].get("3|other", 0),
    }
    for stratum, word in (("1", "One"), ("2", "Two"), ("3", "Three")):
        cell = dose["cells_stratum_by_panel_key_count"][f"{stratum}|5"]
        macros[f"DdAllKnow{word}"] = f"{cell['mean_d_points']:.1f}"
        macros[f"DdAllKnow{word}N"] = cell["n"]
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (HERE / "report_receipt.json").write_text(json.dumps({"numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
