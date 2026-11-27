import hashlib
import importlib.util
import json
import random
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
WITHIN = ROOT / "eval/v2/r22_within_dose"
READERS = ["mistral-large-3", "cohere-command-a"]
DRAWS = 10000
STRATA = (1, 2, 3)


def load_module(name, path):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


evidence = load_module("r9_evidence_analyze", ROOT / "eval/v2/r9_evidence/analyze.py")
controls = load_module("r19_controls_analyze", ROOT / "eval/v2/r19_controls/analyze.py")
sys.path.insert(0, str(ROOT / "eval/v2/r19_controls"))
from collect import parsed_verdict, response_text


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def latest_responses(path):
    database = sqlite3.connect(path)
    latest = {}
    for key, _, status, raw in database.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    return latest


def view(text, packet, binding, item):
    parsed = evidence.audit_response(text, packet)
    if not parsed["parsed"]:
        return None
    index = binding["original_option_indices"]
    labels = {"ABCD"[index["ABCD".index(letter)]]: label for letter, label in parsed["labels"].items()}
    quotes = {"ABCD"[index["ABCD".index(letter)]]: valid for letter, valid in parsed["valid_quotes"].items()}
    key = binding["reference_key"]
    entailed = [letter for letter, label in labels.items() if label == "entailed"]
    unique = entailed == [key] and parsed["eligible"] and quotes[key] and not parsed["ambiguous"] and not parsed["ambiguity_reasons"]
    return {"unique_key": unique, "shared_contradicted": labels[item["shared"]] == "contradicted" and quotes[item["shared"]]}


def content(response):
    return ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None


def slope(rows):
    n = len(rows)
    mx = sum(x for x, _ in rows) / n
    my = sum(y for _, y in rows) / n
    sxx = sum((x - mx) ** 2 for x, _ in rows)
    return sum((x - mx) * (y - my) for x, y in rows) / sxx if sxx else 0.0


def adjusted(rows):
    xs = [(1.0, s, c) for s, c, _ in rows]
    ys = [y for _, _, y in rows]
    xtx = [[sum(a[i] * a[j] for a in xs) for j in range(3)] for i in range(3)]
    xty = [sum(a[i] * y for a, y in zip(xs, ys)) for i in range(3)]
    m = [row[:] + [v] for row, v in zip(xtx, xty)]
    for c in range(3):
        p = max(range(c, 3), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(3):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [a - f * b for a, b in zip(m[r], m[c])]
    return m[1][3] / m[1][1]


def boot(rows, statistic, seed):
    observed = statistic(rows)
    rng = random.Random(seed)
    draws = sorted(statistic([rows[rng.randrange(len(rows))] for _ in rows]) for _ in range(DRAWS))
    return {"estimate_points": round(100 * observed, 2), "one_sided_lower95_points": round(100 * draws[int(0.05 * DRAWS)], 2), "ci95_points": [round(100 * draws[int(0.025 * DRAWS)], 2), round(100 * draws[int(0.975 * DRAWS) - 1], 2)], "bootstrap_p_le_zero": max(sum(v <= 0 for v in draws) / DRAWS, 1 / DRAWS), "n": len(rows)}


def main():
    items = json.loads((WITHIN / "data/items.json").read_text(encoding="utf-8"))
    views = {}
    new_packets = {packet["packet_id"]: packet for packet in json.loads((DATA / "audit_packets.json").read_text(encoding="utf-8"))}
    new_bindings = json.loads((DATA / "audit_bindings.json").read_text(encoding="utf-8"))
    new_latest = latest_responses(DATA / "collection.sqlite3")
    old_packets = {packet["packet_id"]: packet for packet in json.loads((ROOT / "eval/v2/r9_evidence/data/audit_packets.json").read_text(encoding="utf-8"))}
    old_bindings = json.loads((ROOT / "eval/v2/r9_evidence/data/audit_bindings.json").read_text(encoding="utf-8"))
    old_latest = latest_responses(ROOT / "eval/v2/r23_independent_audit/data/collection.sqlite3")
    for packets, bindings, latest, wanted in ((new_packets, new_bindings, new_latest, False), (old_packets, old_bindings, old_latest, True)):
        for packet_id, packet in packets.items():
            binding = bindings[packet_id]
            qid = binding["qid"]
            if qid not in items or items[qid]["in_harvest"] != wanted:
                continue
            assert binding["reference_key"] == items[qid]["key"]
            views[qid] = {reader: view(content(latest.get(f"audit|{packet_id}|{reader}")), packet, binding, items[qid]) for reader in READERS}
    assert set(views) == set(items)
    requests = json.loads((WITHIN / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(WITHIN / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        votes.setdefault(job["proposal"], {}).setdefault(job["qid"], {})[job["model"]] = parsed_verdict(response_text(response)) if status == 200 and response else None
    accepted = {proposal: {qid: controls.operational([votes[proposal][qid].get(model) for model in controls.PANEL]) for qid in items} for proposal in ("shared", "unchosen")}
    complete = [qid for qid in sorted(items) if all(views[qid][reader] is not None for reader in READERS)]
    clear = [qid for qid in complete if all(views[qid][reader]["unique_key"] for reader in READERS)]
    contradicted = [qid for qid in complete if all(views[qid][reader]["shared_contradicted"] for reader in READERS)]

    def tests(subset, seed):
        decided = [qid for qid in subset if accepted["shared"][qid] is not None and accepted["unchosen"][qid] is not None]
        k1 = controls.paired(accepted["shared"], accepted["unchosen"], subset, "greater")
        k2 = boot([(items[qid]["stratum"], accepted["shared"][qid] - accepted["unchosen"][qid]) for qid in decided], slope, seed)
        by_stratum = {str(s): controls.paired(accepted["shared"], accepted["unchosen"], [qid for qid in subset if items[qid]["stratum"] == s], "greater") for s in STRATA}
        return k1, k2, by_stratum

    k1, k2, clear_strata = tests(clear, 3201)
    holm = controls.holm({"K1": k1["exact_mcnemar_p"], "K2": k2["bootstrap_p_le_zero"]})
    k1.update(holm_p=holm["K1"], holds=holm["K1"] < 0.05)
    k2.update(holm_p=holm["K2"], holds=k2["one_sided_lower95_points"] > 0 and holm["K2"] < 0.05)
    c1, c2, contradicted_strata = tests(contradicted, 3202)
    decided_all = [qid for qid in complete if accepted["shared"][qid] is not None and accepted["unchosen"][qid] is not None]
    adjusted_slope = boot([(items[qid]["stratum"], float(qid in clear), accepted["shared"][qid] - accepted["unchosen"][qid]) for qid in decided_all], adjusted, 3203)
    share = {str(s): {"audited": sum(items[qid]["stratum"] == s for qid in complete), "clear_key": sum(items[qid]["stratum"] == s for qid in clear), "shared_contradicted": sum(items[qid]["stratum"] == s for qid in contradicted)} for s in STRATA}
    coverage = {reader: {"parsed": sum(views[qid][reader] is not None for qid in items), "unique_key": sum(bool(views[qid][reader] and views[qid][reader]["unique_key"]) for qid in items)} for reader in READERS}
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "questions": len(items), "both_parsed": len(complete), "clear_key": len(clear), "shared_contradicted": len(contradicted), "coverage": coverage, "K1": k1, "K2": k2, "clear_by_stratum": clear_strata, "contradicted": {"K1": c1, "K2": c2, "by_stratum": contradicted_strata}, "slope_adjusted_for_clear_key": adjusted_slope, "share_by_stratum": share}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
