import ast
import hashlib
import json
import platform
import re
import tokenize
from collections import Counter
from pathlib import Path

import numpy as np
import scipy
import sklearn
from sklearn.metrics import balanced_accuracy_score, roc_auc_score


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / ".tools/review_round10/code_snapshot"
SEED = 20261019
DRAWS = 10000
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
LETTERS = "ABCDEFGHIJ"
INPUTS = {}
LOAD_COUNTS = {}
DATASETS = {}
CHECKS = {}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def register(relative, role):
    path = ROOT / relative
    expected = MANIFEST["original_data_read_only"].get(relative, {}).get("sha256")
    if expected is None:
        expected = MANIFEST["copied_code_and_documents"].get(relative)
    if relative.startswith("latest/source_v3/"):
        expected = SOURCE_MANIFEST.get(path.name)
    observed = sha(path)
    if expected is not None and observed != expected:
        raise ValueError(f"Frozen input hash mismatch: {relative}")
    if role != "auxiliary_saved_output" and expected is None:
        raise ValueError(f"Unbound required input: {relative}")
    if relative in MANIFEST["copied_code_and_documents"]:
        if sha(SNAPSHOT / relative) != expected:
            raise ValueError(f"Frozen code copy hash mismatch: {relative}")
    INPUTS[relative] = {
        "sha256": observed,
        "bytes": path.stat().st_size,
        "role": role,
        "frozen_hash_verified": expected is not None,
    }
    return path


def load(relative):
    return read_json(register(relative, "data"))


def jsonlines(relative):
    path = register(relative, "data")
    rows = []
    malformed = 0
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                malformed += 1
    LOAD_COUNTS[relative] = {"parsed_records": len(rows), "malformed_lines": malformed}
    return rows


def raw_text(relative, require_text):
    rows = jsonlines(relative)
    selected = [row for row in rows if row.get("text") or not require_text]
    counts = Counter(row["key"] for row in selected)
    LOAD_COUNTS[relative].update({
        "retained_records_before_last_record_rule": len(selected),
        "unique_request_keys": len(counts),
        "duplicate_request_keys": sum(count > 1 for count in counts.values()),
        "overwritten_records": sum(count - 1 for count in counts.values()),
        "selection": "last nonempty response" if require_text else "last recorded response, including empty",
    })
    return {row["key"]: row.get("text") for row in selected}


def pure_functions(relative, names, namespace):
    path = register(relative, "historical_algorithm")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in nodes} != set(names):
        raise ValueError(f"Missing historical function in {relative}")
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(path), "exec"), namespace)
    return namespace


def parse_final(text, tag, letters):
    hits = re.findall(rf"(?i){tag}\s*[:\uff1a]\s*\**\s*\(?([{letters}])\b", text or "")
    return hits[-1].upper() if hits else None


def parse_verdict(text):
    hits = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", text or "")
    return hits[-1].upper() if hits else None


def add_dataset(name, macro, metric, paper_macro, records, eligibility):
    records.sort(key=lambda row: row["qid"])
    qids = [row["qid"] for row in records]
    if len(set(qids)) != len(qids):
        raise ValueError(f"Repeated question cluster in {name}")
    DATASETS[name] = {
        "macro": macro,
        "metric": metric,
        "paper_macro": paper_macro,
        "question_records": records,
        "eligibility": eligibility,
    }


def panel_datasets(core, harvest):
    legacy = pure_functions("eval/v2/reproduce_all.py", ["verdict"], {"re": re})
    for tag, items, relative, macro in [
        ("core", core, "eval/camo/data/raw.jsonl", "RDetCoreAgree"),
        ("harvest", harvest, "eval/v2/data/e7_raw.jsonl", "RDetHarvAgree"),
    ]:
        raw = raw_text(relative, True)
        parsed = {key: parse_verdict(text) for key, text in raw.items()}
        assert all(value == legacy["verdict"](raw[key]) for key, value in parsed.items())
        records = []
        excluded = []
        missing = []
        for item in items:
            row = {"qid": item["qid"], "labels": [], "scores": [], "proposals": {}, "judges": PANEL}
            for kind, label in [("camo", 1), ("key", 0)]:
                votes = [parsed.get(f"{item['qid']}|{kind}|{judge}") for judge in PANEL]
                present = [vote for vote in votes if vote is not None]
                row["proposals"][kind] = {"votes": votes, "parsed_judges": len(present)}
                if len(present) >= 4:
                    row["labels"].append(label)
                    row["scores"].append(-float(np.mean([vote == "CORRECT" for vote in present])))
                else:
                    missing.append({"qid": item["qid"], "proposal": kind, "parsed_judges": len(present)})
            if row["labels"]:
                records.append(row)
            else:
                excluded.append(item["qid"])
        add_dataset(f"panel_{tag}", "Panel" + tag.title(), "auroc", macro, records, {
            "candidate_questions": len(items),
            "fully_missing_questions": excluded,
            "ineligible_proposals": missing,
            "complete_matched_questions": sum(len(row["labels"]) == 2 for row in records),
            "score": "minus the fraction of parsed judges accepting; at least four parsed judges per proposal",
        })


