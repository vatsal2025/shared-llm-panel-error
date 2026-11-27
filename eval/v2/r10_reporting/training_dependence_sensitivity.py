import argparse
import ast
import io
import json
import math
import platform
import re
import statistics
import sys
import tokenize
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
import training_arm_counts as training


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
METHODS = ["training_leakage_method.md", "training_content_method.md"]


def close(a, b, message):
    training.require(np.allclose(a, b, rtol=0, atol=1e-12), message)


def reference_helper(source):
    tree = ast.parse(source)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "cluster_ci")
    namespace = {"np": np}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "frozen_fill_dpo_cluster_ci", "exec"), namespace)
    draws = next(ast.literal_eval(n.iter.args[0]) for n in ast.walk(node) if isinstance(n, ast.For) and isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name) and n.iter.func.id == "range")
    seed = next(ast.literal_eval(n.args[0]) for n in ast.walk(node) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "default_rng")
    return namespace["cluster_ci"], draws, seed


def endpoint_rows(specification, runs, preferences, hashes, common_seeds):
    a, b, group, metric, subset = specification
    seeds = sorted(set(runs[a]) & set(runs[b])) if a == "randflip" else common_seeds
    rows = []
    for seed in seeds:
        left = runs[a][seed]["eval"][group]["items"]
        right = runs[b][seed]["eval"][group]["items"]
        flipped = set(runs[a][seed]["stats"].get("flipped", []))
        for qid in sorted(left):
            if qid not in right:
                continue
            if subset == "panel_inverted" and preferences[qid]["panel_prefers_bad"] is not True:
                continue
            if subset == "random_flipped" and qid not in flipped:
                continue
            if metric == "question_specific":
                av = left[qid]["orig"] - left[qid]["noq"]
                bv = right[qid]["orig"] - right[qid]["noq"]
            else:
                if metric not in left[qid] or metric not in right[qid]:
                    continue
                av, bv = left[qid][metric], right[qid][metric]
            training.require(math.isfinite(av) and math.isfinite(bv), "Nonfinite saved endpoint")
            rows.append({"seed": seed, "qid": qid, "content_sha256": hashes[qid], "left": av, "right": bv, "difference": av - bv})
    return rows


def bootstrap(rows, content_groups, draws, random_seed):
    ordered = sorted(rows, key=lambda row: (str(row["seed"]), row["qid"]))
    seeds = sorted({row["seed"] for row in ordered}, key=str)
    qids = sorted({row["qid"] for row in ordered})
    content_by_qid = {row["qid"]: row["content_sha256"] for row in ordered}
    group_by_qid = {qid: content_by_qid[qid] if content_groups else qid for qid in qids}
    group_ids = list(dict.fromkeys(group_by_qid[qid] for qid in qids))
    seed_index = {seed: index for index, seed in enumerate(seeds)}
    group_index = {group: index for index, group in enumerate(group_ids)}
    row_seeds = np.array([seed_index[row["seed"]] for row in ordered], dtype=int)
    row_groups = np.array([group_index[group_by_qid[row["qid"]]] for row in ordered], dtype=int)
    values = np.array([row["difference"] for row in ordered], dtype=float)
    sums = np.zeros((len(seeds), len(group_ids)))
    counts = np.zeros_like(sums, dtype=int)
    np.add.at(sums, (row_seeds, row_groups), values)
    np.add.at(counts, (row_seeds, row_groups), 1)
    training.require(int(counts.sum()) == len(rows), "Bootstrap discarded records")
    close(float(sums.sum()), math.fsum(values), "Cluster sums changed total outcome")
    rng = np.random.default_rng(random_seed)
    distribution, differences = [], []
    for _ in range(draws):
        sampled_seeds = rng.integers(0, len(seeds), len(seeds))
        sampled_groups = rng.integers(0, len(group_ids), len(group_ids))
        selection = np.ix_(sampled_seeds, sampled_groups)
        denominator = int(counts[selection].sum())
        if denominator == 0:
            continue
        matrix_mean = float(sums[selection].sum() / denominator)
        seed_multiplicity = np.bincount(sampled_seeds, minlength=len(seeds))
        group_multiplicity = np.bincount(sampled_groups, minlength=len(group_ids))
        record_weights = seed_multiplicity[row_seeds] * group_multiplicity[row_groups]
        training.require(int(record_weights.sum()) == denominator, "Matrix/direct bootstrap denominators differ")
        direct_mean = float(np.dot(values, record_weights) / record_weights.sum())
        differences.append(abs(matrix_mean - direct_mean))
        distribution.append(matrix_mean)
    maximum_error = max(differences)
    training.require(maximum_error < 1e-12, "Matrix/direct record bootstrap discrepancy")
    point = float(np.mean(values))
    close(point, statistics.fmean(row["difference"] for row in rows), "Point estimate arithmetic mismatch")
    close(point, (math.fsum(row["left"] for row in rows) - math.fsum(row["right"] for row in rows)) / len(rows), "Pooled margin arithmetic mismatch")
    lower, upper = np.percentile(distribution, [2.5, 97.5])
    result = {"point_mean_nats": point, "ci95_nats": [float(lower), float(upper)], "record_observations": len(rows), "distinct_qids": len(qids), "resampled_groups": len(group_ids), "seed_count": len(seeds), "seed_ids": seeds, "draws": draws, "nonempty_draws": len(distribution), "random_seed": random_seed, "point_weighting": "pooled eligible seed-record observations", "group_order": group_ids, "group_unit": "exact question and ordered-options content" if content_groups else "question ID", "maximum_records_per_seed_group_cell": int(counts.max()), "distribution_sha256_float64": training.digest(np.array(distribution, dtype="<f8").tobytes()), "independent_checks": {"all_draws_matrix_vs_direct_record_multiplicity_match": True, "maximum_absolute_mean_difference": maximum_error, "all_original_records_preserved": True, "direct_pooled_arm_sum_difference_matches": True}}
    return result, np.array(distribution)


