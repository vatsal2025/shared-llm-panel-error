import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "latest/source_v3_16_draft/numbers_checklist_easy.tex"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


base = module("r45_analyze", HERE / "analyze.py")
position = module("r45_position", HERE / "posthoc_position.py")
key_check = module("r45_key", HERE / "posthoc_key.py")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def outcomes(answers, items, qids, minimum):
    result = {}
    for s in base.STRATA:
        members = [qid for qid in qids if items[qid]["stratum"] == s]
        cell = {"n": len(members)}
        for label in base.LABELS:
            escaped = easy = kept = 0
            for qid in members:
                given = [answers[qid].get(model) for model in base.MODELS]
                stored = items[qid][label]
                flagged = base.flagged(given, stored, "majority")
                is_easy = sum(answer == stored for answer in given) >= minimum
                escaped += not flagged
                easy += (not flagged) and is_easy
                kept += (not flagged) and not is_easy
            cell[label] = {"escape_review": round(100 * escaped / len(members), 1), "escape_then_easy": round(100 * easy / len(members), 1), "neither_flagged_nor_easy": round(100 * kept / len(members), 1)}
        result[f"stratum_{s}"] = cell
    return result


def main():
    items = json.loads((ROOT / "eval/v2/r26_panel_belief/data/items.json").read_text(encoding="utf-8"))
    qids = sorted(items)
    sets = {"checklist": position.load(), "evaluation_prompt": key_check.triage_answers()}
    result = {"status": "post hoc; no model requests; SuperGPQA tailors easy questions by roster accuracy without stating the rule, so a question is called easy when at least two or all three answers equal the stored key, applied after the majority suspicion rule", "inputs": {"r45/collection.sqlite3": digest(HERE / "data/collection.sqlite3"), "r41/collection.sqlite3": digest(ROOT / "eval/v2/r41_triage_replica/data/collection.sqlite3"), "items.json": digest(ROOT / "eval/v2/r26_panel_belief/data/items.json")}, "code_sha256": digest(Path(__file__)), "rules": {}}
    for name, answers in sets.items():
        for minimum in (2, 3):
            result["rules"][f"{name}|easy_at_{minimum}"] = outcomes(answers, items, qids, minimum)
    (HERE / "data/posthoc_easy.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    two = result["rules"]["checklist|easy_at_2"]["stratum_3"]
    three = result["rules"]["checklist|easy_at_3"]["stratum_3"]
    macros = {"CkEzTwoS": two["shared"]["escape_then_easy"], "CkEzTwoKey": two["key"]["escape_then_easy"], "CkEzTwoKeptS": two["shared"]["neither_flagged_nor_easy"], "CkEzTwoKeptKey": two["key"]["neither_flagged_nor_easy"], "CkEzThreeS": three["shared"]["escape_then_easy"], "CkEzThreeKey": three["key"]["escape_then_easy"], "CkEzThreeKeptS": three["shared"]["neither_flagged_nor_easy"], "CkEzThreeKeptKey": three["key"]["neither_flagged_nor_easy"]}
    assert all(name.isalpha() for name in macros)
    OUT.write_text("".join("\\newcommand{\\" + name + "}{" + f"{value:.1f}" + "\\%}\n" for name, value in sorted(macros.items())), encoding="utf-8", newline="\n")
    for key, value in result["rules"].items():
        print(key, json.dumps(value))


if __name__ == "__main__":
    main()
