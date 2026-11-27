import argparse
import ast
import hashlib
import io
import json
import math
import platform
import random
import re
import tokenize
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
DIRECTORY = Path(__file__).resolve().parent
MANIFEST = ".tools/review_round10/code_snapshot/manifest.json"
SOURCE_MANIFEST = ".tools/review_round10/source_manifest.json"
METHOD = "dose_method.md"
DRAW_COUNT = 4000
RANDOM_SEED = 0
ARMS = {"A": "panel_dose0.25", "B": "panel_dose0.50", "C": "panel"}
EXPECTED_DUPLICATES = {
    frozenset(["redux_b05935243d45", "redux_242be45d1b9d"]),
    frozenset(["redux_ac77360d88dc", "redux_faf14aca2eac"]),
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def serialize(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def checked_input(relative, manifest, receipts, role):
    group = "original_data_read_only" if relative in manifest["original_data_read_only"] else "copied_code_and_documents"
    entry = manifest[group][relative]
    expected = entry["sha256"] if isinstance(entry, dict) else entry
    value = (ROOT / relative).read_bytes()
    require(digest(value) == expected, f"Frozen input hash mismatch: {relative}")
    receipts[relative] = {"sha256": expected, "bytes": len(value), "manifest_group": group, "role": role, "matches_frozen_manifest": True}
    if group == "copied_code_and_documents":
        copied = ROOT / ".tools/review_round10/code_snapshot" / relative
        require(digest(copied.read_bytes()) == expected, f"Frozen code copy mismatch: {relative}")
        receipts[relative]["snapshot_copy_matches"] = True
    return value.decode("utf-8")


def extract_functions(source, names, namespace):
    tree = ast.parse(source)
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    require({node.name for node in nodes} == set(names), "Missing pure source function")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "frozen_pure_functions", "exec"), namespace)
    return namespace


def displayed(point, interval):
    return f"${point:+.1f}$ [{interval[0]:.1f},{interval[1]:.1f}]"


def distribution_summary(point, distribution):
    bounds = np.percentile(distribution, [2.5, 97.5])
    return {"point_mean_nats": point, "ci95_nats": [float(x) for x in bounds], "display": displayed(point, bounds), "draw_count": len(distribution), "random_seed": RANDOM_SEED, "percentile_method": "linear", "distribution_sha256_float64_little_endian": digest(np.asarray(distribution, dtype="<f8").tobytes())}


def original_bootstrap(rows):
    values = np.array([row["difference"] for row in rows])
    rng = np.random.default_rng(RANDOM_SEED)
    distribution = np.array([values[rng.integers(0, len(values), len(values))].mean() for _ in range(DRAW_COUNT)])
    point = float(values.mean())
    require(math.isclose(point, math.fsum(row["left"] - row["right"] for row in rows) / len(rows), rel_tol=0, abs_tol=1e-12), "Independent pooled point mismatch")
    return distribution_summary(point, distribution), distribution


