import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import importlib.util

spec = importlib.util.spec_from_file_location("frozen_analyze", HERE / "analyze.py")
frozen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frozen)

DRAWS = 10000


def collect_pairs():
    import sqlite3
    items = json.loads((HERE / "data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((HERE / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(HERE / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    within = frozen.WITHIN
    verdict_requests = json.loads((within / "data/main_requests.json").read_text(encoding="utf-8"))
    verdict_db = sqlite3.connect(within / "data/collection.sqlite3")
    verdict_rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in verdict_db.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in verdict_requests:
        status, response = verdict_rows.get(job["key"], (None, None))
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = frozen.parsed_verdict(frozen.response_text(response)) if status == 200 and response else None
    pairs = []
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        probs = frozen.probabilities(frozen.response_text(response)) if status == 200 and response else None
        if probs is None:
            continue
        item = items[job["qid"]]
        s = {"CORRECT": 1, "INCORRECT": 0}.get(votes["shared"][job["qid"]].get(job["model"]))
        u = {"CORRECT": 1, "INCORRECT": 0}.get(votes["unchosen"][job["qid"]].get(job["model"]))
        if s is None or u is None:
            continue
        pairs.append((job["qid"], item["stratum"], probs[item["shared"]], probs[item["unchosen"]], s - u))
    return pairs


def cluster_mean(rows, seed):
    groups = {}
    for qid, d in rows:
        groups.setdefault(qid, []).append(d)
    keys = sorted(groups)
    observed = sum(d for _, d in rows) / len(rows)
    rng = random.Random(seed)
    draws = []
    for _ in range(DRAWS):
        sample = []
        for _ in keys:
            sample.extend(groups[keys[rng.randrange(len(keys))]])
        draws.append(sum(sample) / len(sample))
    draws.sort()
    return {"n": len(rows), "mean_points": round(100 * observed, 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "s_only": sum(d == 1 for _, d in rows), "u_only": sum(d == -1 for _, d in rows)}


def main():
    pairs = collect_pairs()
    result = {"status": "post hoc re-split of the frozen r36 data, prompted by a reviewer; not prespecified"}
    result["ties"] = cluster_mean([(q, d) for q, _, ps, pu, d in pairs if abs(ps - pu) < 1e-9], 3611)
    result["ties_both_zero"] = cluster_mean([(q, d) for q, _, ps, pu, d in pairs if ps < 1e-9 and pu < 1e-9], 3612)
    result["u_strictly_more_likely"] = cluster_mean([(q, d) for q, _, ps, pu, d in pairs if pu - ps > 1e-9], 3613)
    result["s_strictly_more_likely"] = cluster_mean([(q, d) for q, _, ps, pu, d in pairs if ps - pu > 1e-9], 3614)
    for s in (1, 2, 3):
        result[f"ties_stratum_{s}"] = cluster_mean([(q, d) for q, st, ps, pu, d in pairs if abs(ps - pu) < 1e-9 and st == s], 3620 + s)
    rows = [(st, d) for _, st, _, _, d in pairs]
    n = len(rows)
    mx = sum(x for x, _ in rows) / n
    my = sum(y for _, y in rows) / n
    result["raw_stratum_slope_points"] = round(100 * sum((x - mx) * (y - my) for x, y in rows) / sum((x - mx) ** 2 for x, _ in rows), 2)
    (HERE / "data/ties_posthoc.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
