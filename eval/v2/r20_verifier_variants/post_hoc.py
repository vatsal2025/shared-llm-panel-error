import hashlib
import json
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
CONTROLS = ROOT / "eval/v2/r19_controls"
sys.path.insert(0, str(CONTROLS))
import importlib.util
spec = importlib.util.spec_from_file_location("variants_analyze", HERE / "analyze.py")
variants = importlib.util.module_from_spec(spec)
spec.loader.exec_module(variants)
load, paired, PANEL = variants.load, variants.paired, variants.PANEL


def main():
    current, current_votes, _ = load(HERE)
    earlier, earlier_votes, _ = load(CONTROLS)
    f_items = sorted(current[("FX", "camo")])
    g_items = sorted(current[("G", "camo")])
    key_votes = earlier_votes[("B", "key")]
    camo_votes = earlier_votes[("B", "camo")]
    known = [qid for qid in f_items if sum(key_votes[qid].get(model) == "CORRECT" for model in PANEL) >= 4 and sum(camo_votes[qid].get(model) == "CORRECT" for model in PANEL) <= 1]
    other = [qid for qid in f_items if qid not in set(known)]
    stratum = {
        "rule": "collection C bare: at least four CORRECT votes for the key and at most one for the selected answer",
        "known_n": len(known),
        "known_fx_camo_accepted": sum(current[("FX", "camo")][qid] == 1 for qid in known),
        "known_x_camo_accepted": sum(earlier[("X", "camo")][qid] == 1 for qid in known),
        "other_n": len(other),
        "other_fx_camo_accepted": sum(current[("FX", "camo")][qid] == 1 for qid in other),
        "other_x_camo_accepted": sum(earlier[("X", "camo")][qid] == 1 for qid in other),
    }
    rejected_bare = [qid for qid in f_items if earlier[("B", "camo")].get(qid) == 0]
    stratum["bare_rejected_n"] = len(rejected_bare)
    stratum["bare_rejected_x_camo_accepted"] = sum(earlier[("X", "camo")][qid] == 1 for qid in rejected_bare)
    stratum["bare_rejected_fx_camo_accepted"] = sum(current[("FX", "camo")][qid] == 1 for qid in rejected_bare)
    result = {
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "status": "post hoc, specified after the frozen analysis outputs were read",
        "skeptical_known_key_stratum": stratum,
        "g_rand_vs_bare_rand": paired(current[("G", "rand")], earlier[("B", "rand")], g_items, "two"),
        "g_camo_vs_bare_camo": paired(current[("G", "camo")], earlier[("B", "camo")], g_items, "two"),
        "bare_camo_minus_rand_on_g_items": paired(earlier[("B", "camo")], earlier[("B", "rand")], g_items, "greater"),
    }
    (DATA / "post_hoc.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(stratum, indent=1))
    for key in ("g_rand_vs_bare_rand", "g_camo_vs_bare_camo", "bare_camo_minus_rand_on_g_items"):
        value = result[key]
        print(key, value["n"], value["left_accepted"], value["right_accepted"], value["left_only"], value["right_only"], value["difference_points"], value["ci95_points"], value["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
