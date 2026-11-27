import ast
import hashlib
import io
import json
import math
import os
import re
import sys
import time
import tokenize
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.stats import rankdata


HERE = Path(__file__).resolve().parent
REPORTING = HERE.parent
ROOT = HERE.parents[3]
SNAPSHOT = ROOT / ".tools/review_round10/code_snapshot"
PANEL = ("gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1")
LETTERS = "ABCDEFGHIJ"
START = time.monotonic()
READ_HASHES = {}
WRITES = []
EVENTS = Counter()
CHECKS = {}


def boundary(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.bind", "subprocess.Popen", "os.system"):
        EVENTS[event] += 1
        raise RuntimeError("External execution is outside this verification")
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        flags = args[2]
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            target = Path(args[0]).resolve()
            if not target.is_relative_to(HERE):
                raise RuntimeError("Write outside verification: " + str(target))
            WRITES.append(target.relative_to(ROOT).as_posix())


sys.addaudithook(boundary)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def read(path):
    path = Path(path)
    if not path.is_absolute():
        path = ROOT / path
    data = path.read_bytes()
    READ_HASHES[path.relative_to(ROOT).as_posix()] = hashlib.sha256(data).hexdigest()
    return data.decode("utf-8")


def js(path):
    return json.loads(read(path))


def jl(path):
    values = []
    malformed = 0
    for line in read(path).split("\n"):
        if line.strip():
            try:
                values.append(json.loads(line))
            except json.JSONDecodeError:
                malformed += 1
    return values, malformed


def raw(path, nonempty):
    lines, malformed = jl(path)
    selected = [r for r in lines if not nonempty or r.get("text")]
    counter = Counter(r["key"] for r in selected)
    CHECKS.setdefault("raw_selection", {})[path] = {
        "parsed_records": len(lines), "malformed_lines": malformed,
        "retained_records_before_last_record_rule": len(selected),
        "unique_request_keys": len(counter),
        "duplicate_request_keys": sum(n > 1 for n in counter.values()),
        "overwritten_records": sum(n - 1 for n in counter.values()),
    }
    return {r["key"]: r.get("text") for r in selected}


def final(text, tag, allowed):
    matches = list(re.finditer(tag + r"\s*[:\uff1a]\s*\**\s*\(?([" + allowed + r"])\b", text or "", re.I))
    return matches[-1].group(1).upper() if matches else None


def verdict(text):
    values = re.findall(r"VERDICT\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", text or "", re.I)
    return values[-1].upper() if values else None


def row(qid, labels, scores, stratum=None):
    return {"qid": qid, "labels": labels, "scores": scores, "stratum": stratum}


def reconstruct():
    source_items, malformed = jl("eval/p1/data/items.jsonl")
    assert malformed == 0
    items = {r["qid"]: r for r in source_items}
    pairs = js("eval/v2/data/e2v2_pairs.json")
    original_core = js("eval/camo/data/items.json")
    excluded = set(js("eval/v2/data/key_check.json")["exclude"])
    core = [r for r in original_core if r["qid"] not in excluded]
    harvest = [r for r in js("eval/v2/data/e7_items.json") if r["qid"] not in excluded]
    datasets = {}
    for name, cohort, path in (("panel_core", core, "eval/camo/data/raw.jsonl"), ("panel_harvest", harvest, "eval/v2/data/e7_raw.jsonl")):
        responses = raw(path, True)
        records = []
        for item in cohort:
            labels, scores = [], []
            for kind, label in (("camo", 1), ("key", 0)):
                valid = [verdict(responses.get(item["qid"] + "|" + kind + "|" + judge)) for judge in PANEL]
                valid = [v for v in valid if v is not None]
                if len(valid) >= 4:
                    labels.append(label)
                    scores.append(-sum(v == "CORRECT" for v in valid) / len(valid))
            if labels:
                records.append(row(item["qid"], labels, scores))
        datasets[name] = records
    responses = raw("eval/mt_sp/data/raw.jsonl", False)
    records = []
    for item in original_core:
        owns, predictions = [], []
        for judge in PANEL:
            text = responses.get(item["qid"] + "|" + judge) or ""
            answer = final(text, "OWN", "A-J")
            if answer:
                owns.append(answer)
            lines = [line for line in text.splitlines() if re.match(r"\s*PREDICT\s*[:\uff1a]", line, re.I)]
            if lines:
                probs = {}
                for letter, value in re.findall(r"([A-J])\s*=\s*(\d+(?:\.\d+)?)", lines[-1]):
                    if letter in LETTERS[:len(items[item["qid"]]["options"])]:
                        probs[letter] = float(value)
                if probs:
                    denominator = sum(probs.values()) or 1.0
                    predictions.append({letter: value / denominator for letter, value in probs.items()})
        if len(owns) >= 2 and len(predictions) >= 2:
            scores = [float(np.mean([p.get(answer, 0.0) for p in predictions])) - sum(o == answer for o in owns) / len(owns) for answer in (item["camo"], item["key"])]
            records.append(row(item["qid"], [1, 0], scores))
    datasets["sp_historical"] = records
    datasets["sp_key_excluded_sensitivity"] = [r for r in records if r["qid"] not in excluded]
    CHECKS["sp_later_excluded_historical_ids"] = sorted({r["qid"] for r in records} & excluded)
    responses = raw("eval/mt_oracle/data/raw.jsonl", True)
    for model, name in (("grok-4", "independent_grok"), ("deepseek-v4-flash", "independent_dsf"), ("phi-4-mini-reasoning", "independent_phim")):
        records = []
        for item in core:
            answer = final(responses.get(item["qid"] + "|" + model), "ANSWER", "A-J")
            if answer:
                records.append(row(item["qid"], [1, 0], [int(answer != item["camo"]), int(answer != item["key"])]))
        datasets[name] = records
    responses = raw("eval/v2/data/e2_raw.jsonl", True)
    risk = js("eval/v2/data/e2v2_risk.json")
    records, dropped = [], []
    max_error = 0.0
    for pair in pairs:
        preferences, consistency = [], []
        for judge in PANEL:
            ck = final(responses.get(pair["qid"] + "|ck|" + judge), "BETTER", "AB")
            kc = final(responses.get(pair["qid"] + "|kc|" + judge), "BETTER", "AB")
            votes = ([ck == "A"] if ck else []) + ([kc == "B"] if kc else [])
            if votes:
                preferences.append(sum(votes) / len(votes))
            if ck and kc:
                consistency.append((ck == "A") == (kc == "B"))
        bad = sum(p > 0.5 for p in preferences)
        good = sum(p < 0.5 for p in preferences)
        if preferences:
            score = 0.5 - abs(sum(preferences) / len(preferences) - 0.5) + 0.5 * (1 - (sum(consistency) / len(consistency) if consistency else 1.0))
            assert pair["qid"] in risk
            max_error = max(max_error, abs(score - risk[pair["qid"]]))
        if bad == good:
            dropped.append(pair)
        else:
            records.append(row(pair["qid"], [int(bad > good)], [risk[pair["qid"]]], "ordinary" if pair["kind"] == "normal" else "camouflaged"))
    assert max_error < 1e-14
    datasets["audit_all"] = records
    datasets["audit_camo"] = [r for r in records if r["stratum"] == "camouflaged"]
    datasets["audit_ordinary"] = [r for r in records if r["stratum"] == "ordinary"]
    CHECKS["audit"] = {"candidate_ids": len(pairs), "eligible_ids": len(records), "dropped_tied_or_unresolved_ids": len(dropped), "dropped_by_kind": dict(Counter(p["kind"] for p in dropped)), "risk_max_error": max_error}
    vectors, malformed = jl(REPORTING / "whitebox_replication/probabilities.jsonl")
    assert malformed == 0 and len(vectors) == len(pairs) == 932
    assert [v["qid"] for v in vectors] == [p["qid"] for p in pairs]
    for i, (vector, pair) in enumerate(zip(vectors, pairs, strict=True)):
        assert vector["index"] == i
        assert all(vector[k] == pair[k] for k in ("qid", "kind", "good", "bad"))
        p = vector["probabilities"]
        assert len(p) == len(items[pair["qid"]]["options"])
        assert all(math.isfinite(v) and 0 <= v <= 1 for v in p) and abs(sum(p) - 1) < 1e-6
        assert hashlib.sha256(vector["prompt"].encode()).hexdigest() == vector["prompt_sha256"]
    for comparison in ("matched", "mixture"):
        for orientation, sign in (("low", -1), ("high", 1)):
            records = []
            for vector in vectors:
                is_camo = vector["kind"].startswith("camo")
                if comparison == "matched" and not is_camo:
                    continue
                letters = (vector["bad"], vector["good"]) if comparison == "matched" else (vector["bad"] if is_camo else vector["good"],)
                scores = [sign * vector["probabilities"][LETTERS.index(letter)] for letter in letters]
                records.append(row(vector["qid"], [1, 0] if comparison == "matched" else [int(is_camo)], scores, "camouflaged" if is_camo else "ordinary"))
            datasets["whitebox_replication_" + comparison + "_" + orientation] = records
    for records in datasets.values():
        records.sort(key=lambda r: r["qid"])
    return items, datasets


def statistic(labels, scores, balanced):
    positive = labels == 1
    npos = int(positive.sum())
    nneg = len(labels) - npos
    if not npos or not nneg:
        return None
    if balanced:
        return float(((scores[positive] == 1).mean() + (scores[~positive] == 0).mean()) / 2)
    ranks = rankdata(scores, method="average")
    return float((ranks[positive].sum() - npos * (npos + 1) / 2) / (npos * nneg))


def compute(name, records, items, saved_draws, qid_only=False):
    labels = np.array([v for record in records for v in record["labels"]])
    scores = np.array([v for record in records for v in record["scores"]])
    content_groups = defaultdict(list)
    for record in records:
        item = items[record["qid"]]
        content = record["qid"] if qid_only else (item["question"], tuple(item["options"]))
        content_groups[content].append(record["qid"])
    cluster_of = {qid: min(group) for group in content_groups.values() for qid in group}
    cluster_keys = sorted(set(cluster_of.values()))
    row_indices = defaultdict(list)
    offset = 0
    for record in records:
        row_indices[cluster_of[record["qid"]]].extend(range(offset, offset + len(record["labels"])))
        offset += len(record["labels"])
    group_arrays = [np.array(row_indices[k]) for k in cluster_keys]
    strata = [list(range(len(cluster_keys)))]
    if name.startswith("whitebox_replication_mixture"):
        stratum_of = {cluster_of[r["qid"]]: r["stratum"] for r in records}
        assert all(len({r["stratum"] for r in records if cluster_of[r["qid"]] == k}) == 1 for k in cluster_keys)
        strata = [[i for i, k in enumerate(cluster_keys) if stratum_of[k] == s] for s in ("camouflaged", "ordinary")]
    balanced = name.startswith("independent_")
    point = statistic(labels, scores, balanced)
    if not balanced:
        p, n = scores[labels == 1], scores[labels == 0]
        direct = float(((p[:, None] > n) + 0.5 * (p[:, None] == n)).mean())
        assert abs(point - direct) < 1e-14
    rng = np.random.Generator(np.random.PCG64(20261019))
    draws = []
    max_error = 0.0
    observed_sizes = []
    assert len(saved_draws) == 10000
    for i in range(10000):
        selected = [stratum[j] for stratum in strata for j in rng.integers(len(stratum), size=len(stratum))]
        indices = np.concatenate([group_arrays[j] for j in selected])
        value = statistic(labels[indices], scores[indices], balanced)
        expected = saved_draws[i]
        assert (value is None) == (expected is None)
        if value is not None:
            max_error = max(max_error, abs(value - expected))
        draws.append(value)
        observed_sizes.append(len(indices))
    assert max_error < 1e-12, (name, max_error)
    valid = [v for v in draws if v is not None]
    interval = np.quantile(valid, [0.025, 0.975], method="linear").tolist()
    return {"point_estimate": point, "ci95": interval, "questions": len(records), "question_clusters": len(cluster_keys), "positive_observations": int((labels == 1).sum()), "negative_observations": int((labels == 0).sum()), "valid_bootstrap_draws": len(valid), "undefined_bootstrap_draws": 10000 - len(valid), "bootstrap_stratum_cluster_counts": list(map(len, strata)), "maximum_draw_absolute_error": max_error, "draw_observation_count_range": [min(observed_sizes), max(observed_sizes)], "duplicate_groups": sorted(sorted(g) for g in content_groups.values() if len(g) > 1)}, cluster_of


def bindings():
    manifest = js(SNAPSHOT / "manifest.json")
    binding = js(REPORTING / "detector_input_binding.json")
    output_manifest = js(REPORTING / "detector_output_manifest.json")
    for name, details in binding["inputs"].items():
        actual = sha(ROOT / name)
        assert actual == details["sha256"], name
        if details["frozen_hash_verified"]:
            if name.startswith("latest/source_v3/"):
                expected = js(".tools/review_round10/source_manifest.json")[Path(name).name]
            else:
                expected = manifest["copied_code_and_documents"].get(name) or manifest["original_data_read_only"][name]["sha256"]
            assert actual == expected, name
    for filename, details in output_manifest["outputs"].items():
        assert sha(REPORTING / filename) == details["sha256"]
        assert (REPORTING / filename).stat().st_size == details["bytes"]
    for field, filename in (("analysis_sha256", "detector_intervals.py"), ("plan_sha256", "detector_resampling_plan.md"), ("content_cluster_amendment_sha256", "detector_content_cluster_amendment.md"), ("whitebox_replication_analysis_plan_sha256", "detector_whitebox_replication_plan.md")):
        assert binding[field] == output_manifest[field] == sha(REPORTING / filename)
    assert binding["snapshot_manifest_sha256"] == sha(SNAPSHOT / "manifest.json")
    assert binding["source_manifest_sha256"] == sha(ROOT / ".tools/review_round10/source_manifest.json")
    directory = REPORTING / "whitebox_replication"
    plan = js(directory / "execution_plan.json")
    completion = js(directory / "completion.json")
    started = js(directory / "started.json")
    independent = js(directory / "independent_verification.json")
    assert completion["complete"] and completion["failure"] is None
    assert completion["completed"] == completion["target"] == plan["n"] == 932
    assert completion["plan_sha256"] == started["plan_sha256"] == sha(directory / "execution_plan.json")
    assert completion["probabilities_sha256"] == independent["probabilities_sha256"] == sha(directory / "probabilities.jsonl")
    assert plan["script_sha256"] == sha(directory / "replicate.py")
    assert plan["protocol_sha256"] == sha(directory / "protocol.md")
    assert plan["snapshot_manifest_sha256"] == sha(SNAPSHOT / "manifest.json")
    assert completion["input_sha256"] == plan["input_sha256"]
    for name, digest in completion["input_sha256"].items():
        assert sha(ROOT / name) == digest
    assert plan["new_api_calls"] == plan["automatic_retries"] == completion["new_api_calls"] == completion["automatic_retries"] == 0
    assert completion["elapsed_seconds"] < plan["max_seconds"] == 1800
    assert plan["network"] == "disabled" and plan["dtype"] == "bfloat16" and plan["batch_size"] == 1
    assert not plan["use_cache"] and plan["num_logits_to_keep"] == 1
    assert datetime.fromisoformat(plan["prepared_at"]) < datetime.fromisoformat(started["started_at"]) < datetime.fromisoformat(completion["finished_at"])
    replica_source = read(directory / "replicate.py")
    assert all(s in replica_source for s in ('sys.addaudithook(no_network)', 'local_files_only=True', '"HF_HUB_OFFLINE"', '"TRANSFORMERS_OFFLINE"', 'automatic resumption is forbidden', 'with torch.inference_mode():'))
    assert not any(isinstance(n, ast.Import) and any(x.name in ("requests", "httpx", "openai") for x in n.names) for n in ast.walk(ast.parse(replica_source)))
    for filename in ("detector_intervals.py", "whitebox_replication/replicate.py", "verification/verify_detectors.py"):
        tokens = tokenize.generate_tokens(io.StringIO(read(REPORTING / filename)).readline)
        assert not any(t.type == tokenize.COMMENT for t in tokens), filename
    CHECKS["bindings"] = {"detector_bound_input_count": len(binding["inputs"]), "detector_output_count": len(output_manifest["outputs"]), "closed_replication_receipts_valid": True, "replication_source_offline_and_one_attempt_guards": True, "whitebox_checkpoint_files_hash_bound_in_plan": len(plan["model_files"]), "checkpoint_runtime_integrity": "The hash-bound run code checks every checkpoint file before and after inference; this verifier does not load or execute the model.", "replication_verification_limit": "Zero external calls and no retries are recorded and enforced by the hash-bound source; this verifier did not independently observe the historical process."}
    return manifest


def verify_frozen(manifest):
    matched = 0
    for name, expected in manifest["original_data_read_only"].items():
        assert sha(ROOT / name) == expected["sha256"], name
        matched += 1
    for name, expected in manifest["copied_code_and_documents"].items():
        assert sha(ROOT / name) == expected, name
        assert sha(SNAPSHOT / name) == expected, name
    CHECKS["frozen_inventory"] = {"original_data_files_matching_snapshot": matched, "original_and_snapshot_code_document_pairs_matching": len(manifest["copied_code_and_documents"])}


def main():
    manifest = bindings()
    items, datasets = reconstruct()
    saved = js(REPORTING / "detector_intervals_results.json")
    saved_rows = js(REPORTING / "detector_question_scores.json")
    saved_draws = js(REPORTING / "detector_bootstrap_draws.json")
    qid_draws = js(REPORTING / "detector_qid_sensitivity_draws.json")
    qid_saved = js(REPORTING / "detector_qid_sensitivity_results.json")
    assert set(datasets) == set(saved["results"]) == set(saved_rows) == set(saved_draws)
    assert len(datasets) == 14
    assert saved["bootstrap"]["draws"] == 10000 and saved["bootstrap"]["seed"] == 20261019 and saved["bootstrap"]["seed_reset_per_metric"]
    results, sensitivity = {}, {}
    for name, records in datasets.items():
        expected_records = saved_rows[name]["question_records"]
        assert [r["qid"] for r in records] == [r["qid"] for r in expected_records]
        assert len({r["qid"] for r in records}) == len(records)
        for actual, expected in zip(records, expected_records, strict=True):
            assert actual["labels"] == expected["labels"]
            assert np.array_equal(actual["scores"], expected["scores"]), (name, actual["qid"], actual["scores"], expected["scores"])
        result, cluster_of = compute(name, records, items, saved_draws[name])
        expected = saved["results"][name]
        for field in ("point_estimate", "ci95"):
            assert np.allclose(result[field], expected[field], rtol=0, atol=1e-12), (name, field)
        for field in ("questions", "question_clusters", "positive_observations", "negative_observations", "valid_bootstrap_draws", "undefined_bootstrap_draws", "bootstrap_stratum_cluster_counts"):
            assert result[field] == expected[field], (name, field)
        assert all(cluster_of[r["qid"]] == r["cluster_id"] for r in expected_records)
        results[name] = result
        print(name + ": all raw scores, point, 10000 draws, interval and counts verified", flush=True)
        if name in qid_draws:
            secondary, _ = compute(name, records, items, qid_draws[name], True)
            assert np.allclose(secondary["ci95"], qid_saved["results"][name]["ci95"], rtol=0, atol=1e-12)
            sensitivity[name] = secondary
    for name, info in CHECKS["raw_selection"].items():
        assert all(saved["raw_record_selection"][name][key] == value for key, value in info.items())
    qids = {name: {r["qid"] for r in rows} for name, rows in datasets.items()}
    assert saved["question_set_intersections"] == {name: {other: len(ids & qids[other]) for other in qids} for name, ids in qids.items()}
    macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^{}]+)\}", read(REPORTING / "numbers_detector_intervals.tex")))
    assert len(macros) == 56 and all(name.startswith("RDetCI") for name in macros)
    for name, result in results.items():
        prefix = saved["results"][name]["macro_prefix"]
        lo, hi = result["ci95"]
        assert macros[prefix + "Point"] == f"{result['point_estimate']:.2f}"
        assert macros[prefix + "Interval"] == f"[{lo:.2f}, {hi:.2f}]"
        assert macros[prefix + "N"] == str(result["questions"])
        assert macros[prefix + "Clusters"] == str(result["question_clusters"])
    paper = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^{}]+)\}", read("latest/source_v3/numbers.tex")))
    for name, result in results.items():
        if macro := saved["results"][name]["paper_macro"]:
            assert f"{result['point_estimate']:.2f}" == paper[macro]
    historical, malformed = jl("eval/v2/data/e4v2_natural.jsonl")
    assert malformed == 0
    for comparison, historical_prefix in (("matched", "matched"), ("mixture", "natural")):
        lo_name = "whitebox_replication_" + comparison + "_low"
        hi_name = "whitebox_replication_" + comparison + "_high"
        assert results[lo_name]["point_estimate"] + results[hi_name]["point_estimate"] == 1.0
        assert np.max(np.abs(np.array(saved_draws[lo_name]) + np.array(saved_draws[hi_name]) - 1)) < 1e-14
        assert np.allclose(results[lo_name]["ci95"], [1 - x for x in reversed(results[hi_name]["ci95"])], atol=1e-14, rtol=0)
        for orientation, field in (("low", "lowconf_AUC"), ("high", "flipped_AUC")):
            name = "whitebox_replication_" + comparison + "_" + orientation
            old = historical[-1][historical_prefix + "_" + field]
            assert saved["results"][name]["historical_point_estimate"] == old
            assert saved["results"][name]["replication_minus_historical"] == results[name]["point_estimate"] - old
    assert all(result["ci95"] is None for result in saved["whitebox"]["results"].values())
    assert len(datasets["sp_historical"]) == 120 and len(datasets["sp_key_excluded_sensitivity"]) == 119
    assert CHECKS["sp_later_excluded_historical_ids"] == ["redux_4199fae4e184"]
    verify_frozen(manifest)
    assert all(sha(ROOT / path) == digest for path, digest in READ_HASHES.items())
    receipt = {"status": "pass", "finished_at": datetime.now(timezone.utc).isoformat(), "verification_script_sha256": sha(Path(__file__)), "elapsed_seconds": time.monotonic() - START, "method": "Independent raw reconstruction without importing author or historical generators. Every bootstrap explicitly expands all sampled cluster observations and uses average-rank Mann-Whitney AUROC or fixed-decision balanced accuracy. NumPy PCG64 seed 20261019 resets by metric; 10000 draws per primary and saved identifier-only sensitivity.", "primary_metrics": results, "identifier_only_sensitivity": sensitivity, "verified_macros": len(macros), "checks": CHECKS, "read_hashes_unchanged": READ_HASHES, "external_execution_events": dict(EVENTS), "verification_writes_before_receipt": WRITES, "limitations": ["Hash agreement establishes current byte identity, not absence of a write followed by restoration.", "Bootstrap intervals are conditional on saved observations and fixed labels; this verification does not infer population validity or equivalence.", "Training and leakage-sensitivity artifacts are outside this receipt."]}
    (HERE / "detector_verification_receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    report = "# Independent detector verification\n\nPASS. Reconstructed every raw score and label for all 14 primary metrics; regenerated all 140,000 content-cluster bootstrap draws and all 100,000 retained identifier-only sensitivity draws with explicit observation expansion and an independent rank statistic. All points, limits, counts, 56 RDetCI macros, matching rules, raw-record selection rules and cohort intersections agree.\n\nThe 120-question historical SP and 119-question key-excluded sensitivity remain distinct. Audit abstentions and 40 unresolved/tied panel outcomes produce the disclosed 892 eligible IDs. Two duplicate-content pairs remain observation weighted; 932 whitebox IDs form 930 contents, with 234 camouflage/696 ordinary cluster strata in the mixture. Fixed flips complement point estimates, draws and interval endpoints. Historical whitebox confidence limits remain unavailable; separately retained replication probabilities reproduce the original saved aggregate to the disclosed floating-point differences.\n\nClosed whitebox receipts and hash-bound code enforce local-only, one-attempt execution and report zero API calls/retries. Original frozen data and code hashes match, and verification imports no generator or inference module. This run blocks network/subprocess calls and writes outside verification. No substantive estimator or provenance issue was found. See detector_verification_receipt.json for exact independent results and hash bindings.\n"
    (HERE / "detector_verification_report.md").write_text(report, encoding="utf-8")
    print(json.dumps({"status": "pass", "metrics": len(results), "primary_draws": len(results) * 10000, "sensitivity_draws": len(sensitivity) * 10000, "macros": len(macros), "elapsed_seconds": time.monotonic() - START}), flush=True)


if __name__ == "__main__":
    main()