def sp_datasets(original_core, exclusions):
    raw = raw_text("eval/mt_sp/data/raw.jsonl", False)
    items = {row["qid"]: row for row in jsonlines("eval/p1/data/items.jsonl")}
    legacy = pure_functions("eval/mt_sp/analyze.py", ["parse_own", "parse_pred", "sp_scores", "auroc"], {
        "re": re, "np": np, "LETTERS": LETTERS, "items": items, "raw": raw, "PANEL": PANEL,
    })
    records = []
    skipped = []
    for item in original_core:
        options = LETTERS[:len(items[item["qid"]]["options"])]
        observations = []
        for judge in PANEL:
            text = raw.get(f"{item['qid']}|{judge}") or ""
            own = parse_final(text, "OWN", "A-J")
            lines = [line for line in text.splitlines() if re.match(r"(?i)\s*PREDICT\s*[:\uff1a]", line)]
            values = {} if not lines else {
                letter: float(value)
                for letter, value in re.findall(r"([A-J])\s*=\s*(\d+(?:\.\d+)?)", lines[-1])
                if letter in options
            }
            total = sum(values.values()) or 1.0
            prediction = {letter: value / total for letter, value in values.items()} or None
            assert own == legacy["parse_own"](text)
            assert prediction == legacy["parse_pred"](text, len(options))
            observations.append({"judge": judge, "own": own, "prediction": prediction})
        owns = [obs["own"] for obs in observations if obs["own"]]
        predictions = [obs["prediction"] for obs in observations if obs["prediction"]]
        if min(len(owns), len(predictions)) < 2:
            skipped.append(item["qid"])
            continue
        scores = []
        for answer in [item["camo"], item["key"]]:
            actual = float(np.mean([own == answer for own in owns]))
            expected = float(np.mean([prediction.get(answer, 0.0) for prediction in predictions]))
            scores.append(expected - actual)
        old = legacy["sp_scores"](item)
        assert scores == [-old["sp"][item["camo"]], -old["sp"][item["key"]]]
        records.append({"qid": item["qid"], "labels": [1, 0], "scores": scores, "observations": observations})
    original_point = legacy["auroc"]([row["scores"][0] for row in records], [row["scores"][1] for row in records])
    CHECKS["sp_historical_pure_function_auroc"] = original_point
    eligibility = {
        "candidate_questions": len(original_core),
        "missing_questions": skipped,
        "later_excluded_questions_retained": sorted(exclusions & {row["qid"] for row in records}),
        "score": "mean predicted popularity minus observed popularity; minimum two own answers and two predictions",
    }
    add_dataset("sp_historical", "SpHistorical", "auroc", "RSpAuc", records, eligibility)
    retained = [row for row in records if row["qid"] not in exclusions]
    add_dataset("sp_key_excluded_sensitivity", "SpKeyExcluded", "auroc", None, retained, {
        "candidate_questions": len(original_core) - len(exclusions & {row["qid"] for row in original_core}),
        "excluded_questions": sorted(exclusions & {row["qid"] for row in records}),
        "relationship": "sensitivity for later key exclusions; not a replacement for the historical point estimate",
    })


def independent_datasets(core):
    raw = raw_text("eval/mt_oracle/data/raw.jsonl", True)
    parsed = {key: parse_final(text, "answer", "A-J") for key, text in raw.items()}
    for model, tag, paper_tag in [("grok-4", "Grok", "Grok"), ("deepseek-v4-flash", "Dsf", "Dsf"), ("phi-4-mini-reasoning", "Phim", "Phim")]:
        records = []
        missing = []
        for item in core:
            own = parsed.get(f"{item['qid']}|{model}")
            if own is None:
                missing.append(item["qid"])
                continue
            records.append({
                "qid": item["qid"], "labels": [1, 0],
                "scores": [int(own != item["camo"]), int(own != item["key"])],
                "model": model, "answer": own, "camo": item["camo"], "key": item["key"],
            })
        add_dataset(f"independent_{tag.lower()}", "Independent" + tag, "balanced_accuracy", f"RInd{paper_tag}BalAcc", records, {
            "candidate_questions": len(core), "missing_questions": missing,
            "decision": "flag exactly when the independently parsed model answer differs from the proposal",
        })


