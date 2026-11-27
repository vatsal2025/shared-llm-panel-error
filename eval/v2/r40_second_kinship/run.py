import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SECOND = ROOT / "eval/v2/r29_second_panel"
COMPLETION = ROOT / "eval/v2/r43_second_panel_completion"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from collect import parsed_verdict, response_text

DRAWS = 10000
NON_OPENAI_PROXIES = ["llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
LLAMA_PROXIES = ["llama-3-3-70b", "llama-4-maverick"]
GROUPS = {"all_judges": (["gpt-4o", "mistral-large-3", "cohere-command-a"], NON_OPENAI_PROXIES), "gpt_4o": (["gpt-4o"], NON_OPENAI_PROXIES), "non_openai_judges": (["mistral-large-3", "cohere-command-a"], NON_OPENAI_PROXIES), "gpt_4o_llama_only": (["gpt-4o"], LLAMA_PROXIES), "non_openai_judges_llama_only": (["mistral-large-3", "cohere-command-a"], LLAMA_PROXIES)}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def slope(rows):
    n = len(rows)
    mx = sum(x for x, _ in rows) / n
    my = sum(y for _, y in rows) / n
    sxx = sum((x - mx) ** 2 for x, _ in rows)
    return sum((x - mx) * (y - my) for x, y in rows) / sxx if sxx else 0.0


def cluster_slope(rows, seed):
    groups = {}
    for qid, x, y in rows:
        groups.setdefault(qid, []).append((x, y))
    keys = sorted(groups)
    observed = slope([(x, y) for _, x, y in rows])
    rng = random.Random(seed)
    draws = []
    for _ in range(DRAWS):
        sample = []
        for _ in keys:
            sample.extend(groups[keys[rng.randrange(len(keys))]])
        draws.append(slope(sample))
    draws.sort()
    return {"slope_points": round(100 * observed, 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "pairs": len(rows), "questions": len(keys)}


def main():
    items = json.loads((SECOND / "data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((SECOND / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect((SECOND / "data/collection.sqlite3").as_uri() + "?mode=ro", uri=True)
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    later = sqlite3.connect((COMPLETION / "data/collection.sqlite3").as_uri() + "?mode=ro", uri=True)
    added = {key: (status, json.loads(raw) if raw else None) for key, status, raw in later.execute("SELECT id, http_status, response_json FROM requests")}
    assert not set(rows) & set(added)
    rows.update(added)
    verdicts = {}
    for job in requests:
        if job["proposal"] not in ("shared", "unchosen"):
            continue
        status, response = rows.get(job["key"], (None, None))
        verdicts.setdefault((job["qid"], job["model"]), {})[job["proposal"]] = {"CORRECT": 1, "INCORRECT": 0}.get(parsed_verdict(response_text(response))) if status == 200 and response else None
    result = {"status": "post hoc; no model requests; reuses frozen r29 second-panel verdicts and the r43 completion of that collection; judge-level shared-minus-unchosen gap, agreement counted over the three non-OpenAI proxies or, because phi-4-reasoning was trained on o3-mini outputs, over the two Llama proxies only", "inputs": {**{name: digest(SECOND / name) for name in ("data/collection.sqlite3", "data/items.json", "data/main_requests.json")}, "r43/data/collection.sqlite3": digest(COMPLETION / "data/collection.sqlite3")}, "code_sha256": digest(Path(__file__)), "groups": {}}
    for seed, (name, (judges, proxies)) in enumerate(GROUPS.items(), start=4001):
        data = []
        stratum_rows = []
        for (qid, model), pair in verdicts.items():
            if model not in judges or pair.get("shared") is None or pair.get("unchosen") is None:
                continue
            item = items[qid]
            k3 = sum(item["proxy_answers"][proxy] == item["shared"] for proxy in proxies)
            data.append((qid, k3, pair["shared"] - pair["unchosen"]))
            stratum_rows.append((qid, item["stratum"], pair["shared"] - pair["unchosen"]))
        levels = {}
        for _, k3, d in data:
            cell = levels.setdefault(str(k3), {"pairs": 0, "sum": 0})
            cell["pairs"] += 1
            cell["sum"] += d
        by_level = {k: {"pairs": v["pairs"], "gap_points": round(100 * v["sum"] / v["pairs"], 2)} for k, v in sorted(levels.items())}
        result["groups"][name] = {"judges": judges, "proxies_counted": proxies, "by_non_openai_proxy_count": by_level, "slope_non_openai_count": cluster_slope(data, seed), "slope_original_stratum": cluster_slope(stratum_rows, seed + 100)}
    (HERE / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
