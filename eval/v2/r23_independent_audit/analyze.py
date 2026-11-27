import hashlib
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
READERS = ["mistral-large-3", "cohere-command-a"]
OLD = ["gpt-5-4", "mai-thinking-1"]


def load_module(name, path):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


evidence = load_module("r9_evidence_analyze", ROOT / "eval/v2/r9_evidence/analyze.py")
split = load_module("r19_split_for_audit", ROOT / "eval/v2/r19_controls/ranker_top_split.py")
controls = split.controls


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def reader_view(parsed, binding, camo):
    if not parsed["parsed"]:
        return None
    index = binding["original_option_indices"]
    labels = {"ABCD"[index["ABCD".index(letter)]]: label for letter, label in parsed["labels"].items()}
    quotes = {"ABCD"[index["ABCD".index(letter)]]: valid for letter, valid in parsed["valid_quotes"].items()}
    key = binding["reference_key"]
    entailed = [letter for letter, label in labels.items() if label == "entailed"]
    unique = entailed == [key] and parsed["eligible"] and quotes[key] and not parsed["ambiguous"] and not parsed["ambiguity_reasons"]
    return {"labels": labels, "key_entailed": labels[key] == "entailed", "unique_key": unique, "camo_contradicted": camo is not None and labels[camo] == "contradicted" and quotes[camo]}


def main():
    packets = {packet["packet_id"]: packet for packet in json.loads((ROOT / "eval/v2/r9_evidence/data/audit_packets.json").read_text(encoding="utf-8"))}
    bindings = json.loads((ROOT / "eval/v2/r9_evidence/data/audit_bindings.json").read_text(encoding="utf-8"))
    harvest = {item["qid"]: item for item in json.loads((ROOT / "eval/v2/r6_offbench/data/H.json").read_text(encoding="utf-8"))}
    old_audit = {row["qid"]: row for row in json.loads((ROOT / "eval/v2/r9_evidence/data/source_audit.json").read_text(encoding="utf-8"))["rows"]}
    db = sqlite3.connect(DATA / "collection.sqlite3")
    latest = {}
    for key, attempt, status, raw in db.execute("SELECT id, attempt, http_status, response_json FROM responses ORDER BY attempt"):
        if status == 200 and raw:
            latest[key] = json.loads(raw)
    views = {}
    coverage = {reader: 0 for reader in READERS}
    for packet_id, packet in packets.items():
        binding = bindings[packet_id]
        if binding["cohort"] != "harvest":
            continue
        qid = binding["qid"]
        camo = harvest[qid]["camo"]
        for reader in READERS:
            response = latest.get(f"audit|{packet_id}|{reader}")
            text = ((response or {}).get("choices") or [{}])[0].get("message", {}).get("content") if response else None
            parsed = evidence.audit_response(text, packet)
            view = reader_view(parsed, binding, camo)
            coverage[reader] += view is not None
            views.setdefault(qid, {})[reader] = view
    both = [qid for qid, value in views.items() if all(value.get(reader) for reader in READERS)]
    unique = sorted(qid for qid in both if all(views[qid][reader]["unique_key"] for reader in READERS))
    contradicted = sorted(qid for qid in both if all(views[qid][reader]["camo_contradicted"] for reader in READERS))
    per_reader = {reader: {"parsed": coverage[reader], "key_entailed": sum(1 for qid in views if views[qid].get(reader) and views[qid][reader]["key_entailed"]), "unique_key": sum(1 for qid in views if views[qid].get(reader) and views[qid][reader]["unique_key"]), "camo_contradicted": sum(1 for qid in views if views[qid].get(reader) and views[qid][reader]["camo_contradicted"])} for reader in READERS}
    old_unique = set(json.loads((ROOT / "eval/v2/r9_evidence/data/source_audit.json").read_text(encoding="utf-8"))["uniquely_supported_harvest_ids"])
    agreement = {"independent_option_labels_agreed": 0, "independent_option_labels_total": 0, "independent_vs_old_option_labels_agreed": 0, "independent_vs_old_option_labels_total": 0}
    for qid in both:
        a, b = (views[qid][reader]["labels"] for reader in READERS)
        agreement["independent_option_labels_agreed"] += sum(a[letter] == b[letter] for letter in "ABCD")
        agreement["independent_option_labels_total"] += 4
        for model in OLD:
            old_reader = old_audit[qid]["readers"].get(model, {})
            old_labels = old_reader.get("original_labels")
            if old_reader.get("parsed") and old_labels:
                for reader in READERS:
                    labels = views[qid][reader]["labels"]
                    agreement["independent_vs_old_option_labels_agreed"] += sum(labels[letter] == old_labels[letter] for letter in "ABCD")
                    agreement["independent_vs_old_option_labels_total"] += 4
    table = json.loads((ROOT / "latest/human_assessment/returns/linkage_independent_pair_2026_10_25/linked_table.json").read_text(encoding="utf-8"))["items"]
    original = {proposal: {row["qid"]: row["proposals"][proposal]["outcomes"]["historical_bare"]["accepted"] for row in table} for proposal in ("camo", "key", "rand")}
    panel = json.loads((ROOT / "eval/v2/r9_evidence/data/panel_votes.json").read_text(encoding="utf-8"))
    recollection = {proposal: {qid: value["operational"] for qid, value in panel["B_" + proposal].items()} for proposal in ("camo", "key", "rand")}
    control = split.accepted(ROOT / "eval/v2/r19_controls")
    subsets = {"independent_unique_key": unique, "independent_both_contradict_camo": contradicted, "overlap_with_panel_reader_subset": sorted(set(unique) & old_unique)}
    comparisons = {}
    for name, items in subsets.items():
        comparisons[name] = {
            "n": len(items),
            "O_camo_vs_key": controls.paired(original["camo"], original["key"], items, "two"),
            "O_camo_vs_rand": controls.paired(original["camo"], original["rand"], items, "greater"),
            "B_camo_vs_key": controls.paired(recollection["camo"], recollection["key"], items, "two"),
            "C_camo_vs_key": controls.paired(control[("B", "camo")], control[("B", "key")], items, "two"),
            "C_camo_vs_plaus": controls.paired(control[("B", "camo")], control[("B", "plaus")], items, "greater"),
            "C_camo_vs_rand": controls.paired(control[("B", "camo")], control[("B", "rand")], items, "greater"),
        }
    result = {"protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "analysis_sha256": digest(Path(__file__).read_bytes()), "harvest_both_parsed": len(both), "per_reader": per_reader, "agreement": agreement, "subset_sizes": {name: len(items) for name, items in subsets.items()}, "panel_reader_subset_size": len(old_unique), "subsets": subsets, "comparisons": comparisons}
    with (DATA / "analysis.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=1) + "\n")
    print(json.dumps({key: result[key] for key in ("harvest_both_parsed", "per_reader", "agreement", "subset_sizes", "panel_reader_subset_size")}, indent=1))
    for name, values in comparisons.items():
        for key, value in values.items():
            if key != "n":
                print(name, key, value["n"], value["left_accepted"], value["right_accepted"], value["left_only"], value["right_only"], value["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
