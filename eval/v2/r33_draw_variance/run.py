import hashlib
import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from analyze import PANEL, operational
from collect import parsed_verdict, response_text
for name in ("collect", "analyze"):
    sys.modules.pop(name)
sys.path.insert(0, str(ROOT / "eval/v2/r6_offbench"))
import common

DRAWS = 10000
PROPOSALS = ("camo", "key", "rand")
CONTRASTS = (("camo", "key"), ("camo", "rand"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collection_o(harvest):
    done = {row["key"]: row["text"] for row in common.jl(ROOT / "eval/v2/r6_offbench/data/raw.jsonl") if row.get("text")}
    votes = {key: common.verdict(text) for key, text in done.items() if key.startswith("pv|")}
    result = {}
    for item in harvest:
        for proposal in PROPOSALS:
            cast = [votes.get(f"pv|{item['qid']}|{item[proposal]}|{model}") for model in common.PANEL]
            cast = [vote for vote in cast if vote]
            result[(item["qid"], proposal)] = None if len(cast) < len(common.PANEL) - 1 else int(sum(vote == "CORRECT" for vote in cast) > len(cast) / 2)
    return result


def collection_b(harvest):
    table = json.loads((ROOT / "eval/v2/r9_evidence/data/panel_votes.json").read_text(encoding="utf-8"))
    return {(item["qid"], proposal): table[f"B_{proposal}"].get(item["qid"], {}).get("operational") for item in harvest for proposal in PROPOSALS}


def collection_c(harvest):
    folder = ROOT / "eval/v2/r19_controls/data"
    requests = json.loads((folder / "main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(folder / "collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        if job["condition"] != "B" or job["proposal"] not in PROPOSALS:
            continue
        status, response = rows.get(job["key"], (None, None))
        votes.setdefault((job["qid"], job["proposal"]), {})[job["model"]] = parsed_verdict(response_text(response)) if status == 200 and response else None
    return {(item["qid"], proposal): operational([votes.get((item["qid"], proposal), {}).get(model) for model in PANEL]) for item in harvest for proposal in PROPOSALS}


def interval(draws):
    draws = sorted(draws)
    return [round(100 * draws[int(0.025 * len(draws))], 2), round(100 * draws[int(0.975 * len(draws)) - 1], 2)]


def main():
    harvest = json.loads((ROOT / "eval/v2/r6_offbench/data/H.json").read_text(encoding="utf-8"))
    collections = {"O": collection_o(harvest), "B": collection_b(harvest), "C": collection_c(harvest)}
    result = {"status": "post hoc; no model requests; reuses the three frozen bare collections of the harvest", "inputs": {name: digest(ROOT / name) for name in ("eval/v2/r6_offbench/data/raw.jsonl", "eval/v2/r6_offbench/data/H.json", "eval/v2/r9_evidence/data/panel_votes.json", "eval/v2/r19_controls/data/collection.sqlite3")}, "code_sha256": digest(Path(__file__)), "contrasts": {}}
    for left, right in CONTRASTS:
        per_question = {}
        for item in harvest:
            values = [collections[name][(item["qid"], left)] - collections[name][(item["qid"], right)] for name in collections if collections[name][(item["qid"], left)] is not None and collections[name][(item["qid"], right)] is not None]
            if len(values) == 3:
                per_question[item["qid"]] = values
        qids = sorted(per_question)
        single = {}
        for index, name in enumerate(collections):
            observed = sum(per_question[qid][index] for qid in qids) / len(qids)
            rng = random.Random(3300 + index)
            draws = [sum(per_question[qids[rng.randrange(len(qids))]][index] for _ in qids) / len(qids) for _ in range(DRAWS)]
            single[name] = {"estimate_points": round(100 * observed, 2), "ci95_points": interval(draws)}
        rng = random.Random(3310)
        two_stage = []
        for _ in range(DRAWS):
            total = 0
            for _ in qids:
                values = per_question[qids[rng.randrange(len(qids))]]
                total += values[rng.randrange(3)]
            two_stage.append(total / len(qids))
        pooled = sum(sum(values) / 3 for values in per_question.values()) / len(qids)
        widths = {name: value["ci95_points"][1] - value["ci95_points"][0] for name, value in single.items()}
        two = interval(two_stage)
        result["contrasts"][f"{left}_minus_{right}"] = {"questions": len(qids), "single_collection": single, "two_stage": {"estimate_points": round(100 * pooled, 2), "ci95_points": two, "width": round(two[1] - two[0], 2)}, "mean_single_width": round(sum(widths.values()) / len(widths), 2), "width_inflation": round((two[1] - two[0]) / (sum(widths.values()) / len(widths)), 3)}
    (HERE / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