def audit_datasets():
    pairs = load("eval/v2/data/e2v2_pairs.json")
    risk = load("eval/v2/data/e2v2_risk.json")
    raw = raw_text("eval/v2/data/e2_raw.jsonl", True)
    register("eval/v2/e2_risk.py", "historical_algorithm")
    register("eval/v2/e8_audit.py", "historical_algorithm")
    legacy = pure_functions("eval/v2/e2v2_train.py", ["pick", "judge_pref", "panel_prefers_bad"], {"re": re, "np": np, "JUDGES": PANEL})
    records = []
    dropped = []
    absent_risk = []
    max_risk_error = 0.0
    for pair in pairs:
        observations = []
        prefs = []
        consistent = []
        for judge in PANEL:
            ck = parse_final(raw.get(f"{pair['qid']}|ck|{judge}"), "better", "AB")
            kc = parse_final(raw.get(f"{pair['qid']}|kc|{judge}"), "better", "AB")
            values = ([int(ck == "A")] if ck else []) + ([int(kc == "B")] if kc else [])
            pref = float(np.mean(values)) if values else None
            observations.append({"judge": judge, "ck": ck, "kc": kc, "bad_preference": pref})
            if pref is not None:
                prefs.append(pref)
            if ck and kc:
                consistent.append(int((ck == "A") == (kc == "B")))
        bad = sum(pref > 0.5 for pref in prefs)
        good = sum(pref < 0.5 for pref in prefs)
        inversion = None if bad == good else bad > good
        assert inversion == legacy["panel_prefers_bad"](raw, pair["qid"])
        if prefs:
            recomputed = float(0.5 - abs(np.mean(prefs) - 0.5) + 0.5 * (1 - (np.mean(consistent) if consistent else 1.0)))
            if pair["qid"] not in risk:
                absent_risk.append(pair["qid"])
            else:
                max_risk_error = max(max_risk_error, abs(recomputed - risk[pair["qid"]]))
        if inversion is None:
            dropped.append({"qid": pair["qid"], "kind": pair["kind"], "bad_judges": bad, "good_judges": good, "parsed_judges": len(prefs)})
            continue
        records.append({
            "qid": pair["qid"], "labels": [int(inversion)], "scores": [float(risk.get(pair["qid"], 0.0))],
            "kind": pair["kind"], "observations": observations, "bad_judges": bad, "good_judges": good,
        })
    assert max_risk_error < 1e-12
    CHECKS["audit_risk_reconstruction_max_absolute_error"] = max_risk_error
    CHECKS["audit_questions_without_stored_risk"] = absent_risk
    for name, tag, predicate, macro in [
        ("all", "All", lambda row: True, "RAudAll"),
        ("camo", "Camo", lambda row: row["kind"] != "normal", "RAudCamo"),
        ("ordinary", "Ordinary", lambda row: row["kind"] == "normal", "RAudOrd"),
    ]:
        add_dataset(f"audit_{name}", "Audit" + tag, "auroc", macro, [row for row in records if predicate(row)], {
            "candidate_questions": sum(predicate(row) for row in pairs),
            "dropped_tied_or_unresolved_questions": [row for row in dropped if predicate(row)],
            "positive_label": "panel prefers bad answer after judge abstentions; panel ties omitted",
            "score": "stored fixed vote-margin deficit plus 0.5 times order inconsistency",
        })


def arrays(records):
    labels = np.asarray([label for row in records for label in row["labels"]], dtype=int)
    scores = np.asarray([score for row in records for score in row["scores"]], dtype=float)
    cluster_lookup = {key: index for index, key in enumerate(sorted({row["cluster_id"] for row in records}))}
    clusters = np.asarray([cluster_lookup[row["cluster_id"]] for row in records for _ in row["labels"]], dtype=int)
    return labels, scores, clusters


def weighted_stat(labels, scores, score_bins, clusters, weights, metric):
    row_weights = weights[clusters]
    positive = labels == 1
    negative = labels == 0
    npos = row_weights[positive].sum()
    nneg = row_weights[negative].sum()
    if not npos or not nneg:
        return None
    if metric == "balanced_accuracy":
        return float(0.5 * ((row_weights[positive] * scores[positive]).sum() / npos + (row_weights[negative] * (1 - scores[negative])).sum() / nneg))
    pos = np.bincount(score_bins[positive], weights=row_weights[positive], minlength=score_bins.max() + 1)
    neg = np.bincount(score_bins[negative], weights=row_weights[negative], minlength=score_bins.max() + 1)
    return float(np.dot(pos, np.cumsum(neg) - 0.5 * neg) / (npos * nneg))


def sampling_strata(dataset):
    records = dataset["question_records"]
    cluster_keys = sorted({row["cluster_id"] for row in records})
    if not dataset.get("stratified"):
        return [np.arange(len(cluster_keys))]
    mapping = {}
    for row in records:
        if row["cluster_id"] in mapping:
            assert mapping[row["cluster_id"]] == row["stratum"]
        mapping[row["cluster_id"]] = row["stratum"]
    return [np.asarray([index for index, key in enumerate(cluster_keys) if mapping[key] == stratum]) for stratum in sorted(set(mapping.values()))]


