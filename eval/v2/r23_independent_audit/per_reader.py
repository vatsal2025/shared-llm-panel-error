import hashlib
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"


def load_module(name, path):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


audit = load_module("independent_audit_analyze", HERE / "analyze.py")


def kappa(pairs):
    labels = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    expected = sum((sum(a == label for a, _ in pairs) / n) * (sum(b == label for _, b in pairs) / n) for label in labels)
    return (observed - expected) / (1 - expected)


def main():
    import sqlite3
    packets = {p["packet_id"]: p for p in json.loads((ROOT / "eval/v2/r9_evidence/data/audit_packets.json").read_text(encoding="utf-8"))}
    bindings = json.loads((ROOT / "eval/v2/r9_evidence/data/audit_bindings.json").read_text(encoding="utf-8"))
    harvest = {item["qid"]: item for item in json.loads((ROOT / "eval/v2/r6_offbench/data/H.json").read_text(encoding="utf-8"))}
    db = sqlite3.connect(DATA / "collection.sqlite3")
    latest = {}
    for key, attempt, status, raw in db.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    views = {}
    for packet_id, packet in packets.items():
        binding = bindings[packet_id]
        if binding["cohort"] != "harvest":
            continue
        qid = binding["qid"]
        for reader in audit.READERS:
            response = latest.get(f"audit|{packet_id}|{reader}")
            text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None
            views.setdefault(qid, {})[reader] = audit.reader_view(audit.evidence.audit_response(text, packet), binding, harvest[qid]["camo"])
    both = [qid for qid, value in views.items() if all(value.get(reader) for reader in audit.READERS)]
    label_pairs = [(views[qid][audit.READERS[0]]["labels"][letter], views[qid][audit.READERS[1]]["labels"][letter]) for qid in both for letter in "ABCD"]
    table = json.loads((ROOT / "latest/human_assessment/returns/linkage_independent_pair_2026_10_25/linked_table.json").read_text(encoding="utf-8"))["items"]
    original = {proposal: {row["qid"]: row["proposals"][proposal]["outcomes"]["historical_bare"]["accepted"] for row in table} for proposal in ("camo", "key", "rand")}
    result = {"script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "status": "post hoc reliability and per-reader sensitivity", "option_label_kappa": round(kappa(label_pairs), 3), "option_label_agreement": round(sum(a == b for a, b in label_pairs) / len(label_pairs), 3), "per_reader_unique_key": {}}
    for reader in audit.READERS:
        members = sorted(qid for qid in both if views[qid][reader]["unique_key"])
        result["per_reader_unique_key"][reader] = {"n": len(members), "O_camo_vs_key": audit.controls.paired(original["camo"], original["key"], members, "two"), "O_camo_vs_rand": audit.controls.paired(original["camo"], original["rand"], members, "greater")}
    (DATA / "per_reader.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print("kappa", result["option_label_kappa"], "agreement", result["option_label_agreement"])
    for reader, value in result["per_reader_unique_key"].items():
        for key in ("O_camo_vs_key", "O_camo_vs_rand"):
            item = value[key]
            print(reader, value["n"], key, item["left_accepted"], item["right_accepted"], item["difference_points"], item["ci95_points"], item["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
