import hashlib
import json
import random
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DOSE = ROOT / "eval/v2/r22_within_dose"
BELIEF = ROOT / "eval/v2/r26_panel_belief"
PASSAGES = ROOT / "eval/v2/r6_offbench/data/passages.jsonl"
OUT = ROOT / "latest/source_v3_16_draft/numbers_lexical_audit.tex"
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import operational, paired, PANEL
from collect import parsed_verdict, response_text

DRAWS = 10000


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tokens(text):
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-").replace("−", "-")
    return re.findall(r"[a-z0-9]+", text.lower())


def contains(passage, option):
    needle = tokens(option)
    hay = tokens(passage)
    if not needle:
        return False
    return any(hay[i:i + len(needle)] == needle for i in range(len(hay) - len(needle) + 1))


def slope(rows):
    n = len(rows)
    mx = sum(x for x, _ in rows) / n
    my = sum(y for _, y in rows) / n
    sxx = sum((x - mx) ** 2 for x, _ in rows)
    return sum((x - mx) * (y - my) for x, y in rows) / sxx if sxx else 0.0


def main():
    items = json.loads((DOSE / "data/items.json").read_text(encoding="utf-8"))
    candidates = json.loads((BELIEF / "data/items.json").read_text(encoding="utf-8"))
    passages = {}
    with PASSAGES.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            passages[row["pid"]] = row["text"]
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
    status = {}
    for qid in qids:
        options = candidates[qid]["candidate"]["options"]
        assert items[qid]["key"] == candidates[qid]["key"]
        text = passages[qid]
        option = lambda label: options["ABCD".index(items[qid][label])]
        status[qid] = {label: contains(text, option(label)) for label in ("key", "shared", "unchosen")}
    subset = [qid for qid in qids if status[qid]["key"] and not status[qid]["shared"] and accepted["shared"].get(qid) is not None and accepted["unchosen"].get(qid) is not None]
    by_stratum = {}
    for s in (1, 2, 3):
        members = [qid for qid in subset if items[qid]["stratum"] == s]
        everyone = [qid for qid in qids if items[qid]["stratum"] == s]
        by_stratum[str(s)] = {"questions": len(everyone), "lexical_subset": len(members), "shared_accepted_percent": round(100 * sum(accepted["shared"][q] for q in members) / len(members), 1), "unchosen_accepted_percent": round(100 * sum(accepted["unchosen"][q] for q in members) / len(members), 1)}
    test = paired(accepted["shared"], accepted["unchosen"], subset, "greater")
    pairs = [(items[qid]["stratum"], accepted["shared"][qid] - accepted["unchosen"][qid]) for qid in subset]
    rng = random.Random(4901)
    draws = sorted(slope([pairs[rng.randrange(len(pairs))] for _ in pairs]) for _ in range(DRAWS))
    result = {
        "status": "post hoc; no model requests; model-free key check: the key's option text appears as a contiguous token sequence in the source passage and the shared answer's does not; the frozen within-question verdicts are reanalysed on that subset",
        "inputs": {"r22/items.json": digest(DOSE / "data/items.json"), "r22/collection.sqlite3": digest(DOSE / "data/collection.sqlite3"), "r26/items.json": digest(BELIEF / "data/items.json"), "r6/passages.jsonl": digest(PASSAGES)},
        "code_sha256": digest(Path(__file__)),
        "counts": {"questions": len(qids), "key_in_passage": sum(v["key"] for v in status.values()), "shared_in_passage": sum(v["shared"] for v in status.values()), "unchosen_in_passage": sum(v["unchosen"] for v in status.values()), "lexical_subset_usable": len(subset)},
        "by_stratum": by_stratum,
        "difference": test,
        "slope": {"slope_points": round(100 * slope(pairs), 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "one_sided_lower95_points": round(100 * draws[int(0.05 * DRAWS)], 2)},
    }
    (HERE / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    interval = lambda cell: f"[{cell[0]:.1f}, {cell[1]:.1f}]"
    macros = {"LxN": len(subset), "LxKeyIn": result["counts"]["key_in_passage"], "LxDiff": f"{test['difference_points']:.1f}", "LxCI": interval(test["ci95_points"]), "LxSlope": f"{result['slope']['slope_points']:.1f}", "LxSlopeCI": interval(result["slope"]["ci95_points"])}
    assert all(name.isalpha() for name in macros)
    OUT.write_text("".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items())), encoding="utf-8", newline="\n")
    print(json.dumps({key: result[key] for key in ("counts", "by_stratum", "slope")}, indent=1))
    print(test)


if __name__ == "__main__":
    main()
