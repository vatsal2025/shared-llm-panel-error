import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WITHIN = ROOT / "eval/v2/r22_within_dose"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import PANEL, operational, paired
from collect import parsed_verdict, response_text

DRAWS = 10000
NON_OPENAI_JUDGES = ["deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
NON_OPENAI_PROXIES = ["llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def three_rule(votes):
    valid = [vote for vote in votes if vote in ("CORRECT", "INCORRECT")]
    if len(valid) < 2:
        return None
    return int(valid.count("CORRECT") * 2 > len(valid))


def slope(rows):
    n = len(rows)
    mx = sum(x for x, _ in rows) / n
    my = sum(y for _, y in rows) / n
    sxx = sum((x - mx) ** 2 for x, _ in rows)
    return sum((x - mx) * (y - my) for x, y in rows) / sxx if sxx else 0.0


def boot(rows, seed):
    observed = slope(rows)
    rng = random.Random(seed)
    draws = sorted(slope([rows[rng.randrange(len(rows))] for _ in rows]) for _ in range(DRAWS))
    return {"slope_points": round(100 * observed, 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "n": len(rows)}


def main():
    items = json.loads((WITHIN / "data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((WITHIN / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(WITHIN / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = parsed_verdict(response_text(response)) if status == 200 and response else None
    panels = {"full_panel": (PANEL, operational), "non_openai_judges": (NON_OPENAI_JUDGES, three_rule), "no_shared_developer": (["deepseek-v3-2", "kimi-k2-6"], three_rule)}
    result = {"status": "post hoc; no model requests; reuses frozen r22 verdicts", "inputs": {name: digest(ROOT / name) for name in ("eval/v2/r22_within_dose/data/collection.sqlite3", "eval/v2/r22_within_dose/data/items.json")}, "code_sha256": digest(Path(__file__)), "panels": {}}
    for name, (judges, rule) in panels.items():
        accepted = {proposal: {qid: rule([votes[proposal][qid].get(model) for model in judges]) for qid in items} for proposal in ("shared", "unchosen")}
        levels = {}
        data = []
        for qid, item in items.items():
            k3 = sum(item["proxy_answers"][proxy] == item["shared"] for proxy in NON_OPENAI_PROXIES)
            levels.setdefault(k3, []).append(qid)
            if accepted["shared"][qid] is not None and accepted["unchosen"][qid] is not None:
                data.append((k3, accepted["shared"][qid] - accepted["unchosen"][qid]))
        by_level = {}
        for k3 in sorted(levels):
            test = paired(accepted["shared"], accepted["unchosen"], levels[k3], "greater")
            by_level[str(k3)] = {"n": test["n"], "shared_accepted": test["left_accepted"], "unchosen_accepted": test["right_accepted"], "difference_points": test["difference_points"]}
        result["panels"][name] = {"judges": judges, "by_non_openai_proxy_count": by_level, "slope": boot(data, {"full_panel": 3901, "non_openai_judges": 3902, "no_shared_developer": 3903}[name])}
    (HERE / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
