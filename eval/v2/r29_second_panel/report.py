import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_second.tex"
WORDS = {"1": "One", "2": "Two", "3": "Three"}
JUDGES = {"gpt-4o": "Gpt", "mistral-large-3": "Mistral", "cohere-command-a": "Cohere"}


def sci(value):
    if value >= 0.001:
        return f"{value:.2g}"
    mantissa, exponent = f"{value:.1e}".split("e")
    return f"{mantissa}\\times 10^{{{int(exponent)}}}"


def pct(numerator, denominator):
    return f"{100 * numerator / denominator:.1f}\\%" if denominator else "--"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    stop = json.loads((DATA / "stop_record.json").read_text(encoding="utf-8"))
    coverage = analysis["coverage"]
    macros = {"SecCostUsd": f"{stop['assumed_committed_usd']:.2f}", "SecRequests": coverage["inventory"], "SecAdmitted": coverage["admitted"], "SecOk": coverage["http_200"], "SecParsed": sum(coverage["parsed"].values()), "SecUsable": analysis["usable_pairs"], "SecMinutes": f"{(stop['last_admission_at'] - stop['started_at']) / 60:.1f}", "SecDeadlineMinutes": f"{(stop['deadline'] - stop['started_at']) / 60:.0f}"}
    for name, tag in (("D1", "DOne"), ("D2", "DTwo"), ("B1", "BOne"), ("B2", "BTwo")):
        value = analysis[name]
        estimate = value.get("estimate_points", value.get("difference_points"))
        macros[f"Sec{tag}Est"] = f"{estimate:.1f}"
        if "one_sided_lower95_points" in value:
            macros[f"Sec{tag}Lower"] = f"{value['one_sided_lower95_points']:.1f}"
        if "ci95_points" in value:
            macros[f"Sec{tag}CI"] = f"[{value['ci95_points'][0]:.1f}, {value['ci95_points'][1]:.1f}]"
        macros[f"Sec{tag}Holm"] = sci(value["holm_p"])
        macros[f"Sec{tag}N"] = value.get("n", value.get("pairs"))
        macros[f"Sec{tag}Holds"] = "holds" if value["holds"] else "does not hold"
    macros["SecBOneQuestions"] = analysis["B1"]["questions"]
    macros["SecBTwoQuestions"] = analysis["B2"]["questions"]
    for s, word in WORDS.items():
        shared = analysis["rates"][f"{s}|shared"]
        unchosen = analysis["rates"][f"{s}|unchosen"]
        macros[f"Sec{word}AccS"] = pct(shared["accepted"], shared["n"])
        macros[f"Sec{word}AccU"] = pct(unchosen["accepted"], unchosen["n"])
        transfer = analysis["transfer"][s]
        macros[f"Sec{word}HoldsS"] = pct(transfer["holds_S"], transfer["pairs"])
        macros[f"Sec{word}HoldsU"] = pct(transfer["holds_U"], transfer["pairs"])
        cell = analysis["conditioned"][f"{s}|holds_key"]
        macros[f"Sec{word}KeyAccS"] = pct(cell["S_accepted"], cell["pairs"])
        macros[f"Sec{word}KeyAccU"] = pct(cell["U_accepted"], cell["pairs"])
    for model, tag in JUDGES.items():
        judge = analysis["per_judge"][model]
        macros[f"Sec{tag}Slope"] = f"{judge['dose_slope_points']:.1f}"
        macros[f"Sec{tag}KeyGap"] = f"{judge['b2_mean_points']:.1f}"
        macros[f"Sec{tag}Pairs"] = judge["pairs"]
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
