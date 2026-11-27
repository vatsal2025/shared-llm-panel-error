import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WITHIN = ROOT / "eval/v2/r22_within_dose"
BELIEF = ROOT / "eval/v2/r26_panel_belief"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import PANEL, operational
from collect import parsed_verdict, response_text
from scoring import extract

DRAWS = 10000


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ledger(folder):
    requests = json.loads((folder / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(folder / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    return requests, rows


def solve(matrix, vector):
    size = len(vector)
    augmented = [row[:] + [value] for row, value in zip(matrix, vector)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-12:
            return None
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        for row in range(size):
            if row != column:
                factor = augmented[row][column] / augmented[column][column]
                augmented[row] = [a - factor * b for a, b in zip(augmented[row], augmented[column])]
    return [augmented[row][size] / augmented[row][row] for row in range(size)]


def adjusted_slope(rows, levels):
    design = [[1.0, stratum] + [1.0 if control == level else 0.0 for level in levels[1:]] for stratum, control, _ in rows]
    width = len(design[0])
    xtx = [[sum(row[i] * row[j] for row in design) for j in range(width)] for i in range(width)]
    xty = [sum(row[i] * y for row, (_, _, y) in zip(design, rows)) for i in range(width)]
    beta = solve(xtx, xty)
    return beta[1] if beta else None


def simple_slope(rows):
    n = len(rows)
    mx = sum(x for x, _, _ in rows) / n
    my = sum(y for _, _, y in rows) / n
    sxx = sum((x - mx) ** 2 for x, _, _ in rows)
    return sum((x - mx) * (y - my) for x, _, y in rows) / sxx if sxx else None


def bootstrap(rows, statistic, seed):
    observed = statistic(rows)
    rng = random.Random(seed)
    draws = sorted(value for value in (statistic([rows[rng.randrange(len(rows))] for _ in rows]) for _ in range(DRAWS)) if value is not None)
    return {"estimate_points": round(100 * observed, 2), "ci95_points": [round(100 * draws[int(0.025 * len(draws))], 2), round(100 * draws[int(0.975 * len(draws)) - 1], 2)], "one_sided_lower95_points": round(100 * draws[int(0.05 * len(draws))], 2), "share_le_zero": sum(value <= 0 for value in draws) / len(draws), "n": len(rows)}


def main():
    items = json.loads((WITHIN / "data/items.json").read_text(encoding="utf-8"))
    belief_items = json.loads((BELIEF / "data/items.json").read_text(encoding="utf-8"))
    requests, rows = ledger(WITHIN)
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = parsed_verdict(response_text(response)) if status == 200 and response else None
    requests, rows = ledger(BELIEF)
    own = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        own.setdefault(job["qid"], {})[job["model"]] = extract(belief_items[job["qid"]]["candidate"], response_text(response)) if status == 200 and response else None
    questions = []
    for qid in sorted(items):
        shared = operational([votes["shared"][qid].get(model) for model in PANEL])
        unchosen = operational([votes["unchosen"][qid].get(model) for model in PANEL])
        if shared is None or unchosen is None:
            continue
        key_count = sum(own.get(qid, {}).get(model) == items[qid]["key"] for model in PANEL)
        questions.append({"qid": qid, "stratum": items[qid]["stratum"], "harvest": items[qid]["in_harvest"], "panel_key_count": key_count, "d": shared - unchosen})
    levels = list(range(6))
    all_rows = [(q["stratum"], q["panel_key_count"], q["d"]) for q in questions]
    non_harvest = [(q["stratum"], q["panel_key_count"], q["d"]) for q in questions if not q["harvest"]]
    cells = {}
    for q in questions:
        cell = cells.setdefault(f"{q['stratum']}|{q['panel_key_count']}", {"n": 0, "d_sum": 0})
        cell["n"] += 1
        cell["d_sum"] += q["d"]
    counts = {}
    for q in questions:
        name = f"{q['stratum']}|{'harvest' if q['harvest'] else 'other'}"
        counts[name] = counts.get(name, 0) + 1
    result = {
        "status": "post hoc; no model requests; reuses frozen r22 verdicts and r26 own answers",
        "inputs": {name: digest(ROOT / name) for name in ("eval/v2/r22_within_dose/data/collection.sqlite3", "eval/v2/r22_within_dose/data/items.json", "eval/v2/r26_panel_belief/data/collection.sqlite3")},
        "code_sha256": digest(Path(__file__)),
        "questions": len(questions),
        "counts_by_stratum_and_harvest": counts,
        "unadjusted_slope": bootstrap(all_rows, simple_slope, 3101),
        "slope_adjusted_for_panel_key_count": bootstrap(all_rows, lambda sample: adjusted_slope(sample, levels), 3102),
        "non_harvest_unadjusted_slope": bootstrap(non_harvest, simple_slope, 3103),
        "non_harvest_slope_adjusted_for_panel_key_count": bootstrap(non_harvest, lambda sample: adjusted_slope(sample, levels), 3104),
        "cells_stratum_by_panel_key_count": {name: {"n": cell["n"], "mean_d_points": round(100 * cell["d_sum"] / cell["n"], 1)} for name, cell in sorted(cells.items())},
    }
    HERE.joinpath("result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
