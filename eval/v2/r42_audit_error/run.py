import hashlib
import json
from pathlib import Path

from scipy.stats import binom

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "eval/v2/r6a_stream_results.json"
OUT = ROOT / "latest/source_v3_16_draft/numbers_audit_error.tex"
N = 50
K = 2
RATES = (0.05, 0.10)
ERRORS = ((0.0, 0.0), (0.2, 0.05), (0.4, 0.10))
WORDS = {0.05: "Five", 0.10: "Ten"}
LEVELS = {(0.0, 0.0): "None", (0.2, 0.05): "Low", (0.4, 0.10): "High"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def excluded(rate, wrong, correct, miss, false_flag):
    return float(binom.sf(K - 1, N, rate * (wrong * (1 - miss) + correct * false_flag)))


def main():
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    attacker = source["A4"]["harvest|non-panel proxy user"]["att"]
    same = source["A4"]["harvest|non-panel proxy user"]
    users = list(source["A15"]["by"].values())
    ordinary = max(users)
    grid = {}
    macros = {}
    for rate in RATES:
        for miss, false_flag in ERRORS:
            cell = {"attacker": excluded(rate, attacker, 0.0, miss, false_flag), "honest_same_questions": excluded(rate, same["aw"], same["acc"] - same["aw"], miss, false_flag), "honest_ordinary_upper": excluded(rate, ordinary, 1.0 - ordinary, miss, false_flag), "honest_ordinary_mean_upper": sum(excluded(rate, value, 1.0 - value, miss, false_flag) for value in users) / len(users)}
            grid[f"r={rate}|miss={miss}|false={false_flag}"] = cell
            tag = WORDS[rate] + LEVELS[(miss, false_flag)]
            macros[f"AeAtt{tag}"] = f"{100 * cell['attacker']:.0f}\\%"
            macros[f"AeSame{tag}"] = f"{100 * cell['honest_same_questions']:.0f}\\%"
            macros[f"AeOrd{tag}"] = f"{100 * cell['honest_ordinary_upper']:.1f}\\%"
            macros[f"AeOrdMean{tag}"] = f"{100 * cell['honest_ordinary_mean_upper']:.1f}\\%"
    macros["AeMissLow"] = "20\\%"
    macros["AeFalseLow"] = "5\\%"
    macros["AeMissHigh"] = "40\\%"
    macros["AeFalseHigh"] = "10\\%"
    result = {"status": "post hoc closed-form sensitivity of the frozen k-strike calculation to auditor error; no model requests", "source_sha256": digest(SOURCE), "code_sha256": digest(Path(__file__)), "submissions": N, "strikes": K, "attacker_accepted_wrong_per_submission": attacker, "honest_same_questions": {"accepted_wrong": same["aw"], "accepted": same["acc"]}, "honest_ordinary_worst_model_accepted_wrong": ordinary, "honest_ordinary_accepted_wrong_by_proxy_user": source["A15"]["by"], "honest_ordinary_accepted_correct_bound": "1 - accepted_wrong (upper bound)", "error_model": "an audited accepted wrong answer is confirmed with probability 1 - miss; an audited accepted correct answer is wrongly marked an error with probability false_flag", "grid": grid}
    (HERE / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    OUT.write_text("".join("\\newcommand{\\" + name + "}{" + value + "}\n" for name, value in sorted(macros.items())), encoding="utf-8", newline="\n")
    print(json.dumps(grid, indent=1))


if __name__ == "__main__":
    main()
