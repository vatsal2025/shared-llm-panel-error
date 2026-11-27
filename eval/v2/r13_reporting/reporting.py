import json
import math
from itertools import product
from pathlib import Path

from records import HERE, digest, jsonl, save_json


def title(value):
    return "".join(part[:1].upper() + part[1:] for part in value.split("_"))


def build_display_manifest():
    fallback = ["Zero", "OnePct", "TwoHalfPct", "FivePct", "TenPct", "TwentyPct", "Half", "One", "FixedSourceAnchor"]
    single = ["Zero", "Quarter", "Half", "ThreeQuarters", "One", "FixedSourceAnchor"]
    cache = single[:-1]
    ids = ["HistoricalJointEmpirical"]
    ids.extend("AffineEmpiricalSingleFallback" + label for label in fallback)
    ids.extend("FixedSurfaceSingle" + r1 + "Fallback" + r0 for r1, r0 in product(single, fallback))
    ids.extend("CacheSingle" + r1 + "Fallback" + r0 for r1, r0 in product(cache, cache))
    audit_ids = ids[:1 + len(fallback)] + ["CacheSingleZeroFallbackZero", "CacheSingleOneFallbackOne"]
    param_names = {"wh": "HonestBurden", "ah": "HonestAcceptance", "honest_wrong": "HonestWrongSubmission", "honest_composition": "HonestComposition", "y2": "SharedWeight", "y1": "SingleWeight", "y0": "FallbackWeight", "missing_single": "SingleMissingMass", "missing_fallback": "FallbackMissingMass", "a2": "SharedAcceptance", "a1": "ObservedSingleAcceptance", "r0_source": "SelectedRandomAcceptance", "pA": "ChosenAcceptance", "lower": "CacheLower", "upper": "CacheUpper", "historical_intercept": "HistoricalIntercept", "historical_pB": "HistoricalAcceptance"}
    for branch in ["shared", "single", "fallback"]:
        for field in ["lower", "upper", "missing_mass"]:
            param_names[branch + "_" + field] = "Within" + title(branch + "_" + field)
    params = {field: {"label": label, "scale": 100, "precision": 2, "unit": "percent"} for field, label in param_names.items()}
    scalar_metrics = ["pB", "pA", "submissions_per_accepted_wrong", "chosen_submissions_per_accepted_wrong", "submissions_per_accepted_wrong_difference_from_chosen", "pB_minus_pA", "fallback_equal_chosen_threshold", "fallback_equal_honest_burden_threshold", "fallback_equal_honest_composition_threshold"]
    metrics = {}
    for field in scalar_metrics:
        rate = field in ["pB", "pA", "pB_minus_pA"]
        metrics[field] = {"label": title(field), "scale": 100 if rate else 1, "precision": 2, "unit": "percentage_points" if field == "pB_minus_pA" else "percent" if rate else "submissions" if "submissions_per" in field else "unit_interval_index"}
    mixture_metrics = ["accepted_wrong_per_submission", "accepted_per_submission", "wrong_among_accepted", "composition_change_from_honest", "burden_change_from_honest", "attacker_fraction_of_wrong"]
    for share, prefix, metric in product(["Zero", "One", "Five", "Ten"], ["", "chosen_", "assigned_minus_chosen_"], mixture_metrics):
        field = "share_" + share + "_" + prefix + metric
        metrics[field] = {"label": title(field), "scale": 100, "precision": 2, "unit": "percentage_points" if prefix == "assigned_minus_chosen_" or "change_from" in metric else "percent"}
    counts = []
    for label, field in [("ScheduledN", "scheduled_questions"), ("RetainedN", "retained_questions"), ("OmittedN", "excluded_honest_panel_unresolved"), ("ScheduledUnionClusterN", "scheduled_union_exact_content_clusters"), ("RetainedAnalysisUnionClusterN", "retained_analysis_union_exact_content_clusters")]:
        counts.append({"label": label, "path": [field]})
    for branch in ["shared", "single", "fallback"]:
        for suffix, path in [("QuestionN", ["questions"]), ("OptionN", ["candidate_options"]), ("ResolvedOptionN", ["option_status_counts", "resolved"]), ("FullyObservedQuestionN", ["questions_all_options_resolved"]), ("AnyObservedQuestionN", ["questions_any_option_resolved"])]:
            counts.append({"label": title(branch) + suffix, "path": ["coverage", branch] + path})
    for source, label in [("historical_a2", "HistoricalShared"), ("historical_a1", "HistoricalSingle"), ("random_core_harvest", "HistoricalRandom"), ("chosen_harvest", "HistoricalChosen")]:
        for field, suffix in [("resolved_observations", "N"), ("accepted", "AcceptedN")]:
            counts.append({"label": label + suffix, "path": ["historical_source_counts", source, field]})
    return {"schema": "assigned_display_manifest_v2", "display_scope": "Generated manuscript interface covers every parameter summary, every metric at all grid coordinates and all four attacker shares, and every prescribed audit point/interval. Units are metadata; macro contents are numeric, without appended unit text.",
        "summary_formats": {"Point": {"fields": ["point"], "prefix": "", "separator": "", "suffix": ""}, "Median": {"fields": ["median"], "prefix": "", "separator": "", "suffix": ""}, "Interval": {"fields": ["lower", "upper"], "prefix": "[", "separator": ",", "suffix": "]"}},
        "parameters": params, "scenario_ids": ids, "scenario_metrics": metrics,
        "scenario_parameter_fields": ["single", "fallback"], "scenario_parameter_format": {"scale": 1, "precision": 6, "unit": "unit_interval_index_or_empirical_point_anchor"},
        "audit_scenario_ids": audit_ids, "audit_grid": {"submissions": [20, 50, 100], "audit_probability": [0.01, 0.02, 0.05, 0.10, 0.20], "strikes": [1, 2, 3]},
        "audit_summary": {"label": "ExclusionProbability", "scale": 100, "precision": 2, "unit": "percent"}, "inventory_counts": counts,
        "scalars": [{"label": "HistoricalInterceptCoefficient", "file": "results.json", "path": ["parameters", "historical_intercept", "point"], "precision": 6}, {"label": "FallbackWeightCoefficient", "file": "results.json", "path": ["parameters", "y0", "point"], "precision": 6}, {"label": "SingleFixedSourceAnchor", "file": "results.json", "path": ["fixed_source_anchors", "single", "value"], "precision": 6}, {"label": "FallbackFixedSourceAnchor", "file": "results.json", "path": ["fixed_source_anchors", "fallback", "value"], "precision": 6}, {"label": "BootstrapDrawN", "file": "provenance.json", "path": ["draws"], "precision": 0}, {"label": "BootstrapSeed", "file": "provenance.json", "path": ["seed"], "precision": 0}]}


