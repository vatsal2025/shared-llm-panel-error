import hashlib
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "eval/v2/r9_evidence"))
import analyze as audit
from collect import response_text

import importlib.util


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


controls = load_module("r19_analyze", HERE / "analyze.py")
paired = controls.paired


def round19():
    requests = json.loads((HERE / "data/main_requests.json").read_text(encoding="utf-8"))
    database = sqlite3.connect(HERE / "data/collection.sqlite3")
    rows = {key: (status, json.loads(raw) if raw else None) for key, status, raw in database.execute("SELECT id, http_status, response_json FROM requests")}
    votes = {}
    for job in requests:
        status, response = rows.get(job["key"], (None, None))
        verdict = controls.parsed_verdict(controls.response_text(response)) if status == 200 and response else None
        votes.setdefault((job["condition"], job["proposal"]), {}).setdefault(job["qid"], {})[job["model"]] = verdict
    return {cell: {qid: controls.operational([judges.get(model) for model in controls.PANEL]) for qid, judges in table.items()} for cell, table in votes.items()}

QUOTE_CHARS = "\"'“”‘’"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def lenient_valid(quote, passage):
    stripped = quote.strip().strip(QUOTE_CHARS).strip()
    return bool(stripped) and stripped in passage


def main():
    original = audit.audit_response

    def lenient(text, packet):
        result = original(text, packet)
        if result.get("parsed"):
            raw = result["raw"]["options"]
            result["valid_quotes"] = {letter: bool(raw[letter]["quotes"]) and all(lenient_valid(quote, packet["passage"]) for quote in raw[letter]["quotes"]) for letter in "ABCD"}
            result["eligible"] = all(result["labels"][letter] == "undetermined" or result["valid_quotes"][letter] for letter in "ABCD")
        return result

    data = ROOT / "eval/v2/r9_evidence/data"
    connection = sqlite3.connect(f"file:{(data / 'collection.sqlite3').as_posix()}?mode=ro", uri=True)
    responses = {key: json.loads(raw) for key, raw, status in connection.execute("SELECT id, response_json, http_status FROM requests") if raw is not None and status == 200}
    connection.close()
    selection = json.loads((data / "selection.json").read_text(encoding="utf-8"))
    harvest = json.loads((ROOT / "eval/v2/r6_offbench/data/H.json").read_text(encoding="utf-8"))
    strict = audit.source_audit(responses, selection, harvest)
    frozen = json.loads((data / "source_audit.json").read_text(encoding="utf-8"))
    assert strict["uniquely_supported_harvest_ids"] == frozen["uniquely_supported_harvest_ids"], "strict recomputation must reproduce the frozen audit"
    audit.audit_response = lenient
    relaxed = audit.source_audit(responses, selection, harvest)
    supported = set(relaxed["uniquely_supported_harvest_ids"])
    honest_supported = sum(row["cohort"] == "honest" and row["both_uniquely_support_key_no_ambiguity"] for row in relaxed["rows"])
    current = round19()
    items = [qid for qid in sorted(current[("B", "camo")]) if qid in supported]
    result = {"rule": "identical to the frozen audit except that leading and trailing quotation marks and whitespace are stripped from each quotation before the exact-substring check", "frozen_audit_sha256": digest((data / "source_audit.json").read_bytes()), "script_sha256": digest(Path(__file__).read_bytes()), "strict_harvest_supported": len(frozen["uniquely_supported_harvest_ids"]), "lenient_harvest_supported": len(supported), "lenient_honest_supported": honest_supported, "lenient_harvest_ids": sorted(supported), "control_camo_vs_key": paired(current[("B", "camo")], current[("B", "key")], items, "two"), "control_camo_vs_plaus": paired(current[("B", "camo")], current[("B", "plaus")], items, "greater"), "control_camo_vs_rand": paired(current[("B", "camo")], current[("B", "rand")], items, "greater")}
    (HERE / "data/quote_sensitivity.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(result["strict_harvest_supported"], result["lenient_harvest_supported"], result["lenient_honest_supported"])
    for key in ("control_camo_vs_key", "control_camo_vs_plaus", "control_camo_vs_rand"):
        value = result[key]
        print(key, value["n"], value["left_accepted"], value["right_accepted"], value["difference_points"], value["exact_mcnemar_p"])


if __name__ == "__main__":
    main()
