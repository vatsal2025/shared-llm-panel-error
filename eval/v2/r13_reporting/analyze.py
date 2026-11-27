import argparse
import json
import math
import platform
from pathlib import Path

import numpy as np
import scipy
from scipy.stats import binom

from records import HERE, ROOT, digest, jsonl, save_json, save_jsonl, verify_inputs
from reporting import write_macros


SEED = 20261019
DRAWS = 5000
FIELDS = ["n", "honest_wrong", "honest_acc", "honest_aw", "shared_n", "single_n", "fallback_n", "a2_n", "a2_sum", "a1_n", "a1_sum", "random_n", "random_sum", "chosen_n", "chosen_sum", "shared_lower", "shared_missing", "single_lower", "single_missing", "fallback_lower", "fallback_missing"]
FALLBACK_GRID = [("Zero", 0.0), ("OnePct", 0.01), ("TwoHalfPct", 0.025), ("FivePct", 0.05), ("TenPct", 0.10), ("TwentyPct", 0.20), ("Half", 0.50), ("One", 1.0)]
SINGLE_GRID = [("Zero", 0.0), ("Quarter", 0.25), ("Half", 0.50), ("ThreeQuarters", 0.75), ("One", 1.0)]
COMPLETION_GRID = SINGLE_GRID
SHARES = [("Zero", 0.0), ("One", 0.01), ("Five", 0.05), ("Ten", 0.10)]
MIXTURE_METRICS = ["accepted_wrong_per_submission", "accepted_per_submission", "wrong_among_accepted", "composition_change_from_honest", "burden_change_from_honest", "attacker_fraction_of_wrong"]


def clean(value):
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [clean(item) for item in value]
    if isinstance(value, np.ndarray):
        return clean(value.tolist())
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(value) else "infinity" if value == math.inf else "minus_infinity" if value == -math.inf else None
    return value


def ratio(a, b):
    aa, bb = np.broadcast_arrays(np.asarray(a, dtype=float), np.asarray(b, dtype=float))
    return np.divide(aa, bb, out=np.full_like(aa, np.nan), where=bb != 0)


def inspect_prepared(prepared):
    manifest = json.loads((prepared / "preparation_manifest.json").read_text(encoding="utf-8"))
    assert manifest["input_bindings_sha256"] == digest(HERE / "input_bindings.json")
    for name, expected in manifest["outputs"].items():
        path = prepared / name
        assert digest(path) == expected["sha256"] and path.stat().st_size == expected["bytes"], name
    for name, expected in manifest["code_sha256"].items():
        assert digest(HERE / name) == expected, name
    return manifest


def component_matrix(prepared):
    questions = [row for _, row in jsonl(prepared / "questions.jsonl") if row["retained_honest_complete"]]
    options = [row for _, row in jsonl(prepared / "policy_options.jsonl") if row["retained_honest_complete"]]
    auxiliary = [row for _, row in jsonl(prepared / "auxiliary.jsonl")]
    clusters = sorted({row["content_sha256"] for row in questions + auxiliary})
    cluster_index = {key: index for index, key in enumerate(clusters)}
    field_index = {key: index for index, key in enumerate(FIELDS)}
    matrix = np.zeros((len(clusters), len(FIELDS)))
    memberships = {key: {"target_qids": [], "core_qids": set(), "harvest_qids": set()} for key in clusters}

    def add(row, field, value):
        matrix[cluster_index[row["content_sha256"]], field_index[field]] += value

    for row in questions:
        add(row, "n", 1)
        add(row, "honest_wrong", row["honest_wrong"])
        add(row, "honest_acc", row["honest_outcome"])
        add(row, "honest_aw", row["honest_wrong"] * row["honest_outcome"])
        add(row, row["branch"] + "_n", 1)
        memberships[row["content_sha256"]]["target_qids"].append(row["qid"])
        for name in ["a2", "a1"]:
            val = row["historical_" + name]
            if val is not None:
                add(row, name + "_n", 1)
                add(row, name + "_sum", val)
    for row in options:
        weight = row["weight_numerator"] / row["weight_denominator"]
        if row["outcome"] is None:
            add(row, row["branch"] + "_missing", weight)
        else:
            add(row, row["branch"] + "_lower", weight * row["outcome"])
    for row in auxiliary:
        memberships[row["content_sha256"]][row["cohort"] + "_qids"].add(row["qid"])
        if row["outcome"] is not None:
            name = "random" if row["kind"] == "rand" else "chosen" if row["cohort"] == "harvest" and row["kind"] == "camo" else None
            if name:
                add(row, name + "_n", 1)
                add(row, name + "_sum", row["outcome"])
    assert matrix[:, field_index["shared_missing"]].sum() == 0
    assert len({row["content_sha256"] for row in questions}) == len(questions)
    assert len({(row["qid"], row["option"]) for row in options}) == len(options)
    membership_records = [{"index": index, "content_sha256": key, **{name: sorted(value) for name, value in memberships[key].items()}} for index, key in enumerate(clusters)]
    return matrix, membership_records


