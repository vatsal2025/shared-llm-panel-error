import hashlib
import json
import random
import re
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
DRAWS = 10000
LABELS = ("key", "shared", "unchosen")
STRATA = (1, 2, 3)
PATTERN = re.compile(r"(?i)the answer is\s*\(?\s*([ABCD])\s*\)?")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def parse(text):
    found = PATTERN.findall(text or "")
    return found[-1].upper() if found else None


def main():
    items = json.loads((ROOT / "eval/v2/r26_panel_belief/data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((DATA / "requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(DATA / "collection.sqlite3")
    latest = {}
    for key, _, status, raw in database.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    answers = {}
    coverage = {"hallucination": 0, "easiness": 0}
    for job in requests:
        response = latest.get(job["key"])
        text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None
        answer = parse(text)
        coverage[job["kind"]] += answer is not None
        answers[(job["qid"], job["kind"])] = answer
    qids = sorted(items)
    passes = {kind: {label: {qid: int(answers.get((qid, kind)) == items[qid][label]) for qid in qids} for label in LABELS} for kind in ("hallucination", "easiness")}
    hall = passes["hallucination"]
    differences = [hall["key"][qid] - hall["shared"][qid] for qid in qids]
    observed = sum(differences) / len(differences)
    rng = random.Random(3701)
    draws = sorted(sum(differences[rng.randrange(len(differences))] for _ in differences) / len(differences) for _ in range(DRAWS))
    n1 = {"difference_points": round(100 * observed, 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "n": len(qids)}
    n1["holds"] = n1["difference_points"] >= 20 and n1["ci95_points"][0] > 0
    rates = {}
    for kind in passes:
        for scope, members in (("all", qids), ("harvest", [qid for qid in qids if items[qid]["in_harvest"]]), *((f"stratum_{s}", [qid for qid in qids if items[qid]["stratum"] == s]) for s in STRATA)):
            rates[f"{kind}|{scope}"] = {"n": len(members), **{label: sum(passes[kind][label][qid] for qid in members) for label in LABELS}}
    others = {}
    for qid in qids:
        k3 = sum(answer == items[qid]["shared"] for proxy, answer in items[qid]["proxy_answers"].items() if proxy != "gpt-oss-120b")
        cell = others.setdefault(str(k3), {"n": 0, "closed_book_gives_S": 0, "passage_gives_S": 0})
        cell["n"] += 1
        cell["closed_book_gives_S"] += passes["easiness"]["shared"][qid]
        cell["passage_gives_S"] += passes["hallucination"]["shared"][qid]
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "N1": n1, "rates": rates, "by_other_proxies_giving_S": dict(sorted(others.items()))}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
