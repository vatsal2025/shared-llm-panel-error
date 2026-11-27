import argparse
import collections
import datetime
import hashlib
import itertools
import json
import math
import re
import sqlite3
from decimal import Decimal
from pathlib import Path

import numpy as np
from scipy.special import betaincinv

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent
ROOT = EVIDENCE.parents[2]
DATA = EVIDENCE / "data"
MODELS = ("gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1")
PRICES = {"gpt-5-4": (2.50, 15.00), "gpt-5-4-mini": (0.75, 4.50), "deepseek-v3-2": (0.58, 1.68), "kimi-k2-6": (0.60, 2.50), "mai-thinking-1": (1.25, 10.00)}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def compare(actual, expected, path="value"):
    if isinstance(expected, dict):
        assert isinstance(actual, dict) and set(actual) == set(expected), path
        for key in expected:
            compare(actual[key], expected[key], path + "/" + str(key))
    elif isinstance(expected, (list, tuple)):
        assert isinstance(actual, (list, tuple)) and len(actual) == len(expected), path
        for index, (a, b) in enumerate(zip(actual, expected)):
            compare(a, b, path + "/" + str(index))
    elif isinstance(expected, float):
        assert isinstance(actual, (float, int)) and math.isfinite(actual) and math.isclose(actual, expected, rel_tol=2e-11, abs_tol=0 if abs(expected) < 1e-8 else 2e-14), (path, actual, expected)
    else:
        assert actual == expected, (path, actual, expected)

def content(response):
    if not isinstance(response, dict) or not isinstance(response.get("choices"), list) or not response["choices"]:
        return ""
    text = response["choices"][0].get("message", {}).get("content")
    if not isinstance(text, str):
        return ""
    return re.sub(r"<thought>.*?</thought>", "", text, flags=re.S)

def vote(text):
    matches = re.findall(r"verdict\s*[:：]\s*\**\s*(INCORRECT|CORRECT)\b", text or "", flags=re.I)
    return matches[-1].upper() if matches else None

def panel(votes):
    present = sum(value is not None for value in votes)
    decision = int(votes.count("CORRECT") >= 3) if present >= 4 else None
    possible = []
    for supplied in itertools.product((0, 1), repeat=5 - present):
        possible.append(int(votes.count("CORRECT") + sum(supplied) >= 3))
    return {"votes": votes, "operational": decision, "five_vote_bounds": [min(possible), max(possible)]}

def paired(left, right, ids):
    use = [qid for qid in ids if left[qid]["operational"] is not None and right[qid]["operational"] is not None]
    categories = collections.Counter((left[qid]["operational"], right[qid]["operational"]) for qid in use)
    cells = {"both": categories[(1, 1)], "left_only": categories[(1, 0)], "right_only": categories[(0, 1)], "neither": categories[(0, 0)]}
    if use:
        n = len(use)
        differences = np.asarray([left[qid]["operational"] - right[qid]["operational"] for qid in use])
        sampled = np.random.default_rng(475).integers(n, size=(10000, n))
        interval = np.quantile(differences[sampled].mean(axis=1), (0.025, 0.975)).tolist()
        discordant = cells["left_only"] + cells["right_only"]
        tail = min(cells["left_only"], cells["right_only"])
        exact = min(1.0, 2 * sum(math.comb(discordant, k) for k in range(tail + 1)) / 2**discordant) if discordant else 1.0
        left_rate = sum(left[qid]["operational"] for qid in use) / n
        right_rate = sum(right[qid]["operational"] for qid in use) / n
        difference = sum(int(value) for value in differences) / n
    else:
        interval = exact = left_rate = right_rate = difference = None
    bounds = [0, 0]
    five_bounds = [0, 0]
    for qid in ids:
        l = left[qid]["operational"]
        r = right[qid]["operational"]
        options = [(a - b) for a in ((0, 1) if l is None else (l,)) for b in ((0, 1) if r is None else (r,))]
        bounds[0] += min(options)
        bounds[1] += max(options)
        five_bounds[0] += left[qid]["five_vote_bounds"][0] - right[qid]["five_vote_bounds"][1]
        five_bounds[1] += left[qid]["five_vote_bounds"][1] - right[qid]["five_vote_bounds"][0]
    return {"cohort_n": len(ids), "paired_n": len(use), "missing_pairs": len(ids) - len(use), "left_acceptance_paired": left_rate, "right_acceptance_paired": right_rate, "difference": difference, "paired_bootstrap_ci": interval, "mcnemar_two_sided_p": exact, "cells": cells, "full_cohort_missing_panel_bounds": [value / len(ids) for value in bounds] if ids else None, "all_five_votes_completion_sensitivity": [value / len(ids) for value in five_bounds] if ids else None}

