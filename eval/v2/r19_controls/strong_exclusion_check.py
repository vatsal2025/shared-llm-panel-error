import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def rate(values):
    known = [value for value in values if value is not None]
    return {"accepted": sum(known), "n": len(known), "percent": round(100 * sum(known) / len(known), 1)}


def main():
    ranking = json.loads((ROOT / "eval/v2/r19d_strong_control/data/strong_ranking.json").read_text(encoding="utf-8"))["items"]
    table = json.loads((ROOT / "latest/human_assessment/returns/linkage_independent_pair_2026_10_25/linked_table.json").read_text(encoding="utf-8"))["items"]
    original = {proposal: {row["qid"]: row["proposals"][proposal]["outcomes"]["historical_bare"]["accepted"] for row in table} for proposal in ("camo", "key", "rand")}
    kept = sorted(qid for qid, value in ranking.items() if value.get("valid"))
    excluded = sorted(qid for qid, value in ranking.items() if not value.get("valid"))
    result = {"script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "kept_n": len(kept), "excluded_n": len(excluded)}
    for proposal in ("camo", "key", "rand"):
        result[proposal] = {"kept": rate([original[proposal].get(qid) for qid in kept]), "excluded": rate([original[proposal].get(qid) for qid in excluded])}
    (HERE / "data/strong_exclusion_check.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
