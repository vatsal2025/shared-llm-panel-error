import hashlib
import json
import random
import re
import sqlite3
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
WITHIN = ROOT / "eval/v2/r22_within_dose"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import PANEL
from collect import parsed_verdict, response_text

DRAWS = 10000
STRATA = (1, 2, 3)
LINE = re.compile(r"(?im)^\s*\**\s*([ABCD])\s*\**\s*[:=]\s*\**\s*(\d+(?:\.\d+)?)\s*%?\s*\**\s*$")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def holm(values):
    order = sorted(values, key=lambda name: values[name])
    adjusted = {}
    running = 0.0
    for rank, name in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * values[name]))
        adjusted[name] = running
    return adjusted


def probabilities(text):
    found = {}
    for letter, value in LINE.findall(text or ""):
        found[letter.upper()] = float(value)
    if set(found) != set("ABCD"):
        return None
    total = sum(found.values())
    if not 95 <= total <= 105:
        return None
    return {letter: found[letter] / total for letter in "ABCD"}


def cluster_bootstrap(rows, statistic, seed):
    groups = {}
    for row in rows:
        groups.setdefault(row[0], []).append(row[1:])
    keys = sorted(groups)
    observed = statistic([row[1:] for row in rows])
    rng = random.Random(seed)
    draws = []
    for _ in range(DRAWS):
        sample = []
        for _ in keys:
            sample.extend(groups[keys[rng.randrange(len(keys))]])
        value = statistic(sample)
        if value is not None:
            draws.append(value)
    draws.sort()
    return {"estimate_points": round(100 * observed, 2), "one_sided_lower95_points": round(100 * draws[int(0.05 * len(draws))], 2), "ci95_points": [round(100 * draws[int(0.025 * len(draws))], 2), round(100 * draws[int(0.975 * len(draws)) - 1], 2)], "bootstrap_p_le_zero": max(sum(value <= 0 for value in draws) / len(draws), 1 / DRAWS), "pairs": len(rows), "questions": len(keys)}


def mean_d(rows):
    return sum(row[0] for row in rows) / len(rows) if rows else None


def stratum_coefficient(rows):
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
    items = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    requests = json.loads((DATA / "main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(DATA / "collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    verdict_requests = json.loads((WITHIN / "data/main_requests.json").read_text(encoding="utf-8"))
    verdict_db = sqlite3.connect(WITHIN / "data/collection.sqlite3")
    verdict_rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in verdict_db.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in verdict_requests:
        status, response = verdict_rows.get(job["key"], (None, None))
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = parsed_verdict(response_text(response)) if status == 200 and response else None
    coverage = {"inventory": len(requests), "admitted": 0, "http_200": 0, "valid": {model: 0 for model in PANEL}}
    pairs = []
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        coverage["admitted"] += job["key"] in rows
        coverage["http_200"] += status == 200
        probs = probabilities(response_text(response)) if status == 200 and response else None
        if probs is None:
            continue
        coverage["valid"][job["model"]] += 1
        item = items[job["qid"]]
        s = {"CORRECT": 1, "INCORRECT": 0}.get(votes["shared"][job["qid"]].get(job["model"]))
        u = {"CORRECT": 1, "INCORRECT": 0}.get(votes["unchosen"][job["qid"]].get(job["model"]))
        pairs.append({"qid": job["qid"], "model": job["model"], "stratum": item["stratum"], "pS": probs[item["shared"]], "pU": probs[item["unchosen"]], "S": s, "U": u})
    usable = [pair for pair in pairs if pair["S"] is not None and pair["U"] is not None]
    e1 = cluster_bootstrap([(pair["qid"], pair["S"] - pair["U"]) for pair in usable if pair["pS"] - pair["pU"] <= 0], lambda sample: mean_d([(d,) for (d,) in sample]), 3601)
    e2 = cluster_bootstrap([(pair["qid"], pair["S"] - pair["U"], pair["stratum"], pair["pS"] - pair["pU"]) for pair in usable], stratum_coefficient, 3602)
    adjusted = holm({"E1": e1["bootstrap_p_le_zero"], "E2": e2["bootstrap_p_le_zero"]})
    e1.update(holm_p=adjusted["E1"], holds=e1["one_sided_lower95_points"] > 0 and adjusted["E1"] < 0.05)
    e2.update(holm_p=adjusted["E2"], holds=e2["one_sided_lower95_points"] > 0 and adjusted["E2"] < 0.05)
    by_stratum = {}
    for s in STRATA:
        members = [pair for pair in usable if pair["stratum"] == s]
        by_stratum[str(s)] = {"pairs": len(members), "mean_pS": round(sum(p["pS"] for p in members) / len(members), 4) if members else None, "mean_pU": round(sum(p["pU"] for p in members) / len(members), 4) if members else None, "share_pS_gt_pU": round(sum(p["pS"] > p["pU"] for p in members) / len(members), 4) if members else None}
    bins = {}
    for name, low, high in (("delta_le_0", -2, 0), ("delta_0_10", 0, 0.10), ("delta_10_30", 0.10, 0.30), ("delta_gt_30", 0.30, 2)):
        members = [pair for pair in usable if low < pair["pS"] - pair["pU"] <= high] if name != "delta_le_0" else [pair for pair in usable if pair["pS"] - pair["pU"] <= 0]
        bins[name] = {"pairs": len(members), "S_accepted": sum(p["S"] for p in members), "U_accepted": sum(p["U"] for p in members)}
    le_zero_by_stratum = {}
    for s in STRATA:
        members = [pair for pair in usable if pair["stratum"] == s and pair["pS"] - pair["pU"] <= 0]
        le_zero_by_stratum[str(s)] = {"pairs": len(members), "S_accepted": sum(p["S"] for p in members), "U_accepted": sum(p["U"] for p in members)}
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "usable_pairs": len(usable), "E1": e1, "E2": e2, "by_stratum": by_stratum, "delta_bins": bins, "delta_le_zero_by_stratum": le_zero_by_stratum}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