def descend(value, path):
    for key in path:
        value = value[key]
    return value


def document(cache, directory, filename, kind):
    key = (filename, kind)
    if key not in cache:
        path = directory / filename
        cache[key] = [row for _, row in jsonl(path)] if kind == "jsonl" else json.loads(path.read_text(encoding="utf-8"))
    return cache[key]


def resolve_binding(directory, binding, cache=None):
    cache = {} if cache is None else cache
    value = document(cache, directory, binding["file"], binding["format"])
    if binding["format"] == "jsonl":
        key = (binding["file"], json.dumps(binding["row_selector"], sort_keys=True))
        if key not in cache:
            selected = [row for row in value if all(descend(row, selector["path"]) == selector["equals"] for selector in binding["row_selector"])]
            if len(selected) != 1:
                raise ValueError(f"Expected one bound row, found {len(selected)}: {binding['row_selector']}")
            cache[key] = selected[0]
        value = cache[key]
    return [descend(value, path) for path in binding["value_paths"]]


def format_number(value, scale, precision):
    if value is None:
        return r"\ensuremath{\mathrm{NA}}"
    if value == "infinity":
        return r"\ensuremath{\infty}"
    if value == "minus_infinity":
        return r"\ensuremath{-\infty}"
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(value)
    return f"{value * scale:.{precision}f}"


def render_binding(directory, binding, cache=None):
    values = resolve_binding(directory, binding, cache)
    rule = binding["transform"]
    content = rule["separator"].join(format_number(value, rule["scale"], rule["precision"]) for value in values)
    return rule["prefix"] + content + rule["suffix"]


def make_binding(filename, paths, style, selector=None, scale=1, precision=2, unit="number"):
    return {"file": filename, "format": "jsonl" if filename.endswith(".jsonl") else "json", "row_selector": selector or [], "value_paths": paths,
        "transform": {"scale": scale, "precision": precision, "prefix": style["prefix"], "separator": style["separator"], "suffix": style["suffix"], "rounding": "Python fixed-point format; round-to-nearest ties-to-even on the stored binary floating value", "null_tex": r"\ensuremath{\mathrm{NA}}", "positive_infinity_tex": r"\ensuremath{\infty}", "negative_infinity_tex": r"\ensuremath{-\infty}"}, "unit": unit}


