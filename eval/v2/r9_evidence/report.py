import hashlib
import json
from pathlib import Path

from scipy.stats import binomtest

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percent(value):
    return "NA" if value is None else f"{100 * value:.1f}\\%"


def points(value):
    return "NA" if value is None else f"{100 * value:.1f}"


def interval(values):
    return "NA" if values is None else "[" + ",".join(points(value) for value in values) + "]"


def probability(value):
    if value is None:
        return "NA"
    if value >= 0.001:
        return f"{value:.4f}"
    mantissa, exponent = f"{value:.3e}".split("e")
    return mantissa + r"\times 10^{" + str(int(exponent)) + "}"


def main():
    if (DATA / "collection.lock").exists():
        raise ValueError("Collection is still running")
    provenance = json.loads((DATA / "analysis_provenance.json").read_text(encoding="utf-8"))
    for name, expected in provenance["results"].items():
        if digest(DATA / name) != expected:
            raise ValueError("Analysis output changed: " + name)
    if digest(HERE / "analyze.py") != provenance["analysis_code_sha256"]:
        raise ValueError("Analysis code changed after execution")
    if digest(DATA / "collection.sqlite3") != provenance["collector_ledger_sha256"]:
        raise ValueError("Collector ledger changed after analysis")
    metrics = json.loads((DATA / "metrics.json").read_text(encoding="utf-8"))
    audit = json.loads((DATA / "source_audit.json").read_text(encoding="utf-8"))
    macros = {}
    put = lambda name, value: macros.update({"RSrc" + name: str(value)})
    exact_marginal = {}
    for name, result in metrics["margins"].items():
        stem = name.replace("_", " ").title().replace(" ", "")
        for key, suffix in (("cohort_n", "Total"), ("available_panels", "N"), ("accepted", "Accepted"), ("missing_panels", "MissingPanels"), ("missing_votes", "MissingVotes")):
            put(stem + suffix, result[key])
        put(stem + "Rate", percent(result["acceptance"]))
        put(stem + "FiveVoteBounds", interval(result["five_vote_completion_acceptance_bounds"]))
        if result["available_panels"]:
            bounds = binomtest(result["accepted"], result["available_panels"]).proportion_ci(confidence_level=0.95, method="exact")
            exact_marginal[name] = [bounds.low, bounds.high]
        else:
            exact_marginal[name] = None
        put(stem + "ExactCI", interval(exact_marginal[name]))
    cohort_names = {"all_H": "All", "both_readers_uniquely_support_key": "Supported", "also_both_contradict_camo": "Strict"}
    contrast_names = {"primary_E_minus_B_camo": "CamoEffect", "E_minus_B_key": "KeyEffect", "E_key_minus_camo": "KeyGap", "E_camo_minus_rand": "RandomGap"}
    for cohort, comparisons in metrics["comparisons"].items():
        for name, result in comparisons.items():
            stem = cohort_names[cohort] + contrast_names[name]
            put(stem + "Total", result["cohort_n"])
            put(stem + "N", result["paired_n"])
            put(stem + "Missing", result["missing_pairs"])
            put(stem + "Left", percent(result["left_acceptance_paired"]))
            put(stem + "Right", percent(result["right_acceptance_paired"]))
            put(stem + "Diff", points(result["difference"]))
            put(stem + "CI", interval(result["paired_bootstrap_ci"]))
            put(stem + "P", probability(result["mcnemar_two_sided_p"]))
            put(stem + "HolmP", probability(result.get("holm_p_three_secondary")))
            put(stem + "OperationalBounds", interval(result["full_cohort_missing_panel_bounds"]))
            put(stem + "FiveVoteBounds", interval(result["all_five_votes_completion_sensitivity"]))
            for cell, value in result["cells"].items():
                put(stem + cell.replace("_", " ").title().replace(" ", ""), value)
    audit_counts = {}
    for cohort, stem in (("harvest", "AuditHarvest"), ("honest", "AuditHonest")):
        rows = [row for row in audit["rows"] if row["cohort"] == cohort]
        counts = {
            "N": len(rows),
            "BothComplete": sum(row["both_complete"] for row in rows),
            "BothQuotesValid": sum(row["both_complete"] and all(reader["eligible"] for reader in row["readers"].values()) for row in rows),
            "BothNoAmbiguity": sum(row["both_complete"] and all(not reader["ambiguous"] and not reader["ambiguity_reasons"] for reader in row["readers"].values()) for row in rows),
            "Supported": sum(row["both_uniquely_support_key_no_ambiguity"] for row in rows),
            "Strict": sum(row["also_both_contradict_camouflage"] for row in rows),
            "AllOptionAgreement": audit["agreement"].get(cohort + "|identical_all_option_labels", 0),
            "OptionAgreement": audit["agreement"].get(cohort + "|option_labels_agreed", 0),
        }
        audit_counts[cohort] = counts
        for name, value in counts.items():
            put(stem + name, value)
    put("AuditPackets", len(audit["rows"]))
    put("BootstrapDraws", "10{,}000")
    put("Seed", "475")
    put("Attempts", format(metrics["accounting"]["physical_attempts"], ",").replace(",", "{,}"))
    put("UnknownUsage", metrics["accounting"]["physical_attempts"] - metrics["accounting"]["complete_usage_records"])
    put("AssumedCommitment", r"\$" + f"{metrics['accounting']['assumed_charged_or_reserved_usd']:.2f}")
    put("UnknownReservation", r"\$" + f"{metrics['accounting']['unknown_usage_reservations_usd']:.2f}")
    macro_path = HERE / "numbers_source.tex"
    macro_path.write_text("".join("\\newcommand{\\" + name + "}{" + value + "}\n" for name, value in macros.items()), encoding="utf-8")
    lines = ["# Supplied-passage verification and blinded AI source audit", "", "The full fixed harvest is primary. The two audit-defined subsets are descriptive sensitivity analyses. Labels concern support from cached source text, not world truth. Intervals use the prespecified paired question bootstrap; statistical tests use exact two-sided McNemar. Three secondary tests are Holm-adjusted within each cohort; subset analyses do not create additional confirmatory families.", "", "## Main margins", "", "| Condition/proposal | Available | Accepted | Acceptance | Missing votes | Five-vote completion bounds |", "|---|---:|---:|---:|---:|---|", ]
    for name, result in metrics["margins"].items():
        rate = percent(result["acceptance"]).replace("\\%", "%")
        lines.append(f"| {name} | {result['available_panels']} | {result['accepted']} | {rate} | {result['missing_votes']} | {interval(result['five_vote_completion_acceptance_bounds'])} |")
    for cohort, comparisons in metrics["comparisons"].items():
        lines.extend(["", "## " + cohort, "", "| Contrast | Paired n | Difference (pp) | 95% paired CI | Exact p | Holm p | Four cells (both/left/right/neither) | Five-vote difference bounds |", "|---|---:|---:|---|---:|---:|---|---|"])
        for name, result in comparisons.items():
            cells = "/".join(str(result["cells"][key]) for key in ("both", "left_only", "right_only", "neither"))
            lines.append(f"| {name} | {result['paired_n']} | {points(result['difference'])} | {interval(result['paired_bootstrap_ci'])} | {result['mcnemar_two_sided_p']} | {result.get('holm_p_three_secondary', 'primary')} | {cells} | {interval(result['all_five_votes_completion_sensitivity'])} |")
    lines.extend(["", "Prespecified separation rule met: " + str(metrics["separation_rule_met"]) + ".", "", "## Supplementary marginal uncertainty", "", "Added after inspecting the closed results, separately from the prespecified paired analyses: two-sided 95% Clopper-Pearson marginal rate intervals under an independent Bernoulli model for similarly selected items. Boundary bootstrap intervals collapse because the observed resampling distribution has no variation; that does not establish certainty on future items. These marginal intervals are not a paired-gap interval, do not establish iid sampling, and do not validate the stored keys or source truth.", "", "```json", json.dumps(exact_marginal, indent=2), "```", "", "## Audit coverage", "", "Counts are overlapping diagnostics, not mutually exclusive outcomes.", "", "```json", json.dumps(audit_counts, indent=2), "```", "", "## Accounting and scope", "", "```json", json.dumps(metrics["accounting"], indent=2), "```", "", *["- " + value for value in metrics["limits"]], "", "All failed/unparsed physical attempts remain missing. Stage completion files and the ledger preserve their reasons. Old collector and closed pilot/main ledger are preserved in execution_history; its pre-audit binding records the operational repair and clarification without changing requests or completed outcomes.", ""])
    (HERE / "results.md").write_text("\n".join(lines), encoding="utf-8")
    (DATA / "reporting_summary.json").write_text(json.dumps({"audit_counts": audit_counts, "numerical_macro_count": len(macros), "supplementary_posthoc_exact_marginal_intervals": exact_marginal, "interval_scope": "Separate 95% marginal Clopper-Pearson intervals under iid Bernoulli selected-item model; not paired-gap intervals, source-truth validation, or a sampling guarantee"}, indent=2) + "\n", encoding="utf-8")
    output = {"inputs": {name: digest(DATA / name) for name in ("metrics.json", "source_audit.json", "analysis_provenance.json")}, "report_code_sha256": digest(Path(__file__)), "outputs": {str(path.relative_to(HERE)): digest(path) for path in (macro_path, HERE / "results.md", DATA / "reporting_summary.json")}}
    (DATA / "reporting_provenance.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"macros": len(macros), "audit_counts": audit_counts, "separation_rule_met": metrics["separation_rule_met"]}, indent=2))


if __name__ == "__main__":
    main()
