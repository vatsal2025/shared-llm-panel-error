import hashlib
import json
import statistics
from pathlib import Path

import numpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_additive.tex"
TAGS = {"F": "Fixed", "A": "Add", "N": "Sep"}


def main():
    blob = (DATA / "summary.json").read_bytes()
    summary = json.loads(blob)
    runs = [json.loads(line) for line in (DATA / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    macros = {}
    index = {(row["arm"], row["seed"], row["attack"]): row for row in runs}
    seeds = sorted({row["seed"] for row in runs})
    for arm, tag in TAGS.items():
        values = summary["arms"][arm]
        pairs = [(index[(arm, seed, 0)]["metrics"], index[(arm, seed, 50)]["metrics"]) for seed in seeds]
        per_attacker = [(b["accepted_wrong"] - a["accepted_wrong"]) / 50 for a, b in pairs]
        share = [100 * (b["wrong_among_accepted"] - a["wrong_among_accepted"]) for a, b in pairs]
        assert statistics.median(per_attacker) == values["marginal_wrong_per_attacker"]["median"]
        macros[f"Rep{tag}PerAttacker"] = f"{values['marginal_wrong_per_attacker']['median']:.2f}"
        macros[f"Rep{tag}PerAttackerRange"] = f"[{numpy.percentile(per_attacker, 5):.2f}, {numpy.percentile(per_attacker, 95):.2f}]"
        macros[f"Rep{tag}Delta"] = f"{values['delta_wrong_among_accepted_points']['median']:.1f}"
        macros[f"Rep{tag}DeltaRange"] = f"[{numpy.percentile(share, 5):.1f}, {numpy.percentile(share, 95):.1f}]"
        macros[f"Rep{tag}AttackAccepted"] = f"{values['attack_accepted']['median']:g}"
        macros[f"Rep{tag}AttackDup"] = f"{values['attack_duplicate_rejections']['median']:g}"
        macros[f"Rep{tag}Base"] = f"{values['base_wrong_among_accepted_points']['median']:.1f}\\%"
        base = [row for row in runs if row["arm"] == arm and row["attack"] == 0]
        macros[f"Rep{tag}HonestPerSubmission"] = f"{statistics.median(row['metrics']['accepted_wrong'] / row['metrics']['submitted'] for row in base):.2f}"
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"summary_sha256": hashlib.sha256(blob).hexdigest(), "numbers_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "report_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "macros": len(macros)}, indent=1) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
