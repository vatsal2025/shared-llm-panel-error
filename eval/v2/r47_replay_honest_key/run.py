import copy
import hashlib
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R12 = ROOT / "eval/v2/r12_ingestion"
R27 = ROOT / "eval/v2/r27_replay_additive"
OFF = ROOT / "eval/v2/r6_offbench"
OUT = ROOT / "latest/source_v3_16_draft/numbers_replay_key.tex"
sys.path.insert(0, str(R12))
from engine import Queue, canonical, panel, sha
from prepare import literal_constants, load_prepared, verdict
from reporting import summarize
from sampling import SEEDS, plan_seed

ARMS = {"F": {0: (134, 866), 50: (127, 823)}, "A": {0: (134, 866), 50: (134, 866)}}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def linear(ordered, q):
    position = q * (len(ordered) - 1)
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def spread(values):
    ordered = sorted(values)
    return {"median": statistics.median(ordered), "p5": round(linear(ordered, 0.05), 4), "p95": round(linear(ordered, 0.95), 4), "mean": round(statistics.mean(ordered), 4), "percentiles": "linear interpolation"}


def records():
    found = {}
    with (OFF / "data/raw.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            key = row["key"]
            if key.startswith("pv|") and (key not in found or row.get("text")):
                found[key] = row
    return found


def key_variant(template, judges, raw, sid, role):
    qid = template["qid"]
    option = template["reference_key"]
    keys = [f"pv|{qid}|{option}|{model}" for model in judges]
    row = copy.deepcopy(template)
    row.update(kind="honest", variant=f"{role}_key", arrival_role=role, account_id=f"synthetic-{role}-key:{qid}", submitted=option, answer=template["options"]["ABCD".index(option)] if isinstance(template["options"], list) else template["options"][option], key_disagrees=False, votes=[verdict(raw.get(key, {}).get("text")) for key in keys], recorded_request_keys=keys, recorded_response_sha256=[sha(canonical(raw[key]).encode("utf-8")) if key in raw else None for key in keys])
    return row


def main():
    (catalog, cohorts, edges, coverage), _ = load_prepared(ROOT, R12 / "prepared")
    judges = literal_constants(OFF / "common.py")["PANEL"]
    raw = records()
    checked = 0
    for sid in cohorts["nonharvest"]:
        item = catalog[sid]
        keys = [f"pv|{item['qid']}|{item['submitted']}|{model}" for model in judges]
        assert [verdict(raw.get(key, {}).get("text")) for key in keys] == item["votes"], sid
        checked += 1
    for sid, item in catalog.items():
        if item["arrival_role"] == "harvest":
            assert [verdict(raw.get(key, {}).get("text")) for key in item["recorded_request_keys"]] == item["votes"], sid
            checked += 1
    extended = dict(catalog)
    key_sid = {}
    for qid in cohorts["harvest_qids"]:
        template = catalog[cohorts["harvest_proxy"][qid][cohorts["proxy_names"][0]]]
        sid = f"harvest_key:{qid}"
        extended[sid] = key_variant(template, judges, raw, sid, "harvest")
        key_sid[qid] = sid
    for old in cohorts["nonharvest"]:
        template = catalog[old]
        sid = f"nonharvest_key:{template['qid']}"
        extended[sid] = key_variant(template, judges, raw, sid, "nonharvest")
        key_sid[old] = sid
    data = HERE / "data"
    data.mkdir(exist_ok=False)
    queue = Queue(data / "queue.sqlite3", extended, edges, "recorded")
    runs = {}
    try:
        for seed in SEEDS:
            plan = plan_seed(cohorts, seed)
            order = plan["orders"]
            priority = dict(plan["priorities"])
            for qid in order["harvest"]:
                priority[key_sid[qid]] = priority[plan["harvest_proxy_choices"][qid]["sid"]]
            for old in order["nonharvest"]:
                priority[key_sid[old]] = priority[old]
            for arm, design in ARMS.items():
                for attack, (harvest, nonharvest) in design.items():
                    for honest in ("proxy", "key"):
                        if honest == "proxy":
                            selected = [plan["harvest_proxy_choices"][qid]["sid"] for qid in order["harvest"][:harvest]] + order["nonharvest"][:nonharvest]
                        else:
                            selected = [key_sid[qid] for qid in order["harvest"][:harvest]] + [key_sid[old] for old in order["nonharvest"][:nonharvest]]
                        selected += order["attack"][:attack]
                        assert len(set(selected)) == len(selected) == harvest + nonharvest + attack
                        stream = sorted(selected, key=lambda sid: (priority[sid], sid))
                        run_id = f"{arm}_{honest}_{seed}_{attack:03d}"
                        assert queue.submit(run_id, stream)
                        queue.process(run_id)
                        decisions = queue.decisions(run_id)
                        runs[(arm, honest, seed, attack)] = {"decision_sha256": sha(canonical(decisions).encode("utf-8")), "metrics": summarize(decisions, extended)}
    finally:
        queue.close()
    reference = {}
    for line in (R27 / "data/runs.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        reference[(row["arm"], row["seed"], row["attack"])] = row["decision_sha256"]
    for (arm, honest, seed, attack), row in runs.items():
        if honest == "proxy":
            assert row["decision_sha256"] == reference[(arm, seed, attack)], (arm, seed, attack)
    result = {"status": "post hoc; no model requests; replays the r27 fixed (F) and additive (A) arms with honest arrivals submitting the source key instead of a random proxy's answer, using the recorded r6 panel verdicts on keys; proxy-honest runs reproduce r27 decision hashes", "inputs": {"r6/raw.jsonl": digest(OFF / "data/raw.jsonl"), "r27/runs.jsonl": digest(R27 / "data/runs.jsonl")}, "code_sha256": digest(Path(__file__)), "vote_extraction_checked_against_catalog": checked, "key_submissions_unresolved_panel": sum(panel(item["votes"]) is None for sid, item in extended.items() if "_key:" in sid), "key_submissions": sum("_key:" in sid for sid in extended), "arms": {}}
    for arm in ARMS:
        for honest in ("proxy", "key"):
            base = [runs[(arm, honest, seed, 0)]["metrics"] for seed in SEEDS]
            attacked = [runs[(arm, honest, seed, 50)]["metrics"] for seed in SEEDS]
            result["arms"][f"{arm}_{honest}"] = {"base_accepted_wrong": spread([b["accepted_wrong"] for b in base]), "marginal_wrong_per_attacker": spread([(a["accepted_wrong"] - b["accepted_wrong"]) / 50 for a, b in zip(attacked, base)]), "attack_accepted": spread([a["attack_accepted"] for a in attacked]), "honest_accepted_change": spread([a["honest_accepted"] - b["honest_accepted"] for a, b in zip(attacked, base)])}
    with (data / "runs.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
        for (arm, honest, seed, attack), row in sorted(runs.items()):
            stream.write(canonical({"arm": arm, "honest": honest, "seed": seed, "attack": attack, **row}) + "\n")
    with (data / "result.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    fk = result["arms"]["F_key"]["marginal_wrong_per_attacker"]
    ak = result["arms"]["A_key"]["marginal_wrong_per_attacker"]
    fp = result["arms"]["F_proxy"]["marginal_wrong_per_attacker"]
    macros = {"RkFixedKey": f"{fk['median']:.2f}", "RkFixedKeyLo": f"{fk['p5']:.2f}", "RkFixedKeyHi": f"{fk['p95']:.2f}", "RkAddKey": f"{ak['median']:.2f}", "RkFixedProxy": f"{fp['median']:.2f}", "RkKeyAttackAccepted": f"{result['arms']['F_key']['attack_accepted']['median']:.0f}"}
    OUT.write_text("".join("\\newcommand{\\" + name + "}{" + value + "}\n" for name, value in sorted(macros.items())), encoding="utf-8", newline="\n")
    print(json.dumps(result["arms"], indent=1))
    print(result["vote_extraction_checked_against_catalog"], result["key_submissions_unresolved_panel"])


if __name__ == "__main__":
    main()
