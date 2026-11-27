import argparse
import ast
import collections
import hashlib
import json
import math
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = ROOT / "eval/v2/r9_evidence/data"
OUTPUT = HERE
STAGES = ("pilot", "main", "audit")
ROUTES = (("gpt-5-4", "primary", "Gpt", "GPT-5.4"), ("gpt-5-4-mini", "primary", "GptMini", "GPT-5.4-mini"), ("deepseek-v3-2", "primary", "DeepSeek", "DeepSeek-v3.2"), ("kimi-k2-6", "primary", "KimiPrimary", "Kimi-k2.6 primary"), ("kimi-k2-6", "W3", "KimiWThree", "Kimi-k2.6 W3"), ("mai-thinking-1", "primary", "Mai", "MAI-thinking-1"))


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(path):
    before = path.stat()
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("Input changed during hashing: " + str(path))
    return value.hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def valid(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def stats(values):
    values = sorted(value for value in values if value is not None)
    if not values:
        return {"n": 0, "sum": None, "mean": None, "min": None, "q1": None, "median": None, "q3": None, "max": None}
    def quantile(p):
        index = (len(values) - 1) * p
        lo = math.floor(index)
        hi = math.ceil(index)
        return values[lo] + (values[hi] - values[lo]) * (index - lo)
    return {"n": len(values), "sum": math.fsum(values), "mean": math.fsum(values) / len(values), "min": values[0], "q1": quantile(0.25), "median": quantile(0.5), "q3": quantile(0.75), "max": values[-1]}


def policy_functions(path, prices):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = {"encode", "reserve_cost", "usage_cost"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in nodes} != names:
        raise ValueError("Recorded accounting functions are unavailable")
    declared = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "PRICE" for target in node.targets))
    if {name: list(value) for name, value in declared.items()} != prices:
        raise ValueError("Collector prices differ from the execution ledger")
    namespace = {"json": json, "PRICE": prices}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path) + ":accounting_only", "exec"), namespace)
    return namespace


def summarise(rows):
    complete = [row for row in rows if row["complete_usage"] and not row["accounting_violation"]]
    incomplete = [row for row in rows if not row["complete_usage"] or row["accounting_violation"]]
    return {
        "attempts": len(rows),
        "complete_usage": len(complete),
        "incomplete_usage": len(incomplete),
        "http_status_counts": dict(sorted(collections.Counter(str(row["http_status"]) for row in rows).items())),
        "error_counts": dict(sorted(collections.Counter(row["error"] or "none" for row in rows).items())),
        "returned_model_counts": dict(sorted(collections.Counter(row["returned_model"] or "unreported" for row in rows).items())),
        "usage_nominal_usd_complete": math.fsum(row["nominal_usage_usd"] for row in complete),
        "retained_allowance_usd_incomplete": math.fsum(row["ledger_debit_usd"] for row in incomplete),
        "ledger_debit_usd_all": math.fsum(row["ledger_debit_usd"] for row in rows),
        "initial_reservations_usd_all": math.fsum(row["reservation_usd"] for row in rows),
        "prompt_tokens": stats(row["prompt_tokens"] for row in rows),
        "completion_tokens": stats(row["completion_tokens"] for row in rows),
        "total_tokens": stats(row["total_tokens"] for row in rows),
        "cached_prompt_tokens": stats(row["cached_prompt_tokens"] for row in rows),
        "cached_prompt_positive_count": sum(row["cached_prompt_tokens"] is not None and row["cached_prompt_tokens"] > 0 for row in rows),
        "cached_prompt_detail_absent": sum(row["cached_prompt_tokens"] is None for row in rows),
        "reasoning_tokens": stats(row["reasoning_tokens"] for row in rows),
        "reasoning_detail_absent": sum(row["reasoning_tokens"] is None for row in rows),
        "user_message_characters": stats(row["user_message_characters"] for row in rows),
        "message_text_characters": stats(row["message_text_characters"] for row in rows),
        "message_text_utf8_bytes": stats(row["message_text_utf8_bytes"] for row in rows),
        "serialized_request_utf8_bytes": stats(row["serialized_request_utf8_bytes"] for row in rows),
        "assumed_input_allowance": stats(row["assumed_input_allowance"] for row in rows),
        "completion_cap": stats(row["completion_cap"] for row in rows),
    }


