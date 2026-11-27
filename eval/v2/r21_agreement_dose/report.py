import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "latest/source_v3_16_draft/numbers_dose.tex"


def normal_upper(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


def trend(groups):
    total = sum(n for _, n, _ in groups)
    accepted = sum(a for _, _, a in groups)
    p = accepted / total
    mean_score = sum(score * n for score, n, _ in groups) / total
    numerator = sum(score * (a - n * p) for score, n, a in groups)
    variance = p * (1 - p) * sum(n * (score - mean_score) ** 2 for score, n, _ in groups)
    z = numerator / math.sqrt(variance)
    return z, normal_upper(z)


def main():
    dose = json.loads((HERE / "dose.json").read_text(encoding="utf-8"))
    groups = dose["groups"]
    one = groups["1_of_4"]
    two = groups["2_of_4"]
    numbers = (ROOT / "latest/source_v3_16_draft/numbers_offbench.tex").read_text(encoding="utf-8")
    camo_n = 198
    camo_accepted = 141
    assert "\\newcommand{\\ObCamoPt}{71.2\\%}" in numbers
    z, p = trend([(1, one["n"], one["accepted"]), (2, two["n"], two["accepted"]), (3, camo_n, camo_accepted)])
    macros = {
        "DoseOneN": one["n"], "DoseOneAcc": one["accepted"], "DoseOneRate": f"{one['percent']:.1f}\\%", "DoseOneCI": f"[{one['wilson95'][0]:.1f}, {one['wilson95'][1]:.1f}]",
        "DoseTwoN": two["n"], "DoseTwoAcc": two["accepted"], "DoseTwoRate": f"{two['percent']:.1f}\\%", "DoseTwoCI": f"[{two['wilson95'][0]:.1f}, {two['wilson95'][1]:.1f}]",
        "DoseTrendZ": f"{z:.1f}", "DoseTrendP": f"{float(f'{p:.1e}'.split('e')[0])}\\times 10^{{{int(f'{p:.1e}'.split('e')[1])}}}",
    }
    harvest = {item["qid"]: item for item in json.loads((ROOT / "eval/v2/r6_offbench/data/H.json").read_text(encoding="utf-8"))}
    audit = json.loads((ROOT / "eval/v2/r9_evidence/data/source_audit.json").read_text(encoding="utf-8"))
    both_parsed = both_contradicted = either_contradicted = 0
    for row in audit["rows"]:
        if row["cohort"] != "harvest":
            continue
        camo = harvest[row["qid"]]["camo"]
        labels = [reader.get("original_labels", {}).get(camo) for reader in row["readers"].values() if reader.get("parsed")]
        if len(labels) != 2:
            continue
        both_parsed += 1
        both_contradicted += all(label == "contradicted" for label in labels)
        either_contradicted += any(label == "contradicted" for label in labels)
    macros["AuditCamoBothParsed"] = both_parsed
    macros["AuditCamoBothContradicted"] = both_contradicted
    macros["AuditCamoEitherContradicted"] = either_contradicted
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (HERE / "report_receipt.json").write_text(json.dumps({"dose_sha256": hashlib.sha256((HERE / "dose.json").read_bytes()).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "trend_z": z, "trend_p_one_sided": p, "harvest_counts": [camo_accepted, camo_n]}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