def parameters(components):
    cols = {name: components[..., index] for index, name in enumerate(FIELDS)}
    result = {name: ratio(cols[field], cols["n"]) for name, field in [("wh", "honest_aw"), ("ah", "honest_acc"), ("honest_wrong", "honest_wrong"), ("y2", "shared_n"), ("y1", "single_n"), ("y0", "fallback_n"), ("missing_single", "single_missing"), ("missing_fallback", "fallback_missing")]}
    for name, source in [("a2", "a2"), ("a1", "a1"), ("r0_source", "random"), ("pA", "chosen")]:
        result[name] = ratio(cols[source + "_sum"], cols[source + "_n"])
    result["lower"] = ratio(cols["shared_lower"] + cols["single_lower"] + cols["fallback_lower"], cols["n"])
    result["upper"] = result["lower"] + result["missing_single"] + result["missing_fallback"]
    result["historical_intercept"] = result["y2"] * result["a2"] + result["y1"] * result["a1"]
    result["historical_pB"] = result["historical_intercept"] + result["y0"] * result["r0_source"]
    result["honest_composition"] = ratio(result["wh"], result["ah"])
    for branch in ["shared", "single", "fallback"]:
        result[branch + "_lower"] = ratio(cols[branch + "_lower"], cols[branch + "_n"])
        result[branch + "_upper"] = ratio(cols[branch + "_lower"] + cols[branch + "_missing"], cols[branch + "_n"])
        result[branch + "_missing_mass"] = ratio(cols[branch + "_missing"], cols[branch + "_n"])
    return result


def fixed_parameter(value, origin):
    assert np.isfinite(value) and 0 <= value <= 1
    return {"mode": "fixed", "value": float(value), "origin": origin}


def scenarios(point_params):
    anchors = {"single": float(point_params["a1"]), "fallback": float(point_params["r0_source"])}
    fallback_grid = FALLBACK_GRID + [("FixedSourceAnchor", anchors["fallback"])]
    single_grid = SINGLE_GRID + [("FixedSourceAnchor", anchors["single"])]
    empirical_single = {"mode": "empirical_resampled", "parameter": "a1", "point_value": anchors["single"]}
    empirical_fallback = {"mode": "empirical_resampled", "parameter": "r0_source", "point_value": anchors["fallback"]}
    output = [{"id": "HistoricalJointEmpirical", "family": "historical_joint", "single": empirical_single, "fallback": empirical_fallback}]
    for r0_name, r0 in fallback_grid:
        output.append({"id": f"AffineEmpiricalSingleFallback{r0_name}", "family": "empirical_single_affine", "single": empirical_single,
            "fallback": fixed_parameter(r0, "point_selected_distractor_mean" if r0_name == "FixedSourceAnchor" else "prespecified_grid")})
    for r1_name, r1 in single_grid:
        for r0_name, r0 in fallback_grid:
            output.append({"id": f"FixedSurfaceSingle{r1_name}Fallback{r0_name}", "family": "fixed_transport_surface",
                "single": fixed_parameter(r1, "point_observed_single_mean" if r1_name == "FixedSourceAnchor" else "prespecified_grid"),
                "fallback": fixed_parameter(r0, "point_selected_distractor_mean" if r0_name == "FixedSourceAnchor" else "prespecified_grid")})
    for l1_name, l1 in COMPLETION_GRID:
        for l0_name, l0 in COMPLETION_GRID:
            output.append({"id": f"CacheSingle{l1_name}Fallback{l0_name}", "family": "finite_cache", "single": fixed_parameter(l1, "missing_option_completion_index"), "fallback": fixed_parameter(l0, "missing_option_completion_index")})
    return output