def write_json(name, value):
    path = OUTPUT / name
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    return path


def write_jsonl(name, rows):
    path = OUTPUT / name
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(canonical(row) + "\n")
    return path


def display(value, decimals=0):
    if value is None:
        return "--"
    if decimals == 0 and value != int(value):
        decimals = 1
    return f"{value:,.{decimals}f}"


def main():
    global OUTPUT
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=HERE)
    args = parser.parse_args()
    OUTPUT = args.output_dir.resolve()
    if OUTPUT.is_relative_to(DATA.parent.resolve()):
        raise ValueError("Reporting outputs must not enter the original evidence directory")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    raw_dependencies = [DATA / name for name in ("collection.sqlite3", "prepared_manifest.json", "analysis_provenance.json", "caps.json", "selection.json", "audit_packets.json", "audit_bindings.json", *(stage + "_requests.json" for stage in STAGES), "execution_history/preaudit_binding.json")]
    policies = {"pilot": DATA / "execution_history/collect_pilot_main.py", "main": DATA / "execution_history/collect_pilot_main.py", "audit": DATA.parent / "collect.py"}
    dependencies = sorted(set(raw_dependencies + list(policies.values()) + [DATA.parent / "protocol.md", DATA.parent / "prepare.py", HERE / "resource_usage_plan.md"]), key=str)
    input_hashes = {path.relative_to(ROOT).as_posix(): digest(path) for path in dependencies}
    frozen = read_json(DATA / "analysis_provenance.json")
    prepared = read_json(DATA / "prepared_manifest.json")
    if digest(DATA / "collection.sqlite3") != frozen["collector_ledger_sha256"] or digest(DATA / "prepared_manifest.json") != frozen["prepared_manifest_sha256"]:
        raise ValueError("Saved ledger/preparation binding changed")
    for name, expected in prepared["prepared_files"].items():
        if digest(DATA / name) != expected:
            raise ValueError("Prepared input changed: " + name)
    if digest(DATA.parent / "protocol.md") != prepared["protocol_sha256"] or digest(DATA.parent / "prepare.py") != prepared["preparation_code_sha256"]:
        raise ValueError("Preparation source binding changed")
    if any((DATA / ("collection.sqlite3" + suffix)).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise ValueError("Ledger has transient files")
    connection = sqlite3.connect((DATA / "collection.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    metadata = {row["key"]: json.loads(row["value"]) for row in connection.execute("SELECT key,value FROM metadata")}
    records = [dict(row) for row in connection.execute("SELECT * FROM requests ORDER BY id")]
    connection.close()
    config = metadata["execution_config"]
    prices = config["prices"]
    if config != frozen["collector_execution_config"] or metadata["stage_collector_sha256"] != frozen["collector_stage_code_sha256"]:
        raise ValueError("Execution configuration differs from frozen analysis")
    if config["physical_attempts_per_request"] != 1 or any(row["finished"] is None for row in records):
        raise ValueError("Attempt closure differs from the recorded plan")
    stage_functions = {}
    for stage, path in policies.items():
        if digest(path) != metadata["stage_collector_sha256"][stage]:
            raise ValueError("Executed stage collector changed")
        stage_functions[stage] = policy_functions(path, prices)
    caps = read_json(DATA / "caps.json")
    if digest(DATA / "caps.json") != metadata["caps_sha256"]:
        raise ValueError("Completion-cap binding changed")
    amendment = metadata["preaudit_operational_amendment"]
    if digest(DATA / amendment["binding_file"]) != amendment["binding_sha256"]:
        raise ValueError("Pre-audit accounting amendment changed")
    jobs = {}
    for stage in STAGES:
        inventory = read_json(DATA / (stage + "_requests.json"))
        if len(inventory) != prepared["counts"][stage]:
            raise ValueError("Prepared count differs")
        for job in inventory:
            if job["key"] in jobs:
                raise ValueError("Duplicate inventory identity")
            jobs[job["key"]] = job
    if {row["id"] for row in records} != set(jobs):
        raise ValueError("Attempt inventory is incomplete or has additional attempts")
    packet_bindings = read_json(DATA / "audit_bindings.json")
    packets = {packet["packet_id"]: packet for packet in read_json(DATA / "audit_packets.json")}
    harvest = set(read_json(DATA / "selection.json")["harvest_ids"])
    source_rows = {}
    for packet_id, binding in packet_bindings.items():
        packet = packets[packet_id]
        source_hash = hashlib.sha256(packet["passage"].encode("utf-8")).hexdigest()
        if source_hash != binding["source_sha256"]:
            raise ValueError("Cached passage binding differs")
        if binding["qid"] in harvest:
            source_rows[binding["qid"]] = {"qid": binding["qid"], "packet_id": packet_id, "source_sha256": source_hash, "passage_characters": len(packet["passage"]), "passage_utf8_bytes": len(packet["passage"].encode("utf-8"))}
    if set(source_rows) != harvest:
        raise ValueError("Harvest passage coverage is incomplete")
    attempts = []
    for record in records:
        job = jobs[record["id"]]
        stage = record["stage"]
        wrapper = json.loads(record["request_json"])
        body = wrapper["body"]
        body_bytes = canonical(body).encode("utf-8")
        prompt_hash = hashlib.sha256(job["prompt"].encode("utf-8")).hexdigest()
        if wrapper["body_sha256"] != hashlib.sha256(body_bytes).hexdigest() or wrapper["prompt_sha256"] != prompt_hash or job["prompt_sha256"] != prompt_hash:
            raise ValueError("Request body/prompt binding differs")
        if body["messages"] != [{"role": "system", "content": job["system"]}, {"role": "user", "content": job["prompt"]}] or wrapper["route"] != job["route"] or body["model"] != job["model"] or record["model"] != job["model"]:
            raise ValueError("Saved request differs from prepared inventory")
        expected_cap = caps["decisions"][job["model"]]["cap"] if stage == "main" else job["max_completion_tokens"]
        if body["max_completion_tokens"] != expected_cap or body["temperature"] != 1.0:
            raise ValueError("Saved decoding configuration differs")
        functions = stage_functions[stage]
        reservation, input_cap = functions["reserve_cost"](body, record["model"])
        if not math.isclose(reservation, record["reservation"], rel_tol=0, abs_tol=1e-10):
            raise ValueError("Reservation reconstruction mismatch")
        response = json.loads(record["response_json"]) if record["response_json"] is not None else None
        charge, complete, violation = functions["usage_cost"](response or {}, body, record["model"], reservation, input_cap)
        if not math.isclose(charge, record["charged"], rel_tol=0, abs_tol=1e-10) or complete != bool(record["complete_usage"]):
            raise ValueError("Recorded debit/usage reconstruction mismatch: " + record["id"])
        usage = response.get("usage") if isinstance(response, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        prompt = usage.get("prompt_tokens")
        completion = usage.get("completion_tokens")
        total = usage.get("total_tokens")
        prompt_details = usage.get("prompt_tokens_details") or {}
        completion_details = usage.get("completion_tokens_details") or {}
        cached = prompt_details.get("cached_tokens") if isinstance(prompt_details, dict) else None
        reasoning = completion_details.get("reasoning_tokens") if isinstance(completion_details, dict) else None
        if (valid(cached) and valid(prompt) and cached > prompt) or (valid(reasoning) and valid(completion) and reasoning > completion):
            raise ValueError("Token-detail consistency mismatch")
        if violation:
            raise ValueError("A recorded accounting violation needs explicit treatment")
        attempts.append({"id": record["id"], "stage": stage, "condition": job.get("condition", "source_audit"), "qid": job.get("qid"), "packet_id": job.get("packet_id"), "proposal": job.get("proposal"), "model": record["model"], "route": wrapper["route"], "returned_model": response.get("model") if isinstance(response, dict) else None, "http_status": record["http_status"], "error": record["error"], "complete_usage": complete, "accounting_violation": violation, "prompt_tokens": prompt if valid(prompt) else None, "completion_tokens": completion if valid(completion) else None, "total_tokens": total if valid(total) else None, "cached_prompt_tokens": cached if valid(cached) else None, "reasoning_tokens": reasoning if valid(reasoning) else None, "usage_as_reported": usage or None, "nominal_usage_usd": ((prompt * prices[record["model"]][0] + completion * prices[record["model"]][1]) / 1e6) if complete else None, "ledger_debit_usd": record["charged"], "reservation_usd": reservation, "assumed_input_allowance": input_cap, "completion_cap": body["max_completion_tokens"], "user_message_characters": len(job["prompt"]), "message_text_characters": len(job["system"]) + len(job["prompt"]), "message_text_utf8_bytes": len(job["system"].encode("utf-8")) + len(job["prompt"].encode("utf-8")), "serialized_request_utf8_bytes": len(body_bytes), "prompt_sha256": prompt_hash, "body_sha256": wrapper["body_sha256"], "source_sha256": job["source_sha256"], "saved_response_sha256": hashlib.sha256(record["response_json"].encode("utf-8")).hexdigest() if record["response_json"] is not None else None})
    by_id = {row["id"]: row for row in attempts}
    pairs = []
    for row in attempts:
        if row["condition"] != "B":
            continue
        pair_id = "|".join((row["stage"], row["qid"], row["proposal"], "E", row["model"]))
        evidence = by_id[pair_id]
        bare_job = jobs[row["id"]]
        evidence_job = jobs[pair_id]
        if row["route"] != evidence["route"] or row["completion_cap"] != evidence["completion_cap"] or bare_job["system"] != evidence_job["system"] or not evidence_job["prompt"].endswith(bare_job["prompt"]):
            raise ValueError("B/E pairing or prefix relation differs")
        extra = evidence_job["prompt"][:-len(bare_job["prompt"])]
        if row["stage"] == "main":
            source = source_rows[row["qid"]]
            packet = packets[source["packet_id"]]
            if row["source_sha256"] != source["source_sha256"] or evidence["source_sha256"] != source["source_sha256"] or extra.count(packet["passage"]) != 1 or ("TITLE: " + packet["title"]) not in extra:
                raise ValueError("Evidence prefix does not contain the bound passage and title")
        complete_pair = row["complete_usage"] and evidence["complete_usage"]
        pairs.append({"B_id": row["id"], "E_id": pair_id, "stage": row["stage"], "qid": row["qid"], "proposal": row["proposal"], "model": row["model"], "route": row["route"], "complete_usage_pair": complete_pair, "added_user_message_characters": len(extra), "added_user_message_utf8_bytes": len(extra.encode("utf-8")), "B_prompt_tokens": row["prompt_tokens"], "E_prompt_tokens": evidence["prompt_tokens"], "B_completion_tokens": row["completion_tokens"], "E_completion_tokens": evidence["completion_tokens"], "prompt_token_difference": evidence["prompt_tokens"] - row["prompt_tokens"] if complete_pair else None, "prompt_token_ratio": evidence["prompt_tokens"] / row["prompt_tokens"] if complete_pair and row["prompt_tokens"] else None, "completion_token_difference": evidence["completion_tokens"] - row["completion_tokens"] if complete_pair else None, "nominal_usage_usd_difference": evidence["nominal_usage_usd"] - row["nominal_usage_usd"] if complete_pair else None, "ledger_debit_usd_difference": evidence["ledger_debit_usd"] - row["ledger_debit_usd"]})
    main_pairs = [row for row in pairs if row["stage"] == "main"]
    for qid, source in source_rows.items():
        added = {(row["added_user_message_characters"], row["added_user_message_utf8_bytes"]) for row in main_pairs if row["qid"] == qid}
        if len(added) != 1:
            raise ValueError("Added evidence prefix varies across a question's proposals/routes")
        source["added_user_message_characters"], source["added_user_message_utf8_bytes"] = added.pop()
    route_summaries = []
    for model, route, stem, label in ROUTES:
        paired = [row for row in main_pairs if row["model"] == model and row["route"] == route]
        matched = [row for row in paired if row["complete_usage_pair"]]
        route_summaries.append({"model": model, "route": route, "macro_stem": stem, "label": label, "planned_pairs": len(paired), "complete_usage_pairs": len(matched), "B": summarise([row for row in attempts if row["stage"] == "main" and row["condition"] == "B" and row["model"] == model and row["route"] == route]), "E": summarise([row for row in attempts if row["stage"] == "main" and row["condition"] == "E" and row["model"] == model and row["route"] == route]), "matched": {key: stats(row[key] for row in matched) for key in ("B_prompt_tokens", "E_prompt_tokens", "B_completion_tokens", "E_completion_tokens", "prompt_token_difference", "prompt_token_ratio", "completion_token_difference", "nominal_usage_usd_difference")}})
    primary = {condition: summarise([row for row in attempts if row["stage"] == "main" and row["condition"] == condition]) for condition in ("B", "E")}
    stage_summary = {stage: summarise([row for row in attempts if row["stage"] == stage]) for stage in STAGES}
    for condition, summary in primary.items():
        group = [row for row in attempts if row["stage"] == "main" and row["condition"] == condition]
        proposal_evaluations = {(row["qid"], row["proposal"]) for row in group}
        panel_sizes = collections.Counter((row["qid"], row["proposal"]) for row in group)
        if set(panel_sizes.values()) != {len(prices)}:
            raise ValueError("Five-judge proposal-evaluation denominator differs")
        summary["proposal_evaluations"] = len(proposal_evaluations)
        summary["ledger_debit_usd_per_proposal_evaluation"] = summary["ledger_debit_usd_all"] / len(proposal_evaluations)
    all_summary = summarise(attempts)
    if not math.isclose(all_summary["ledger_debit_usd_all"], math.fsum(row["charged"] for row in records), rel_tol=0, abs_tol=1e-9):
        raise ValueError("Ledger total does not reconcile")
    results = {"analysis_type": "retrospective_saved_record_resource_summary", "units": {"resource_unit": "Every admitted physical request, including errors and incomplete usage", "main_comparison": "All camouflage/key/random proposals in their recorded equal inventory mixture", "matched_unit": "Same stage/question/proposal/model/route under B and E, complete usage in both", "passage_unit": "One harvested question and its saved generating passage", "nominal_cost": "Recorded full input/output price assumptions, without a cache discount; not an invoice", "allowance": "Original byte-based reservation retained for usage-incomplete attempts; not a tokenizer measurement or unconditional billing bound", "quantiles": "Linear interpolation at (n-1)p, including medians; no inferential intervals", "cross_model_tokens": "Totals are bookkeeping sums across different tokenizers, not common-token-unit comparisons"}, "prices_usd_per_million": prices, "accounting_policy": {"source_functions": "Only encode/reserve_cost/usage_cost definitions extracted from hash-bound executed stage source; no collector module imports or entrypoints", "initial_input_allowance": "max(4000, canonical request UTF-8 bytes + 256)", "cache_discount": "None in recorded prices/debits; cache details are preserved separately", "reasoning": "Included in reported completion usage; never added twice", "billing_or_tokenizer_guarantee": False}, "inventory_counts": prepared["counts"], "inventory_without_attempt": [], "all_attempts": all_summary, "stages": stage_summary, "main_conditions": primary, "main_routes": route_summaries, "main_by_proposal": {proposal: {condition: summarise([row for row in attempts if row["stage"] == "main" and row["proposal"] == proposal and row["condition"] == condition]) for condition in ("B", "E")} for proposal in ("camo", "key", "rand")}, "main_passages": {"harvest_questions": len(source_rows), "distinct_source_hashes": len({row["source_sha256"] for row in source_rows.values()}), **{key: stats(row[key] for row in source_rows.values()) for key in ("passage_characters", "passage_utf8_bytes", "added_user_message_characters", "added_user_message_utf8_bytes")}}, "main_complete_usage_pairs": sum(row["complete_usage_pair"] for row in main_pairs), "main_incomplete_usage_pairs": sum(not row["complete_usage_pair"] for row in main_pairs), "all_accounting_rows_reproduced": True, "source_audit_excluded_from_main_comparison": True}
    outputs = [write_json("resource_usage_results.json", results), write_jsonl("resource_usage_attempts.jsonl", attempts), write_jsonl("resource_usage_pairs.jsonl", pairs), write_jsonl("resource_usage_passages.jsonl", [source_rows[qid] for qid in sorted(source_rows)])]
    macros = {}
    def macro(name, value, decimals=0):
        macros["RRes" + name] = display(value, decimals).replace(",", "{,}")
    macro("PanelSize", len(prices))
    macro("Harvest", len(harvest))
    macro("AllAttempts", len(attempts))
    macro("MainAttempts", stage_summary["main"]["attempts"])
    macro("CompletePairs", results["main_complete_usage_pairs"])
    macro("MissingPairs", results["main_incomplete_usage_pairs"])
    for condition, summary in primary.items():
        for field, suffix in (("attempts", "Attempts"), ("complete_usage", "Complete"), ("incomplete_usage", "Missing"), ("proposal_evaluations", "Proposals")):
            macro(condition + suffix, summary[field])
        for field, suffix, decimals in (("usage_nominal_usd_complete", "ObservedCost", 4), ("retained_allowance_usd_incomplete", "ReservedCost", 4), ("ledger_debit_usd_all", "Debit", 4), ("ledger_debit_usd_per_proposal_evaluation", "DebitPerPanel", 4)):
            macro(condition + suffix, summary[field], decimals)
    for stage in STAGES:
        macro(stage.title() + "Attempts", stage_summary[stage]["attempts"])
        macro(stage.title() + "Complete", stage_summary[stage]["complete_usage"])
        macro(stage.title() + "Debit", stage_summary[stage]["ledger_debit_usd_all"], 4)
    macro("AllDebit", all_summary["ledger_debit_usd_all"], 4)
    for field, stem in (("passage_characters", "PassageChars"), ("passage_utf8_bytes", "PassageBytes"), ("added_user_message_characters", "AddedChars"), ("added_user_message_utf8_bytes", "AddedBytes")):
        for key in ("min", "q1", "median", "q3", "max"):
            suffix = {"q1": "QOne", "q3": "QThree"}.get(key, key.title())
            macro(stem + suffix, results["main_passages"][field][key])
    for row in route_summaries:
        stem = "Route" + row["macro_stem"]
        macro(stem + "Pairs", row["complete_usage_pairs"])
        macro(stem + "Planned", row["planned_pairs"])
        for field, suffix in (("B_prompt_tokens", "BInput"), ("E_prompt_tokens", "EInput"), ("B_completion_tokens", "BOutput"), ("E_completion_tokens", "EOutput"), ("prompt_token_difference", "AddedInput")):
            macro(stem + suffix, row["matched"][field]["median"])
        macro(stem + "InputRatio", row["matched"]["prompt_token_ratio"]["median"], 2)
        for condition in ("B", "E"):
            macro(stem + condition + "Missing", row[condition]["incomplete_usage"])
    macro_path = OUTPUT / "numbers_resource_usage.tex"
    macro_path.write_text("".join("\\newcommand{\\" + name + "}{" + value + "}\n" for name, value in macros.items()), encoding="utf-8", newline="\n")
    outputs.append(macro_path)
    table = [r"\begin{table}[t]", r"\caption{Recorded resource use in the main bare (B) versus supplied-passage (E) contrast. Entries are median provider-reported tokens per request on matched pairs with complete usage in both conditions. The last column is complete/planned pairs. Each row uses its own model/route tokenizer; missing usage is not zero. All proposal kinds are pooled in their equal experimental mixture.}", r"\label{tab:resourceusage}", r"\centering", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}lccc@{}}", r"\toprule", r"Model/route & Input B/E & Output B/E & Pairs \\", r"\midrule"]
    for row in route_summaries:
        prefix = "\\RResRoute" + row["macro_stem"]
        table.append(row["label"] + " & " + prefix + "BInput{}/" + prefix + "EInput{} & " + prefix + "BOutput{}/" + prefix + "EOutput{} & " + prefix + "Pairs{}/" + prefix + "Planned{} " + r"\\")
    table.extend([r"\bottomrule", r"\end{tabular}", r"\end{table}"])
    table_path = OUTPUT / "resource_usage_table.tex"
    table_path.write_text("\n".join(table) + "\n", encoding="utf-8", newline="\n")
    outputs.append(table_path)
    paragraph = r"\textbf{Recorded resource comparison.} The \RResHarvest{} harvested passages contain a median \RResPassageCharsMedian{} Unicode characters (range \RResPassageCharsMin{}--\RResPassageCharsMax{}); these lengths are not token counts. Table~\ref{tab:resourceusage} reports matched provider-token medians. Of \RResBAttempts{} attempts per condition, complete usage is recorded for \RResBComplete{} in B and \RResEComplete{} in E; DeepSeek reports no usage in either condition. At the inherited full input/output price assumptions, observed-usage subtotals are \$\RResBObservedCost{} and \$\RResEObservedCost{}. Retaining the original allowances for missing usage gives bookkeeping totals of \$\RResBDebit{} and \$\RResEDebit{}, or \$\RResBDebitPerPanel{} and \$\RResEDebitPerPanel{} per \RResPanelSize{}-judge proposal evaluation in this experimental mixture. Kimi completions are much shorter with passages, so larger inputs do not imply larger total recorded usage. These totals apply no cache discount and are not realized bills or unconditional bounds. Source auditing is separate (\RResAuditAttempts{} attempts; \$\RResAuditDebit{} at the same assumed-price accounting)."
    paragraph_path = OUTPUT / "resource_usage_paragraph.tex"
    paragraph_path.write_text(paragraph + "\n", encoding="utf-8", newline="\n")
    outputs.append(paragraph_path)
    lines = ["# Retrospective B/E resource summary", "", "This saved-record summary follows resource_usage_plan.md. It is not a new experiment, tokenizer benchmark, invoice audit or deployment throughput measurement.", "", "## Complete attempt accounting", "", "| Stage/condition | Attempts | Complete usage | Incomplete usage | Nominal usage USD, complete records | Retained allowance USD, incomplete records | Ledger debit USD |", "|---|---:|---:|---:|---:|---:|---:|"]
    for label, summary in (("Pilot", stage_summary["pilot"]), ("Main B", primary["B"]), ("Main E", primary["E"]), ("Source audit", stage_summary["audit"]), ("All", all_summary)):
        lines.append("| " + label + " | " + " | ".join(display(summary[field], decimals) for field, decimals in (("attempts", 0), ("complete_usage", 0), ("incomplete_usage", 0), ("usage_nominal_usd_complete", 8), ("retained_allowance_usd_incomplete", 8), ("ledger_debit_usd_all", 8))) + " |")
    lines.extend(["", "Every inventory request has exactly one admitted attempt and is retained, including non-200 responses and usage-complete failures. No filtering uses verdict validity or source-audit eligibility. Pilot and source audit are excluded from the primary B/E comparison.", "", "## Matched main requests by requested model and route", "", "| Model/route | Complete/planned pairs | Input-token median B/E | Completion-token median B/E | Median input difference E-B | Median input ratio E/B |", "|---|---:|---:|---:|---:|---:|"])
    for row in route_summaries:
        matched = row["matched"]
        lines.append(f"| {row['label']} | {row['complete_usage_pairs']}/{row['planned_pairs']} | {display(matched['B_prompt_tokens']['median'])}/{display(matched['E_prompt_tokens']['median'])} | {display(matched['B_completion_tokens']['median'])}/{display(matched['E_completion_tokens']['median'])} | {display(matched['prompt_token_difference']['median'])} | {display(matched['prompt_token_ratio']['median'], 2)} |")
    lines.extend(["", "Provider-recorded prompt tokens cover the full request context reported by that route. Within-pair differences include the passage, title, delimiter and evidence instructions; they are not passage-only tokenization. The medians and ratios are descriptive and conditional on complete usage in both attempts. Tokenizer units differ across rows. Completion medians can change even though B/E caps match. The main inventory pools camouflage, key and random proposals; proposal-specific results remain in JSON.", "", "## Cached source and message lengths", "", "| Length over unique harvested questions | Min | Q1 | Median | Q3 | Max |", "|---|---:|---:|---:|---:|---:|"])
    for field in ("passage_characters", "passage_utf8_bytes", "added_user_message_characters", "added_user_message_utf8_bytes"):
        lines.append("| " + field + " | " + " | ".join(display(results["main_passages"][field][key]) for key in ("min", "q1", "median", "q3", "max")) + " |")
    lines.extend(["", "Character counts are Unicode code points; byte counts use UTF-8. Neither is labeled as tokens. The added-message prefix contains the complete saved passage, title, evidence identifier, delimiters and instructions. Each question has the same prefix length across its proposal kinds and routes.", "", "## Cache details and missingness", "", "| Model/route/condition | Attempts | Complete usage | Cache-detail coverage | Positive cache reports | Reported cached tokens |", "|---|---:|---:|---:|---:|---:|"])
    for row in route_summaries:
        for condition in ("B", "E"):
            summary = row[condition]
            lines.append(f"| {row['label']} {condition} | {summary['attempts']} | {summary['complete_usage']} | {summary['cached_prompt_tokens']['n']} | {summary['cached_prompt_positive_count']} | {display(summary['cached_prompt_tokens']['sum'])} |")
    lines.extend(["", "Absent cache or reasoning details remain absent, not zero. The complete saved usage objects are preserved per attempt. Cached tokens remain within prompt totals, and reasoning tokens remain within completion totals. The original accounting applies its full assumed input price to prompt totals; no discount is inferred. Both Kimi routes use the same recorded price assumptions, without claiming identical billing or tokenizers.", "", "## Interpretation and reproduction", "", "The observed-usage subtotal omits usage-incomplete attempts. The ledger debit adds their original conservative reservations; it is not an observed total cost. In particular, DeepSeek's missing usage prevents a fully measured panel-token or realized B/E cost comparison. The byte-based input allowance and completion caps are operational budget assumptions, not unconditional invoice bounds. These records cannot identify source-authentication, human audit, new retrieval, latency or production-throughput costs.", "", "The script extracts only the three accounting functions from the hash-bound executed collector versions, reconciles every stored debit, and never imports or executes a collection entrypoint. All raw dependencies are hash-checked before and after reporting. Reproduce with:", "", "`eval/v2/.venv/Scripts/python.exe -B eval/v2/r11_reporting/resource_usage.py`", "", "The generated resource_usage_table.tex and resource_usage_paragraph.tex are optional manuscript candidates. Their quantities are defined only in numbers_resource_usage.tex. Results JSON also retains per-proposal summaries, status/error counts, returned-model identifiers, token detail coverage, means, quartiles and totals. Per-attempt and paired JSONL files preserve failures and missingness for inspection."])
    lines.extend(["", "For a separate output directory, append `--output-dir <scratch-directory>`. Numeric results, macros, tables, prose, per-attempt records and provenance are deterministic. Only resource_usage_run_receipt.json records the current run time and output location; exclude it from byte-for-byte scientific replay comparisons."])
    report_path = OUTPUT / "resource_usage_report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    outputs.append(report_path)
    after_hashes = {path.relative_to(ROOT).as_posix(): digest(path) for path in dependencies}
    if input_hashes != after_hashes:
        raise ValueError("An original dependency changed during reporting")
    provenance = {"script": Path(__file__).relative_to(ROOT).as_posix(), "code_sha256": digest(Path(__file__)), "retrospective_plan_sha256": digest(HERE / "resource_usage_plan.md"), "inputs_sha256": input_hashes, "original_inputs_unchanged": True, "stage_collector_sha256": metadata["stage_collector_sha256"], "all_ledger_debits_and_reservations_reconciled": True, "attempts_retained": len(attempts), "main_matched_inventory_pairs": len(main_pairs), "macro_definitions": len(macros), "outputs_sha256": {path.name: digest(path) for path in outputs}, "new_model_network_inference_training_or_collection_calls": 0, "limits": ["Assumed-price accounting is not verified invoicing", "Missing usage and missing cache details are preserved", "No common tokenizer or production workload is assumed", "No source authentication or full-pipeline cost is measured"]}
    write_json("resource_usage_provenance.json", provenance)
    write_json("resource_usage_run_receipt.json", {"generated_at": datetime.now(timezone.utc).isoformat(), "output_directory": str(OUTPUT), "code_sha256": provenance["code_sha256"], "provenance_sha256": digest(OUTPUT / "resource_usage_provenance.json"), "deterministic_payloads": [path.name for path in outputs] + ["resource_usage_provenance.json"], "original_inputs_unchanged": True})
    print(json.dumps({"attempts": len(attempts), "main_B": {key: primary["B"][key] for key in ("attempts", "complete_usage", "incomplete_usage", "usage_nominal_usd_complete", "retained_allowance_usd_incomplete", "ledger_debit_usd_all", "ledger_debit_usd_per_proposal_evaluation")}, "main_E": {key: primary["E"][key] for key in ("attempts", "complete_usage", "incomplete_usage", "usage_nominal_usd_complete", "retained_allowance_usd_incomplete", "ledger_debit_usd_all", "ledger_debit_usd_per_proposal_evaluation")}, "main_routes": [{"label": row["label"], "pairs": row["complete_usage_pairs"], "planned": row["planned_pairs"], "input_B": row["matched"]["B_prompt_tokens"]["median"], "input_E": row["matched"]["E_prompt_tokens"]["median"], "output_B": row["matched"]["B_completion_tokens"]["median"], "output_E": row["matched"]["E_completion_tokens"]["median"]} for row in route_summaries], "macro_definitions": len(macros), "input_hashes_unchanged": True}, indent=2))


if __name__ == "__main__":
    main()
