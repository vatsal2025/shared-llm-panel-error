import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DOSE = ROOT / "eval/v2/r22_within_dose"
OUT = ROOT / "latest/source_v3_16_draft/numbers_position_main.tex"
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import operational, paired, PANEL
from collect import parsed_verdict, response_text

DRAWS = 10000


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def slope(rows):
    n = len(rows)
    mx = sum(x for x, _ in rows) / n
    my = sum(y for _, y in rows) / n
    sxx = sum((x - mx) ** 2 for x, _ in rows)
    return sum((x - mx) * (y - my) for x, y in rows) / sxx if sxx else 0.0


def slope_interval(rows, seed):
    rng = random.Random(seed)
    draws = sorted(slope([rows[rng.randrange(len(rows))] for _ in rows]) for _ in range(DRAWS))
    return {"slope_points": round(100 * slope(rows), 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "n": len(rows)}


def main():
    items = json.loads((DOSE / "data/items.json").read_text(encoding="utf-8"))
    requests = json.loads((DOSE / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect((DOSE / "data/collection.sqlite3").as_uri() + "?mode=ro", uri=True)
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        verdict = parsed_verdict(response_text(response)) if status == 200 and response else None
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = verdict
    accepted = {proposal: {qid: operational([judges.get(model) for model in PANEL]) for qid, judges in table.items()} for proposal, table in votes.items()}
    qids = sorted(items)
    usable = [qid for qid in qids if accepted["shared"].get(qid) is not None and accepted["unchosen"].get(qid) is not None]
    letter = lambda qid, label: items[qid][label] if isinstance(items[qid][label], str) else "ABCD"[items[qid][label]]
    positions = {label: {option: sum(letter(qid, label) == option for qid in qids) for option in "ABCD"} for label in ("key", "shared", "unchosen")}
    off_a = [qid for qid in usable if letter(qid, "shared") != "A" and letter(qid, "unchosen") != "A"]
    before = [qid for qid in usable if letter(qid, "shared") < letter(qid, "unchosen")]
    after = [qid for qid in usable if letter(qid, "shared") > letter(qid, "unchosen")]
    stratum_rows = lambda members: [(items[qid]["stratum"], accepted["shared"][qid] - accepted["unchosen"][qid]) for qid in members]
    result = {
        "status": "post hoc; no model requests; answer-position checks of the frozen within-question experiment, whose shared-answer ties were broken by option letter",
        "inputs": {name: digest(DOSE / name) for name in ("data/items.json", "data/main_requests.json", "data/collection.sqlite3")},
        "code_sha256": digest(Path(__file__)),
        "positions": positions,
        "neither_at_A": {"difference": paired(accepted["shared"], accepted["unchosen"], off_a, "greater"), "slope": slope_interval(stratum_rows(off_a), 4801)},
        "shared_listed_first": paired(accepted["shared"], accepted["unchosen"], before, "greater"),
        "shared_listed_second": paired(accepted["shared"], accepted["unchosen"], after, "greater"),
    }
    (HERE / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    interval = lambda cell: f"[{cell[0]:.1f}, {cell[1]:.1f}]"
    oa = result["neither_at_A"]
    macros = {"PoSharedA": positions["shared"]["A"], "PoUnchosenA": positions["unchosen"]["A"], "PoOaN": oa["difference"]["n"], "PoOaDiff": f"{oa['difference']['difference_points']:.1f}", "PoOaCI": interval(oa["difference"]["ci95_points"]), "PoOaSlope": f"{oa['slope']['slope_points']:.1f}", "PoOaSlopeCI": interval(oa["slope"]["ci95_points"]), "PoFirstDiff": f"{result['shared_listed_first']['difference_points']:.1f}", "PoSecondDiff": f"{result['shared_listed_second']['difference_points']:.1f}"}
    assert all(name.isalpha() for name in macros)
    OUT.write_text("".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items())), encoding="utf-8", newline="\n")
    print(json.dumps({key: result[key] for key in ("positions", "neither_at_A")}, indent=1))
    print(result["shared_listed_first"]["difference_points"], result["shared_listed_first"]["n"], result["shared_listed_second"]["difference_points"], result["shared_listed_second"]["n"])


if __name__ == "__main__":
    main()
