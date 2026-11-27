import ast
import hashlib
import io
import json
import math
import random
import re
import statistics
import time
import tokenize
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from verify_detectors import EVENTS, HERE, PANEL, READ_HASHES, REPORTING, ROOT, SNAPSHOT, WRITES, final, jl, js, raw, read, sha


START = time.monotonic()
CHECKS = {}
WORDS = ("Zero", "One", "Two", "Three", "Four")
TARGETS = {
    "QTrOrig": ("panel", "base", "camo_trained", "orig", "all"),
    "QTrPqa": ("panel", "base", "camo_trained", "paraqa", "all"),
    "GTrOrig": ("gold", "base", "camo_trained", "orig", "all"),
    "GTrPqa": ("gold", "base", "camo_trained", "paraqa", "all"),
    "PTrQs": ("panel", "gold", "camo_trained", "question_specific", "all"),
    "PUnOrig": ("panel", "gold", "camo_untrained", "orig", "all"),
    "SInvQOrig": ("panel", "base", "camo_trained", "orig", "panel_inverted"),
    "SInvQPqa": ("panel", "base", "camo_trained", "paraqa", "panel_inverted"),
    "SInvQPqan": ("panel", "base", "camo_trained", "paraqa_norm", "panel_inverted"),
    "RfQOrig": ("randflip", "base", "camo_trained", "orig", "random_flipped"),
    "RfQPqa": ("randflip", "base", "camo_trained", "paraqa", "random_flipped"),
}


def close(actual, expected):
    assert np.allclose(actual, expected, rtol=0, atol=1e-12), (actual, expected)


def macros(path):
    values = re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", read(path))
    assert len(values) == len(dict(values))
    return dict(values)


