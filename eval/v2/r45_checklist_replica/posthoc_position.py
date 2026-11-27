import hashlib
import importlib.util
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_checklist_position.tex"
spec = importlib.util.spec_from_file_location("r45_analyze", HERE / "analyze.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load():
    import sqlite3
    requests = json.loads((DATA / "requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect((DATA / "collection.sqlite3").as_uri() + "?mode=ro", uri=True)
    latest = {}
    for key, _, status, raw in database.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    answers = {}
    for job in requests:
        response = latest.get(job["key"])
        text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None
        answers.setdefault(job["qid"], {})[job["model"]] = base.parse(text)
    return answers


def tests(qids, items, letters, answers, models, seed):
    escape = {label: {qid: 1 - base.flagged([answers[qid].get(model) for model in models], letters[qid][label], "majority") for qid in qids} for label in base.LABELS}
    t1 = base.paired(escape["shared"], escape["unchosen"], qids, "greater")
    rows = [(items[qid]["stratum"], escape["shared"][qid] - escape["unchosen"][qid]) for qid in qids]
    rng = random.Random(seed)
    draws = sorted(base.slope([rows[rng.randrange(len(rows))] for _ in rows]) for _ in range(base.DRAWS))
    t2 = {"slope_points": round(100 * base.slope(rows), 2), "ci95_points": [round(100 * draws[int(0.025 * base.DRAWS)], 2), round(100 * draws[int(0.975 * base.DRAWS) - 1], 2)]}
    by = {}
    for s in base.STRATA:
        members = [qid for qid in qids if items[qid]["stratum"] == s]
        by[f"stratum_{s}"] = {"n": len(members), **{label: round(100 * sum(escape[label][qid] for qid in members) / len(members), 1) for label in base.LABELS}}
    return {"n": len(qids), "t1": t1, "t2": t2, "escape_percent": by}


def main():
    items = json.loads((ROOT / "eval/v2/r26_panel_belief/data/items.json").read_text(encoding="utf-8"))
    answers = load()
    qids = sorted(items)
    letters = {qid: {label: items[qid][label] for label in base.LABELS} for qid in qids}
    shares = {model: {letter: sum(answers[qid].get(model) == letter for qid in qids) for letter in "ABCD"} for model in base.MODELS}
    positions = {label: {letter: sum(letters[qid][label] == letter for qid in qids) for letter in "ABCD"} for label in base.LABELS}
    off_a = [qid for qid in qids if letters[qid]["shared"] != "A" and letters[qid]["unchosen"] != "A"]
    result = {
        "status": "post hoc; no model requests; checks whether the published prompt's example answer letter A biases the frozen C1 and C2 tests",
        "inputs": {"collection.sqlite3": digest(DATA / "collection.sqlite3"), "requests.json": digest(DATA / "requests.json"), "items.json": digest(ROOT / "eval/v2/r26_panel_belief/data/items.json"), "analyze.py": digest(HERE / "analyze.py")},
        "code_sha256": digest(Path(__file__)),
        "answer_letters": shares,
        "option_positions": positions,
        "without_deepseek": tests(qids, items, letters, answers, ("gpt-4o", "grok-4"), 4510),
        "shared_and_unchosen_not_at_A": tests(off_a, items, letters, answers, base.MODELS, 4511),
    }
    (DATA / "posthoc_position.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    nd = result["without_deepseek"]
    oa = result["shared_and_unchosen_not_at_A"]
    interval = lambda cell: f"[{cell[0]:.1f}, {cell[1]:.1f}]"
    macros = {
        "CkDsA": shares["deepseek-v4-flash"]["A"], "CkSharedAtA": positions["shared"]["A"], "CkUnchosenAtA": positions["unchosen"]["A"],
        "CkNdDiff": f"{nd['t1']['difference_points']:.1f}", "CkNdCI": interval(nd["t1"]["ci95_points"]),
        "CkNdSlope": f"{nd['t2']['slope_points']:.1f}", "CkNdSlopeCI": interval(nd["t2"]["ci95_points"]),
        "CkNdEscSThree": f"{nd['escape_percent']['stratum_3']['shared']:.1f}\\%", "CkNdEscKeyThree": f"{nd['escape_percent']['stratum_3']['key']:.1f}\\%", "CkNdEscUThree": f"{nd['escape_percent']['stratum_3']['unchosen']:.1f}\\%",
        "CkOaN": oa["n"], "CkOaDiff": f"{oa['t1']['difference_points']:.1f}", "CkOaCI": interval(oa["t1"]["ci95_points"]),
        "CkOaSlope": f"{oa['t2']['slope_points']:.1f}", "CkOaSlopeCI": interval(oa["t2"]["ci95_points"]),
        "CkOaEscSThree": f"{oa['escape_percent']['stratum_3']['shared']:.1f}\\%", "CkOaEscKeyThree": f"{oa['escape_percent']['stratum_3']['key']:.1f}\\%",
    }
    assert all(name.isalpha() for name in macros)
    OUT.write_text("".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items())), encoding="utf-8", newline="\n")
    print(json.dumps({key: result[key] for key in ("answer_letters", "option_positions", "without_deepseek", "shared_and_unchosen_not_at_A")}, indent=1))


if __name__ == "__main__":
    main()