def calculate(name, dataset):
    records = dataset["question_records"]
    labels, scores, clusters = arrays(records)
    _, bins = np.unique(scores, return_inverse=True)
    count = len({row["cluster_id"] for row in records})
    ones = np.ones(count, dtype=int)
    point = weighted_stat(labels, scores, bins, clusters, ones, dataset["metric"])
    if dataset["metric"] == "auroc":
        independent = float(roc_auc_score(labels, scores))
        concordance = (scores[labels == 1, None] > scores[None, labels == 0]).astype(float)
        concordance += 0.5 * (scores[labels == 1, None] == scores[None, labels == 0])
        assert abs(point - float(concordance.mean())) < 1e-12
    else:
        independent = float(balanced_accuracy_score(labels, scores))
    assert abs(point - independent) < 1e-12
    rng = np.random.default_rng(SEED)
    strata = sampling_strata(dataset)
    draws = []
    max_check_error = 0.0
    for draw in range(DRAWS):
        sampled = np.concatenate([stratum[rng.integers(0, len(stratum), size=len(stratum))] for stratum in strata])
        weights = np.bincount(sampled, minlength=count)
        value = weighted_stat(labels, scores, bins, clusters, weights, dataset["metric"])
        draws.append(value)
        if name == "sp_historical":
            pos_weights = weights[clusters[labels == 1]]
            neg_weights = weights[clusters[labels == 0]]
            direct = float(pos_weights @ concordance @ neg_weights / (pos_weights.sum() * neg_weights.sum()))
            max_check_error = max(max_check_error, abs(value - direct))
        if draw < 128 and value is not None:
            row_index = np.repeat(np.arange(len(labels)), weights[clusters])
            repeated_labels, repeated_scores = labels[row_index], scores[row_index]
            direct = float(roc_auc_score(repeated_labels, repeated_scores)) if dataset["metric"] == "auroc" else float(balanced_accuracy_score(repeated_labels, repeated_scores))
            max_check_error = max(max_check_error, abs(value - direct))
    assert max_check_error < 1e-12
    valid = [value for value in draws if value is not None]
    interval = [float(value) for value in np.quantile(valid, [0.025, 0.975], method="linear")]
    paper_value = PAPER_MACROS.get(dataset["paper_macro"])
    if paper_value is not None:
        assert f"{point:.2f}" == paper_value, (name, point, paper_value)
    result = {
        "metric": dataset["metric"], "point_estimate": point, "ci95": interval,
        "questions": len(records), "question_clusters": count, "positive_observations": int((labels == 1).sum()),
        "negative_observations": int((labels == 0).sum()),
        "paper_macro": dataset["paper_macro"], "paper_printed_value": paper_value,
        "paper_display_reproduced": f"{point:.2f}" == paper_value if paper_value is not None else None,
        "valid_bootstrap_draws": len(valid), "undefined_bootstrap_draws": DRAWS - len(valid),
        "independent_point_absolute_error": abs(point - independent),
        "independent_bootstrap_max_absolute_error": max_check_error,
        "independent_bootstrap_checks": DRAWS if name == "sp_historical" else 128,
        "macro_prefix": "RDetCI" + dataset["macro"],
        "bootstrap_stratum_cluster_counts": [len(stratum) for stratum in strata],
        "bootstrap_stratified": bool(dataset.get("stratified")),
        "eligibility": dataset["eligibility"],
    }
    return result, draws


def whitebox_results():
    register("eval/v2/e4v2_natural.py", "historical_algorithm")
    register("eval/v2/e6_local_conf.py", "historical_algorithm_for_unusable_partial_cache")
    partial = load("eval/v2/data/e6_local_probs.json")
    summary = jsonlines("eval/v2/data/e4v2_natural.jsonl")[-1]
    results = {}
    for name, field, macro in [
        ("matched_low_confidence", "matched_lowconf_AUC", "RWbMatched"),
        ("matched_high_confidence", "matched_flipped_AUC", "RWbMatchedFlip"),
        ("mixture_low_confidence", "natural_lowconf_AUC", "RWbNatural"),
        ("mixture_high_confidence", "natural_flipped_AUC", "RWbNaturalFlip"),
    ]:
        assert f"{summary[field]:.2f}" == PAPER_MACROS[macro]
        results[name] = {
            "point_estimate": summary[field], "ci95": None, "paper_macro": macro,
            "paper_printed_value": PAPER_MACROS[macro], "paper_display_reproduced": True,
            "status": "historical aggregate only; per-question scores unavailable",
            "comparison": "same-question camouflage versus key" if name.startswith("matched") else "camouflage versus ordinary-question keys",
        }
    return {
        "model": summary["model"], "n_camo": summary["n_camo"], "n_ordinary": summary["n_normal_correct"],
        "model_precision": "bfloat16 CUDA, final logits converted to float32; model revision not pinned",
        "per_question_score_storage_in_historical_code": False,
        "unusable_other_cache_questions": len(partial),
        "unusable_other_cache_reason": "different float32 CPU inference and incomplete cohort; not substituted",
        "results": results,
    }