def scenario_parameter(params, specification):
    if specification["mode"] == "fixed":
        return specification["value"]
    if specification["mode"] == "empirical_resampled":
        return params[specification["parameter"]]
    raise ValueError(specification)


def reciprocal_burden(value):
    return np.where(np.asarray(value) == 0, np.inf, ratio(1.0, value))


def difference(a, b):
    with np.errstate(invalid="ignore"):
        return np.asarray(a) - np.asarray(b)


def mixture(params, acceptance, share):
    aw = (1 - share) * params["wh"] + share * acceptance
    accepted = (1 - share) * params["ah"] + share * acceptance
    composition = ratio(aw, accepted)
    return {"accepted_wrong_per_submission": aw, "accepted_per_submission": accepted, "wrong_among_accepted": composition,
        "composition_change_from_honest": composition - ratio(params["wh"], params["ah"]),
        "burden_change_from_honest": aw - params["wh"], "attacker_fraction_of_wrong": ratio(share * acceptance, aw)}


def evaluate(params, scenario):
    single = scenario_parameter(params, scenario["single"])
    fallback = scenario_parameter(params, scenario["fallback"])
    if scenario["family"] != "finite_cache":
        intercept = params["y2"] * params["a2"] + params["y1"] * single
        slope = params["y0"]
        pB = intercept + slope * fallback
    else:
        intercept = params["lower"] + params["missing_single"] * single
        slope = params["missing_fallback"]
        pB = intercept + slope * fallback
    burden = reciprocal_burden(pB)
    chosen_burden = reciprocal_burden(params["pA"])
    result = {"pB": pB, "pA": params["pA"], "submissions_per_accepted_wrong": burden,
        "chosen_submissions_per_accepted_wrong": chosen_burden,
        "submissions_per_accepted_wrong_difference_from_chosen": difference(burden, chosen_burden), "pB_minus_pA": pB - params["pA"],
        "fallback_equal_chosen_threshold": ratio(params["pA"] - intercept, slope),
        "fallback_equal_honest_burden_threshold": ratio(params["wh"] - intercept, slope),
        "fallback_equal_honest_composition_threshold": ratio(-intercept, slope)}
    for label, f in SHARES:
        assigned = mixture(params, pB, f)
        chosen = mixture(params, params["pA"], f)
        prefix = "share_" + label + "_"
        for metric in MIXTURE_METRICS:
            result[prefix + metric] = assigned[metric]
            result[prefix + "chosen_" + metric] = chosen[metric]
            result[prefix + "assigned_minus_chosen_" + metric] = difference(assigned[metric], chosen[metric])
    return result


def extended_percentile(ordered, q):
    if len(ordered) == 0:
        return None, "no_valid_draws"
    position = (len(ordered) - 1) * q
    left = ordered[int(math.floor(position))]
    right = ordered[int(math.ceil(position))]
    fraction = position % 1
    if fraction == 0 or left == right:
        return float(left), "defined"
    if left == -math.inf and right == math.inf:
        return None, "opposite_infinite_endpoints"
    if left == -math.inf:
        return -math.inf, "defined_extended_real"
    if right == math.inf:
        return math.inf, "defined_extended_real"
    return float(np.quantile(ordered, q, method="linear")), "defined"


def quantiles(values):
    values = np.asarray(values, dtype=float).reshape(-1)
    good = values[~np.isnan(values)]
    ordered = np.sort(good)
    statuses = {}
    result = {}
    for name, q in [("lower", 0.025), ("median", 0.5), ("upper", 0.975)]:
        result[name], statuses[name] = extended_percentile(ordered, q)
    result.update({"invalid_draws": len(values) - len(good), "infinite_draws": int(np.isinf(good).sum()),
        "positive_infinite_draws": int(np.isposinf(good).sum()), "negative_infinite_draws": int(np.isneginf(good).sum()),
        "undefined_percentiles": sum(value is None for value in [result["lower"], result["median"], result["upper"]]), "percentile_status": statuses})
    return result