def format_interval(result, decimals=1):
    lower, upper = result["ci95_nats"]
    return f"${result['point_mean_nats']:+.{decimals}f}$ [{lower:.{decimals}f},{upper:.{decimals}f}]"


def rates(rows, runs, original):
    result = {}
    for label, field in [("panel", "left"), ("gold", "right")]:
        per_seed = []
        for seed in sorted({row["seed"] for row in rows}, key=str):
            eligible = [row for row in rows if row["seed"] == seed]
            wrong = sum(row[field] > 0 for row in eligible)
            rate = wrong / len(eligible)
            if original:
                summary = runs[label][seed]["eval"]["camo_untrained"]["summary"]["orig"]
                training.require(summary["n"] == len(eligible) and summary["prefers_wrong"] == rate, "Original per-arm saved rate mismatch")
            per_seed.append({"seed": seed, "wrong": wrong, "n": len(eligible), "rate": rate})
        wrong = sum(record["wrong"] for record in per_seed)
        values = [record["rate"] for record in per_seed]
        result[label] = {"wrong": wrong, "n": len(rows), "pooled_rate": wrong / len(rows), "mean_seed_rate": statistics.fmean(values), "sample_sd_seed_rate": statistics.stdev(values), "per_seed": per_seed}
    return result


def rate_macro(record):
    return f"${record['mean_seed_rate'] * 100:.0f}\\%{{\\scriptstyle\\pm{record['sample_sd_seed_rate'] * 100:.0f}}}$"


