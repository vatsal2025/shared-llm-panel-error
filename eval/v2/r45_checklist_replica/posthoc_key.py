import hashlib
import importlib.util
import json
import random
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TRIAGE = ROOT / "eval/v2/r41_triage_replica"
OUT = ROOT / "latest/source_v3_16_draft/numbers_checklist_key.tex"
DRAWS = 10000
spec = importlib.util.spec_from_file_location("r45_analyze", HERE / "analyze.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
position_spec = importlib.util.spec_from_file_location("r45_position", HERE / "posthoc_position.py")
position = importlib.util.module_from_spec(position_spec)
position_spec.loader.exec_module(position)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def triage_answers():
    requests = json.loads((TRIAGE / "data/requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect((TRIAGE / "data/collection.sqlite3").as_uri() + "?mode=ro", uri=True)
    latest = {}
    for key, _, status, raw in database.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    answers = {}
    for job in requests:
        response = latest.get(job["key"])
        text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None
        found = base.re.findall(r"(?i)answer\s*:\s*\**\s*\(?\s*([ABCD])\b", text or "")
        answers.setdefault(job["qid"], {})[job["model"]] = found[-1].upper() if found else None
    return answers


def compare(answers, items, qids, seed):
    shared = {qid: 1 - base.flagged([answers[qid].get(model) for model in base.MODELS], items[qid]["shared"], "majority") for qid in qids}
    key = {qid: 1 - base.flagged([answers[qid].get(model) for model in base.MODELS], items[qid]["key"], "majority") for qid in qids}
    test = base.paired(shared, key, qids, "two-sided")
    rng = random.Random(seed)
    diffs = [shared[qid] - key[qid] for qid in qids]
    draws = sorted(sum(diffs[rng.randrange(len(diffs))] for _ in diffs) / len(diffs) for _ in range(DRAWS))
    return {"n": len(qids), "shared_escape": sum(shared.values()), "key_escape": sum(key.values()), "shared_only": sum(shared[q] and not key[q] for q in qids), "key_only": sum(key[q] and not shared[q] for q in qids), "difference_points": round(100 * sum(diffs) / len(diffs), 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "exact_mcnemar_p_two_sided": test["exact_mcnemar_p"]}


def main():
    items = json.loads((ROOT / "eval/v2/r26_panel_belief/data/items.json").read_text(encoding="utf-8"))
    top = sorted(qid for qid in items if items[qid]["stratum"] == 3)
    result = {
        "status": "post hoc; no model requests; paired shared-key versus true-key escape at the highest agreement level, majority rule, for the checklist replica and the evaluation-prompt triage replica",
        "inputs": {"r45/collection.sqlite3": digest(HERE / "data/collection.sqlite3"), "r41/collection.sqlite3": digest(TRIAGE / "data/collection.sqlite3"), "items.json": digest(ROOT / "eval/v2/r26_panel_belief/data/items.json")},
        "code_sha256": digest(Path(__file__)),
        "checklist": compare(position.load(), items, top, 4520),
        "evaluation_prompt": compare(triage_answers(), items, top, 4521),
    }
    (HERE / "data/posthoc_key.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    ck = result["checklist"]
    tr = result["evaluation_prompt"]
    fmt_p = lambda p: f"{p:.2f}"
    interval = lambda cell: f"[{cell[0]:.1f}, {cell[1]:.1f}]"
    macros = {"CkSkDiff": f"{ck['difference_points']:.1f}", "CkSkCI": interval(ck["ci95_points"]), "CkSkP": fmt_p(ck["exact_mcnemar_p_two_sided"]), "TrSkDiff": f"{tr['difference_points']:.1f}", "TrSkCI": interval(tr["ci95_points"]), "TrSkP": fmt_p(tr["exact_mcnemar_p_two_sided"])}
    assert all(name.isalpha() for name in macros)
    OUT.write_text("".join("\\newcommand{\\" + name + "}{" + value + "}\n" for name, value in sorted(macros.items())), encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