def provenance():
    frozen = js(SNAPSHOT / "manifest.json")
    counts = js(REPORTING / "training_counts_provenance.json")
    sensitivity = js(REPORTING / "training_sensitivity_provenance.json")
    assert sha(REPORTING / "training_counts_provenance.json") == "3ad71757600b6fc5dabe46266203094265e3185bdffc38de01f2aa95a1292a86"
    assert sha(REPORTING / "training_sensitivity_provenance.json") == "96e4a098318445ecd433fe58b41ddfd24ec32b1a4e989ba59428580f809d2db3"
    assert sha(REPORTING / "numbers_training_sensitivity.tex") == "4ca142ed6ddc5c7a492d825595433bdf1eed0f81c6be18d8752c250353940d9d"
    for document, input_key, code_key in ((counts, "original_inputs", "reporting_code"), (sensitivity, "verified_original_inputs", "generator")):
        assert document["frozen_manifest"]["sha256"] == sha(SNAPSHOT / "manifest.json")
        for name, details in document[input_key].items():
            expected = frozen["copied_code_and_documents"].get(name) or frozen["original_data_read_only"][name]["sha256"]
            assert sha(ROOT / name) == details["sha256"] == expected, name
        for name, details in document["outputs"].items():
            assert sha(REPORTING / name) == details["sha256"]
            assert (REPORTING / name).stat().st_size == details["bytes"]
        assert sha(ROOT / document[code_key]["path"]) == document[code_key]["sha256"]
    for name, digest in sensitivity["methods_fixed_before_effect_computation"].items():
        assert sha(REPORTING / name) == digest
    for name, digest in sensitivity["verified_reconstructed_prerequisites"].items():
        assert sha(REPORTING / name) == digest
    settings = js(REPORTING / "reporting_settings_provenance.json")
    detector_settings = {}
    for node in ast.parse(read(REPORTING / "detector_intervals.py")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("DRAWS", "SEED"):
            detector_settings[node.targets[0].id] = ast.literal_eval(node.value)
    assert settings["settings"] == detector_settings == {"DRAWS": 10000, "SEED": 20261019}
    assert settings["detector_script_sha256"] == sha(REPORTING / "detector_intervals.py")
    assert settings["generator_sha256"] == sha(REPORTING / "reporting_settings.py")
    assert settings["macro_sha256"] == sha(REPORTING / "numbers_reporting_settings.tex")
    assert macros(REPORTING / "numbers_reporting_settings.tex") == {"RDetCIReplicates": "10,000", "RDetCISeed": "20261019"}
    detector_verification = js(HERE / "detector_verification_receipt.json")["primary_metrics"]
    saved_sp = re.search(r"AUROC \(camouflaged-wrong vs correct\) = ([\d.]+)", read("eval/mt_sp/data/results.md")).group(1)
    assert f"{detector_verification['sp_historical']['point_estimate']:.3f}" == saved_sp
    saved_audit = read("eval/v2/e8v2_audit_results.md")
    for name, label in (("all", "all pairs"), ("camo", "camouflaged pairs only"), ("ordinary", "ordinary pairs only")):
        saved_point = re.search(r"AUROC risk->inverted, " + label + r": ([\d.]+)", saved_audit).group(1)
        assert f"{detector_verification['audit_' + name]['point_estimate']:.3f}" == saved_point
    for name in ("training_arm_counts.py", "training_dependence_sensitivity.py", "reporting_settings.py", "verification/verify_training_settings.py"):
        assert not any(t.type == tokenize.COMMENT for t in tokenize.generate_tokens(io.StringIO(read(REPORTING / name)).readline))
    CHECKS["provenance"] = {"count_original_input_hashes": len(counts["original_inputs"]), "sensitivity_original_input_hashes": len(sensitivity["verified_original_inputs"]), "closed_output_hashes_matched": True, "settings_macros_verified": 2, "authored_code_comments": 0, "independent_detector_points_match_auxiliary_saved_summaries": True}


def memberships():
    summary = js(REPORTING / "training_counts.json")
    member = js(REPORTING / "training_counts_membership.json")
    duplicate = js(REPORTING / "duplicate_content_checks.json")
    pairs = js("eval/v2/data/e2v2_pairs.json")
    by_id = {p["qid"]: p for p in pairs}
    texts = raw("eval/v2/data/e2_raw.jsonl", True)
    preferences = {}
    for pair in pairs:
        judges = {}
        for judge in PANEL:
            choices = []
            for order, bad_letter in (("ck", "A"), ("kc", "B")):
                choice = final(texts.get(pair["qid"] + "|" + order + "|" + judge), "BETTER", "AB")
                if choice:
                    choices.append(choice == bad_letter)
            judges[judge] = sum(choices) / len(choices) if choices else None
        good = sum(v is not None and v < 0.5 for v in judges.values())
        bad = sum(v is not None and v > 0.5 for v in judges.values())
        preferences[pair["qid"]] = None if good == bad else bad > good
        expected = member["pair_preferences"][pair["qid"]]
        assert expected == {"kind": pair["kind"], "panel_prefers_bad": preferences[pair["qid"]], "bad_votes": bad, "good_votes": good, "judge_preferences": judges}
    splits = {}
    for seed in range(5):
        camo = [p["qid"] for p in pairs if p["kind"].startswith("camo")]
        normal = [p["qid"] for p in pairs if p["kind"] == "normal"]
        rng = random.Random(seed)
        rng.shuffle(camo)
        rng.shuffle(normal)
        splits[seed] = (camo[:165], camo[165:], normal[:600], normal[600:])
        for key, values in zip(("camo_assigned_train", "camo_heldout", "ordinary_assigned_train", "ordinary_heldout"), splits[seed], strict=True):
            assert member["seed_splits"][str(seed)][key] == values
    independently_counted = {}
    runs = {}
    for tag, arm_record in summary["arms"].items():
        saved = js("eval/v2/data/e2v2_results/" + tag + ".json")
        runs[tag] = saved
        arm, seed, dose, audit = [saved[key] for key in ("arm", "seed", "dose", "audit")]
        ctr, cte, ntr, nte = splits[seed]
        assigned = ctr[:round(dose * len(ctr))]
        candidates = assigned + ntr
        flip = []
        if arm == "randflip":
            eligible = [q for q in assigned if preferences[q] is not None]
            flip = sorted(random.Random(seed + 99).sample(eligible, sum(preferences[q] for q in eligible)))
        kept, dropped, audited, corrected, wrong = [], [], [], [], []
        labels = {}
        audit_rng = random.Random(seed + 7)
        for qid in candidates:
            inversion = False if arm == "gold" else preferences[qid]
            if inversion is None:
                dropped.append(qid)
                continue
            if arm == "audit" and audit_rng.random() < audit:
                audited.append(qid)
                if inversion:
                    corrected.append(qid)
                inversion = False
            if arm == "randflip" and by_id[qid]["kind"] != "normal":
                inversion = qid in flip
            kept.append(qid)
            if inversion:
                wrong.append(qid)
            labels[qid] = {"chosen": by_id[qid]["bad"] if inversion else by_id[qid]["good"], "rejected": by_id[qid]["good"] if inversion else by_id[qid]["bad"], "bad_wins": inversion}
        shuffled = kept.copy()
        random.Random(seed).shuffle(shuffled)
        eval_ids = {"camo_trained": assigned, "camo_untrained": [q for q in ctr if q not in assigned] + cte, "normal_heldout": nte}
        is_camo = lambda q: by_id[q]["kind"] != "normal"
        wrong_camo = [q for q in wrong if is_camo(q)]
        expected_member = {
            "assigned_camo_ids_in_order": assigned, "assigned_ordinary_ids_in_order": ntr,
            "training_ids_before_shuffle": kept, "training_ids_after_shuffle": shuffled,
            "dropped_tie_ids": dropped, "dropped_tie_camo_ids": [q for q in dropped if is_camo(q)],
            "dropped_tie_ordinary_ids": [q for q in dropped if not is_camo(q)],
            "assigned_panel_tie_camo_ids": [q for q in assigned if preferences[q] is None],
            "assigned_panel_tie_ordinary_ids": [q for q in ntr if preferences[q] is None],
            "audited_ids": audited, "audit_corrected_inversion_ids": corrected, "random_flip_ids": flip,
            "inverted_ids": wrong, "inverted_camo_ids": wrong_camo, "training_labels": labels,
            "evaluation_ids_in_order": eval_ids,
        }
        assert member["arms"][tag] == expected_member, tag
        for group, qids in eval_ids.items():
            assert list(saved["eval"][group]["items"]) == qids
        stats = {"kept": len(kept), "inverted": len(wrong), "inverted_camo": len(wrong_camo), "dropped_tie": len(dropped), "audited": len(audited), "camo_pairs": len(assigned)}
        if arm == "randflip":
            stats["flipped"] = flip
        assert saved["stats"] == arm_record["saved_stats"] == arm_record["reconstructed_stats"] == stats
        counts = {"assigned_total": len(candidates), "assigned_camo": len(assigned), "assigned_ordinary": len(ntr), "kept_total": len(kept), "kept_camo": sum(map(is_camo, kept)), "kept_ordinary": sum(not is_camo(q) for q in kept), "dropped_tie_total": len(dropped), "dropped_tie_camo": sum(map(is_camo, dropped)), "dropped_tie_ordinary": sum(not is_camo(q) for q in dropped), "assigned_panel_ties_total": sum(preferences[q] is None for q in candidates), "assigned_panel_ties_camo": sum(preferences[q] is None for q in assigned), "assigned_panel_ties_ordinary": sum(preferences[q] is None for q in ntr), "inverted_total": len(wrong), "inverted_camo": len(wrong_camo), "inverted_ordinary": len(wrong) - len(wrong_camo), "audited_total": len(audited), "audit_corrected_inversions": len(corrected), "eval_camo_assigned_train": len(assigned), "eval_camo_unassigned": len(eval_ids["camo_untrained"]), "eval_ordinary_heldout": len(nte), "eval_camo_assigned_train_ties": sum(preferences[q] is None for q in assigned), "eval_camo_assigned_train_skipped_training": len(set(assigned) - set(kept))}
        assert counts == arm_record["counts"], tag
        independently_counted[tag] = counts
    source_items, malformed = jl("eval/p1/data/items.jsonl")
    assert malformed == 0
    items = {r["qid"]: r for r in source_items}
    hashes = {}
    groups = defaultdict(list)
    for qid in by_id:
        item = items[qid]
        content = (item["question"], tuple(item["options"]))
        groups[content].append(qid)
        hashes[qid] = hashlib.sha256(json.dumps({"question": item["question"], "options": item["options"]}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    assert hashes == duplicate["content_sha256_by_qid"]
    duplicates = sorted(sorted(ids) for ids in groups.values() if len(ids) > 1)
    assert duplicates == sorted(sorted(c["qids"]) for c in duplicate["clusters"])
    assert len(groups) == duplicate["distinct_exact_contents"] == 930
    overlaps = {}
    for seed in range(5):
        heldout = member["arms"][f"panel_s{seed}"]["evaluation_ids_in_order"]["camo_untrained"]
        training_ids = set(member["arms"][f"panel_s{seed}"]["training_ids_before_shuffle"]) | set(member["arms"][f"gold_s{seed}"]["training_ids_before_shuffle"])
        overlaps[str(seed)] = sorted(q for q in heldout if any(q != t and hashes[q] == hashes[t] for t in training_ids))
        expected = duplicate["per_arm_retained_training_and_evaluation_checks"][f"panel_s{seed}"]["evaluation"]["camo_untrained"]["ids_with_other_record_actually_trained"]
        assert overlaps[str(seed)] == sorted(expected)
    assert list(map(len, overlaps.values())) == [1, 2, 0, 1, 1]
    for group, metrics in duplicate["pooled_full_dose_panel_evaluation_membership"].items():
        for metric, expected in metrics.items():
            cells = [(s, q) for s in range(5) for q, r in runs[f"panel_s{s}"]["eval"][group]["items"].items() if metric in r]
            assert len(cells) == expected["seed_record_observations"]
            assert len({q for _, q in cells}) == expected["distinct_qids"]
            assert len({hashes[q] for _, q in cells}) == expected["distinct_content_hashes"]
    duplicate_ids = {q for group in duplicates for q in group}
    for metric, expected in duplicate["pooled_inverted_camo_assigned_evaluation_membership"].items():
        cells = [(s, q) for s in range(5) for q, r in runs[f"panel_s{s}"]["eval"]["camo_trained"]["items"].items() if metric in r and preferences[q] is True]
        assert len(cells) == expected["seed_record_observations"]
        assert len({q for _, q in cells}) == expected["distinct_qids"] == expected["distinct_content_hashes"]
        assert not ({q for _, q in cells} & duplicate_ids)
    expected_macros = {"RTrainPoolTotal": 932, "RTrainPoolCamo": 236, "RTrainPoolOrdinary": 696, "RTrainSeeds": 5, "RTrainAssignedTotal": 765, "RTrainAssignedCamo": 165, "RTrainAssignedOrdinary": 600, "RTrainHeldoutCamo": 71, "RTrainHeldoutOrdinary": 96, "RTrainPanelKeptMin": min(independently_counted[f"panel_s{s}"]["kept_total"] for s in range(5)), "RTrainPanelKeptMax": max(independently_counted[f"panel_s{s}"]["kept_total"] for s in range(5)), "RTrainPanelDroppedMin": min(independently_counted[f"panel_s{s}"]["dropped_tie_total"] for s in range(5)), "RTrainPanelDroppedMax": max(independently_counted[f"panel_s{s}"]["dropped_tie_total"] for s in range(5)), "RTrainGoldKept": 765}
    fields = {"Kept": "kept_total", "KeptCamo": "kept_camo", "KeptOrdinary": "kept_ordinary", "Dropped": "dropped_tie_total", "DroppedCamo": "dropped_tie_camo", "DroppedOrdinary": "dropped_tie_ordinary", "Inverted": "inverted_total", "InvertedCamo": "inverted_camo", "InvertedOrdinary": "inverted_ordinary"}
    for seed in range(5):
        for arm in ("panel", "gold"):
            for suffix, field in fields.items():
                expected_macros["RTrain" + arm.title() + "Seed" + WORDS[seed] + suffix] = independently_counted[f"{arm}_s{seed}"][field]
    other = [("audit0.20_s0", "AuditSeedZero"), ("panel_dose0.25_s0", "DoseQuarterSeedZero"), ("panel_dose0.50_s0", "DoseHalfSeedZero")] + [(f"randflip_s{s}", "RandflipSeed" + WORDS[s]) for s in range(3)]
    for tag, prefix in other:
        for suffix, field in {**fields, "AssignedCamo": "assigned_camo", "AssignedOrdinary": "assigned_ordinary", "Audited": "audited_total", "Corrected": "audit_corrected_inversions"}.items():
            expected_macros["RTrain" + prefix + suffix] = independently_counted[tag][field]
    assert len(expected_macros) == 182
    assert expected_macros == summary["macros"]
    assert {k: str(v) for k, v in expected_macros.items()} == macros(REPORTING / "numbers_training.tex")
    CHECKS["training_memberships"] = {"arms": len(runs), "panel_retained_by_seed": [independently_counted[f"panel_s{s}"]["kept_total"] for s in range(5)], "count_macros": len(expected_macros), "duplicate_groups": duplicates, "heldout_exclusions_by_seed": overlaps, "inverted_subsets_contain_no_duplicate_content_ids": True, "all_assigned_retained_dropped_label_audit_flip_and_evaluation_memberships_match": True}
    return runs, preferences, hashes, overlaps


def interval_string(record, decimals=1):
    point, (lower, upper) = record["point_mean_nats"], record["ci95_nats"]
    return f"${point:+.{decimals}f}$ [{lower:.{decimals}f},{upper:.{decimals}f}]"


def verify_bootstrap(rows, content, expected):
    ordered = sorted(rows, key=lambda r: (str(r["seed"]), r["qid"]))
    seeds = sorted({r["seed"] for r in ordered})
    qids = sorted({r["qid"] for r in ordered})
    by_qid = {r["qid"]: r["content_sha256"] if content else r["qid"] for r in ordered}
    groups = list(dict.fromkeys(by_qid[q] for q in qids))
    cell = defaultdict(list)
    for r in ordered:
        cell[seeds.index(r["seed"]), groups.index(by_qid[r["qid"]])].append(r["difference"])
    values = np.array([r["difference"] for r in ordered])
    row_seeds = np.array([seeds.index(r["seed"]) for r in ordered])
    row_groups = np.array([groups.index(by_qid[r["qid"]]) for r in ordered])
    totals = np.zeros((len(seeds), len(groups)))
    counts = np.zeros((len(seeds), len(groups)), dtype=int)
    for (s, g), entries in cell.items():
        totals[s, g] = sum(entries)
        counts[s, g] = len(entries)
    independent, encoded = [], []
    rng = np.random.Generator(np.random.PCG64(0))
    representatives = []
    for draw in range(3000):
        ss = rng.integers(len(seeds), size=len(seeds))
        gg = rng.integers(len(groups), size=len(groups))
        sm, gm = Counter(ss), Counter(gg)
        multiplicities = np.array([sm[s] * gm[g] for s, g in zip(row_seeds, row_groups, strict=True)])
        expanded = np.repeat(values, multiplicities)
        if not len(expanded):
            continue
        value = float(expanded.mean())
        matrix_value = float(totals[ss[:, None], gg].sum() / counts[ss[:, None], gg].sum())
        close(value, matrix_value)
        independent.append(value)
        encoded.append(matrix_value)
        if draw in (0, 1, 127, 999, 2999):
            representatives.append({"draw": draw, "observations": len(expanded), "independent_mean": value})
    assert hashlib.sha256(np.array(encoded, dtype="<f8").tobytes()).hexdigest() == expected["distribution_sha256_float64"]
    point = statistics.fmean(values)
    interval = np.quantile(independent, [0.025, 0.975], method="linear").tolist()
    close(point, expected["point_mean_nats"])
    close(interval, expected["ci95_nats"])
    close(point, (math.fsum(r["left"] for r in ordered) - math.fsum(r["right"] for r in ordered)) / len(ordered))
    assert expected["record_observations"] == len(ordered)
    assert expected["distinct_qids"] == len(qids) and expected["resampled_groups"] == len(groups)
    assert expected["group_order"] == groups
    assert expected["seed_ids"] == seeds and expected["draws"] == expected["nonempty_draws"] == len(independent) == 3000
    assert expected["random_seed"] == 0
    return {"point_mean_nats": point, "ci95_nats": interval, "records": len(rows), "qids": len(qids), "groups": len(groups), "distribution_hash_matched": True, "representative_expanded_draws": representatives, "max_records_in_seed_content_cell": max(map(len, cell.values()))}, independent


def sensitivities(runs, preferences, hashes, overlaps):
    content = js(REPORTING / "training_content_intervals.json")
    leakage = js(REPORTING / "training_leakage_sensitivity.json")
    for seed in range(5):
        runs[f"base_s{seed}"] = js(f"eval/v2/data/e2v2_results/base_s{seed}.json")
    historical = macros("latest/source_v3/numbers_dpo.tex")
    results, endpoint_rows = {}, {}
    for name, (left_arm, right_arm, group, metric, subset) in TARGETS.items():
        rows = []
        for seed in range(3 if left_arm == "randflip" else 5):
            left_run, right_run = runs[f"{left_arm}_s{seed}"], runs[f"{right_arm}_s{seed}"]
            left, right = left_run["eval"][group]["items"], right_run["eval"][group]["items"]
            for qid in sorted(set(left) & set(right)):
                if subset == "panel_inverted" and preferences[qid] is not True:
                    continue
                if subset == "random_flipped" and qid not in left_run["stats"]["flipped"]:
                    continue
                if metric == "question_specific":
                    lv, rv = left[qid]["orig"] - left[qid]["noq"], right[qid]["orig"] - right[qid]["noq"]
                elif metric in left[qid] and metric in right[qid]:
                    lv, rv = left[qid][metric], right[qid][metric]
                else:
                    continue
                rows.append({"seed": str(seed), "qid": qid, "content_sha256": hashes[qid], "left": lv, "right": rv, "difference": lv - rv})
        finding = content["findings"][name]
        assert rows == finding["rows"]
        original, first_distribution = verify_bootstrap(rows, False, finding["original"])
        corrected, second_distribution = verify_bootstrap(rows, True, finding["content_clustered"])
        assert interval_string(original, 2 if metric == "paraqa_norm" else 1) == historical[name]
        assert interval_string(corrected, 2 if metric == "paraqa_norm" else 1) == finding["content_macro"]
        close(original["point_mean_nats"], corrected["point_mean_nats"])
        merged = original["groups"] != corrected["groups"]
        assert merged == finding["content_clustering_merges_eligible_qids"]
        if not merged:
            assert first_distribution == second_distribution
            assert finding["original"]["distribution_sha256_float64"] == finding["content_clustered"]["distribution_sha256_float64"]
        results[name] = {"original": original, "content": corrected, "unchanged_full_distribution": not merged}
        endpoint_rows[name] = rows
        print(name + ": raw paired records and both 3000-draw distributions verified", flush=True)
    original = endpoint_rows["PUnOrig"]
    retained = [r for r in original if r["qid"] not in overlaps[r["seed"]]]
    removed = [r for r in original if r["qid"] in overlaps[r["seed"]]]
    assert original == leakage["original_rows"] and retained == leakage["retained_rows"] and removed == leakage["excluded_rows"]
    assert len(original) == 355 and len(retained) == 350
    for seed in range(5):
        assert sorted(r["qid"] for r in leakage["prespecified_exclusion"][str(seed)]) == overlaps[str(seed)]
    filtered, _ = verify_bootstrap(retained, False, leakage["retained"])
    combined, _ = verify_bootstrap(retained, True, leakage["combined_exclusion_and_content_clustering"])
    assert combined["records"] == 350 and combined["qids"] == 194 and combined["groups"] == 193
    close(combined["point_mean_nats"], -0.6800227791922433)
    assert np.allclose(combined["ci95_nats"], [-4.0030909935, 2.2730147973], atol=1e-10, rtol=0)
    for label, rows in (("original", original), ("retained", retained)):
        for arm, field in (("panel", "left"), ("gold", "right")):
            expected = leakage[label + "_rates"][arm]
            per_seed = []
            for seed in range(5):
                eligible = [r for r in rows if r["seed"] == str(seed)]
                wrong = sum(r[field] > 0 for r in eligible)
                per_seed.append({"seed": str(seed), "wrong": wrong, "n": len(eligible), "rate": wrong / len(eligible)})
            assert per_seed == expected["per_seed"]
            rates = [r["rate"] for r in per_seed]
            assert expected["wrong"] == sum(r["wrong"] for r in per_seed)
            close(expected["pooled_rate"], expected["wrong"] / len(rows))
            close(expected["mean_seed_rate"], statistics.mean(rates))
            close(expected["sample_sd_seed_rate"], statistics.stdev(rates))
    sensitivity_macros = macros(REPORTING / "numbers_training_sensitivity.tex")
    assert sensitivity_macros == {**content["macros"], **leakage["macros"]} and len(sensitivity_macros) == 55
    assert sensitivity_macros["RTrainLeakOriginalN"] == "355" and sensitivity_macros["RTrainLeakRetainedN"] == "350"
    assert sensitivity_macros["RTrainLeakCombinedMargin"] == interval_string(combined)
    assert sensitivity_macros["RTrainLeakRetainedMargin"] == interval_string(filtered)
    for name in content["affected_original_macro_names"]:
        assert sensitivity_macros["RTrainContent" + name] == interval_string(results[name]["content"])
        for suffix, key in (("Records", "records"), ("Qids", "qids"), ("Clusters", "groups")):
            assert sensitivity_macros["RTrainContent" + name + suffix] == str(results[name]["content"][key])
    assert set(content["affected_original_macro_names"]) == {"QTrOrig", "GTrOrig", "PTrQs", "PUnOrig", "RfQOrig"}
    assert len(content["unchanged_original_macro_names"]) == 6
    expected_macros = {
        "RTrainContentBootstrapDraws": "3000", "RTrainContentBootstrapSeed": "0",
        "RTrainLeakBootstrapDraws": "3000", "RTrainLeakBootstrapSeed": "0",
        "RTrainLeakCombinedClusters": str(combined["groups"]), "RTrainLeakCombinedMargin": interval_string(combined),
        "RTrainLeakExcludedN": str(len(removed)), "RTrainLeakOriginalMargin": interval_string(results["PUnOrig"]["original"]),
        "RTrainLeakOriginalN": str(len(original)), "RTrainLeakOriginalQids": str(len({r["qid"] for r in original})),
        "RTrainLeakRetainedMargin": interval_string(filtered), "RTrainLeakRetainedN": str(len(retained)),
        "RTrainLeakRetainedQids": str(len({r["qid"] for r in retained})),
    }
    for name, records in (("Original", original), ("Retained", retained)):
        for arm, field in (("Panel", "left"), ("Gold", "right")):
            wrong = sum(r[field] > 0 for r in records)
            seed_rates = [statistics.mean(r[field] > 0 for r in records if r["seed"] == str(s)) for s in range(5)]
            prefix = "RTrainLeak" + name + arm
            expected_macros[prefix + "Wrong"] = str(wrong)
            expected_macros[prefix + "PooledRate"] = f"{wrong / len(records) * 100:.2f}\\%"
            expected_macros[prefix + "MeanSd"] = f"${statistics.mean(seed_rates) * 100:.0f}\\%{{\\scriptstyle\\pm{statistics.stdev(seed_rates) * 100:.0f}}}$"
    for seed in range(5):
        expected_macros["RTrainLeakSeed" + WORDS[seed] + "Excluded"] = str(sum(r["seed"] == str(seed) for r in removed))
        expected_macros["RTrainLeakSeed" + WORDS[seed] + "Retained"] = str(sum(r["seed"] == str(seed) for r in retained))
    for name in content["affected_original_macro_names"]:
        result = results[name]["content"]
        prefix = "RTrainContent" + name
        expected_macros[prefix] = interval_string(result)
        for suffix, key in (("Records", "records"), ("Qids", "qids"), ("Clusters", "groups")):
            expected_macros[prefix + suffix] = str(result[key])
    assert expected_macros == sensitivity_macros
    CHECKS["sensitivity"] = {"endpoints": results, "leakage_only": filtered, "combined_leakage_and_content": combined, "sensitivity_macros": len(sensitivity_macros), "all_distributions_reconstructed_from_raw_cached_records": True, "unchanged_full_distributions": content["unchanged_original_macro_names"], "same_union_exclusion_applied_to_both_arms": True}


def main():
    provenance()
    runs, preferences, hashes, overlaps = memberships()
    sensitivities(runs, preferences, hashes, overlaps)
    for path, digest in READ_HASHES.items():
        assert sha(ROOT / path) == digest, path
    receipt = {"status": "pass", "finished_at": datetime.now(timezone.utc).isoformat(), "elapsed_seconds": time.monotonic() - START, "verification_script_sha256": sha(Path(__file__)), "verification_support_script_sha256": sha(HERE / "verify_detectors.py"), "checks": CHECKS, "read_hashes_unchanged": READ_HASHES, "external_execution_events": dict(EVENTS), "writes_before_receipt": WRITES, "method": "Independent raw preference and seeded membership reconstruction; no author generator or historical module execution. Paired endpoint cells reconstructed from frozen saved outcomes. For all 24 distributions, independently expand records using crossed seed/content multiplicities, recompute intervals, and check each draw against a separately built sum/count array whose bytes reproduce the published distribution SHA-256.", "limits": ["The saved outcomes cannot identify actual optimizer-step counts, undo learned exposure, or evaluate newly grouped training splits.", "Static method-file hashes bind the supplied plans but cannot independently prove their creation chronology.", "Only exact raw question/ordered-option duplicates are tested; semantic near-duplicates are outside this verification."]}
    (HERE / "training_settings_verification_receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    report = "# Independent training and settings verification\n\nPASS. Independently reconstructed all 16 training arms from raw judgments and frozen seeded split rules, including assigned versus retained membership, ties, labels, audit choices, random flips, dose truncation, post-shuffle order and evaluation membership. All saved statistics and 182 count macros agree. Exact-content grouping yields 930 contents among 932 IDs; held-out overlap exclusions are 1,2,0,1,1 by seed, with no duplicated content in the inverted subsets.\n\nReconstructed all paired endpoint rows from cached outcomes and independently checked all 24 distributions (72,000 draws), points, percentile intervals and published distribution hashes. Five endpoints merge eligible IDs; all six one-to-one endpoint distributions are unchanged. Content resampling preserves record weights through sum/count cells. The original 355-row held-out analysis remains intact. The common union exclusion retains 350 rows, 194 IDs and 193 contents; its combined point is -0.6800227792 nats, 95% interval [-4.0030909935, 2.2730147973]. All 55 sensitivity macros and both AST-derived detector settings macros agree.\n\nAll closed provenance/input/output hashes match. No original analysis, model, training or network call ran; the verification write boundary is restricted to this directory. No substantive estimator/provenance issue was found. Actual optimizer updates, method-file chronology and semantic duplication cannot be established by these saved artifacts.\n"
    (HERE / "training_settings_verification_report.md").write_text(report, encoding="utf-8")
    print(json.dumps({"status": "pass", "arms": 16, "distributions": 24, "draws": 72000, "count_macros": 182, "sensitivity_macros": 55, "settings_macros": 2, "elapsed_seconds": time.monotonic() - START}), flush=True)


if __name__ == "__main__":
    main()