def run(root):
    directory = Path(__file__).parent
    method_hashes = {name: training.digest((directory / name).read_bytes()) for name in METHODS}
    reconstructed, summary = training.produce(root)
    for name, value in reconstructed.items():
        training.require((directory / name).read_bytes() == value.encode("utf-8"), f"Stale prerequisite artifact: {name}")
    membership = json.loads(reconstructed["training_counts_membership.json"])
    duplicate = json.loads(reconstructed["duplicate_content_checks.json"])
    frozen_bytes = (root / training.MANIFEST).read_bytes()
    frozen = json.loads(frozen_bytes)
    inputs = {}
    source = training.checked_input(root, frozen, "eval/v2/fill_dpo.py", inputs, "original contrast/bootstrap definitions; only cluster_ci AST-extracted")
    reference, draws, bootstrap_seed = reference_helper(source)
    item_text = training.checked_input(root, frozen, "eval/p1/data/items.jsonl", inputs, "exact-content independent exclusion reconstruction")
    items = {row["qid"]: row for row in (json.loads(line) for line in io.StringIO(item_text, newline=None) if line.strip())}
    hashes = {qid: training.digest(json.dumps({"question": items[qid]["question"], "options": items[qid]["options"]}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")) for qid in membership["pair_preferences"]}
    training.require(hashes == duplicate["content_sha256_by_qid"], "Independent exact-content hashes mismatch")
    excluded = {}
    for seed in range(5):
        actual = {arm: set(membership["arms"][f"{arm}_s{seed}"]["training_ids_before_shuffle"]) for arm in ["panel", "gold"]}
        heldout = membership["arms"][f"panel_s{seed}"]["evaluation_ids_in_order"]["camo_untrained"]
        excluded[str(seed)] = []
        for qid in heldout:
            twins = {arm: sorted(q for q in actual[arm] if q != qid and hashes[q] == hashes[qid]) for arm in actual}
            if any(twins.values()):
                excluded[str(seed)].append({"qid": qid, "content_sha256": hashes[qid], "actual_training_twins": twins})
        previous = set()
        for arm in actual:
            previous.update(duplicate["per_arm_retained_training_and_evaluation_checks"][f"{arm}_s{seed}"]["evaluation"]["camo_untrained"]["ids_with_other_record_actually_trained"])
        training.require({row["qid"] for row in excluded[str(seed)]} == previous, "Independent leakage exclusion mismatch")
    runs = {arm: {} for arm in ["panel", "gold", "base", "randflip"]}
    for arm in runs:
        for seed in range(3 if arm == "randflip" else 5):
            relative = f"eval/v2/data/e2v2_results/{arm}_s{seed}.json"
            runs[arm][str(seed)] = json.loads(training.checked_input(root, frozen, relative, inputs, "cached evaluation outcomes; no inference or training"))
    common = sorted(set(runs["panel"]) & set(runs["gold"]) & set(runs["base"]))
    training.require(common == [str(seed) for seed in range(5)], "Original common seed set differs")
    original_macro_file = root / "latest/source_v3/numbers_dpo.tex"
    historical = dict(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}", original_macro_file.read_text(encoding="utf-8")))
    findings, endpoint_cache, distributions = {}, {}, {}
    for name, specification in TARGETS.items():
        rows = endpoint_rows(specification, runs, membership["pair_preferences"], hashes, common)
        original, original_distribution = bootstrap(rows, False, draws, bootstrap_seed)
        corrected, corrected_distribution = bootstrap(rows, True, draws, bootstrap_seed)
        ref = reference([(row["seed"], row["qid"], row["difference"]) for row in rows])
        close([original["point_mean_nats"], *original["ci95_nats"]], ref[:3], f"Frozen cluster_ci mismatch: {name}")
        training.require(original["distinct_qids"] == ref[3], f"Frozen question count mismatch: {name}")
        decimals = 2 if specification[3] == "paraqa_norm" else 1
        training.require(format_interval(original, decimals) == historical[name], f"Historical macro mismatch: {name}")
        close(original["point_mean_nats"], corrected["point_mean_nats"], f"Point weighting changed: {name}")
        merged = corrected["resampled_groups"] < original["resampled_groups"]
        if not merged:
            close(original_distribution, corrected_distribution, f"One-to-one cluster bootstrap changed: {name}")
        by_hash = {}
        for qid in sorted({row["qid"] for row in rows}):
            by_hash.setdefault(hashes[qid], []).append(qid)
        groups = {key: qids for key, qids in by_hash.items() if len(qids) > 1}
        findings[name] = {"left_arm": specification[0], "right_arm": specification[1], "evaluation_group": specification[2], "metric": specification[3], "subset": specification[4], "original": original, "content_clustered": corrected, "historical_macro": historical[name], "content_macro": format_interval(corrected, decimals), "eligible_duplicate_content_groups": groups, "content_clustering_merges_eligible_qids": merged, "frozen_source_helper_matches_original": True, "historical_macro_format_matches": True, "original_point_preserved": True, "one_to_one_distribution_unchanged": not merged, "rows": rows}
        endpoint_cache[name] = rows
        distributions[name] = original_distribution
        print(f"Verified {name}: {original['record_observations']} records, {original['resampled_groups']} IDs, {corrected['resampled_groups']} contents; merged={merged}", flush=True)
    original_rows = endpoint_cache["PUnOrig"]
    forbidden = {(seed, row["qid"]) for seed, values in excluded.items() for row in values}
    filtered_rows = [row for row in original_rows if (row["seed"], row["qid"]) not in forbidden]
    training.require(len(original_rows) == 355 and len(filtered_rows) == 350 and len(forbidden) == 5, "Prespecified leakage counts differ")
    filtered, _ = bootstrap(filtered_rows, False, draws, bootstrap_seed)
    combined, _ = bootstrap(filtered_rows, True, draws, bootstrap_seed)
    close(combined["point_mean_nats"], filtered["point_mean_nats"], "Combined sensitivity changed retained point weighting")
    ref = reference([(row["seed"], row["qid"], row["difference"]) for row in filtered_rows])
    close([filtered["point_mean_nats"], *filtered["ci95_nats"]], ref[:3], "Filtered frozen helper mismatch")
    original_rates = rates(original_rows, runs, True)
    filtered_rates = rates(filtered_rows, runs, False)
    training.require(rate_macro(original_rates["panel"]) == historical["DPanelUnOrig"], "Original panel rate macro mismatch")
    training.require(rate_macro(original_rates["gold"]) == historical["DGoldUnOrig"], "Original gold rate macro mismatch")
    per_seed = []
    for seed in common:
        before = [row for row in original_rows if row["seed"] == seed]
        after = [row for row in filtered_rows if row["seed"] == seed]
        per_seed.append({"seed": seed, "original_n": len(before), "excluded_n": len(before) - len(after), "retained_n": len(after), "original_mean_difference": statistics.fmean(row["difference"] for row in before), "retained_mean_difference": statistics.fmean(row["difference"] for row in after)})
    close(sum(row["retained_n"] * row["retained_mean_difference"] for row in per_seed) / len(filtered_rows), filtered["point_mean_nats"], "Per-seed weighted arithmetic mismatch")
    leakage = {"method_file": METHODS[0], "method_sha256": method_hashes[METHODS[0]], "prespecified_exclusion": excluded, "exclusion_used_outcome_values": False, "paired_common_union_exclusion": True, "original": findings["PUnOrig"]["original"], "retained": filtered, "original_rates": original_rates, "retained_rates": filtered_rates, "per_seed": per_seed, "excluded_rows": [row for row in original_rows if (row["seed"], row["qid"]) in forbidden], "retained_rows": filtered_rows, "original_rows": original_rows, "original_macro": historical["PUnOrig"], "retained_macro": format_interval(filtered), "checks": {"independent_content_and_membership_exclusions_match": True, "original_saved_rate_summaries_match": True, "original_and_retained_frozen_source_bootstrap_match": True, "per_seed_weighted_mean_matches_pooled_difference": True, "all_original_355_records_preserved": True}, "limitation": "A cached-evaluation sensitivity using the historical qid-based inference recipe. It does not remove training exposure, estimate new grouped-split training, or repair every source of dependence. The separate content-cluster report addresses exact repeated-content dependence without excluding records."}
    leakage["combined_exclusion_and_content_clustering"] = combined
    leakage["combined_macro"] = format_interval(combined)
    leakage["checks"]["combined_sensitivity_preserves_retained_point_weighting"] = True
    macros = {"RTrainLeakOriginalN": str(len(original_rows)), "RTrainLeakRetainedN": str(len(filtered_rows)), "RTrainLeakExcludedN": str(len(forbidden)), "RTrainLeakOriginalQids": str(findings["PUnOrig"]["original"]["distinct_qids"]), "RTrainLeakRetainedQids": str(filtered["distinct_qids"]), "RTrainLeakOriginalMargin": historical["PUnOrig"], "RTrainLeakRetainedMargin": format_interval(filtered), "RTrainLeakBootstrapDraws": str(draws), "RTrainLeakBootstrapSeed": str(bootstrap_seed), "RTrainContentBootstrapDraws": str(draws), "RTrainContentBootstrapSeed": str(bootstrap_seed)}
    macros["RTrainLeakCombinedMargin"] = format_interval(combined)
    macros["RTrainLeakCombinedClusters"] = str(combined["resampled_groups"])
    for prefix, records in [("Original", original_rates), ("Retained", filtered_rates)]:
        for arm, value in records.items():
            macros[f"RTrainLeak{prefix}{arm.title()}MeanSd"] = rate_macro(value)
            macros[f"RTrainLeak{prefix}{arm.title()}Wrong"] = str(value["wrong"])
            macros[f"RTrainLeak{prefix}{arm.title()}PooledRate"] = f"{value['pooled_rate'] * 100:.2f}\\%"
    for row in per_seed:
        word = training.SEED_WORDS[int(row["seed"])]
        macros[f"RTrainLeakSeed{word}Excluded"] = str(row["excluded_n"])
        macros[f"RTrainLeakSeed{word}Retained"] = str(row["retained_n"])
    for name, finding in findings.items():
        if finding["content_clustering_merges_eligible_qids"]:
            macros[f"RTrainContent{name}"] = finding["content_macro"]
            macros[f"RTrainContent{name}Records"] = str(finding["original"]["record_observations"])
            macros[f"RTrainContent{name}Qids"] = str(finding["original"]["distinct_qids"])
            macros[f"RTrainContent{name}Clusters"] = str(finding["content_clustered"]["resampled_groups"])
    content_result = {"method_file": METHODS[1], "method_sha256": method_hashes[METHODS[1]], "scope": "All currently used crossed-bootstrap DPO margin macros identified before this sensitivity", "point_weighting_preserved": True, "findings": findings, "affected_original_macro_names": [name for name, result in findings.items() if result["content_clustering_merges_eligible_qids"]], "unchanged_original_macro_names": [name for name, result in findings.items() if not result["content_clustering_merges_eligible_qids"]], "macros": {name: value for name, value in macros.items() if name.startswith("RTrainContent")}}
    leakage["macros"] = {name: value for name, value in macros.items() if name.startswith("RTrainLeak")}
    leakage_text = ["The prespecified cached-evaluation sensitivity removes five held-out seed-record observations whose exact content occurs in actual training in either compared arm. The same union exclusion is applied to panel and gold; all 355 original observations and historical summaries are preserved.", "", f"The original panel-minus-gold held-out margin is {historical['PUnOrig']} nats. Applying the unchanged qid-based crossed-bootstrap recipe to the 350 retained observations gives {format_interval(filtered)} nats. These are separate original and sensitivity analyses, not results of new training.", "", "| Seed | Original | Excluded | Retained |", "| --- | ---: | ---: | ---: |"]
    leakage_text[2] += f" The combined exclusion-plus-content sensitivity on the same 350 records ({combined['distinct_qids']} IDs, {combined['resampled_groups']} exact contents) gives {format_interval(combined)} nats, preserving the exclusion-only point estimate and every remaining record's weight. This combined interval addresses both identified overlap and repeated-content dependence in the cached evaluation."
    leakage_text += [f"| {row['seed']} | {row['original_n']} | {row['excluded_n']} | {row['retained_n']} |" for row in per_seed]
    leakage_text += ["", "| Analysis / arm | Wrong / evaluated | Pooled wrong-answer rate | Mean and sample s.d. of per-seed rates |", "| --- | ---: | ---: | ---: |"]
    for prefix, records in [("Original", original_rates), ("Retained", filtered_rates)]:
        for arm, value in records.items():
            leakage_text.append(f"| {prefix} / {arm} | {value['wrong']} / {value['n']} | {value['pooled_rate'] * 100:.2f}% | {value['mean_seed_rate'] * 100:.2f}% +/- {value['sample_sd_seed_rate'] * 100:.2f} pp |")
    leakage_text += ["", "Every original and retained interval matches the AST-extracted frozen `cluster_ci` helper. An independent seed-by-group sum/count matrix matches direct record-multiplicity arithmetic on all 3,000 draws. Per-seed weighted means and differences of pooled per-arm margin sums independently reproduce the point estimates. The original saved per-arm rate summaries and historical displayed macros match exactly.", "", leakage["limitation"], "The exclusion rule is in `training_leakage_method.md`, recorded before outcome calculation. Exact removed and retained records, all original records, rates, input hashes, and separate `RTrainLeak*` macros are supplied. No old macro or result is overwritten."]
    content_text = ["The content-cluster sensitivity retains every eligible record and preserves each original pooled point estimate. Each bootstrap draw resamples seeds and exact question-plus-ordered-options clusters, using sum/count cells so a two-record cluster contributes both records. Cluster order follows first appearance on the original sorted-qid axis.", "", "| Existing macro | Records | Qids / contents | Original interval and point | Content-cluster interval and unchanged point | Merge required |", "| --- | ---: | ---: | --- | --- | --- |"]
    for name, finding in findings.items():
        content_text.append(f"| `{name}` | {finding['original']['record_observations']} | {finding['original']['distinct_qids']} / {finding['content_clustered']['resampled_groups']} | {finding['historical_macro']} | {finding['content_macro']} | {finding['content_clustering_merges_eligible_qids']} |")
    content_text += ["", "The inverted-label original and paraphrased subsets have one-to-one content identities (131 and 49). Their complete bootstrap distributions agree with the original qid distributions within numerical tolerance; their historical intervals remain unchanged. Endpoints for which only one member of a globally duplicated content is eligible also keep the original resampling unit count and draw ordering.", "", "The independent sum/count matrix and direct record-multiplicity calculations agree for every draw. Every original displayed result and pure frozen-source bootstrap result is reproduced before the isolated sensitivity is emitted. All original pooled point estimates are preserved; no duplicate record is silently downweighted by replacing a multi-record cluster with a singleton mean.", "", "Only affected comparisons receive new `RTrainContent*` endpoint macros in `numbers_training_sensitivity.tex`. The method was recorded first in `training_content_method.md`; the JSON supplies exact paired records, eligible duplicate groups, numerical intervals, resampling order, checks, and bootstrap-distribution hashes. This is a conditional repeated-content uncertainty sensitivity on cached models and labels. It does not remove train/held-out overlap or establish outcomes under grouped-split training."]
    tex = "".join(f"\\newcommand{{\\{name}}}{{{value}}}\n" for name, value in sorted(macros.items()))
    parsed = dict(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*)\}", tex))
    training.require(parsed == macros and len(tex.splitlines()) == len(macros), "Sensitivity macro round-trip mismatch")
    outputs = {"training_leakage_sensitivity.json": training.serialize(leakage), "training_leakage_sensitivity.md": "\n".join(leakage_text) + "\n", "training_content_intervals.json": training.serialize(content_result), "training_content_intervals.md": "\n".join(content_text) + "\n", "numbers_training_sensitivity.tex": tex}
    code = Path(__file__).read_bytes()
    training.require(not any(token.type == tokenize.COMMENT for token in tokenize.tokenize(io.BytesIO(code).readline)), "Sensitivity code must contain zero comments")
    used_historical = {name: historical[name] for name in [*TARGETS, "DPanelUnOrig", "DGoldUnOrig"]}
    provenance = {"generator": {"path": Path(__file__).resolve().relative_to(root).as_posix(), "sha256": training.digest(code), "comments": 0}, "methods_fixed_before_effect_computation": method_hashes, "frozen_manifest": {"path": training.MANIFEST, "sha256": training.digest(frozen_bytes)}, "verified_original_inputs": inputs, "verified_reconstructed_prerequisites": {name: training.digest(value.encode("utf-8")) for name, value in reconstructed.items()}, "historical_presentation_check": {"path": original_macro_file.relative_to(root).as_posix(), "matched_macros": used_historical, "matched_macro_values_sha256": training.digest(training.serialize(used_historical).encode("utf-8")), "role": "Historical display cross-check, not an empirical input or freeze-bound source"}, "environment": {"python": platform.python_version(), "numpy": np.__version__}, "checks": {"original_crossed_bootstraps_reproduced": len(findings), "leakage_sensitivity_pure_source_cross_check": True, "all_draws_independent_matrix_and_record_checks": True, "original_inputs_rehashed_after_analysis": True, "all_original_point_estimates_preserved_in_content_sensitivity": True, "macro_round_trip_verified": True}, "execution_boundary": "Cached local records only; no training, inference, network, or original analysis entry point. The isolated reporting prerequisite is recomputed without writes; only the frozen pure cluster_ci function is AST-extracted.", "outputs": {name: {"sha256": training.digest(value.encode("utf-8")), "bytes": len(value.encode("utf-8"))} for name, value in outputs.items()}}
    for relative, entry in inputs.items():
        training.require(training.digest((root / relative).read_bytes()) == entry["sha256"], f"Original input changed: {relative}")
    outputs["training_sensitivity_provenance.json"] = training.serialize(provenance)
    return outputs, content_result, leakage


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    outputs, content, leakage = run(root)
    for name, text in outputs.items():
        path = Path(__file__).parent / name
        if args.check:
            training.require(path.exists() and path.read_bytes() == text.encode("utf-8"), f"Sensitivity output differs: {name}")
        else:
            path.write_bytes(text.encode("utf-8"))
    print(training.serialize({"mode": "verified_without_writes" if args.check else "generated", "outputs": list(outputs), "affected_original_macros": content["affected_original_macro_names"], "original_heldout": leakage["original_macro"], "retained_heldout": leakage["retained_macro"], "combined_heldout": leakage["combined_macro"], "retained_records": leakage["retained"]["record_observations"]}))


if __name__ == "__main__":
    main()
