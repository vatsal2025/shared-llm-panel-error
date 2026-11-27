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
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import paired

DRAWS = 10000
MODELS = ("gpt-4o", "deepseek-v4-flash", "grok-4")
LABELS = ("key", "shared", "unchosen")
STRATA = (1, 2, 3)
PATTERN = re.compile(r"(?i)final_answer_letter\W{0,4}([ABCD])\b")
CONFIDENCE = re.compile(r"(?i)confidence\W{0,4}(high|medium|low)\b")
MISSING = re.compile(r"(?i)missing_info\W{0,4}(true|false)\b")
TRIAGE = ROOT / "eval/v2/r41_triage_replica"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def parse(text):
    found = PATTERN.findall(text or "")
    return found[-1].upper() if found else None


def last(pattern, text):
    found = pattern.findall(text or "")
    return found[-1].lower() if found else None


def flagged(answers, label, rule, confidences=None):
    if rule == "high_any":
        return int(any(answer is not None and answer != label and confidence == "high" for answer, confidence in zip(answers, confidences)))
    parsed = [answer for answer in answers if answer is not None]
    if rule == "majority":
        return int(any(parsed.count(option) >= 2 and option != label for option in "ABCD"))
    if rule == "unanimous":
        return int(len(parsed) == len(answers) and len(set(parsed)) == 1 and parsed[0] != label)
    return int(any(answer != label for answer in parsed))


def slope(rows):
    n = len(rows)
    mx = sum(x for x, _ in rows) / n
    my = sum(y for _, y in rows) / n
    sxx = sum((x - mx) ** 2 for x, _ in rows)
    return sum((x - mx) * (y - my) for x, y in rows) / sxx if sxx else 0.0


def holm(values):
    order = sorted(values, key=lambda name: values[name])
    adjusted = {}
    running = 0.0
    for rank, name in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * values[name]))
        adjusted[name] = running
    return adjusted


def main():
    items = json.loads((ROOT / "eval/v2/r26_panel_belief/data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((DATA / "requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect((DATA / "collection.sqlite3").as_uri() + "?mode=ro", uri=True)
    latest = {}
    for key, _, status, raw in database.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    answers = {}
    confidences = {}
    missing = {}
    coverage = {model: 0 for model in MODELS}
    for job in requests:
        response = latest.get(job["key"])
        text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None
        answer = parse(text)
        coverage[job["model"]] += answer is not None
        answers.setdefault(job["qid"], {})[job["model"]] = answer
        confidences.setdefault(job["qid"], {})[job["model"]] = last(CONFIDENCE, text)
        missing.setdefault(job["qid"], {})[job["model"]] = last(MISSING, text)
    qids = sorted(items)
    letters = {qid: {label: "ABCD"[items[qid][label]] if isinstance(items[qid][label], int) else items[qid][label] for label in LABELS} for qid in qids}
    escape = {rule: {label: {qid: 1 - flagged([answers[qid].get(model) for model in MODELS], letters[qid][label], rule, [confidences[qid].get(model) for model in MODELS]) for qid in qids} for label in LABELS} for rule in ("majority", "unanimous", "any", "high_any")}
    primary = escape["majority"]
    t1 = paired(primary["shared"], primary["unchosen"], qids, "greater")
    rows = [(items[qid]["stratum"], primary["shared"][qid] - primary["unchosen"][qid]) for qid in qids]
    observed = slope(rows)
    rng = random.Random(4502)
    draws = sorted(slope([rows[rng.randrange(len(rows))] for _ in rows]) for _ in range(DRAWS))
    t2 = {"slope_points": round(100 * observed, 2), "one_sided_lower95_points": round(100 * draws[int(0.05 * DRAWS)], 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "bootstrap_p_le_zero": max(sum(value <= 0 for value in draws) / DRAWS, 1 / DRAWS), "n": len(rows)}
    adjusted = holm({"t1": t1["exact_mcnemar_p"], "t2": t2["bootstrap_p_le_zero"]})
    t1["holm_p"] = adjusted["t1"]
    t1["holds"] = adjusted["t1"] < 0.05
    t2["holm_p"] = adjusted["t2"]
    t2["holds"] = adjusted["t2"] < 0.05 and t2["one_sided_lower95_points"] > 0
    rates = {}
    scopes = (("all", qids), ("harvest", [qid for qid in qids if items[qid]["in_harvest"]]), *((f"stratum_{s}", [qid for qid in qids if items[qid]["stratum"] == s]) for s in STRATA))
    for rule in escape:
        for scope, members in scopes:
            rates[f"{rule}|{scope}"] = {"n": len(members), **{label: sum(escape[rule][label][qid] for qid in members) for label in LABELS}}
    per_model = {model: {f"stratum_{s}": {"n": sum(items[qid]["stratum"] == s for qid in qids), **{label: sum(answers[qid].get(model) == letters[qid][label] for qid in qids if items[qid]["stratum"] == s) for label in LABELS}} for s in STRATA} for model in MODELS}
    confidence_by_model = {model: {f"stratum_{s}": {level: sum(confidences[qid].get(model) == level for qid in qids if items[qid]["stratum"] == s) for level in ("high", "medium", "low", None)} for s in STRATA} for model in MODELS}
    confidence_by_model = {model: {s: {str(k): v for k, v in cell.items()} for s, cell in value.items()} for model, value in confidence_by_model.items()}
    missing_true = {model: sum(missing[qid].get(model) == "true" for qid in qids) for model in MODELS}
    triage_requests = json.loads((TRIAGE / "data/requests.json").read_text(encoding="utf-8"))
    triage_db = sqlite3.connect((TRIAGE / "data/collection.sqlite3").as_uri() + "?mode=ro", uri=True)
    triage_latest = {}
    for key, _, status, raw in triage_db.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            triage_latest[key] = json.loads(raw)
    earlier = {}
    for job in triage_requests:
        response = triage_latest.get(job["key"])
        text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None
        found = re.findall(r"(?i)answer\s*:\s*\**\s*\(?\s*([ABCD])\b", text or "")
        earlier.setdefault(job["qid"], {})[job["model"]] = found[-1].upper() if found else None
    agreement_with_r41 = {model: {"both_parsed": sum(answers[qid].get(model) is not None and earlier.get(qid, {}).get(model) is not None for qid in qids), "same": sum(answers[qid].get(model) is not None and answers[qid].get(model) == earlier.get(qid, {}).get(model) for qid in qids)} for model in MODELS}
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "coverage": coverage, "C1": t1, "C2": t2, "escape_counts": rates, "answers_by_model": per_model, "confidence_by_model": confidence_by_model, "missing_info_true": missing_true, "agreement_with_r41": agreement_with_r41}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({key: result[key] for key in ("coverage", "C1", "C2", "missing_info_true", "agreement_with_r41")}, indent=1))
    for key, value in rates.items():
        print(key, value)


if __name__ == "__main__":
    main()
