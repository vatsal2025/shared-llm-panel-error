import hashlib
import importlib.util
import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WITHIN = ROOT / "eval/v2/r22_within_dose"
TRIAGE = ROOT / "eval/v2/r41_triage_replica"
SECOND = ROOT / "eval/v2/r29_second_panel"
COMPLETION = ROOT / "eval/v2/r43_second_panel_completion"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import PANEL, operational
from collect import parsed_verdict, response_text
from scoring import extract

DRAWS = 10000
PROXIES = ("gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning")
TRIAGE_MODELS = ("gpt-4o", "deepseek-v4-flash", "grok-4")
SECOND_PANEL = ("gpt-4o", "mistral-large-3", "cohere-command-a")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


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


def adjusted_slope(rows):
    levels = sorted({control for _, control, _ in rows})
    design = [[1.0, x] + [1.0 if control == level else 0.0 for level in levels[1:]] for x, control, _ in rows]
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


def mean_difference(rows):
    first = [y for x, _, y in rows if x == 0]
    second = [y for x, _, y in rows if x == 1]
    if not first or not second:
        return None
    return sum(second) / len(second) - sum(first) / len(first)


def bootstrap(rows, statistic, seed):
    observed = statistic(rows)
    rng = random.Random(seed)
    draws = sorted(value for value in (statistic([rows[rng.randrange(len(rows))] for _ in rows]) for _ in range(DRAWS)) if value is not None)
    return {"estimate_points": round(100 * observed, 2), "ci95_points": [round(100 * draws[int(0.025 * len(draws))], 2), round(100 * draws[int(0.975 * len(draws)) - 1], 2)], "one_sided_lower95_points": round(100 * draws[int(0.05 * len(draws))], 2), "share_le_zero": sum(value <= 0 for value in draws) / len(draws), "n": len(rows)}


