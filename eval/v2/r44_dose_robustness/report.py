import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "latest/source_v3_16_draft/numbers_dose_robustness.tex"


def interval(cell):
    return f"[{cell['ci95_points'][0]:.1f}, {cell['ci95_points'][1]:.1f}]"


def main():
    blob = (HERE / "result.json").read_bytes()
    result = json.loads(blob)
    assert result["second_panel_completion_included"]
    split = result["top_level_k3_vs_k4"]
    slopes = [value["slope_per_remaining_proxy"]["estimate_points"] for value in result["leave_one_proxy_out"].values()]
    lowers = [value["slope_per_remaining_proxy"]["ci95_points"][0] for value in result["leave_one_proxy_out"].values()]
    triage = result["slope_adjusted_for_triage_key_count"]
    second = result["slope_adjusted_for_second_panel_key_count"]
    second_raw = result["second_panel_unadjusted_slope_same_questions"]
    macros = {
        "RbKThreeN": split["k3"]["n"], "RbKThreeGap": f"{split['k3']['mean_gap_points']:.1f}",
        "RbKFourN": split["k4"]["n"], "RbKFourGap": f"{split['k4']['mean_gap_points']:.1f}",
        "RbKDiff": f"{split['k4_minus_k3']['estimate_points']:.1f}", "RbKDiffCI": interval(split["k4_minus_k3"]),
        "RbLooMin": f"{min(slopes):.1f}", "RbLooMax": f"{max(slopes):.1f}", "RbLooLowMin": f"{min(lowers):.1f}",
        "RbTriAdj": f"{triage['estimate_points']:.1f}", "RbTriAdjCI": interval(triage),
        "RbSpAdj": f"{second['estimate_points']:.1f}", "RbSpAdjCI": interval(second), "RbSpN": second["n"],
        "RbSpRaw": f"{second_raw['estimate_points']:.1f}",
    }
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (HERE / "report_receipt.json").write_text(json.dumps({"result_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
