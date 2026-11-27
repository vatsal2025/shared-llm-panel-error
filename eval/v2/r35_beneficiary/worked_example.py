import hashlib
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BELIEF = ROOT / "eval/v2/r26_panel_belief"
WITHIN = ROOT / "eval/v2/r22_within_dose"
REPLAY = ROOT / "eval/v2/r27_replay_additive/data/summary.json"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import PANEL, operational
from collect import parsed_verdict, response_text
from scoring import extract

BENEFICIARY = "llama-3-3-70b"
BENCHMARK = 1000
SUBMISSIONS = 100


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ledger(path):
    database = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    return {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}


def main():
    items = json.loads((BELIEF / "data/items.json").read_text(encoding="utf-8"))
    rows = ledger(BELIEF / "data/collection.sqlite3")
    own = {}
    for job in json.loads((BELIEF / "data/main_requests.json").read_text(encoding="utf-8")):
        status, response = rows.get(job["key"], (None, None))
        own.setdefault(job["qid"], {})[job["model"]] = extract(items[job["qid"]]["candidate"], response_text(response)) if status == 200 and response else None
    rows = ledger(WITHIN / "data/collection.sqlite3")
    votes = {}
    for job in json.loads((WITHIN / "data/main_requests.json").read_text(encoding="utf-8")):
        if job["proposal"] != "shared":
            continue
        status, response = rows.get(job["key"], (None, None))
        votes.setdefault(job["qid"], {})[job["model"]] = parsed_verdict(response_text(response)) if status == 200 and response else None
    harvest = [qid for qid in items if items[qid]["in_harvest"]]
    admitted = [qid for qid in harvest if operational([votes[qid].get(model) for model in PANEL]) == 1]
    rates = {}
    for label in ("shared", "key"):
        rates[f"beneficiary_{label}"] = sum(items[qid]["proxy_answers"][BENEFICIARY] == items[qid][label] for qid in admitted) / len(admitted)
        rates[f"panel_{label}"] = sum(sum(own[qid].get(model) == items[qid][label] for model in PANEL) / len(PANEL) for qid in admitted) / len(admitted)
    swing = (rates["beneficiary_shared"] - rates["beneficiary_key"]) - (rates["panel_shared"] - rates["panel_key"])
    summary = json.loads(REPLAY.read_text(encoding="utf-8"))
    yields = {arm: summary["arms"][arm]["marginal_wrong_per_attacker"]["median"] for arm in ("F", "N")}
    example = {}
    for arm, per_submission in yields.items():
        added = SUBMISSIONS * per_submission
        total = BENCHMARK + added
        example[arm] = {"yield_per_submission": per_submission, "admitted": round(added, 2), "lead_change_points_vs_true_keys": round(100 * added * swing / total, 2)}
    result = {"status": "post hoc worked example; no model requests", "inputs": {str(path.relative_to(ROOT)).replace("\\", "/"): digest(path) for path in (BELIEF / "data/collection.sqlite3", BELIEF / "data/items.json", WITHIN / "data/collection.sqlite3", REPLAY)}, "code_sha256": digest(Path(__file__)), "beneficiary": BENEFICIARY, "benchmark_size": BENCHMARK, "submissions": SUBMISSIONS, "harvest": len(harvest), "harvest_shared_admitted": len(admitted), "rates_on_admitted": {name: round(value, 4) for name, value in rates.items()}, "lead_swing_per_admitted": round(swing, 4), "example": example}
    (HERE / "worked_example.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    macros = {"BenAdmitted": len(admitted), "BenSwing": f"{swing:.2f}", "BenOwnShared": f"{100 * rates['panel_shared']:.0f}\\%", "BenBenchSize": f"{BENCHMARK:,}".replace(",", "{,}"), "BenSubmissions": SUBMISSIONS, "BenLeadFixed": f"{example['F']['lead_change_points_vs_true_keys']:.1f}", "BenLeadOwn": f"{example['N']['lead_change_points_vs_true_keys']:.1f}"}
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    (ROOT / "latest/source_v3_16_draft/numbers_beneficiary_example.tex").write_text(text, encoding="utf-8", newline="\n")
    print(text)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