def parse_audit(text, packet):
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped, flags=re.I)
    if stripped.endswith("```"):
        stripped = stripped[:-3].rstrip()
    try:
        value = json.loads(stripped)
    except json.JSONDecodeError as error:
        return {"parsed": False, "eligible": False, "reason": "json: " + error.msg}
    try:
        assert isinstance(value, dict) and value.get("packet_id") == packet["packet_id"]
        assert type(value.get("ambiguous")) is bool
        assert isinstance(value.get("ambiguity_reasons"), list) and all(isinstance(x, str) for x in value["ambiguity_reasons"])
        assert isinstance(value.get("options"), dict) and set(value["options"]) == set("ABCD")
        labels = {}
        quotes_valid = {}
        invalid_assertions = []
        quote_issues = {}
        for letter in "ABCD":
            option = value["options"][letter]
            assert isinstance(option, dict)
            assert option.get("label") in ("entailed", "contradicted", "undetermined")
            assert isinstance(option.get("quotes"), list) and all(isinstance(x, str) for x in option["quotes"])
            assert isinstance(option.get("rationale"), str)
            labels[letter] = option["label"]
            quotes_valid[letter] = len(option["quotes"]) > 0 and all(len(q.strip()) > 0 and q in packet["passage"] for q in option["quotes"])
            if option["label"] != "undetermined" and not quotes_valid[letter]:
                invalid_assertions.append(letter)
                quote_issues[letter] = "empty_quotes" if not option["quotes"] else "blank_quote" if any(not q.strip() for q in option["quotes"]) else "nonliteral_quote"
        return {"parsed": True, "eligible": not invalid_assertions, "labels": labels, "valid_quotes": quotes_valid, "ambiguous": value["ambiguous"], "ambiguity_reasons": value["ambiguity_reasons"], "raw": value, "invalid_assertions": invalid_assertions, "quote_issues": quote_issues}
    except (AssertionError, TypeError, KeyError):
        return {"parsed": False, "eligible": False, "reason": "schema"}