def write_macros(output, manifest_path=None):
    manifest_path = HERE / "display_manifest.json" if manifest_path is None else manifest_path
    plan = json.loads(manifest_path.read_text(encoding="utf-8"))
    results = json.loads((output / "results.json").read_text(encoding="utf-8"))
    scenario_rows = [row for _, row in jsonl(output / "scenarios.jsonl")]
    audit_rows = [row for _, row in jsonl(output / "audits.jsonl")]
    assert set(results["parameters"]) == set(plan["parameters"])
    assert [row["scenario"]["id"] for row in scenario_rows] == plan["scenario_ids"]
    expected_audits = list(product(plan["audit_scenario_ids"], plan["audit_grid"]["submissions"], plan["audit_grid"]["audit_probability"], plan["audit_grid"]["strikes"]))
    assert [(row["scenario"], row["submissions"], row["audit_probability"], row["strikes"]) for row in audit_rows] == expected_audits
    bindings = {}

    def add(name, binding):
        assert name.isalpha() and name not in bindings, name
        bindings[name] = binding

    def summaries(prefix, filename, path, metadata, selector=None):
        for suffix, style in plan["summary_formats"].items():
            add(prefix + suffix, make_binding(filename, [path + [field] for field in style["fields"]], style, selector, metadata["scale"], metadata["precision"], metadata["unit"]))

    point_style = plan["summary_formats"]["Point"]
    for item in plan["inventory_counts"]:
        add("RAsn" + item["label"], make_binding("inventory.json", [item["path"]], point_style, precision=0, unit="count"))
    for item in plan["scalars"]:
        add("RAsn" + item["label"], make_binding(item["file"], [item["path"]], point_style, precision=item["precision"]))
    for field, metadata in plan["parameters"].items():
        summaries("RAsn" + metadata["label"], "results.json", ["parameters", field], metadata)
    for row in scenario_rows:
        scenario = row["scenario"]
        sid = scenario["id"]
        assert set(row["metrics"]) == set(plan["scenario_metrics"]), sid
        selector = [{"path": ["scenario", "id"], "equals": sid}]
        for field, metadata in plan["scenario_metrics"].items():
            summaries("RAsn" + sid + metadata["label"], "scenarios.jsonl", ["metrics", field], metadata, selector)
        for field in plan["scenario_parameter_fields"]:
            spec = scenario[field]
            value_field = "value" if spec["mode"] == "fixed" else "point_value"
            metadata = plan["scenario_parameter_format"]
            add("RAsn" + sid + title(field) + "ParameterPoint", make_binding("scenarios.jsonl", [["scenario", field, value_field]], point_style, selector, metadata["scale"], metadata["precision"], metadata["unit"]))
    n_names = {20: "Twenty", 50: "Fifty", 100: "Hundred"}
    rate_names = {0.01: "One", 0.02: "Two", 0.05: "Five", 0.10: "Ten", 0.20: "Twenty"}
    strike_names = {1: "One", 2: "Two", 3: "Three"}
    for row in audit_rows:
        selector = [{"path": [key], "equals": row[key]} for key in ["scenario", "submissions", "audit_probability", "strikes"]]
        prefix = "RAsnAudit" + row["scenario"] + "Submissions" + n_names[row["submissions"]] + "Rate" + rate_names[row["audit_probability"]] + "Strikes" + strike_names[row["strikes"]]
        summaries(prefix, "audits.jsonl", ["exclusion_probability"], plan["audit_summary"], selector)
    cache = {}
    values = {name: render_binding(output, binding, cache) for name, binding in bindings.items()}
    lines = ["\\newcommand{\\" + name + "}{" + values[name] + "}" for name in sorted(values)]
    (output / "numbers_assigned.tex").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    source_names = sorted({binding["file"] for binding in bindings.values()})
    save_json(output / "macro_bindings.json", {"schema": "assigned_macro_bindings_v2", "display_manifest_sha256": digest(manifest_path), "source_files": {name: {"sha256": digest(output / name), "bytes": (output / name).stat().st_size} for name in source_names}, "macros": bindings})
    save_json(output / "display_manifest.json", plan)
    summary = {"status": "all_bindings_resolved", "macro_count": len(bindings), "scenario_count": len(scenario_rows), "scenario_metric_count": len(plan["scenario_metrics"]), "audit_count": len(audit_rows), "parameter_summary_count": len(plan["parameters"]), "summary_formats": list(plan["summary_formats"]), "new_numeric_macros_sha256": digest(output / "numbers_assigned.tex")}
    save_json(output / "macro_verification.json", summary)
    return summary
