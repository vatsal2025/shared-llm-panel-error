import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_doseaudit.tex"
WORDS = {"1": "One", "2": "Two", "3": "Three"}


def sci(value):
    if value >= 0.001:
        return f"{value:.2g}"
    mantissa, exponent = f"{value:.1e}".split("e")
    return f"{mantissa}\\times 10^{{{int(exponent)}}}"


def pct(numerator, denominator):
    return f"{100 * numerator / denominator:.1f}\\%" if denominator else "--"


def ci(value):
    return f"[{value[0]:.1f}, {value[1]:.1f}]"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    completion = json.loads((DATA / "completion.json").read_text(encoding="utf-8"))
    k1 = analysis["K1"]
    k2 = analysis["K2"]
    macros = {
        "DaCostUsd": f"{completion['spent_usd']:.2f}",
        "DaRequests": completion["requests"],
        "DaAudited": analysis["both_parsed"],
        "DaClear": analysis["clear_key"],
        "DaContra": analysis["shared_contradicted"],
        "DaKOneDiff": f"{k1['difference_points']:.1f}",
        "DaKOneCI": ci(k1["ci95_points"]),
        "DaKOneHolm": sci(k1["holm_p"]),
        "DaKTwoEst": f"{k2['estimate_points']:.1f}",
        "DaKTwoCI": ci(k2["ci95_points"]),
        "DaKTwoLower": f"{k2['one_sided_lower95_points']:.1f}",
        "DaContraDiff": f"{analysis['contradicted']['K1']['difference_points']:.1f}",
        "DaContraSlope": f"{analysis['contradicted']['K2']['estimate_points']:.1f}",
        "DaAdjEst": f"{analysis['slope_adjusted_for_clear_key']['estimate_points']:.1f}",
        "DaAdjCI": ci(analysis["slope_adjusted_for_clear_key"]["ci95_points"]),
        "DaHolds": "hold" if k1["holds"] and k2["holds"] else "do not both hold",
    }
    for s, word in WORDS.items():
        share = analysis["share_by_stratum"][s]
        macros[f"Da{word}ClearShare"] = pct(share["clear_key"], share["audited"])
        cell = analysis["clear_by_stratum"][s]
        macros[f"Da{word}AccS"] = pct(cell["left_accepted"], cell["n"])
        macros[f"Da{word}AccU"] = pct(cell["right_accepted"], cell["n"])
        macros[f"Da{word}N"] = cell["n"]
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