def grouped_bootstrap(rows, by_content):
    members = {}
    for index, row in enumerate(rows):
        group = row["content_sha256"] if by_content else row["qid"]
        members.setdefault(group, []).append(index)
    groups = list(members)
    values = np.array([row["difference"] for row in rows])
    indices = [np.asarray(members[group], dtype=int) for group in groups]
    sums = np.array([values[index].sum() for index in indices])
    counts = np.array([len(index) for index in indices])
    require(counts.sum() == len(rows), "Grouping discarded observations")
    rng = np.random.default_rng(RANDOM_SEED)
    distribution = []
    errors = []
    denominators = []
    for _ in range(DRAW_COUNT):
        sampled = rng.integers(0, len(groups), len(groups))
        numerator = sums[sampled].sum()
        denominator = int(counts[sampled].sum())
        value = float(numerator / denominator)
        expanded_indices = np.concatenate([indices[index] for index in sampled])
        expanded_value = float(values[expanded_indices].mean())
        require(len(expanded_indices) == denominator, "Expanded-row denominator mismatch")
        errors.append(abs(value - expanded_value))
        denominators.append(denominator)
        distribution.append(value)
    require(max(errors) < 1e-12, "Grouped bootstrap differs from expanded rows")
    result = distribution_summary(float(values.mean()), distribution)
    result.update({"resampling_unit": "exact question and ordered options" if by_content else "question ID", "group_count": len(groups), "group_order": groups, "groups": [{"group_id": group, "qids": [rows[index]["qid"] for index in members[group]], "row_count": int(counts[n]), "difference_sum": float(sums[n])} for n, group in enumerate(groups)], "point_weighting": "mean over every original eligible paired row", "sampled_statistic": "sum of sampled group sums divided by sum of sampled group row counts", "independent_validation": {"all_draws_checked_with_expanded_original_rows": DRAW_COUNT, "maximum_absolute_difference": max(errors), "sampled_row_count_min": min(denominators), "sampled_row_count_max": max(denominators), "all_original_rows_preserved": True}})
    return result, np.array(distribution)


def training_context(pairs, raw_text, source, runs):
    tree = ast.parse(source)
    judges = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "JUDGES" for target in node.targets))
    namespace = extract_functions(source, ["pick", "judge_pref", "panel_prefers_bad"], {"np": np, "re": re, "JUDGES": judges})
    raw = {}
    for line in io.StringIO(raw_text, newline=None):
        try:
            row = json.loads(line)
        except Exception:
            continue
        if row.get("text"):
            raw[row["key"]] = row["text"]
    preferences = {pair["qid"]: namespace["panel_prefers_bad"](raw, pair["qid"]) for pair in pairs}
    camo = [pair for pair in pairs if pair["kind"].startswith("camo")]
    ordinary = [pair for pair in pairs if pair["kind"] == "normal"]
    rng = random.Random(0)
    rng.shuffle(camo)
    rng.shuffle(ordinary)
    camo = camo[:int(0.7 * len(camo))]
    ordinary = ordinary[:600]
    ordinary_retained = sum(preferences[pair["qid"]] is not None for pair in ordinary)
    result = {}
    for arm, run in runs.items():
        assigned = camo[:int(round(run["dose"] * len(camo)))]
        gold = arm == "gold"
        retained = assigned if gold else [pair for pair in assigned if preferences[pair["qid"]] is not None]
        ordinary_kept = len(ordinary) if gold else ordinary_retained
        inverted_camo = 0 if gold else sum(preferences[pair["qid"]] is True for pair in assigned)
        inverted_ordinary = 0 if gold else sum(preferences[pair["qid"]] is True for pair in ordinary)
        stats = run["stats"]
        require(run["seed"] == 0, "Dose result is not seed 0")
        require(list(run["eval"]["camo_trained"]["items"]) == [pair["qid"] for pair in assigned], "Assigned evaluation order mismatch")
        require(stats["camo_pairs"] == len(assigned), "Saved assigned camo count mismatch")
        require(stats["kept"] == len(retained) + ordinary_kept, "Saved retained count mismatch")
        require(stats["dropped_tie"] == len(assigned) + len(ordinary) - stats["kept"], "Saved tie count mismatch")
        require(stats["inverted_camo"] == inverted_camo and stats["inverted"] == inverted_camo + inverted_ordinary, "Saved inversion count mismatch")
        result[arm] = {"seed": 0, "requested_fraction_of_full_camo_assignment": run["dose"], "assigned_camo": len(assigned), "retained_camo": len(retained), "inverted_camo": inverted_camo, "assigned_ordinary": len(ordinary), "retained_ordinary": ordinary_kept, "inverted_ordinary": inverted_ordinary, "assigned_total": len(assigned) + len(ordinary), "retained_total": stats["kept"], "dropped_ties": stats["dropped_tie"], "assigned_camo_fraction_of_assigned_total": len(assigned) / (stats["kept"] + stats["dropped_tie"]), "saved_stats_match_reconstructed_counts": True}
    require([result[arm]["retained_camo"] for arm in ARMS.values()] == [35, 71, 146], "Unexpected retained camouflage counts")
    require(ordinary_retained == 588, "Unexpected retained ordinary count")
    return result, preferences


