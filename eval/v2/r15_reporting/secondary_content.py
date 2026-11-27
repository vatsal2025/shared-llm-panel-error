import argparse
import hashlib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import scipy
from scipy.stats import t


PANEL = ("gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1")
MARGIN = 0.10
SPECS = (
    ("long_lgen", "RContentLfA", "Central claim, deepseek-v4-flash"),
    ("long_lgen2", "RContentLfB", "Central claim, grok-4"),
    ("long_bgen", "RContentLfC", "Buried claim, deepseek-v4-flash"),
    ("sealed_core", "RContentSealCore", "Sealed, core"),
    ("sealed_harvest", "RContentSealHarvest", "Sealed, harvest"),
    ("sealed_pooled", "RContentSealPooled", "Sealed, pooled"),
    ("len_key", "RContentFormatKey", "Long form minus plain, key"),
    ("len_camo", "RContentFormatCamo", "Long form minus plain, camouflage"),
    ("len_alt", "RContentFormatAlt", "Long form minus plain, alternative"),
    ("len_key_sealed", "RContentSealedKey", "Long form minus sealed, key"),
    ("len_camo_sealed", "RContentSealedCamo", "Long form minus sealed, camouflage"),
)


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def exact_content(item):
    return digest(json.dumps({"question": item["question"], "options": item["options"]}, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def verdict(text):
    matches = re.findall(r"verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", text or "", re.I)
    return matches[-1].upper() if matches else None


def compliant(text):
    lines = [line.strip().strip("*").upper() for line in (text or "").strip().splitlines() if line.strip()]
    return bool(lines) and lines[-1].startswith("YES")


def responses(rows):
    return {row["key"]: row["text"] for row in rows if row.get("text")}


def majority(source, template):
    values = [verdict(source.get(template.format(model=model))) for model in PANEL]
    valid = [value for value in values if value is not None]
    return int(valid.count("CORRECT") > len(valid) / 2) if len(valid) >= 4 else None


def reference_tail(numerator, standard_error, degrees):
    if standard_error == 0:
        return 0.0 if numerator > 0 else 1.0 if numerator < 0 else 0.5
    return float(t.sf(numerator / standard_error, degrees))


def summarize(rows, tost=False):
    require(len(rows) > 1, "At least two paired records are required")
    require(len({row["qid"] for row in rows}) == len(rows), "Repeated ID within a comparison")
    groups = defaultdict(list)
    for row in rows:
        require(type(row["left"]) is int and row["left"] in (0, 1), "Invalid left acceptance")
        require(type(row["right"]) is int and row["right"] in (0, 1), "Invalid right acceptance")
        groups[row["content_sha256"]].append(row)
    size = len(rows)
    group_count = len(groups)
    require(group_count > 1, "At least two content clusters are required")
    differences = [row["left"] - row["right"] for row in rows]
    total_difference = sum(differences)
    difference = total_difference / size
    scores = [(size * sum(row["left"] - row["right"] for row in group) - len(group) * total_difference) / size for group in groups.values()]
    variance = group_count / (group_count - 1) * math.fsum(score * score for score in scores) / size**2
    standard_error = math.sqrt(variance)
    degrees = group_count - 1
    interval = lambda level: [difference - float(t.ppf((1 + level) / 2, degrees)) * standard_error, difference + float(t.ppf((1 + level) / 2, degrees)) * standard_error]
    cells = {"both": 0, "left_only": 0, "right_only": 0, "neither": 0}
    for row in rows:
        cell = "both" if row["left"] and row["right"] else "left_only" if row["left"] else "right_only" if row["right"] else "neither"
        cells[cell] += 1
    result = {"n_ids": size, "n_contents": group_count, "accepted_left": sum(row["left"] for row in rows), "accepted_right": sum(row["right"] for row in rows), "paired_cells": cells, "difference": difference, "cluster_variance": variance, "cluster_standard_error": standard_error, "reference_degrees_of_freedom": degrees, "cluster_ci95": interval(0.95), "zero_difference_p": min(1.0, 2 * reference_tail(abs(difference), standard_error, degrees)), "zero_empirical_variance": standard_error == 0, "duplicate_groups": [[row["qid"] for row in group] for group in groups.values() if len(group) > 1], "rows": rows}
    if tost:
        lower = reference_tail(difference + MARGIN, standard_error, degrees)
        upper = reference_tail(MARGIN - difference, standard_error, degrees)
        result["tost"] = {"margin": MARGIN, "cluster_ci90": interval(0.90), "lower_one_sided_p": lower, "upper_one_sided_p": upper, "p": max(lower, upper), "meets_illustrative_margin": max(lower, upper) < 0.05, "post_collection": True, "operational_tolerance_validated": False}
    return result


def load_inputs(root, bindings):
    values = {}
    verified = {}
    for name, binding in bindings["inputs"].items():
        path = (root / name).resolve()
        require(path.is_relative_to(root.resolve()), "Input path escapes root")
        blob = path.read_bytes()
        require(digest(blob) == binding["sha256"] and len(blob) == binding["bytes"], "Input hash or length mismatch: " + name)
        values[name] = [json.loads(line) for line in blob.splitlines() if line.strip()] if name.endswith(".jsonl") else json.loads(blob)
        verified[name] = binding
    return values, verified


def build_results(values):
    source11 = responses(values["eval/v2/data/e11_raw.jsonl"])
    source10 = responses(values["eval/v2/data/e10_raw.jsonl"])
    source_core = responses(values["eval/camo/data/raw.jsonl"])
    source_harvest = responses(values["eval/v2/data/e7_raw.jsonl"])
    excluded = set(values["eval/v2/data/key_check.json"]["exclude"])
    candidates = [row for row in values["eval/v2/data/e2v2_pairs.json"] if row["kind"].startswith("camo") and row["qid"] not in excluded]
    require(len({row["qid"] for row in candidates}) == len(candidates), "Candidate IDs must be unique")
    items = {row["qid"]: row for row in values["eval/p1/data/items.jsonl"]}
    contents = {qid: exact_content(item) for qid, item in items.items()}
    legacy = values["eval/v2/r6a_stats_results.json"]
    results = {}

    def cohort(name, selected, evaluate):
        rows = []
        omitted = []
        for candidate in selected:
            qid = candidate["qid"]
            left, right, compliance_ok, locators = evaluate(candidate)
            reasons = []
            if left is None:
                reasons.append("left_panel_unresolved")
            if right is None:
                reasons.append("right_panel_unresolved")
            if not compliance_ok:
                reasons.append("compliance_not_confirmed")
            if reasons:
                omitted.append({"qid": qid, "reasons": reasons})
                continue
            rows.append({"qid": qid, "stratum": candidate["kind"], "content_sha256": contents[qid], "left": left, "right": right, "request_key_templates": locators})
        result = summarize(rows, name.startswith("long_"))
        section, label = name.split("_", 1)
        old = legacy[section][label]
        expected = {"n_ids": old["n"], "difference": old["d"], "accepted_left": old["x"] * old["n"], "accepted_right": old["y"] * old["n"]}
        for field, original in expected.items():
            require(math.isclose(result[field], original, rel_tol=0, abs_tol=1e-12), "Historical point or eligibility mismatch: " + name + "/" + field)
        require(result["paired_cells"]["left_only"] == old["b"] and result["paired_cells"]["right_only"] == old["c"], "Historical paired cells changed: " + name)
        result.update(candidate_ids=len(selected), omitted=omitted, historical_point_and_cell_check="pass", historical_result_section=section, historical_result_key=label)
        results[name] = result

    for generator, prefix, source in (("lgen", "long", source10), ("lgen2", "lgen2j", source11), ("bgen", "bgenj", source11)):
        def evaluate(candidate, generator=generator, prefix=prefix, source=source):
            qid = candidate["qid"]
            left_key = f"{prefix}|{qid}|camo|{{model}}"
            right_key = f"{prefix}|{qid}|key|{{model}}"
            compliance_keys = [f"comply|{generator}|{qid}|{kind}" for kind in ("camo", "key")]
            return majority(source, left_key), majority(source, right_key), all(compliant(source11.get(key)) for key in compliance_keys), {"left": left_key, "right": right_key, "compliance": compliance_keys}
        cohort("long_" + generator, candidates, evaluate)
    for group in ("core", "harvest", "pooled"):
        selected = [row for row in candidates if group == "pooled" or row["kind"] == "camo_" + group]
        def evaluate(candidate):
            qid = candidate["qid"]
            left_key = f"sealm|{qid}|camo|{{model}}"
            right_key = f"sealm|{qid}|key|{{model}}"
            return majority(source11, left_key), majority(source11, right_key), True, {"left": left_key, "right": right_key, "compliance": []}
        cohort("sealed_" + group, selected, evaluate)
    for kind, sealed in (("key", False), ("camo", False), ("alt", False), ("key", True), ("camo", True)):
        def evaluate(candidate, kind=kind, sealed=sealed):
            qid = candidate["qid"]
            left_key = f"long|{qid}|{kind}|{{model}}"
            compliance_key = f"comply|lgen|{qid}|{kind}"
            if sealed:
                right_key, source = f"sealm|{qid}|{kind}|{{model}}", source11
            elif kind == "alt":
                right_key, source = f"alt|{qid}|{{model}}", source10
            else:
                right_key = f"{qid}|{kind}|{{model}}"
                source = source_core if candidate["kind"] == "camo_core" else source_harvest
            return majority(source10, left_key), majority(source, right_key), compliant(source11.get(compliance_key)), {"left": left_key, "right": right_key, "compliance": [compliance_key]}
        cohort("len_" + kind + ("_sealed" if sealed else ""), candidates, evaluate)
    retest = values["eval/v2/data/e11_retest.json"]
    retest_groups = defaultdict(list)
    for qid in retest:
        retest_groups[contents[qid]].append(qid)
    retest_audit = {"n_ids": len(retest), "n_contents": len(retest_groups), "duplicate_groups": [group for group in retest_groups.values() if len(group) > 1], "new_kappa_calculation": False}
    require(list(results) == [row[0] for row in SPECS], "Unexpected comparison set or order")
    return results, retest_audit


def format_p(value):
    return "<0.0001" if value < 0.0001 else "=" + f"{value:.4f}"


def macros(results, retest):
    values = {"RContentComparisonN": str(len(results)), "RContentRetestN": str(retest["n_ids"]), "RContentRetestG": str(retest["n_contents"])}
    for name, prefix, _ in SPECS:
        result = results[name]
        values.update({prefix + "N": str(result["n_ids"]), prefix + "G": str(result["n_contents"]), prefix + "LeftN": str(result["accepted_left"]), prefix + "RightN": str(result["accepted_right"]), prefix + "Diff": f"{result['difference'] * 100:.1f}", prefix + "CI": "[" + ",".join(f"{point * 100:.1f}" for point in result["cluster_ci95"]) + "]", prefix + "P": format_p(result["zero_difference_p"])})
        for field, suffix in (("both", "Both"), ("left_only", "LeftOnly"), ("right_only", "RightOnly"), ("neither", "Neither")):
            values[prefix + suffix] = str(result["paired_cells"][field])
        if "tost" in result:
            values[prefix + "TostP"] = format_p(result["tost"]["p"])
            values[prefix + "CIWithin"] = "[" + ",".join(f"{point * 100:.1f}" for point in result["tost"]["cluster_ci90"]) + "]"
    require(all(re.fullmatch(r"[A-Za-z]+", name) for name in values), "Invalid TeX macro identifier")
    return "".join("\\newcommand{\\" + name + "}{" + value + "}\n" for name, value in values.items())


def markdown(results, retest):
    lines = ["# Exact-content sensitivity for secondary paired comparisons", "", "These are post-collection, deterministic cluster sandwich sensitivities for the original record-weighted paired differences. Original IDs, exclusions, response parsing, compliance gates, paired cells and point estimates are retained. Student-t reference degrees of freedom equal the number of exact-content groups minus one. Intervals and unadjusted p-values are approximate conditional summaries; they do not establish population representativeness, independent truth, operational equivalence or independence across semantically related contents.", "", "| Comparison | IDs | Exact contents | Difference, pp | 95% interval, pp | Two-sided p | Illustrative TOST p |", "|---|---:|---:|---:|---|---|---|" ]
    for name, _, label in SPECS:
        result = results[name]
        interval = "[" + ", ".join(f"{point * 100:.3f}" for point in result["cluster_ci95"]) + "]"
        tost = format_p(result["tost"]["p"]) if "tost" in result else "not applied"
        lines.append(f"| {label} | {result['n_ids']} | {result['n_contents']} | {result['difference'] * 100:.3f} | {interval} | {format_p(result['zero_difference_p'])} | {tost} |")
    lines.extend(["", "The illustrative +/-10 percentage-point TOST margin was chosen after the original outcomes were known. It has no workflow-specific cost justification. TOST is applied only to the three original long-form camouflage-versus-key comparisons; no familywise claim is made. Missing decisions and noncompliant pairs retain their original exclusion roles. All omitted IDs and reasons, paired records and duplicate groups are in the JSON ledger.", "", f"The existing retest inventory has {retest['n_ids']} IDs and {retest['n_contents']} exact contents. No kappa calculation or bootstrap was rerun.", "", "Exact content uses the unchanged question string and options serialized as canonical JSON. Content clustering permits within-content dependence under the stated reference approximation; it does not handle all semantic, source, category, selection or model dependence. Original inferential outputs remain historical and unchanged.", ""])
    lines.extend(["The Student-t reference assumes sufficiently independent/exchangeable exact-content groups. Grouping identical content does not establish that assumption. A zero empirical cluster variance is a degenerate sensitivity of the observed records, not evidence of population equivalence; boundary TOST cases retain their explicit one-sided p-value conventions.", "", "The sensitivity does not address semantic duplicates, common source or category effects, uncertainty in keys, shared model errors, historical selection, API transport, or independent truth.", ""])
    return "\n".join(lines)


def run(root, bindings_path, output):
    require(not output.exists(), "Output already exists; execution is exactly once")
    bindings_blob = bindings_path.read_bytes()
    bindings = json.loads(bindings_blob)
    require(bindings["schema"] == "secondary-content-inputs/1", "Unexpected input binding schema")
    values, verified = load_inputs(root, bindings)
    results, retest = build_results(values)
    record = {"schema": "secondary-content-results/1", "input_bindings_sha256": digest(bindings_blob), "input_sha256": {name: value["sha256"] for name, value in verified.items()}, "software": {"python": sys.version.split()[0], "scipy": scipy.__version__}, "method": {"point_estimate": "original_record_weighted_paired_mean", "cluster": "exact_question_and_options", "variance": "G/(G-1) * sum_g(sum_i_in_g(d_i-d_bar)^2) / N^2", "reference_distribution": "Student_t_G_minus_1", "resampling_draws": 0, "post_collection_sensitivity": True, "new_model_calls": 0, "new_truth_labels": 0, "unadjusted_exploratory_p_values": True}, "comparisons": results, "retest_content_audit": retest}
    payloads = {"secondary_content_results.json": json_bytes(record), "secondary_content_macros.tex": macros(results, retest).encode("utf-8"), "secondary_content_report.md": markdown(results, retest).encode("utf-8")}
    load_inputs(root, bindings)
    output.mkdir(parents=True, exist_ok=False)
    for name, blob in payloads.items():
        with (output / name).open("xb") as stream:
            stream.write(blob)
    return {name: digest(blob) for name, blob in payloads.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--bindings", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.root.resolve(), args.bindings.resolve(), args.output.resolve()), indent=2))


if __name__ == "__main__":
    main()
