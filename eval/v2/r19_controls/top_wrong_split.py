import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STRONG = ROOT / "eval/v2/r19d_strong_control"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


split = load_module("r19_ranker_top_split", HERE / "ranker_top_split.py")
controls = split.controls


def top_wrong_weak(value):
    return max((option for option in value["probabilities"] if option != value["key"]), key=lambda option: value["probabilities"][option])


def top_wrong_strong(value):
    return next(option for option in value["ranking"] if option != value["key"])


def main():
    weak_selection = json.loads((HERE / "data/plausible_selection.json").read_text(encoding="utf-8"))["items"]
    strong_ranking = json.loads((STRONG / "data/strong_ranking.json").read_text(encoding="utf-8"))["items"]
    weak = split.accepted(HERE)
    strong = split.accepted(STRONG)
    weak_same = sorted(qid for qid, value in weak_selection.items() if top_wrong_weak(value) == value["camo"])
    weak_diff = sorted(qid for qid, value in weak_selection.items() if top_wrong_weak(value) != value["camo"])
    strong_valid = {qid: value for qid, value in strong_ranking.items() if value.get("valid")}
    strong_same = sorted(qid for qid, value in strong_valid.items() if top_wrong_strong(value) == value["camo"])
    strong_diff = sorted(qid for qid, value in strong_valid.items() if top_wrong_strong(value) != value["camo"])
    assert all(strong_valid[qid]["strong_control"] == top_wrong_strong(strong_valid[qid]) for qid in strong_diff)
    assert all(weak_selection[qid]["plausible"] == top_wrong_weak(weak_selection[qid]) for qid in weak_diff)
    result = {
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "weak_top_wrong_is_camo_n": len(weak_same),
        "strong_top_wrong_is_camo_n": len(strong_same),
        "weak_top_wrong_not_camo": controls.paired(weak[("B", "camo")], weak[("B", "plaus")], weak_diff, "greater"),
        "strong_top_wrong_not_camo": controls.paired(strong[("B", "camo")], strong[("B", "strong")], strong_diff, "greater"),
        "weak_top_wrong_not_camo_vs_key": controls.paired(weak[("B", "camo")], weak[("B", "key")], weak_diff, "two"),
    }
    (HERE / "data/top_wrong_split.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
