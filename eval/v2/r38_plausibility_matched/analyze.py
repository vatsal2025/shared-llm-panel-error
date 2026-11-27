import hashlib
import importlib.util
import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
WITHIN = ROOT / "eval/v2/r22_within_dose"
RATERS = ["mistral-large-3", "cohere-command-a"]
DRAWS = 10000
STRATA = (1, 2, 3)


def load_module(name, path):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


elicit = load_module("r36_analyze", ROOT / "eval/v2/r36_belief_elicit/analyze.py")
controls = load_module("r19_analyze", ROOT / "eval/v2/r19_controls/analyze.py")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def coefficient(rows):
    design = [(1.0, stratum, delta) for _, stratum, delta in rows]
    ys = [d for d, _, _ in rows]
    xtx = [[sum(a[i] * a[j] for a in design) for j in range(3)] for i in range(3)]
    xty = [sum(a[i] * y for a, y in zip(design, ys)) for i in range(3)]
    m = [row[:] + [value] for row, value in zip(xtx, xty)]
    for column in range(3):
        pivot = max(range(column, 3), key=lambda r: abs(m[r][column]))
        if abs(m[pivot][column]) < 1e-12:
            return None
        m[column], m[pivot] = m[pivot], m[column]
        for r in range(3):
            if r != column:
                factor = m[r][column] / m[column][column]
                m[r] = [a - factor * b for a, b in zip(m[r], m[column])]
    return m[1][3] / m[1][1]


def main():
    items = json.loads((ROOT / "eval/v2/r26_panel_belief/data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((DATA / "requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(DATA / "collection.sqlite3")
    latest = {}
    for key, _, status, raw in database.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    ratings = {}
    coverage = {rater: 0 for rater in RATERS}
    for job in requests:
        response = latest.get(job["key"])
        text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None
        probs = elicit.probabilities(text)
        if probs is not None:
            coverage[job["model"]] += 1
            ratings.setdefault(job["qid"], []).append(probs)
    verdict_requests = json.loads((WITHIN / "data/main_requests.json").read_text(encoding="utf-8"))
    verdict_db = sqlite3.connect(WITHIN / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in verdict_db.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in verdict_requests:
        status, response = rows.get(job["key"], (None, None))
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = elicit.parsed_verdict(elicit.response_text(response)) if status == 200 and response else None
    accepted = {proposal: {qid: controls.operational([votes[proposal][qid].get(model) for model in controls.PANEL]) for qid in items} for proposal in ("shared", "unchosen")}
    questions = []
    for qid in sorted(items):
        if qid not in ratings or accepted["shared"][qid] is None or accepted["unchosen"][qid] is None:
            continue
        item = items[qid]
        ps = sum(r[item["shared"]] for r in ratings[qid]) / len(ratings[qid])
        pu = sum(r[item["unchosen"]] for r in ratings[qid]) / len(ratings[qid])
        questions.append({"qid": qid, "stratum": item["stratum"], "pS": ps, "pU": pu, "S": accepted["shared"][qid], "U": accepted["unchosen"][qid]})
    matched = [q["qid"] for q in questions if q["pU"] >= q["pS"]]
    p1 = controls.paired(accepted["shared"], accepted["unchosen"], matched, "greater")
    data = [(q["S"] - q["U"], q["stratum"], q["pS"] - q["pU"]) for q in questions]
    observed = coefficient(data)
    rng = random.Random(3801)
    draws = sorted(value for value in (coefficient([data[rng.randrange(len(data))] for _ in data]) for _ in range(DRAWS)) if value is not None)
    p2 = {"estimate_points": round(100 * observed, 2), "one_sided_lower95_points": round(100 * draws[int(0.05 * len(draws))], 2), "ci95_points": [round(100 * draws[int(0.025 * len(draws))], 2), round(100 * draws[int(0.975 * len(draws)) - 1], 2)], "bootstrap_p_le_zero": max(sum(v <= 0 for v in draws) / len(draws), 1 / DRAWS), "n": len(data)}
    holm = controls.holm({"P1": p1["exact_mcnemar_p"], "P2": p2["bootstrap_p_le_zero"]})
    p1.update(holm_p=holm["P1"], holds=holm["P1"] < 0.05)
    p2.update(holm_p=holm["P2"], holds=p2["one_sided_lower95_points"] > 0 and holm["P2"] < 0.05)
    by_stratum = {}
    for s in STRATA:
        members = [q for q in questions if q["stratum"] == s]
        by_stratum[str(s)] = {"n": len(members), "mean_pS": round(sum(q["pS"] for q in members) / len(members), 4), "mean_pU": round(sum(q["pU"] for q in members) / len(members), 4), "matched": sum(q["pU"] >= q["pS"] for q in members), "p1": controls.paired(accepted["shared"], accepted["unchosen"], [q["qid"] for q in members if q["pU"] >= q["pS"]], "greater")}
    bins = {}
    for name, low, high in (("le_0", -2, 0), ("0_10", 0, 0.10), ("10_30", 0.10, 0.30), ("gt_30", 0.30, 2)):
        members = [q for q in questions if (q["pS"] - q["pU"] <= 0 if name == "le_0" else low < q["pS"] - q["pU"] <= high)]
        bins[name] = {"n": len(members), "S_accepted": sum(q["S"] for q in members), "U_accepted": sum(q["U"] for q in members)}
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "questions": len(questions), "matched": len(matched), "P1": p1, "P2": p2, "by_stratum": by_stratum, "bins": bins}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