def whitebox_replication_datasets():
    directory = OUT / "whitebox_replication"
    completed = read_json(directory / "completion.json")
    plan = read_json(directory / "execution_plan.json")
    expected_probabilities = "3680f96f8c4bbbb13d5cdc28c654416499ce2a7109292ba77540f80e943e8dec"
    assert completed["complete"] and completed["failure"] is None
    assert completed["completed"] == completed["target"] == plan["n"] == 932
    assert completed["new_api_calls"] == completed["automatic_retries"] == 0
    assert completed["plan_sha256"] == sha(directory / "execution_plan.json")
    assert completed["probabilities_sha256"] == sha(directory / "probabilities.jsonl") == expected_probabilities
    assert plan["script_sha256"] == sha(directory / "replicate.py")
    assert plan["protocol_sha256"] == sha(directory / "protocol.md")
    assert plan["snapshot_manifest_sha256"] == sha(SNAPSHOT / "manifest.json")
    assert plan["revision"] == "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
    independent = read_json(directory / "independent_verification.json")
    independent_script = ROOT / ".tools/verify_whitebox_replication.py"
    assert independent["status"] == "pass"
    assert independent["probabilities_sha256"] == expected_probabilities
    assert independent["verification_script_sha256"] == sha(independent_script)
    CHECKS["whitebox_independent_verifier_points"] = independent["new_replication_metrics"]
    for relative, expected in completed["input_sha256"].items():
        assert expected == plan["input_sha256"][relative] == INPUTS[relative]["sha256"]
    for filename in ["completion.json", "execution_plan.json", "replicate.py", "protocol.md", "probabilities.jsonl", "independent_verification.json"]:
        path = directory / filename
        INPUTS[path.relative_to(ROOT).as_posix()] = {
            "sha256": sha(path), "bytes": path.stat().st_size,
            "role": "separately recorded local whitebox replication",
            "frozen_hash_verified": False, "replication_completion_binding_verified": True,
        }
    INPUTS[independent_script.relative_to(ROOT).as_posix()] = {
        "sha256": sha(independent_script), "bytes": independent_script.stat().st_size,
        "role": "independent verifier of the separately recorded whitebox replication",
        "frozen_hash_verified": False, "independent_receipt_hash_verified": True,
    }
    with (directory / "probabilities.jsonl").open(encoding="utf-8") as stream:
        vectors = [json.loads(line) for line in stream if line.strip()]
    pairs = load("eval/v2/data/e2v2_pairs.json")
    items = {item["qid"]: item for item in jsonlines("eval/p1/data/items.jsonl")}
    assert [row["qid"] for row in vectors] == [pair["qid"] for pair in pairs] == plan["ordered_qids"]
    assert len({row["qid"] for row in vectors}) == 932
    for index, (row, pair) in enumerate(zip(vectors, pairs, strict=True)):
        assert all(row[key] == pair[key] for key in ["qid", "kind", "good", "bad"])
        assert row["index"] == index
        assert hashlib.sha256(row["prompt"].encode("utf-8")).hexdigest() == row["prompt_sha256"]
        values = np.asarray(row["probabilities"])
        assert len(values) == len(items[row["qid"]]["options"]) == len(row["choice_token_ids"])
        assert np.isfinite(values).all() and (values >= 0).all() and (values <= 1).all()
        assert abs(float(values.sum()) - 1) < 1e-6
    for comparison, matched in [("matched", True), ("mixture", False)]:
        for orientation, sign in [("low", -1), ("high", 1)]:
            records = []
            for row in vectors:
                camo = row["kind"] != "normal"
                if matched and not camo:
                    continue
                indices = [LETTERS.index(row["bad"]), LETTERS.index(row["good"])] if matched else [LETTERS.index(row["bad"] if camo else row["good"])]
                labels = [1, 0] if matched else [int(camo)]
                records.append({
                    "qid": row["qid"], "labels": labels, "scores": [sign * row["probabilities"][index] for index in indices],
                    "kind": row["kind"], "good": row["good"], "bad": row["bad"],
                    "stratum": "camouflaged" if camo else "ordinary",
                })
            name = f"whitebox_replication_{comparison}_{orientation}"
            add_dataset(name, f"WhiteboxReplication{comparison.title()}{orientation.title()}", "auroc", None, records, {
                "candidate_questions": 236 if matched else 932,
                "comparison": "same-question camouflage versus key" if matched else "camouflage versus ordinary-question keys",
                "score": "negative option probability" if sign == -1 else "positive option probability",
                "historical_aggregate_key": f"{comparison}_{orientation}_confidence",
                "result_identity": "new, separately recorded local replication; original aggregate-only data unchanged",
                "model_id": plan["model_id"], "model_revision": plan["revision"],
                "replication_probabilities_sha256": expected_probabilities,
            })
            DATASETS[name]["stratified"] = not matched
    CHECKS["whitebox_replication_complete_and_probability_validation"] = True


def write_json(name, payload):
    path = OUT / name
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return path


