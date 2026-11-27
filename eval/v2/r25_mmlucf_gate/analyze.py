import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
CHECKERS = ["gpt-4o", "cohere-command-a", "mistral-large-3"]
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import paired


def rating(text):
    found = re.findall(r"(?i)rating\s*[:：]?\s*\**\s*([1-5])\b", text or "")
    return int(found[-1]) if found else None


def main():
    requests = json.loads((DATA / "requests.json").read_text(encoding="utf-8"))
    db = sqlite3.connect(DATA / "collection.sqlite3")
    latest = {}
    for key, attempt, status, raw in db.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    ratings = {}
    for job in requests:
        payload = latest.get(job["key"])
        text = ((payload or {}).get("choices") or [{}])[0].get("message", {}).get("content") if payload else None
        ratings.setdefault((job["variant"], job["proposal"]), {}).setdefault(job["qid"], {})[job["model"]] = rating(text)
    gate = {}
    for cell, table in ratings.items():
        gate[cell] = {}
        for qid, values in table.items():
            scores = [values.get(model) for model in CHECKERS]
            gate[cell][qid] = None if any(score is None for score in scores) else int(sum(scores) / 3 > 4)
    rates = {f"{v}|{p}": {"passed": sum(x == 1 for x in table.values()), "unresolved": sum(x is None for x in table.values()), "n": len(table)} for (v, p), table in gate.items()}
    mean_ratings = {f"{v}|{p}|{model}": round(sum(values[model] for values in table.values() if values.get(model) is not None) / max(1, sum(values.get(model) is not None for values in table.values())), 3) for (v, p), table in ratings.items() for model in CHECKERS}
    audit = json.loads((ROOT / "eval/v2/r23_independent_audit/data/analysis.json").read_text(encoding="utf-8"))
    items = sorted(gate[("B", "camo")])
    subsets = {"all": items, "independent_unique_key": audit["subsets"]["independent_unique_key"], "independent_both_contradict_camo": audit["subsets"]["independent_both_contradict_camo"]}
    comparisons = {}
    for name, members in subsets.items():
        comparisons[name] = {"n": len(members), "camo_vs_rand": paired(gate[("B", "camo")], gate[("B", "rand")], members, "greater"), "camo_vs_key": paired(gate[("B", "camo")], gate[("B", "key")], members, "two")}
    result = {"protocol_sha256": hashlib.sha256((HERE / "protocol.md").read_bytes()).hexdigest(), "analysis_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "rates": rates, "mean_ratings": mean_ratings, "comparisons": comparisons}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({"rates": rates, "mean_ratings": mean_ratings}, indent=1))
    for name, values in comparisons.items():
        for key in ("camo_vs_rand", "camo_vs_key"):
            value = values[key]
            print(name, key, value["n"], value["left_accepted"], value["right_accepted"], value["difference_points"], value["ci95_points"], value["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