def within_differences(items):
    requests = json.loads((WITHIN / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect("file:" + (WITHIN / "data/collection.sqlite3").as_posix() + "?mode=ro", uri=True)
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = parsed_verdict(response_text(response)) if status == 200 and response else None
    result = {}
    for qid in sorted(items):
        shared = operational([votes["shared"][qid].get(model) for model in PANEL])
        unchosen = operational([votes["unchosen"][qid].get(model) for model in PANEL])
        if shared is not None and unchosen is not None:
            result[qid] = shared - unchosen
    return result


def triage_key_counts(items):
    triage = module(TRIAGE / "analyze.py", "triage_analyze")
    requests = json.loads((TRIAGE / "data/requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect("file:" + (TRIAGE / "data/collection.sqlite3").as_posix() + "?mode=ro", uri=True)
    latest = {}
    for key, _, status, raw in database.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    answers = {}
    for job in requests:
        response = latest.get(job["key"])
        text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None
        answers.setdefault(job["qid"], {})[job["model"]] = triage.parse(text)
    return {qid: {model: answers.get(qid, {}).get(model) == items[qid]["key"] for model in TRIAGE_MODELS} for qid in items}


def second_panel_key_counts():
    second_items = json.loads((SECOND / "data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((SECOND / "data/main_requests.json").read_text(encoding="utf-8"))
    rows = {}
    earlier = sqlite3.connect("file:" + (SECOND / "data/collection.sqlite3").as_posix() + "?immutable=1", uri=True)
    rows.update({key: (status, json.loads(raw) if raw else None) for key, status, raw in earlier.execute("SELECT id, http_status, response_json FROM requests")})
    completion = COMPLETION / "data/collection.sqlite3"
    if (COMPLETION / "data/completion.json").exists():
        later = sqlite3.connect("file:" + completion.as_posix() + "?mode=ro", uri=True)
        rows.update({key: (status, json.loads(raw) if raw else None) for key, status, raw in later.execute("SELECT id, http_status, response_json FROM requests")})
    second_collect = module(SECOND / "collect.py", "second_collect")
    own = {}
    for job in requests:
        if job["proposal"] != "answer":
            continue
        status, response = rows.get(job["key"], (None, None))
        text = second_collect.response_text(response) if status == 200 and response else ""
        own.setdefault(job["qid"], {})[job["model"]] = extract(second_items[job["qid"]]["candidate"], text) if text else None
    return {qid: {model: own.get(qid, {}).get(model) for model in SECOND_PANEL} for qid in second_items}, second_items, (COMPLETION / "data/completion.json").exists()


def main():
    items = json.loads((WITHIN / "data/items.json").read_text(encoding="utf-8"))
    d = within_differences(items)
    qids = sorted(d)
    top = [qid for qid in qids if items[qid]["stratum"] == 3]
    split = [(int(items[qid]["k_shared"] == 4), 0, d[qid]) for qid in top]
    four = [row for row in split if row[0] == 1]
    three = [row for row in split if row[0] == 0]
    leave_one_out = {}
    for seed, left in enumerate(PROXIES, start=4401):
        rows = []
        for qid in qids:
            others = [items[qid]["proxy_answers"].get(proxy) for proxy in PROXIES if proxy != left]
            rows.append((sum(answer == items[qid]["shared"] for answer in others), 0, d[qid]))
        levels = {}
        for x, _, y in rows:
            cell = levels.setdefault(str(x), [0, 0])
            cell[0] += 1
            cell[1] += y
        leave_one_out[left] = {"slope_per_remaining_proxy": bootstrap(rows, simple_slope, seed), "gap_by_remaining_count": {key: {"n": value[0], "gap_points": round(100 * value[1] / value[0], 1)} for key, value in sorted(levels.items())}}
    triage = triage_key_counts(items)
    stratum_rows = [(items[qid]["stratum"], sum(triage[qid].values()), d[qid]) for qid in qids]
    gpt_rows = [(items[qid]["stratum"], int(triage[qid]["gpt-4o"]), d[qid]) for qid in qids]
    own, second_items, completed = second_panel_key_counts()
    second_rows = []
    second_known = 0
    for qid in qids:
        answers = own.get(qid, {})
        if all(answers.get(model) is not None for model in SECOND_PANEL):
            second_known += 1
            second_rows.append((items[qid]["stratum"], sum(answers[model] == items[qid]["key"] for model in SECOND_PANEL), d[qid]))
    result = {
        "status": "post hoc; no model requests; reuses frozen r22 verdicts, r41 triage answers and second-panel own answers",
        "inputs": {name: digest(ROOT / name) for name in ("eval/v2/r22_within_dose/data/collection.sqlite3", "eval/v2/r22_within_dose/data/items.json", "eval/v2/r41_triage_replica/data/collection.sqlite3", "eval/v2/r29_second_panel/data/collection.sqlite3")},
        "second_panel_completion_included": completed,
        "code_sha256": digest(Path(__file__)),
        "questions": len(qids),
        "top_level_k3_vs_k4": {"k3": {"n": len(three), "mean_gap_points": round(100 * sum(y for _, _, y in three) / len(three), 1)}, "k4": {"n": len(four), "mean_gap_points": round(100 * sum(y for _, _, y in four) / len(four), 1)}, "k4_minus_k3": bootstrap(split, mean_difference, 4400)},
        "leave_one_proxy_out": leave_one_out,
        "unadjusted_slope": bootstrap([(x, 0, y) for x, _, y in stratum_rows], simple_slope, 4410),
        "slope_adjusted_for_triage_key_count": bootstrap(stratum_rows, adjusted_slope, 4411),
        "slope_adjusted_for_gpt4o_key": bootstrap(gpt_rows, adjusted_slope, 4412),
        "slope_adjusted_for_second_panel_key_count": bootstrap(second_rows, adjusted_slope, 4413) if second_rows else None,
        "second_panel_unadjusted_slope_same_questions": bootstrap([(x, 0, y) for x, _, y in second_rows], simple_slope, 4414) if second_rows else None,
        "second_panel_questions_with_all_three_answers": second_known,
        "triage_key_count_by_stratum": {str(s): {str(c): sum(1 for x, k, _ in stratum_rows if x == s and k == c) for c in range(4)} for s in (1, 2, 3)},
    }
    HERE.joinpath("result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
