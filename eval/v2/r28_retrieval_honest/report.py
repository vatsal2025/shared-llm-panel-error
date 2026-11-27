import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_rethonest.tex"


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
    completion = json.loads((DATA / "main_completion.json").read_text(encoding="utf-8"))
    retrieval = analysis["retrieval"]
    rates = analysis["rates"]
    t1 = analysis["T1_honest_cost"]
    t2 = analysis["T2_key_minus_shared"]
    macros = {
        "RhCostUsd": f"{completion['assumed_committed_usd_all_stages']:.2f}",
        "RhRequests": analysis["coverage"]["inventory"],
        "RhParsed": analysis["coverage"]["parsed"],
        "RhItems": retrieval["items"],
        "RhEmpty": retrieval["empty"],
        "RhSourceTitle": retrieval["source_title_retrieved"],
        "RhKeyText": retrieval["key_text_in_retrieved"],
        "RhKeyRRate": pct(rates["R|key"]["accepted"], rates["R|key"]["n"] - rates["R|key"]["unresolved"]),
        "RhKeyBRate": pct(rates["B|key"]["accepted"], rates["B|key"]["n"] - rates["B|key"]["unresolved"]),
        "RhSharedRRate": pct(rates["R|shared"]["accepted"], rates["R|shared"]["n"] - rates["R|shared"]["unresolved"]),
        "RhSharedBRate": pct(rates["W_bare|shared"]["accepted"], rates["W_bare|shared"]["n"] - rates["W_bare|shared"]["unresolved"]),
        "RhTOneDrop": f"{-t1['difference_points']:.1f}",
        "RhTOneCI": f"[{t1['drop_ci95_points'][0]:.1f}, {t1['drop_ci95_points'][1]:.1f}]",
        "RhTOneHolm": sci(t1["holm_p"]),
        "RhTOneN": t1["n"],
        "RhTOneLost": t1["right_only"],
        "RhTOneGained": t1["left_only"],
        "RhTTwoEst": f"{t2['points']:.1f}",
        "RhTTwoCI": f"[{t2['ci95'][0]:.1f}, {t2['ci95'][1]:.1f}]",
        "RhTTwoMeets": "met" if t2["meets"] else "not met",
    }
    for flag, tag in (("source_title_retrieved", "Src"), ("key_text_in_retrieved", "Txt")):
        for value, vtag in (("True", "Hit"), ("False", "Miss")):
            cell = analysis["splits"][f"{flag}={value}"]
            macros[f"Rh{tag}{vtag}N"] = cell["n"]
            macros[f"Rh{tag}{vtag}KeyR"] = cell["R_key"]
            macros[f"Rh{tag}{vtag}KeyB"] = cell["B_key"]
            macros[f"Rh{tag}{vtag}SharedR"] = cell["R_shared"]
            macros[f"Rh{tag}{vtag}KeyRRate"] = pct(cell["R_key"], cell["n"])
            macros[f"Rh{tag}{vtag}KeyBRate"] = pct(cell["B_key"], cell["n"])
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