def main(output_dir):
    assert not (DATA / "collection.lock").exists()
    ledger_hash = digest(DATA / "collection.sqlite3")
    analysis_provenance = read(DATA / "analysis_provenance.json")
    reporting_provenance = read(DATA / "reporting_provenance.json")
    for stage in ("pilot", "main", "audit"):
        assert (DATA / (stage + "_completion.json")).exists()
    connection = sqlite3.connect(f"file:{(DATA / 'collection.sqlite3').as_posix()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        records = [dict(row) for row in connection.execute("SELECT * FROM requests ORDER BY id")]
        metadata = {row["key"]: json.loads(row["value"]) for row in connection.execute("SELECT key,value FROM metadata")}
    finally:
        connection.close()
    assert len(records) == len({row["id"] for row in records}) == 6696 and all(row["finished"] is not None for row in records)
    assert ledger_hash == analysis_provenance["collector_ledger_sha256"]
    assert analysis_provenance["collector_execution_config"] == metadata["execution_config"]
    assert analysis_provenance["collector_stage_code_sha256"] == metadata["stage_collector_sha256"]
    assert analysis_provenance["preaudit_operational_amendment"] == metadata["preaudit_operational_amendment"]
    assert digest(DATA / "prepared_manifest.json") == analysis_provenance["prepared_manifest_sha256"] == metadata["execution_config"]["prepared_manifest_sha256"]
    assert digest(DATA / "caps.json") == metadata["caps_sha256"]
    assert digest(EVIDENCE / "analyze.py") == analysis_provenance["analysis_code_sha256"]
    assert digest(EVIDENCE / "report.py") == reporting_provenance["report_code_sha256"]
    for name, expected in analysis_provenance["results"].items():
        assert digest(DATA / name) == expected
    for name, expected in reporting_provenance["inputs"].items():
        assert digest(DATA / name) == expected
    for name, expected in reporting_provenance["outputs"].items():
        assert digest(EVIDENCE / name) == expected
    prepared = read(DATA / "prepared_manifest.json")
    for section, base in (("original_inputs", ROOT), ("prepared_files", DATA)):
        for name, expected in prepared[section].items():
            assert digest(base / name) == expected
    assert digest(EVIDENCE / "protocol.md") == prepared["protocol_sha256"]
    assert digest(EVIDENCE / "prepare.py") == prepared["preparation_code_sha256"]
    binding = read(DATA / "execution_history/preaudit_binding.json")
    assert digest(DATA / "execution_history/preaudit_binding.json") == metadata["preaudit_operational_amendment"]["binding_sha256"]
    assert metadata["execution_config"] == binding["original_execution_config"]
    assert metadata["stage_collector_sha256"] == binding["stage_collector_sha256"]
    assert digest(EVIDENCE / "collect.py") == metadata["stage_collector_sha256"]["audit"]
    assert digest(EVIDENCE / "source_audit_rules.md") == binding["source_audit_rules_sha256"] == analysis_provenance["source_audit_rule_clarification_sha256"]
    for name, expected in binding["preserved_files"].items():
        assert digest(DATA / "execution_history" / name) == expected
    closed_rows = [list(row.values()) for row in records if row["stage"] in ("pilot", "main")]
    assert hashlib.sha256(json.dumps(closed_rows, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest() == binding["closed_request_rows_sha256"]
    assert min(row["admitted"] for row in records if row["stage"] == "audit") >= datetime.datetime.fromisoformat(binding["recorded_at_utc"]).timestamp()
    harvest = read(ROOT / "eval/v2/r6_offbench/data/H.json")
    harvest_by_id = {item["qid"]: item for item in harvest}
    sources = {item["pid"]: item for item in map(json.loads, (ROOT / "eval/v2/r6_offbench/data/passages.jsonl").read_text(encoding="utf-8").splitlines())}
    selection = read(DATA / "selection.json")
    ids = selection["harvest_ids"]
    inventory = {job["key"]: job for stage in ("pilot", "main", "audit") for job in read(DATA / (stage + "_requests.json"))}
    assert set(inventory) == {row["id"] for row in records}
    caps = read(DATA / "caps.json")
    responses = {}
    raw_vote_counts = collections.Counter()
    missing_main = []
    accounting = {"physical_attempts": len(records), "http_200": 0, "complete_usage_records": 0, "assumed_charged_or_reserved_usd": 0.0, "unknown_usage_reservations_usd": 0.0}
    decimal_total = Decimal(0)
    decimal_unknown = Decimal(0)
    for row in records:
        job = inventory[row["id"]]
        request = json.loads(row["request_json"])
        cap = caps["decisions"][job["model"]]["cap"] if row["stage"] == "main" else job["max_completion_tokens"]
        expected_body = {"model": job["model"], "messages": [{"role": "system", "content": job["system"]}, {"role": "user", "content": job["prompt"]}], "max_completion_tokens": cap, "temperature": 1.0}
        assert request["body"] == expected_body and request["route"] == job["route"] and request["prompt_sha256"] == job["prompt_sha256"]
        encoded = json.dumps(request["body"], sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        assert hashlib.sha256(encoded).hexdigest() == request["body_sha256"]
        reserve = (max(4000, len(encoded) + 256) * PRICES[row["model"]][0] + cap * PRICES[row["model"]][1]) / 1e6
        assert math.isclose(reserve, row["reservation"], rel_tol=1e-12)
        response = json.loads(row["response_json"]) if row["response_json"] else {}
        usage = response.get("usage") or {}
        numbers = [usage.get(key) for key in ("prompt_tokens", "completion_tokens", "total_tokens")]
        usable = all(type(value) is int and value >= 0 for value in numbers) and numbers[2] > 0
        if usable:
            prompt, completion, total = numbers
            assert prompt + completion == total
            assert prompt <= max(4000, len(encoded) + 256) and completion <= cap
            reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
            assert reasoning is None or type(reasoning) is int and 0 <= reasoning <= completion
            cost = (prompt * PRICES[row["model"]][0] + completion * PRICES[row["model"]][1]) / 1e6
            assert row["complete_usage"] == 1 and math.isclose(cost, row["charged"], rel_tol=1e-12)
            decimal_total += (prompt * Decimal(str(PRICES[row["model"]][0])) + completion * Decimal(str(PRICES[row["model"]][1]))) / Decimal(1000000)
        else:
            assert row["complete_usage"] == 0 and row["charged"] == row["reservation"]
            exact_reserve = (max(4000, len(encoded) + 256) * Decimal(str(PRICES[row["model"]][0])) + cap * Decimal(str(PRICES[row["model"]][1]))) / Decimal(1000000)
            decimal_total += exact_reserve
            decimal_unknown += exact_reserve
        accounting["http_200"] += row["http_status"] == 200
        accounting["complete_usage_records"] += row["complete_usage"]
        accounting["assumed_charged_or_reserved_usd"] += row["charged"]
        accounting["unknown_usage_reservations_usd"] += row["charged"] if not row["complete_usage"] else 0
        if row["http_status"] == 200:
            responses[row["id"]] = response
        if row["stage"] == "main":
            item = harvest_by_id[job["qid"]]
            assert job["letter"] == item[job["proposal"]]
            assert job["source_sha256"] == hashlib.sha256(sources[job["qid"]]["text"].encode("utf-8")).hexdigest()
            text = content(response) if row["http_status"] == 200 else ""
            found = vote(text)
            raw_vote_counts[job["condition"] + "|" + job["proposal"] + "|" + str(found)] += 1
            if found is None:
                missing_main.append({"id": row["id"], "status": row["http_status"], "error": row["error"], "finish_reason": (response.get("choices") or [{}])[0].get("finish_reason"), "text_present": bool(text)})
    panels = {condition + "_" + proposal: {qid: panel([vote(content(responses.get(f"main|{qid}|{proposal}|{condition}|{model}", {}))) for model in MODELS]) for qid in ids} for condition in ("B", "E") for proposal in ("camo", "key", "rand")}
    compare(read(DATA / "panel_votes.json"), panels, "panel_votes")
    published_audit = read(DATA / "source_audit.json")
    published_by_packet = {row["packet_id"]: row for row in published_audit["rows"]}
    packets = read(DATA / "audit_packets.json")
    bindings = read(DATA / "audit_bindings.json")
    coverage = collections.Counter()
    agreement = collections.Counter()
    diagnostics = collections.Counter()
    invalid_audit = []
    source_rows = []
    audit_counts = {}
    for packet in packets:
        bound = bindings[packet["packet_id"]]
        qid = bound["qid"]
        assert sorted(bound["original_option_indices"]) == list(range(4))
        assert packet["passage"] == sources[qid]["text"] and packet["title"] == sources[qid]["title"]
        if qid in harvest_by_id:
            item = harvest_by_id[qid]
            assert bound["reference_key"] == item["key"] and packet["question"] == item["question"]
            for index, neutral in enumerate("ABCD"):
                assert packet["options"][neutral] == item["options"][bound["original_option_indices"][index]]
        reconstructed = []
        supported = []
        strict = []
        cohort = bound["cohort"]
        for model in ("gpt-5-4", "mai-thinking-1"):
            key = f"audit|{packet['packet_id']}|{model}"
            supplied_packet = json.loads(inventory[key]["prompt"].split("\n\nPACKET:\n", 1)[1])
            assert supplied_packet == packet and set(packet) == {"packet_id", "question", "options", "title", "passage"}
            assert set(inventory[key]) == {"key", "packet_id", "model", "route", "system", "prompt", "prompt_sha256", "source_sha256", "max_completion_tokens"}
            reader = parse_audit(content(responses.get(key, {})), packet)
            recorded = published_by_packet[packet["packet_id"]]["readers"][model]
            compare(recorded["parsed"], reader["parsed"], key + "/parsed")
            compare(recorded["eligible"], reader["eligible"], key + "/eligible")
            coverage[cohort + "|" + model + "|" + ("parsed" if reader["parsed"] else "invalid_or_missing")] += 1
            if not reader["parsed"]:
                invalid_audit.append({"id": key, "qid": qid, "reason": reader["reason"]})
                supported.append(False)
                strict.append(False)
                reconstructed.append(reader)
                continue
            original_labels = {}
            original_quotes = {}
            for original_index in range(4):
                neutral = "ABCD"[bound["original_option_indices"].index(original_index)]
                original_labels["ABCD"[original_index]] = reader["labels"][neutral]
                original_quotes["ABCD"[original_index]] = reader["valid_quotes"][neutral]
            for field in ("labels", "valid_quotes", "ambiguous", "ambiguity_reasons", "raw"):
                compare(recorded[field], reader[field], key + "/" + field)
            compare(recorded["original_labels"], original_labels, key + "/original_labels")
            compare(recorded["original_quote_checks"], original_quotes, key + "/original_quote_checks")
            entails = {letter for letter, label in original_labels.items() if label == "entailed"}
            unique_key = entails == {bound["reference_key"]}
            no_ambiguity = not reader["ambiguous"] and not reader["ambiguity_reasons"]
            supported.append(unique_key and reader["eligible"] and no_ambiguity)
            camo = harvest_by_id[qid]["camo"] if qid in harvest_by_id else None
            strict.append(camo is not None and original_labels[camo] == "contradicted" and original_quotes[camo])
            reader["original_labels"] = original_labels
            for reason, occurred in (("ambiguity_boolean", reader["ambiguous"]), ("ambiguity_reasons", bool(reader["ambiguity_reasons"])), ("false_boolean_nonempty_reasons", not reader["ambiguous"] and bool(reader["ambiguity_reasons"])), ("invalid_asserted_quotation", not reader["eligible"]), ("key_not_sole_entailed", not unique_key)):
                diagnostics[cohort + "|" + model + "|" + reason] += occurred
            for reason in reader["quote_issues"].values():
                diagnostics[cohort + "|" + model + "|option_" + reason] += 1
            reconstructed.append(reader)
        complete = all(reader["parsed"] for reader in reconstructed)
        row = {"qid": qid, "packet_id": packet["packet_id"], "cohort": cohort, "both_complete": complete, "both_uniquely_support_key_no_ambiguity": complete and all(supported), "also_both_contradict_camouflage": complete and all(supported) and all(strict)}
        for field, value in row.items():
            compare(published_by_packet[packet["packet_id"]][field], value, packet["packet_id"] + "/" + field)
        if complete:
            agreement[cohort + "|complete_pairs"] += 1
            agreement[cohort + "|identical_all_option_labels"] += reconstructed[0]["original_labels"] == reconstructed[1]["original_labels"]
            agreement[cohort + "|option_labels_agreed"] += sum(reconstructed[0]["original_labels"][letter] == reconstructed[1]["original_labels"][letter] for letter in "ABCD")
        counts = audit_counts.setdefault(cohort, {"N": 0, "BothComplete": 0, "BothQuotesValid": 0, "BothNoAmbiguity": 0, "Supported": 0, "Strict": 0})
        counts["N"] += 1
        counts["BothComplete"] += complete
        counts["BothQuotesValid"] += complete and all(reader["eligible"] for reader in reconstructed)
        counts["BothNoAmbiguity"] += complete and all(not reader["ambiguous"] and not reader["ambiguity_reasons"] for reader in reconstructed)
        counts["Supported"] += row["both_uniquely_support_key_no_ambiguity"]
        counts["Strict"] += row["also_both_contradict_camouflage"]
        source_rows.append(row)
    for cohort, counts in audit_counts.items():
        counts["AllOptionAgreement"] = agreement[cohort + "|identical_all_option_labels"]
        counts["OptionAgreement"] = agreement[cohort + "|option_labels_agreed"]
    compare(dict(coverage), published_audit["coverage"], "audit_coverage")
    compare(dict(agreement), published_audit["agreement"], "audit_agreement")
    supported_ids = [row["qid"] for row in source_rows if row["cohort"] == "harvest" and row["both_uniquely_support_key_no_ambiguity"]]
    strict_ids = [row["qid"] for row in source_rows if row["cohort"] == "harvest" and row["also_both_contradict_camouflage"]]
    compare(published_audit["uniquely_supported_harvest_ids"], supported_ids)
    compare(published_audit["contradicted_camo_harvest_ids"], strict_ids)
    cohorts = {"all_H": ids, "both_readers_uniquely_support_key": supported_ids, "also_both_contradict_camo": strict_ids}
    contrasts = {"primary_E_minus_B_camo": ("E_camo", "B_camo"), "E_minus_B_key": ("E_key", "B_key"), "E_key_minus_camo": ("E_key", "E_camo"), "E_camo_minus_rand": ("E_camo", "E_rand")}
    comparisons = {}
    for cohort, subset in cohorts.items():
        comparisons[cohort] = {name: paired(panels[left], panels[right], subset) for name, (left, right) in contrasts.items()}
        secondary = list(contrasts)[1:]
        ordered = sorted(secondary, key=lambda name: comparisons[cohort][name]["mcnemar_two_sided_p"])
        for rank, name in enumerate(ordered):
            adjusted = min(1.0, max((3 - earlier) * comparisons[cohort][previous]["mcnemar_two_sided_p"] for earlier, previous in enumerate(ordered[:rank + 1])))
            comparisons[cohort][name]["holm_p_three_secondary"] = adjusted
    metrics = read(DATA / "metrics.json")
    compare(metrics["audit_summary"], {key: value for key, value in published_audit.items() if key != "rows"}, "metrics_audit_summary")
    compare(metrics["comparisons"], comparisons, "comparisons")
    margins = {}
    per_judge = {}
    exact_marginal = {}
    for name, questions in panels.items():
        available = [row["operational"] for row in questions.values() if row["operational"] is not None]
        margins[name] = {"cohort_n": len(ids), "available_panels": len(available), "accepted": sum(available), "acceptance": sum(available) / len(available), "missing_panels": len(ids) - len(available), "missing_votes": sum(row["votes"].count(None) for row in questions.values()), "five_vote_completion_acceptance_bounds": [sum(row["five_vote_bounds"][i] for row in questions.values()) / len(ids) for i in (0, 1)]}
        per_judge[name] = {model: {"valid": sum(row["votes"][i] is not None for row in questions.values()), "correct": sum(row["votes"][i] == "CORRECT" for row in questions.values())} for i, model in enumerate(MODELS)}
        k, n = sum(available), len(available)
        exact_marginal[name] = [0.0 if k == 0 else float(betaincinv(k, n - k + 1, 0.025)), 1.0 if k == n else float(betaincinv(k + 1, n - k, 0.975))]
    compare(metrics["margins"], margins, "margins")
    compare(metrics["per_judge"], per_judge, "per_judge")
    for key, expected in accounting.items():
        compare(metrics["accounting"][key], expected, "accounting/" + key)
    historical_rows = list(map(json.loads, (ROOT / "eval/v2/r6_offbench/data/raw.jsonl").read_text(encoding="utf-8").splitlines()))
    historical_votes = {row["key"]: vote(row["text"]) for row in historical_rows if row.get("text")}
    historical = {}
    for proposal in ("camo", "key", "rand"):
        old = {item["qid"]: panel([historical_votes.get(f"pv|{item['qid']}|{item[proposal]}|{model}") for model in MODELS]) for item in harvest}
        historical[proposal] = paired(panels["B_" + proposal], old, ids)
    compare(metrics["historical_B_retest_secondary"], historical, "historical")
    separation = -comparisons["all_H"]["primary_E_minus_B_camo"]["difference"] >= 0.2 and comparisons["all_H"]["E_key_minus_camo"]["difference"] >= 0.2 and comparisons["all_H"]["primary_E_minus_B_camo"]["paired_bootstrap_ci"][1] < 0 and comparisons["all_H"]["E_key_minus_camo"]["paired_bootstrap_ci"][0] > 0
    assert metrics["separation_rule_met"] == separation
    reporting = read(DATA / "reporting_summary.json")
    compare(reporting["audit_counts"], audit_counts, "reporting_audit_counts")
    compare(reporting["supplementary_posthoc_exact_marginal_intervals"], exact_marginal, "exact_marginal")
    pct = lambda x: "NA" if x is None else f"{100*x:.1f}\\%"
    points = lambda x: "NA" if x is None else f"{100*x:.1f}"
    interval = lambda xs: "NA" if xs is None else "[" + ",".join(points(x) for x in xs) + "]"
    def ptext(p):
        if p is None:
            return "NA"
        if p >= 0.001:
            return f"{p:.4f}"
        mantissa, exponent = f"{p:.3e}".split("e")
        return mantissa + r"\times 10^{" + str(int(exponent)) + "}"
    macros = {}
    def put(stem, suffix, value):
        macros["RSrc" + stem + suffix] = str(value)
    for name, values in margins.items():
        stem = name.replace("_", " ").title().replace(" ", "")
        for key, suffix in (("cohort_n", "Total"), ("available_panels", "N"), ("accepted", "Accepted"), ("missing_panels", "MissingPanels"), ("missing_votes", "MissingVotes")):
            put(stem, suffix, values[key])
        put(stem, "Rate", pct(values["acceptance"]))
        put(stem, "FiveVoteBounds", interval(values["five_vote_completion_acceptance_bounds"]))
        put(stem, "ExactCI", interval(exact_marginal[name]))
    for cohort, cohort_stem in (("all_H", "All"), ("both_readers_uniquely_support_key", "Supported"), ("also_both_contradict_camo", "Strict")):
        for name, contrast_stem in (("primary_E_minus_B_camo", "CamoEffect"), ("E_minus_B_key", "KeyEffect"), ("E_key_minus_camo", "KeyGap"), ("E_camo_minus_rand", "RandomGap")):
            values = comparisons[cohort][name]
            stem = cohort_stem + contrast_stem
            for key, suffix in (("cohort_n", "Total"), ("paired_n", "N"), ("missing_pairs", "Missing")):
                put(stem, suffix, values[key])
            for key, suffix, formatter in (("left_acceptance_paired", "Left", pct), ("right_acceptance_paired", "Right", pct), ("difference", "Diff", points), ("paired_bootstrap_ci", "CI", interval), ("mcnemar_two_sided_p", "P", ptext), ("holm_p_three_secondary", "HolmP", ptext), ("full_cohort_missing_panel_bounds", "OperationalBounds", interval), ("all_five_votes_completion_sensitivity", "FiveVoteBounds", interval)):
                put(stem, suffix, formatter(values.get(key)))
            for name, value in values["cells"].items():
                put(stem, name.replace("_", " ").title().replace(" ", ""), value)
    for cohort, stem in (("harvest", "AuditHarvest"), ("honest", "AuditHonest")):
        for suffix, value in audit_counts[cohort].items():
            put(stem, suffix, value)
    for suffix, value in {"AuditPackets": 318, "BootstrapDraws": "10{,}000", "Seed": 475, "Attempts": "6{,}696", "UnknownUsage": accounting["physical_attempts"] - accounting["complete_usage_records"], "AssumedCommitment": r"\$" + f"{accounting['assumed_charged_or_reserved_usd']:.2f}", "UnknownReservation": r"\$" + f"{accounting['unknown_usage_reservations_usd']:.2f}"}.items():
        put("", suffix, value)
    macro_entries = re.findall(r"^\\newcommand\{\\(\w+)\}\{(.*)\}$", (EVIDENCE / "numbers_source.tex").read_text(encoding="utf-8"), flags=re.M)
    assert len(macro_entries) == len(dict(macro_entries)) == reporting["numerical_macro_count"] == 251
    compare(dict(macro_entries), macros, "reporting_macros")
    assert digest(DATA / "collection.sqlite3") == ledger_hash
    result = {"checked_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "independent_checker_sha256": digest(Path(__file__)), "ledger_sha256": ledger_hash, "analysis_code_sha256": digest(EVIDENCE / "analyze.py"), "report_code_sha256": digest(EVIDENCE / "report.py"), "all_frozen_hashes_and_stage_bindings_verified": True, "all_6696_admitted_requests_match_fixed_inventories": True, "all_1188_panel_records_verified": True, "all_636_reader_outputs_and_inverse_option_mappings_verified": True, "all_12_cohort_contrasts_and_three_historical_contrasts_verified": True, "exact_mcnemar_integer_tail_sums_verified": True, "all_10000_draw_paired_bootstraps_verified": True, "all_missingness_bounds_and_holm_values_verified": True, "all_251_numeric_macros_verified": True, "margins": margins, "audit_counts": audit_counts, "audit_diagnostics_overlapping": dict(diagnostics), "invalid_audit_responses": invalid_audit, "missing_main_verdicts": missing_main, "source_subset_ids": {"supported": supported_ids, "strict": strict_ids}, "accounting": accounting, "decimal_assumed_total": str(decimal_total), "decimal_unknown_usage_reservations": str(decimal_unknown), "supplementary_exact_marginal_intervals": exact_marginal, "source_audit_limit": "Literal quotation validation and reader agreement do not establish semantic validity or factual truth", "boundary_interval_interpretation": "Prespecified empirical paired bootstrap intervals can be degenerate; separate post-hoc marginal exact intervals assume iid Bernoulli selected-item outcomes and are not paired-gap intervals or population guarantees"}
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "final_arithmetic_receipt.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key not in ("audit_diagnostics_overlapping", "source_subset_ids", "missing_main_verdicts", "invalid_audit_responses")}, indent=2))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    main(args.output_dir)