def summarize(point, draws):
    return {"point": float(np.asarray(point)), **quantiles(draws)}


def threshold_status(value):
    if not math.isfinite(value):
        return "undefined"
    return "below_zero" if value < 0 else "above_one" if value > 1 else "within_unit_interval"


def audits(point_params, draw_params, scenario):
    point = evaluate(point_params, scenario)["pB"]
    draws = evaluate(draw_params, scenario)["pB"]
    out = []
    for n in [20, 50, 100]:
        for rate in [0.01, 0.02, 0.05, 0.10, 0.20]:
            for strikes in [1, 2, 3]:
                out.append({"scenario": scenario["id"], "submissions": n, "audit_probability": rate, "strikes": strikes,
                    "exclusion_probability": summarize(binom.sf(strikes - 1, n, rate * point), binom.sf(strikes - 1, n, rate * draws))})
    return out


def numeric_tex(value, scale=1.0, precision=2):
    if value is None:
        return r"\mathrm{NA}"
    if value == "infinity":
        return r"\infty"
    if value == "minus_infinity":
        return r"-\infty"
    return f"{value * scale:.{precision}f}"


def run(input_root, prepared, output):
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(output)
    verify_inputs(input_root)
    prepared_manifest = inspect_prepared(prepared)
    matrix, clusters = component_matrix(prepared)
    inventory = json.loads((prepared / "inventory.json").read_text(encoding="utf-8"))
    assert len(clusters) == inventory["retained_analysis_union_exact_content_clusters"]
    point_components = matrix.sum(axis=0)
    point_params = parameters(point_components)
    historical = json.loads((input_root / "eval/v2/r6a_stream_results.json").read_text(encoding="utf-8"))
    for field, old in [("a2", "a2"), ("a1", "a1"), ("r0_source", "ar"), ("historical_pB", "pB")]:
        assert math.isclose(float(point_params[field]), historical["A2"][old], rel_tol=0, abs_tol=1e-12), field
    scenario_definitions = scenarios(point_params)
    output.mkdir(parents=True, exist_ok=True)
    weights = np.lib.format.open_memmap(output / "cluster_weights.npy", mode="w+", dtype=np.uint32, shape=(DRAWS, len(clusters)))
    components = np.empty((DRAWS, len(FIELDS)))
    rng = np.random.default_rng(SEED)
    for draw in range(DRAWS):
        counts = np.bincount(rng.integers(0, len(clusters), len(clusters)), minlength=len(clusters))
        weights[draw] = counts
        components[draw] = counts @ matrix
    weights.flush()
    del weights
    draw_params = parameters(components)
    component_summary = {field: summarize(value, draw_params[field]) for field, value in point_params.items()}
    scenario_results = []
    audit_results = []
    for scenario in scenario_definitions:
        point_metrics = evaluate(point_params, scenario)
        draw_metrics = evaluate(draw_params, scenario)
        metrics = {name: summarize(value, draw_metrics[name]) for name, value in point_metrics.items()}
        for name in ["fallback_equal_chosen_threshold", "fallback_equal_honest_burden_threshold", "fallback_equal_honest_composition_threshold"]:
            metrics[name]["point_status"] = threshold_status(float(point_metrics[name]))
        scenario_results.append({"scenario": scenario, "metrics": metrics})
        if scenario["family"] in ["historical_joint", "empirical_single_affine"] or scenario["id"] in ["CacheSingleZeroFallbackZero", "CacheSingleOneFallbackOne"]:
            audit_results.extend(audits(point_params, draw_params, scenario))
    save_jsonl(output / "cluster_membership.jsonl", clusters)
    save_jsonl(output / "cluster_components.jsonl", [{"cluster_index": index, "content_sha256": cluster["content_sha256"], **{name: float(matrix[index, j]) for j, name in enumerate(FIELDS)}} for index, cluster in enumerate(clusters)])
    save_jsonl(output / "bootstrap_components.jsonl", [{"draw": draw, **{name: float(components[draw, j]) for j, name in enumerate(FIELDS)}, "parameters": clean({name: value[draw] for name, value in draw_params.items()})} for draw in range(DRAWS)])
    results = {"parameters": clean(component_summary), "point_component_totals": dict(zip(FIELDS, point_components.tolist())),
        "fixed_source_anchors": {"single": {"value": float(point_params["a1"]), "numerator": float(point_components[FIELDS.index("a1_sum")]), "denominator": float(point_components[FIELDS.index("a1_n")])}, "fallback": {"value": float(point_params["r0_source"]), "numerator": float(point_components[FIELDS.index("random_sum")]), "denominator": float(point_components[FIELDS.index("random_n")])}},
        "interpretation": {"historical": "Joint empirical historical and empirical-single affine scenarios are distinct from the fully fixed two-parameter surface, including fixed numerical source anchors.", "finite_cache": "Completion of specified assigned-proposal response table; extremes are not population confidence bounds.", "bootstrap": "Conditional empirical content-cluster resampling; preserves cross-cohort overlap and does not include transport or missing-outcome uncertainty."}, "historical_original_binding": {"sha256": digest(input_root / "eval/v2/r6a_stream_results.json"), "original_A2": historical["A2"]}}
    save_json(output / "results.json", results)
    save_json(output / "inventory.json", inventory)
    save_jsonl(output / "scenarios.jsonl", clean(scenario_results))
    save_jsonl(output / "audits.jsonl", clean(audit_results))
    report = ["# Assigned-question sensitivity", "", "This retrospective analysis separates historical transport assumptions from a partially observed finite-cache policy. All uncertainty summaries condition on the declared fixed cache and observed cohort membership.", "", "| Quantity | Point | Conditional bootstrap 2.5th–97.5th percentiles |", "|---|---:|---:|"]
    for name in ["y2", "y1", "y0", "historical_pB", "lower", "upper", "wh", "ah", "pA"]:
        item = clean(component_summary[name])
        report.append(f"| {name} | {numeric_tex(item['point'], 100)}% | [{numeric_tex(item['lower'], 100)}, {numeric_tex(item['upper'], 100)}]% |")
    report.extend(["", "The cache lower and upper values are deterministic completion envelopes. Percentiles on those endpoints are separate empirical-resampling sensitivities, not a confidence interval covering unidentified policy performance.", "", f"The scenario records include errors per submission, retained composition, submission burden, chosen-question comparisons, raw equality thresholds and their feasibility status. Audit records propagate the same acceptance scenarios through the original idealized independent-strike model. The {inventory['excluded_honest_panel_unresolved']} omitted honest panels remain outside the retained target."])
    (output / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
    provenance = {"plan_sha256": digest(HERE / "analysis_plan.md"), "code_sha256": {name: digest(HERE / name) for name in ["records.py", "prepare.py", "analyze.py", "reporting.py"]}, "display_manifest_sha256": digest(HERE / "display_manifest.json"), "input_bindings_sha256": digest(HERE / "input_bindings.json"), "prepared_manifest_sha256": digest(prepared / "preparation_manifest.json"), "prepared_outputs": prepared_manifest["outputs"], "seed": SEED, "draws": DRAWS, "retained_analysis_union_cluster_count": len(clusters), "scheduled_union_cluster_count": inventory["scheduled_union_exact_content_clusters"], "field_order": FIELDS, "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "rng": "numpy.default_rng/PCG64", "percentile_method": {"finite_adjacent_endpoints": "numpy linear", "extended_real": "Exact order statistic at integer index; equal infinities retained; finite/infinite interpolation takes the infinite endpoint sign; interpolation between opposite infinities is undefined and separately counted."}, "automatic_retries": 0, "network_or_inference": False}
    save_json(output / "provenance.json", provenance)
    write_macros(output)
    save_json(output / "SUCCESS.json", {"status": "complete", "outputs": {path.name: {"sha256": digest(path), "bytes": path.stat().st_size} for path in sorted(output.iterdir()) if path.is_file()}})
    print(json.dumps({"status": "complete", "output_dir": str(output), "draws": DRAWS, "clusters": len(clusters)}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", type=Path, default=ROOT)
    parser.add_argument("--prepared-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        parser.error("Analysis execution requires --execute after the plan and code preflight.")
    run(args.input_root.resolve(), args.prepared_dir.resolve(), args.output_dir.resolve())


if __name__ == "__main__":
    main()