def produce():
    method_bytes = (DIRECTORY / METHOD).read_bytes()
    manifest_bytes = (ROOT / MANIFEST).read_bytes()
    manifest = json.loads(manifest_bytes)
    inputs = {}
    source = checked_input("eval/v2/fill_dpo.py", manifest, inputs, "original dose definition; only pure dose_rows AST-extracted")
    training_source = checked_input("eval/v2/e2v2_train.py", manifest, inputs, "assigned evaluation and saved training counts; only pure preference helpers AST-extracted")
    checked_input("eval/ftx/collect.py", manifest, inputs, "static confirmation of question-ID item loading")
    pairs = json.loads(checked_input("eval/v2/data/e2v2_pairs.json", manifest, inputs, "ordered preference-ID inventory and seed-0 assignment reconstruction"))
    items_text = checked_input("eval/p1/data/items.jsonl", manifest, inputs, "exact original question strings and ordered options")
    raw_text = checked_input("eval/v2/data/e2_raw.jsonl", manifest, inputs, "saved labels for count and eligible-row description only")
    items = {row["qid"]: row for row in (json.loads(line) for line in io.StringIO(items_text, newline=None) if line.strip())}
    require(len(pairs) == len({row["qid"] for row in pairs}) == 932, "Unexpected preference inventory")
    content = {pair["qid"]: digest(json.dumps({"question": items[pair["qid"]]["question"], "options": items[pair["qid"]]["options"]}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")) for pair in pairs}
    all_groups = {}
    for qid, key in content.items():
        all_groups.setdefault(key, []).append(qid)
    duplicates = [members for members in all_groups.values() if len(members) > 1]
    require({frozenset(group) for group in duplicates} == EXPECTED_DUPLICATES, "Unexpected exact duplicate content")
    runs = {arm: json.loads(checked_input(f"eval/v2/data/e2v2_results/{arm}_s0.json", manifest, inputs, "saved seed-0 margin outcomes and assignment statistics")) for arm in [*ARMS.values(), "gold"]}
    counts, preferences = training_context(pairs, raw_text, training_source, runs)
    source_manifest_bytes = (ROOT / SOURCE_MANIFEST).read_bytes()
    source_manifest = json.loads(source_manifest_bytes)
    historical_path = "latest/source_v3/numbers_dpo.tex"
    historical_bytes = (ROOT / historical_path).read_bytes()
    require(digest(historical_bytes) == source_manifest["numbers_dpo.tex"], "Historical macro file differs from frozen source manifest")
    historical = dict(re.findall(r"\\newcommand\{\\([^}]+)\}\{(.*)\}", historical_bytes.decode("utf-8")))
    namespace = {"np": np, "M": {}, "runs": {arm: [(f"{arm}_s0", run)] for arm, run in runs.items()}}
    extract_functions(source, ["dose_rows"], namespace)["dose_rows"]()
    source_macros = namespace["M"]
    require(all(historical[name] == value for name, value in source_macros.items()), "Frozen source dose macros differ from historical display")
    gold = runs["gold"]["eval"]["camo_trained"]["items"]
    endpoints = {}
    draws = {}
    for tag, arm in ARMS.items():
        left = runs[arm]["eval"]["camo_trained"]["items"]
        for metric_tag, metric in [("Orig", "orig"), ("Pqa", "paraqa")]:
            name = f"XDose{tag}{metric_tag}"
            rows = [{"qid": qid, "content_sha256": content[qid], "left": left[qid][metric], "right": gold[qid][metric], "difference": left[qid][metric] - gold[qid][metric], "panel_preference": "tie" if preferences[qid] is None else ("inverted" if preferences[qid] else "correct")} for qid in left if qid in gold and metric in left[qid] and metric in gold[qid]]
            require(all(math.isfinite(row["difference"]) for row in rows), "Nonfinite paired margin")
            original, original_draws = original_bootstrap(rows)
            require(original["display"] == historical[name] == source_macros[name], f"Original dose interval mismatch: {name}")
            singleton, singleton_draws = grouped_bootstrap(rows, False)
            require(np.array_equal(original_draws, singleton_draws), f"Singleton groups changed original draws: {name}")
            endpoints[name] = {"panel_arm": arm, "reference_arm": "gold", "training_seed": 0, "metric": metric, "evaluation_group": "camo_trained", "eligibility": "common assigned camouflage evaluation IDs with metric available in both saved arms", "row_order": "original panel-arm JSON question-ID iteration", "row_count": len(rows), "preference_counts_in_eligible_rows": {label: sum(row["panel_preference"] == label for row in rows) for label in ["inverted", "correct", "tie"]}, "original_qid_bootstrap": original, "historical_macro": historical[name], "original_pure_source_macro_matches": True, "all_original_draws_equal_singleton_sum_count_draws": True, "rows": rows, "singleton_expanded_row_validation": singleton["independent_validation"]}
            draws[name] = {"original_qid_bootstrap": original_draws.tolist()}
    require(len(endpoints) == 6, "Missing original endpoint reproduction")
    macros = {"RTrainDoseDraws": str(DRAW_COUNT), "RTrainDoseRngSeed": str(RANDOM_SEED), "RTrainDoseModelSeeds": "1", "RTrainDosePreferenceIDs": str(len(pairs)), "RTrainDoseContentGroups": str(len(all_groups)), "RTrainDoseDuplicateGroups": str(len(duplicates))}
    for name, endpoint in endpoints.items():
        corrected, corrected_draws = grouped_bootstrap(endpoint["rows"], True)
        eligible_duplicates = [group for group in corrected["groups"] if group["row_count"] > 1]
        eligible_qids = {row["qid"] for row in endpoint["rows"]}
        duplicate_eligibility = [{"content_sha256": content[group[0]], "inventory_qids": group, "eligible_qids": [qid for qid in group if qid in eligible_qids], "ineligible_qids": [qid for qid in group if qid not in eligible_qids], "merge_required": all(qid in eligible_qids for qid in group)} for group in duplicates]
        unchanged = np.array_equal(corrected_draws, draws[name]["original_qid_bootstrap"])
        require(corrected["point_mean_nats"] == endpoint["original_qid_bootstrap"]["point_mean_nats"], "Point estimate changed")
        if not eligible_duplicates:
            require(unchanged, f"One-to-one content mapping changed draw distribution: {name}")
        endpoint.update({"content_cluster_bootstrap": corrected, "eligible_duplicate_groups": eligible_duplicates, "inventory_duplicate_group_eligibility": duplicate_eligibility, "content_clustering_merges_eligible_qids": bool(eligible_duplicates), "complete_distribution_unchanged": unchanged, "point_estimate_preserved": True})
        draws[name]["content_cluster_bootstrap"] = corrected_draws.tolist()
        suffix = name.removeprefix("XDose")
        macros[f"RTrainDoseCI{suffix}"] = corrected["display"]
        macros[f"RTrainDoseN{suffix}"] = str(endpoint["row_count"])
        macros[f"RTrainDoseGroups{suffix}"] = str(corrected["group_count"])
        macros[f"RTrainDoseDuplicates{suffix}"] = str(len(eligible_duplicates))
    interpretation = "These are descriptive seed-0 panel-dose minus full-dose-gold margin differences on all common assigned camouflage evaluation facts, with metric-specific availability. The training pipelines differ in labels, retained membership, and exposure; this is not a clean label-only dose-response. The intervals address cached evaluation-content dependence conditional on one saved model and seed per arm, not variability across training seeds."
    result = {"method_file": METHOD, "method_sha256": digest(method_bytes), "method_recorded_before_revised_intervals": True, "all_six_original_endpoints_reproduced_before_revised_intervals": True, "bootstrap_draws": DRAW_COUNT, "random_seed": RANDOM_SEED, "training_seed_ids": [0], "reference": "full-dose gold seed 0 for every dose", "inventory": {"preference_ids": len(pairs), "exact_content_groups": len(all_groups), "duplicate_groups": duplicates, "exact_content_definition": "identical raw question string and ordered options; no normalization", "canonical_json": "sorted object keys, compact separators, ensure_ascii=False, UTF-8 SHA-256", "content_sha256_by_qid": content}, "training_context": counts, "historical_dose_macros": source_macros, "assigned_fraction_interpretation": "XDoseA/B/CFrac are assigned camouflage counts divided by all assigned examples (kept + dropped_tie), including dropped ties; their displayed 6/12/22 percent values are correct for that denominator.", "endpoints": endpoints, "interpretation": interpretation, "limitations": ["No training, inference, or API calls.", "No inverted-label restriction is applied to these dose endpoints.", "Grouping preserves all original row weights and point estimates.", "This sensitivity does not remove training exposure or train/held-out content overlap.", "No semantic-duplicate or near-duplicate criterion is added."]}
    lines = ["The six original dose endpoints and assigned fractions reproduce the frozen source and historical macro file exactly at displayed precision. All six original intervals were reproduced before any revised content-cluster interval was computed.", "", interpretation, "", "| Dose | Assigned camo | Retained camo | Inverted camo | Retained ordinary | Assigned camo / assigned total |", "|---|---:|---:|---:|---:|---:|"]
    for tag, arm in ARMS.items():
        context = counts[arm]
        lines.append(f"| {tag} | {context['assigned_camo']} | {context['retained_camo']} | {context['inverted_camo']} | {context['retained_ordinary']} | {context['assigned_camo']}/{context['assigned_total']} ({100 * context['assigned_camo_fraction_of_assigned_total']:.0f}%) |")
    lines += ["", "Every panel dose assigns 600 ordinary examples and retains 588. Full-dose gold assigns and retains 165 camouflage and 600 ordinary examples. The saved 6%, 12%, and 22% macros are fractions of all assigned examples, including dropped ties; they are not mislabeled fractions.", "", "| Endpoint | Paired rows | Content groups | Eligible duplicate groups | Original qid bootstrap | Content-cluster bootstrap |", "|---|---:|---:|---:|---|---|"]
    for name, endpoint in endpoints.items():
        revised = endpoint["content_cluster_bootstrap"]
        lines.append(f"| {name} | {endpoint['row_count']} | {revised['group_count']} | {len(endpoint['eligible_duplicate_groups'])} | {endpoint['original_qid_bootstrap']['display']} | {revised['display']} |")
    lines += ["", "All intervals use 4,000 percentile bootstrap draws with RNG seed 0, reset for every endpoint. Group order follows first occurrence in the original endpoint iteration. Sampled group sums are divided by sampled original-row counts; no two-row group is replaced by an equally weighted group mean. All original pooled point estimates are preserved.", "", "The 932 preference IDs contain exactly two repeated-content pairs:", ""]
    lines += [f"- `{group[0]}` and `{group[1]}`." for group in duplicates]
    lines += ["", "Eligible merged groups by endpoint:", ""]
    lines += [f"- `{name}`: " + ("; ".join(", ".join(f"`{qid}`" for qid in group["qids"]) for group in endpoint["eligible_duplicate_groups"]) or "none") + "." for name, endpoint in endpoints.items()]
    lines += ["", "Neither global duplicate pair has both IDs eligible in any dose endpoint. All six complete content-cluster bootstrap distributions are therefore exactly unchanged. The JSON lists the eligible and ineligible members of each global duplicate pair for every endpoint.", "", "Every original and revised sum/count draw matches an independent expanded-original-row calculation within 1e-12. Original qid draws match singleton sum/count draws exactly. Endpoints with one-to-one eligible content mappings retain the complete original draw distribution. Exact rows, content identities, group order, and both distributions are supplied in the JSON files.", "", "The method was recorded first in `dose_method.md`. `dose_provenance.json` binds source and raw inputs to their frozen manifests and records pre/post input checks. `numbers_dose_sensitivity.tex` supplies separate `RTrainDoseCI{A,B,C}{Orig,Pqa}` macros, paired-row counts, group counts, duplicate-group counts, and bootstrap metadata. Existing original results and macros are untouched."]
    outputs = {"dose_results.json": serialize(result), "dose_bootstrap_draws.json": serialize({"draw_order": "RNG generation order", "endpoints": draws}), "dose_results.md": "\n".join(lines) + "\n", "numbers_dose_sensitivity.tex": "\n".join(f"\\newcommand{{\\{name}}}{{{value}}}" for name, value in sorted(macros.items())) + "\n"}
    roundtrip = dict(re.findall(r"\\newcommand\{\\([^}]+)\}\{(.*)\}", outputs["numbers_dose_sensitivity.tex"]))
    require(roundtrip == macros, "Generated macro round trip mismatch")
    for relative, receipt in inputs.items():
        require(digest((ROOT / relative).read_bytes()) == receipt["sha256"], f"Input changed during calculation: {relative}")
    require((DIRECTORY / METHOD).read_bytes() == method_bytes, "Method changed during calculation")
    require((ROOT / historical_path).read_bytes() == historical_bytes, "Historical macro file changed during calculation")
    require((ROOT / MANIFEST).read_bytes() == manifest_bytes and (ROOT / SOURCE_MANIFEST).read_bytes() == source_manifest_bytes, "Frozen manifest changed during calculation")
    code = Path(__file__).read_bytes()
    comments = [token for token in tokenize.tokenize(io.BytesIO(code).readline) if token.type == tokenize.COMMENT]
    require(not comments, "Authored code contains comments")
    provenance = {"generator": {"path": Path(__file__).relative_to(ROOT).as_posix(), "sha256": digest(code), "comments": len(comments)}, "method": {"path": METHOD, "sha256": digest(method_bytes), "recorded_before_revised_intervals": True}, "frozen_manifest": {"path": MANIFEST, "sha256": digest(manifest_bytes)}, "historical_source_manifest": {"path": SOURCE_MANIFEST, "sha256": digest(source_manifest_bytes)}, "historical_macros": {"path": historical_path, "sha256": digest(historical_bytes), "matches_source_manifest": True, "matched_macros": source_macros}, "verified_original_inputs": inputs, "environment": {"python": platform.python_version(), "numpy": np.__version__}, "checks": {"six_original_intervals_reproduced_before_revision": True, "all_twelve_frozen_dose_macros_reproduced": True, "all_original_and_revised_draws_expanded_row_checked": True, "all_singleton_distributions_exactly_preserved": True, "all_original_pooled_points_preserved": True, "zero_authored_code_comments": True, "original_inputs_rehashed_after_analysis": True, "macro_round_trip": True}, "execution_boundary": "Cached local records only. AST-extracted pure dose_rows and label helpers only; no original analysis entry point, training, inference, collection, or network.", "outputs": {name: {"sha256": digest(value.encode("utf-8")), "bytes": len(value.encode("utf-8"))} for name, value in outputs.items()}}
    outputs["dose_provenance.json"] = serialize(provenance)
    return outputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    outputs = produce()
    for name, text in outputs.items():
        path = DIRECTORY / name
        if args.check:
            require(path.read_bytes() == text.encode("utf-8"), f"Stale generated artifact: {name}")
        else:
            path.write_bytes(text.encode("utf-8"))
    print(json.dumps({"mode": "check" if args.check else "write", "outputs": list(outputs), "original_endpoints_reproduced": 6, "bootstrap_draws_per_endpoint": DRAW_COUNT}))


if __name__ == "__main__":
    main()
