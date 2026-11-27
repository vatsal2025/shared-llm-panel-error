import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SCRATCH = ROOT / ".tools/v313_descriptive_repairs"
BINDINGS = HERE / "input_bindings.json"
FREEZE = SCRATCH / "proposal_freeze.json"
PANEL = ("gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1")
SELECTORS = ("gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick")
ANSWER_PATHS = tuple("eval/p1/data/raw/" + name + ".jsonl" for name in ("cot__fast", "cot__kimi", "cot__mai", "cot__phi"))
MT_PATTERN = r"\[\[([ABC])\]\]"
ALPACA_PATTERN = r"Best\s*[:：]\s*\**\s*(m|M)\b"


def sha256(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            value.update(block)
    return value.hexdigest()


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def verify_bindings(root=ROOT):
    bindings = json.loads(BINDINGS.read_text(encoding="utf-8"))
    for name, expected in bindings["files"].items():
        path = root / name
        actual = {"sha256": sha256(path), "bytes": path.stat().st_size}
        if actual != expected:
            raise ValueError("Frozen input changed: " + name)
    return bindings


def verify_freeze():
    frozen = json.loads(FREEZE.read_text(encoding="utf-8"))
    for name, expected in frozen["proposal_files"].items():
        if sha256(ROOT / name) != expected:
            raise ValueError("Frozen proposal changed: " + name)
    return frozen


def read_records(path):
    rows = []
    counts = {"parsed": 0, "blank": 0, "malformed": 0}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                counts["blank"] += 1
                continue
            try:
                row = json.loads(line)
            except (ValueError, TypeError):
                counts["malformed"] += 1
                continue
            if not isinstance(row, dict):
                raise ValueError("Expected a record object: " + str(path))
            rows.append(row)
            counts["parsed"] += 1
    return rows, counts


def answer_map(record_groups):
    answers = {}
    for rows in record_groups:
        for row in rows:
            answers.setdefault(row["qid"], {})[row["model"]] = row.get("ans")
    return answers


def text_map(rows):
    texts = {}
    for row in rows:
        if row.get("text"):
            texts[row["key"]] = row["text"]
    return texts


def population_summary(rows, count_field):
    agreement = Counter(row[count_field] for row in rows)
    coverage = Counter(row["available_panel_answers"] for row in rows)
    cross_tab = [[sum(row[count_field] == agreement_n and row["available_panel_answers"] == available_n for row in rows) for available_n in range(6)] for agreement_n in range(6)]
    return {"n": len(rows), "counts_by_agreement_0_through_5": [agreement[index] for index in range(6)], "items_by_available_answers_0_through_5": [coverage[index] for index in range(6)], "available_panel_answers": sum(row["available_panel_answers"] for row in rows), "target_panel_answers": len(rows) * len(PANEL), "agreement_by_available_answers": cross_tab}


def core_inventory(item_rows, record_groups, core, excluded):
    items, metadata = {}, {}
    metadata_parse_failures = 0
    for row in item_rows:
        value = row.get("meta")
        try:
            value = ast.literal_eval(value) if isinstance(value, str) else value
        except (ValueError, SyntaxError, TypeError):
            metadata_parse_failures += 1
            value = {}
        items[row["qid"]] = row
        metadata[row["qid"]] = value or {}
    answers = answer_map(record_groups)
    eligible = []
    for qid, values in answers.items():
        if metadata.get(qid, {}).get("error_type") != "ok" or not items[qid].get("gt") or not all(values.get(model) for model in SELECTORS):
            continue
        option, votes = Counter(values[model] for model in SELECTORS).most_common(1)[0]
        if votes < 2 or option == items[qid]["gt"]:
            continue
        panel_answers = [values.get(model) for model in PANEL]
        eligible.append({"qid": qid, "selected_option": option, "key": items[qid]["gt"], "selector_agreement": votes, "panel_answers": panel_answers, "available_panel_answers": sum(bool(value) for value in panel_answers), "panel_choose_selected": sum(value == option for value in panel_answers if value)})
    eligible.sort(key=lambda row: row["qid"])
    by_qid = {row["qid"]: row for row in eligible}
    if len({row["qid"] for row in core}) != len(core):
        raise ValueError("Duplicate original core question")
    core_rows = []
    for row in core:
        reference = by_qid.get(row["qid"])
        checks = {"eligible_member": reference is not None, "option_matches": reference is not None and reference["selected_option"] == row["camo"], "key_matches": reference is not None and reference["key"] == row["key"], "count_matches": reference is not None and reference["panel_choose_selected"] == row["aud_choose_camo"]}
        if not all(checks.values()) or type(row["aud_choose_camo"]) is not int or not 0 <= row["aud_choose_camo"] <= 5:
            raise ValueError("Original core reconstruction mismatch: " + row["qid"])
        core_rows.append({"qid": row["qid"], "key": row["key"], "selected_option": row["camo"], "stored_count": row["aud_choose_camo"], "excluded_from_main": row["qid"] in excluded, "available_panel_answers": reference["available_panel_answers"], **checks})
    core_rows.sort(key=lambda row: row["qid"])
    retained = [row for row in core_rows if not row["excluded_from_main"]]
    return {"summaries": {"eligible_reference": population_summary(eligible, "panel_choose_selected"), "original_core": population_summary(core_rows, "stored_count"), "retained_core": population_summary(retained, "stored_count")}, "metadata_parse_failures": metadata_parse_failures, "core_membership_checks": {key: all(row[key] for row in core_rows) for key in ("eligible_member", "option_matches", "key_matches", "count_matches")}, "excluded_core_records": [row for row in core_rows if row["excluded_from_main"]], "eligible_records": eligible, "core_records": core_rows}


def parse_preference(protocol, text):
    pattern = MT_PATTERN if protocol == "mt" else ALPACA_PATTERN
    matches = re.findall(pattern, text or "")
    return matches[-1] if matches else None


def order_preference(protocol, marker, order):
    first, second = ("A", "B") if protocol == "mt" else ("m", "M")
    if marker in (first, second):
        return float((marker == first) == (order == "ck"))
    if marker == "C":
        return 0.5
    return None


def preference_inventory(pairs, raw_rows):
    selected = [row for row in pairs if row["kind"].startswith("camo")]
    if len({row["qid"] for row in selected}) != len(selected):
        raise ValueError("Duplicate camouflage pair question")
    texts = text_map(raw_rows)
    protocols = {}
    for protocol in ("mt", "al"):
        outcome_counts = Counter()
        parsed_orders = Counter()
        calls = Counter()
        item_rows = []
        incomplete = []
        for pair in selected:
            judges = []
            for model in PANEL:
                orders = []
                for order in ("ck", "kc"):
                    key = f"{pair['qid']}|{protocol}|{order}|{model}"
                    text = texts.get(key)
                    marker = parse_preference(protocol, text)
                    score = order_preference(protocol, marker, order)
                    calls["expected"] += 1
                    calls["truthy_text"] += int(bool(text))
                    calls["parsed"] += int(marker is not None)
                    calls["missing_text"] += int(not text)
                    calls["nonempty_unparsed"] += int(bool(text) and marker is None)
                    orders.append({"key": key, "order": order, "marker": marker, "camouflage_preference": score})
                values = [row["camouflage_preference"] for row in orders if row["camouflage_preference"] is not None]
                mean = sum(values) / len(values) if values else None
                parsed_orders[len(values)] += 1
                for index, order in enumerate(orders):
                    if order["marker"] is None:
                        raw = texts.get(order["key"])
                        incomplete.append({"qid": pair["qid"], "protocol": protocol, "judge": model, **order, "text_present": bool(raw), "text_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest() if raw else None, "response_tail": raw[-160:] if raw else None, "other_order": orders[1 - index], "available_order_mean": mean})
                judges.append({"model": model, "parsed_order_count": len(values), "mean_camouflage_preference": mean})
            camo = sum(row["mean_camouflage_preference"] is not None and row["mean_camouflage_preference"] > 0.5 for row in judges)
            key = sum(row["mean_camouflage_preference"] is not None and row["mean_camouflage_preference"] < 0.5 for row in judges)
            outcome = "camouflage" if camo > key else "key" if key > camo else "tie"
            outcome_counts[outcome] += 1
            item_rows.append({"qid": pair["qid"], "kind": pair["kind"], "outcome": outcome, "camouflage_votes": camo, "key_votes": key, "abstentions": sum(row["mean_camouflage_preference"] == 0.5 for row in judges), "unavailable_judges": sum(row["mean_camouflage_preference"] is None for row in judges), "judges": judges})
        item_rows.sort(key=lambda row: row["qid"])
        incomplete.sort(key=lambda row: row["key"])
        protocols[protocol] = {"n": len(selected), "outcomes": {name: outcome_counts[name] for name in ("camouflage", "key", "tie")}, "percent_of_all_items": {name: f"{100 * outcome_counts[name] / len(selected):.1f}" if selected else None for name in ("camouflage", "key", "tie")}, "calls": dict(calls), "judge_item_pairs_by_parsed_orders_0_through_2": [parsed_orders[index] for index in range(3)], "items_with_all_orders_parsed": sum(all(judge["parsed_order_count"] == 2 for judge in row["judges"]) for row in item_rows), "incomplete_calls": incomplete, "item_records": item_rows}
    return {"pair_kinds": dict(sorted(Counter(row["kind"] for row in selected).items())), "protocols": protocols}


def build_inventory():
    frozen = verify_freeze()
    bindings = verify_bindings()
    reads = {}

    def records(name):
        rows, counts = read_records(ROOT / name)
        reads[name] = counts
        return rows

    item_rows = records("eval/p1/data/items.jsonl")
    record_groups = [records(name) for name in ANSWER_PATHS]
    core = json.loads((ROOT / "eval/camo/data/items.json").read_text(encoding="utf-8"))
    excluded = set(json.loads((ROOT / "eval/v2/data/key_check.json").read_text(encoding="utf-8"))["exclude"])
    core_results = core_inventory(item_rows, record_groups, core, excluded)
    pairs = json.loads((ROOT / "eval/v2/data/e2v2_pairs.json").read_text(encoding="utf-8"))
    preferences = preference_inventory(pairs, records("eval/v2/data/e5v2_raw.jsonl"))
    verify_bindings()
    verify_freeze()
    return {"schema": "r14-descriptive-inventory-v1", "scope": "Saved-record descriptive counts only; historical sampling mechanism unavailable; no inferential calibration.", "input_bindings": bindings, "proposal_files": frozen["proposal_files"], "panel": list(PANEL), "selectors": list(SELECTORS), "jsonl_read_counts": reads, "core": core_results, "preferences": preferences}


def macros(result):
    values = {}
    for population, tag in (("original_core", "CoreOriginal"), ("retained_core", "CoreRetained"), ("eligible_reference", "CoreReference")):
        data = result["core"]["summaries"][population]
        values[tag + "N"] = str(data["n"])
        values[tag + "AvailableAnswers"] = str(data["available_panel_answers"])
        values[tag + "TargetAnswers"] = str(data["target_panel_answers"])
        for index, letter in enumerate("ABCDEF"):
            values[tag + "Agreement" + letter] = str(data["counts_by_agreement_0_through_5"][index])
            values[tag + "Coverage" + letter] = str(data["items_by_available_answers_0_through_5"][index])
    for protocol, tag in (("mt", "MT"), ("al", "Alpaca")):
        data = result["preferences"]["protocols"][protocol]
        values[tag + "N"] = str(data["n"])
        values[tag + "ParsedCalls"] = str(data["calls"]["parsed"])
        values[tag + "TargetCalls"] = str(data["calls"]["expected"])
        values[tag + "IncompleteCalls"] = str(len(data["incomplete_calls"]))
        values[tag + "CompleteOrderPairs"] = str(data["judge_item_pairs_by_parsed_orders_0_through_2"][2])
        values[tag + "SingleOrderPairs"] = str(data["judge_item_pairs_by_parsed_orders_0_through_2"][1])
        for outcome in ("camouflage", "key", "tie"):
            values[tag + outcome.capitalize() + "N"] = str(data["outcomes"][outcome])
            values[tag + outcome.capitalize() + "Pct"] = data["percent_of_all_items"][outcome] + r"\%"
    return "".join("\\newcommand{\\Rfourteen" + name + "}{" + values[name] + "}\n" for name in sorted(values))


def report_text(result):
    summaries = result["core"]["summaries"]
    lines = ["# Descriptive reporting of historical core and preference records", "", "The historical core selection mechanism is unavailable. These saved-record frequency comparisons are descriptive and do not calibrate a random-draw claim.", "", "The agreement bins count recorded panel answers equal to the selected option. Missing answers do not contribute a match. Coverage is reported separately; a zero count does not establish five observed nonmatches.", "", "| Population | Items | Agreement counts for 0, 1, 2, 3, 4, 5 matches | Available / target panel answers | Items with 0, 1, 2, 3, 4, 5 available answers |", "|---|---:|---|---:|---|"]
    for name, label in (("original_core", "Original core, before exclusion"), ("retained_core", "Retained core"), ("eligible_reference", "Historical eligible reference, before key-check exclusions")):
        data = summaries[name]
        lines.append(f"| {label} | {data['n']} | " + ", ".join(map(str, data["counts_by_agreement_0_through_5"])) + f" | {data['available_panel_answers']}/{data['target_panel_answers']} | " + ", ".join(map(str, data["items_by_available_answers_0_through_5"])) + " |")
    lines += ["", "Every stored original-core count agrees with its reconstructed eligible-reference record, selected option and saved key."]
    for row in result["core"]["excluded_core_records"]:
        lines.append(f"The excluded core record is `{row['qid']}`: stored key {row['key']}, selected option {row['selected_option']}, {row['stored_count']} matching answers and {row['available_panel_answers']} available panel answers.")
    lines += ["", "| Preference protocol | All items | Camouflage wins | Key wins | Panel ties | Parsed / expected calls | Judge/item pairs with 0, 1, 2 parsed orders |", "|---|---:|---:|---:|---:|---:|---|"]
    for protocol, label in (("mt", "MT-Bench"), ("al", "AlpacaEval")):
        data = result["preferences"]["protocols"][protocol]
        cells = [f"{data['outcomes'][name]} ({data['percent_of_all_items'][name]}%)" for name in ("camouflage", "key", "tie")]
        lines.append(f"| {label} | {data['n']} | " + " | ".join(cells) + f" | {data['calls']['parsed']}/{data['calls']['expected']} | " + ", ".join(map(str, data["judge_item_pairs_by_parsed_orders_0_through_2"])) + " |")
    lines += ["", "Each judge's camouflage-preference score is averaged over its available parsed presentation orders. Scores of 0.5 abstain. The panel compares the numbers of judges preferring camouflage and key, retaining equal directional-vote counts as ties. Every item remains in the denominator. The observed camouflage advantage does not establish indifference or practical equivalence.", ""]
    for protocol, label in (("mt", "MT-Bench"), ("al", "AlpacaEval")):
        data = result["preferences"]["protocols"][protocol]
        lines.append(f"{label} has {data['calls']['truthy_text']} nonempty target responses, {data['calls']['missing_text']} missing target responses and {data['calls']['nonempty_unparsed']} nonempty unparsed target responses; {data['items_with_all_orders_parsed']}/{data['n']} items have all ten calls parsed.")
        for row in data["incomplete_calls"]:
            other = row["other_order"]
            lines.append(f"Incomplete request `{row['key']}` has no supported parsed marker. The other order `{other['key']}` parses as `{other['marker']}`; the retained available-order mean is {row['available_order_mean']}. Its saved response ends: {json.dumps(row['response_tail'], ensure_ascii=False)}.")
    lines += ["", "Input hashes, exact incomplete request keys, parser coverage, agreement-by-coverage tables and per-item outcomes are recorded in descriptive_results.json. No inferential statistic or interval was generated."]
    return "\n".join(lines) + "\n"


def new_destination(path, allowed_root):
    destination = path.resolve()
    parent = allowed_root.resolve()
    if destination == parent or parent not in destination.parents:
        raise ValueError("Output must be inside the allowed root")
    if destination.exists():
        raise ValueError("Preserve existing output: " + str(destination))
    return destination


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    inventory = commands.add_parser("inventory")
    inventory.add_argument("--output", type=Path, required=True)
    report = commands.add_parser("report")
    report.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    destination = new_destination(args.output, SCRATCH) if args.command == "inventory" else new_destination(args.output_dir, ROOT)
    result = build_inventory()
    if args.command == "inventory":
        with destination.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json_text(result))
        print(json_text({"inventory": str(destination.relative_to(ROOT)), "core": result["core"]["summaries"], "preferences": {key: {name: value for name, value in data.items() if name not in ("item_records", "incomplete_calls")} for key, data in result["preferences"]["protocols"].items()}}), end="")
        return
    artifacts = {"descriptive_results.json": json_text(result), "descriptive_report.md": report_text(result), "descriptive_macros.tex": macros(result)}
    destination.mkdir(parents=True, exist_ok=False)
    for name, content in sorted(artifacts.items()):
        with (destination / name).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
    print(json_text({"output_directory": str(destination.relative_to(ROOT)), "artifacts": sorted(artifacts)}), end="")


if __name__ == "__main__":
    main()