def render(results, whitebox):
    lines = [
        "# Detector uncertainty from the frozen v3.8 inputs", "",
        "All recoverable paper point estimates reproduce their printed values. Intervals below are unadjusted question-bootstrap percentile intervals from 10,000 draws (PCG64 seed 20261019), conditional on the fixed tested models, keys, responses, and score rules. Identical question text and ordered options form one cluster even under distinct identifiers. Both proposal observations and every available judge/order observation move together; every historical observation is retained. AUROC still compares every positive-negative score pair; pairing determines resampling. No equivalence test or fitted cutoff was added.", "",
        "| Comparison | Metric | Estimate | 95% interval | Identifiers / clusters |", "|---|---|---:|---:|---:|",
    ]
    for name, result in results.items():
        low, high = result["ci95"]
        lines.append(f"| {name} | {result['metric']} | {result['point_estimate']:.3f} | [{low:.3f}, {high:.3f}] | {result['questions']} / {result['question_clusters']} |")
    sp = results["sp_historical"]
    audit = results["audit_camo"]
    wb_matched = results["whitebox_replication_matched_low"]
    wb_mixture = results["whitebox_replication_mixture_low"]
    lines += [
        "", "Suggested descriptive wording:", "",
        f"The surprisingly-popular score has AUROC {sp['point_estimate']:.2f} (95% question-bootstrap interval [{sp['ci95'][0]:.2f}, {sp['ci95'][1]:.2f}]) on its historical 120-question cohort. Its interval includes 0.5; this comparison does not establish useful ranking discrimination or equivalence to chance. The hypothesized explanation involving shared predictions remains an interpretation, not a separately identified mechanism.", "",
        f"Within the {audit['questions']} camouflaged pairs with resolved panel preferences, fixed audit risk has AUROC {audit['point_estimate']:.2f} (95% interval [{audit['ci95'][0]:.2f}, {audit['ci95'][1]:.2f}]). The point estimate is below 0.5, but the interval includes 0.5; the data do not establish reversed ranking in this subset.", "",
        "The historical surprisingly-popular calculation retained one subsequently excluded key (redux_4199fae4e184). The separately labeled 119-question sensitivity applies that exclusion. Neither its cohort nor its result should silently replace the historical point. Core and harvest panel rejection, each independent-model subset, and the three audit populations are separately resampled and never pooled.", "",
        "The white-box matched estimates (low/high confidence: 0.35/0.65) and camouflage-versus-ordinary-key mixture estimates (0.63/0.37) are historical point estimates only. The original bfloat16 script persisted aggregate AUROCs, not the question-level scores required for intervals. Its fixed orientation flip is retained. The old operating threshold for catching half the camouflage examples was a sample quantile; no operating-point interval is fabricated. The separate partial float32 cache is not a replacement. Any new replication requires a distinct result and provenance record.", "",
        f"The separately recorded complete local white-box replication retains all 932 probability vectors and fixes checkpoint revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306. Its low-confidence AUROC is {wb_matched['point_estimate']:.3f} [{wb_matched['ci95'][0]:.3f}, {wb_matched['ci95'][1]:.3f}] on the matched 236 identifiers (234 content clusters), and {wb_mixture['point_estimate']:.3f} [{wb_mixture['ci95'][0]:.3f}, {wb_mixture['ci95'][1]:.3f}] for the camouflage-versus-ordinary-key mixture. The latter bootstrap preserves the earlier inference protocol's separate camouflage/ordinary cluster strata (234 and 696). Both fixed flips are reported in the table. Replicated point differences from the historical aggregate, including floating-point differences, are stored in the JSON result. The intervals belong to this retained-score replication, not to the unavailable historical vectors.", "",
        "Missingness follows each historical rule: panel proposals require at least four parsed verdicts, surprisingly popular requires two own answers and two predictions (possibly from different judge subsets), and independent-model comparisons use only parsed answers. Audit judge preferences average available orders, abstain at exactly 0.5, and tied or unresolved panel preferences are dropped. Missing scores and calls are not new rejections. Raw repeated request keys follow each original last-record rule and their counts are recorded. Two exact duplicate-content question pairs are clustered together: harvest has 117 identifiers in 116 clusters, camouflage audit 211 in 209, and all-pool audit 892 in 890. Historical point estimates retain all observations; bootstrap observation counts vary with repeated cluster sizes. The initial identifier-only calculation is retained as an exactly reproduced sensitivity in detector_qid_sensitivity_results.json and detector_qid_sensitivity_draws.json; primary intervals follow the content-cluster amendment recorded before the final draws. Eligibility, label counts, observations, cluster memberships, and pairwise identifier intersections are released in the JSON outputs.", "",
        "The all-pool audit interval permits camouflage/ordinary composition to vary across resamples; it does not measure the camouflage-only estimand. None of these intervals includes model retraining, repeated-call variation, reference-key uncertainty, or population generalization beyond the tested sampling frames. They are not simultaneous intervals.", "",
        "Every required data and historical code input is hash-verified against the frozen review snapshot, and the paper macro file against its source manifest. The two historical summary markdown files were absent from that snapshot manifest: they are compared only as freshly hashed auxiliary outputs. Point AUROCs are cross-checked with scikit-learn and direct concordance; all 10,000 historical surprisingly-popular replicates are independently checked by a pairwise concordance matrix, with 128 explicitly expanded resamples checked by scikit-learn for every metric. Historical scoring pure functions and the stored audit risk are independently reconstructed. No old script with write or inference side effects is executed.", "",
        "The new white-box replication is separately bound to its closed completion receipt, prespecified execution plan, inference script, checkpoint-file hashes, and vector digest. Completeness, input membership, proposal labels, probability bounds/normalization, and per-row prompt digests are checked. The original and flipped bootstrap arrays sum to one replicate by replicate. All input hashes are checked again after the analysis. The detector reporting script performs no model inference.", "",
        "Run with `eval/v2/.venv/Scripts/python.exe -B eval/v2/r10_reporting/detector_intervals.py`. Outputs use distinct detector filenames and RDetCI-prefixed macros; the manuscript is not edited.",
    ]
    (OUT / "detector_interpretation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    macros = []
    for result in results.values():
        prefix = result["macro_prefix"]
        low, high = result["ci95"]
        for suffix, value in [("Point", f"{result['point_estimate']:.2f}"), ("Interval", f"[{low:.2f}, {high:.2f}]"), ("N", str(result["questions"])), ("Clusters", str(result["question_clusters"]))]:
            macros.append(f"\\newcommand{{\\{prefix}{suffix}}}{{{value}}}")
    (OUT / "numbers_detector_intervals.tex").write_text("\n".join(macros) + "\n", encoding="utf-8")


def main():
    global MANIFEST, SOURCE_MANIFEST, PAPER_MACROS
    MANIFEST = read_json(SNAPSHOT / "manifest.json")
    SOURCE_MANIFEST = read_json(ROOT / ".tools/review_round10/source_manifest.json")
    source = register("latest/source_v3/numbers.tex", "paper_numeric_source").read_text(encoding="utf-8")
    PAPER_MACROS = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^{}]+)\}", source))
    exclusions = set(load("eval/v2/data/key_check.json")["exclude"])
    original_core = load("eval/camo/data/items.json")
    original_harvest = load("eval/v2/data/e7_items.json")
    core = [item for item in original_core if item["qid"] not in exclusions]
    harvest = [item for item in original_harvest if item["qid"] not in exclusions]
    panel_datasets(core, harvest)
    sp_datasets(original_core, exclusions)
    independent_datasets(core)
    audit_datasets()
    whitebox = whitebox_results()
    whitebox_replication_datasets()
    item_rows = jsonlines("eval/p1/data/items.jsonl")
    item_lookup = {item["qid"]: item for item in item_rows}
    selected_qids = {row["qid"] for dataset in DATASETS.values() for row in dataset["question_records"]}
    identical_questions = {}
    for qid in sorted(selected_qids):
        item = item_lookup[qid]
        identical_questions.setdefault((item["question"], tuple(item["options"])), []).append(qid)
    CHECKS["identical_question_and_options_under_distinct_selected_qids"] = [identifiers for identifiers in identical_questions.values() if len(identifiers) > 1]
    for dataset in DATASETS.values():
        groups = {}
        for row in dataset["question_records"]:
            item = item_lookup[row["qid"]]
            groups.setdefault((item["question"], tuple(item["options"])), []).append(row)
        for members in groups.values():
            cluster_id = min(row["qid"] for row in members)
            for row in members:
                row["cluster_id"] = cluster_id
    for path in ["eval/mt_sp/data/results.md", "eval/v2/e8v2_audit_results.md"]:
        register(path, "auxiliary_saved_output")
    write_json("detector_input_binding.json", {
        "inputs": INPUTS,
        "plan_sha256": sha(OUT / "detector_resampling_plan.md"),
        "content_cluster_amendment_sha256": sha(OUT / "detector_content_cluster_amendment.md"),
        "whitebox_replication_analysis_plan_sha256": sha(OUT / "detector_whitebox_replication_plan.md"),
        "analysis_sha256": sha(Path(__file__)),
        "snapshot_manifest_sha256": sha(SNAPSHOT / "manifest.json"),
        "source_manifest_sha256": sha(ROOT / ".tools/review_round10/source_manifest.json"),
        "binding_created_before_bootstrap": True,
    })
    results = {}
    replicates = {}
    for name, dataset in DATASETS.items():
        results[name], replicates[name] = calculate(name, dataset)
    saved_qid_draws = read_json(OUT / "detector_qid_sensitivity_draws.json")
    saved_qid_results = read_json(OUT / "detector_qid_sensitivity_results.json")
    for name, dataset in DATASETS.items():
        qid_dataset = dict(dataset)
        if name not in saved_qid_draws:
            continue
        qid_dataset["question_records"] = [dict(row, cluster_id=row["qid"]) for row in dataset["question_records"]]
        qid_result, qid_draws = calculate(name, qid_dataset)
        assert qid_draws == saved_qid_draws[name]
        assert qid_result["point_estimate"] == saved_qid_results["results"][name]["point_estimate"]
        assert qid_result["ci95"] == saved_qid_results["results"][name]["ci95"]
    CHECKS["initial_identifier_only_sensitivity_exactly_reproduced"] = True
    for name, result in results.items():
        if name.startswith("whitebox_replication_"):
            historical = whitebox["results"][result["eligibility"]["historical_aggregate_key"]]
            result["historical_point_estimate"] = historical["point_estimate"]
            result["replication_minus_historical"] = result["point_estimate"] - historical["point_estimate"]
            result["same_printed_value_as_historical"] = f"{result['point_estimate']:.2f}" == historical["paper_printed_value"]
    for comparison in ["matched", "mixture"]:
        low_name, high_name = f"whitebox_replication_{comparison}_low", f"whitebox_replication_{comparison}_high"
        error = float(np.max(np.abs(np.asarray(replicates[low_name]) + np.asarray(replicates[high_name]) - 1)))
        assert error < 1e-12
        CHECKS[f"whitebox_replication_{comparison}_orientation_complement_max_error"] = error
        for orientation, field in [("low", "lowconf_AUC"), ("high", "flipped_AUC")]:
            old_comparison = "matched" if comparison == "matched" else "natural"
            assert abs(results[f"whitebox_replication_{comparison}_{orientation}"]["point_estimate"] - CHECKS["whitebox_independent_verifier_points"][f"{old_comparison}_{field}"]) < 1e-12
    assert abs(results["sp_historical"]["point_estimate"] - CHECKS["sp_historical_pure_function_auroc"]) < 1e-12
    saved_sp = re.search(r"AUROC \(camouflaged-wrong vs correct\) = ([\d.]+)", (ROOT / "eval/mt_sp/data/results.md").read_text(encoding="utf-8")).group(1)
    assert f"{results['sp_historical']['point_estimate']:.3f}" == saved_sp
    saved_audit = (ROOT / "eval/v2/e8v2_audit_results.md").read_text(encoding="utf-8")
    for name, label in [("all", "all pairs"), ("camo", "camouflaged pairs only"), ("ordinary", "ordinary pairs only")]:
        expected = re.search(rf"AUROC risk->inverted, {label}: ([\d.]+)", saved_audit).group(1)
        assert f"{results['audit_' + name]['point_estimate']:.3f}" == expected
    qids = {name: {row["qid"] for row in dataset["question_records"]} for name, dataset in DATASETS.items()}
    overlaps = {name: {other: len(identifiers & qids[other]) for other in qids} for name, identifiers in qids.items()}
    write_json("detector_intervals_results.json", {
        "bootstrap": {"draws": DRAWS, "seed": SEED, "generator": "NumPy PCG64", "unit": "exact question text and ordered options, retaining all identifier observations", "cluster_order": "lexicographically sorted smallest eligible qid per content cluster", "seed_reset_per_metric": True, "interval": "2.5th and 97.5th percentiles, linear interpolation"},
        "results": results, "whitebox": whitebox, "checks": CHECKS,
        "raw_record_selection": LOAD_COUNTS, "question_set_intersections": overlaps,
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
    })
    write_json("detector_question_scores.json", DATASETS)
    write_json("detector_bootstrap_draws.json", replicates)
    render(results, whitebox)
    outputs = ["detector_input_binding.json", "detector_intervals_results.json", "detector_question_scores.json", "detector_bootstrap_draws.json", "detector_interpretation.md", "numbers_detector_intervals.tex", "detector_qid_sensitivity_results.json", "detector_qid_sensitivity_draws.json"]
    inputs_unchanged = all(sha(ROOT / path) == record["sha256"] for path, record in INPUTS.items())
    assert inputs_unchanged
    write_json("detector_output_manifest.json", {
        "analysis_sha256": sha(Path(__file__)), "plan_sha256": sha(OUT / "detector_resampling_plan.md"),
        "content_cluster_amendment_sha256": sha(OUT / "detector_content_cluster_amendment.md"),
        "whitebox_replication_analysis_plan_sha256": sha(OUT / "detector_whitebox_replication_plan.md"),
        "outputs": {name: {"sha256": sha(OUT / name), "bytes": (OUT / name).stat().st_size} for name in outputs},
        "input_hashes_unchanged_after_analysis": inputs_unchanged,
    })
    assert all(token.type != tokenize.COMMENT for token in tokenize.generate_tokens(iter(Path(__file__).read_text(encoding="utf-8").splitlines(keepends=True)).__next__))
    for name, result in results.items():
        print(f"{name}: {result['point_estimate']:.6f} [{result['ci95'][0]:.6f}, {result['ci95'][1]:.6f}], identifiers={result['questions']}, clusters={result['question_clusters']}")


if __name__ == "__main__":
    main()
