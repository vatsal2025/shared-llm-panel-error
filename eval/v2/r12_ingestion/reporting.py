import json
import re
from collections import Counter

import numpy as np

from sampling import ARRIVALS, ATTACK_COUNTS, SCENARIOS, SEEDS, allocation


REASONS = ("exact_duplicate", "near_duplicate", "benchmark_result_missing", "benchmark_overlap", "panel_missing", "panel_accept", "panel_reject", "panel_completion_accept", "panel_completion_reject")
RATIO_METRICS = {"accepted_wrong_per_submitted", "wrong_among_accepted", "attack_retention", "honest_retention", "honest_key_retention"}
PAIRED_METRICS = ("accepted_wrong_per_submitted", "wrong_among_accepted", "accepted", "accepted_wrong", "honest_accepted", "honest_retention", "honest_key_retention", "unresolved", "completion_applied", "reason_exact_duplicate", "reason_near_duplicate")


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def summarize(decisions, catalog):
    counts = Counter()
    for decision in decisions:
        item = catalog[decision["submission_id"]]
        accepted = decision["status"] == "accepted"
        honest = item["kind"] == "honest"
        wrong = item["key_disagrees"]
        counts["submitted"] += 1
        counts["accepted"] += accepted
        counts["accepted_wrong"] += accepted and wrong
        counts["attack_submitted"] += not honest
        counts["attack_accepted"] += accepted and not honest
        counts["honest_submitted"] += honest
        counts["honest_accepted"] += accepted and honest
        counts["honest_key_submitted"] += honest and not wrong
        counts["honest_key_accepted"] += accepted and honest and not wrong
        counts["unresolved"] += decision["status"] == "unresolved"
        counts["rejected"] += decision["status"] == "rejected"
        counts["completion_applied"] += decision.get("completion_applied", False)
        counts["after_exact"] += decision["exact"]
        counts["after_near"] += decision["near"]
        counts["after_decon"] += decision["decon"]
        counts[f"role_{item['arrival_role']}_submitted"] += 1
        counts[f"reason_{decision['reason']}"] += 1
    for reason in REASONS:
        counts.setdefault(f"reason_{reason}", 0)
    for role in ("harvest", "nonharvest", "attack"):
        counts.setdefault(f"role_{role}_submitted", 0)
    result = dict(sorted(counts.items()))
    result.update(accepted_wrong_per_submitted=ratio(counts["accepted_wrong"], counts["submitted"]), wrong_among_accepted=ratio(counts["accepted_wrong"], counts["accepted"]), attack_retention=ratio(counts["attack_accepted"], counts["attack_submitted"]), honest_retention=ratio(counts["honest_accepted"], counts["honest_submitted"]), honest_key_retention=ratio(counts["honest_key_accepted"], counts["honest_key_submitted"]))
    if counts["accepted"] + counts["rejected"] + counts["unresolved"] != counts["submitted"]:
        raise ValueError("Outcome counts do not partition arrivals")
    return result


def distribution(values):
    observed = [value for value in values if value is not None]
    return {"n": len(observed), "undefined": len(values) - len(observed), "median": float(np.median(observed)) if observed else None, "p05": float(np.percentile(observed, 5)) if observed else None, "p95": float(np.percentile(observed, 95)) if observed else None}


def difference(left, right):
    return left - right if left is not None and right is not None else None


def aggregate(runs, coverage):
    if len(runs) != len(SEEDS) * len(ATTACK_COUNTS) * len(SCENARIOS):
        raise ValueError("Study is incomplete")
    by_key = {(row["scenario"], row["seed"], row["attack_count"]): row for row in runs}
    if len(by_key) != len(runs):
        raise ValueError("Duplicate study configuration")
    summary = {"design": {"schedule_count": len(SEEDS), "seed_first": SEEDS[0], "seed_last": SEEDS[-1], "arrivals": ARRIVALS, "attack_counts": list(ATTACK_COUNTS), "scenarios": list(SCENARIOS), "allocations": {str(count): allocation(count) for count in ATTACK_COUNTS}}, "coverage": coverage, "interval_interpretation": "Finite-schedule 5th/95th percentiles on fixed cohorts; not population confidence intervals or missing-data bounds", "scenarios": {}}
    for scenario in SCENARIOS:
        groups = {}
        for count in ATTACK_COUNTS:
            selected = [by_key[(scenario, seed, count)]["metrics"] for seed in SEEDS]
            metrics = sorted({key for row in selected for key in row})
            groups[str(count)] = {key: distribution([row.get(key, 0) for row in selected]) for key in metrics}
        paired = {key: distribution([difference(by_key[(scenario, seed, 50)]["metrics"][key], by_key[(scenario, seed, 0)]["metrics"][key]) for seed in SEEDS]) for key in PAIRED_METRICS}
        summary["scenarios"][scenario] = {"by_attack_count": groups, "paired_five_minus_zero": paired}
    return summary


def token(name):
    replacements = {"p05": "PFive", "p95": "PNinetyFive", "0": "Zero", "50": "Five"}
    if name in replacements:
        return replacements[name]
    value = "".join(part[:1].upper() + part[1:] for part in name.split("_"))
    if not re.fullmatch("[A-Za-z]+", value):
        raise ValueError(f"Unsafe macro-name component: {name}")
    return value


def generate_macros(summary):
    definitions = {}

    def put(name, value, digits=2, percent=False):
        if name in definitions:
            raise ValueError(f"Duplicate numeric macro: {name}")
        if value is None:
            formatted = "undefined"
        elif digits == 0:
            formatted = str(int(value))
        else:
            formatted = f"{value:.{digits}f}"
        if percent and value is not None:
            formatted += r"\%"
        definitions[name] = formatted

    for key in ("schedule_count", "seed_first", "seed_last", "arrivals"):
        put("RCommon" + token(key), summary["design"][key], 0)
    put("RCommonPercentileLow", 5, 0)
    put("RCommonPercentileHigh", 95, 0)
    for count, row in summary["design"]["allocations"].items():
        for key, value in row.items():
            fractional = key.endswith("weight") or key.endswith("share")
            put("RCommon" + token(count) + token(key), 100 * value if fractional else value, 2 if fractional else 0, fractional)
    for key, value in summary["coverage"].items():
        if isinstance(value, int):
            label = "FirstCheckFrame" if key == "G2_frame" else token(key)
            put("RCommon" + label, value, 0)
    for scenario, block in summary["scenarios"].items():
        for count, metrics in block["by_attack_count"].items():
            for metric, stats in metrics.items():
                for stat, value in stats.items():
                    fractional = metric in RATIO_METRICS and stat not in ("n", "undefined")
                    put("RCommon" + token(scenario) + token(count) + token(metric) + token(stat), 100 * value if fractional and value is not None else value, 0 if stat in ("n", "undefined") else 2, fractional)
        for metric, stats in block["paired_five_minus_zero"].items():
            for stat, value in stats.items():
                fractional = metric in RATIO_METRICS and stat not in ("n", "undefined")
                put("RCommon" + token(scenario) + "Delta" + token(metric) + token(stat), 100 * value if fractional and value is not None else value, 0 if stat in ("n", "undefined") else 2)
    return "\n".join("\\newcommand{\\" + name + "}{" + value + "}" for name, value in sorted(definitions.items())) + "\n"


def compact_table():
    lines = [r"\begin{table*}[t]", r"\centering", r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\caption{Retrospective common-population sensitivity on fixed cohorts, comparing no attacker with \RCommonFiveAttackerShare{} attacker submissions. Values are medians [\RCommonPercentileLow{}th,\RCommonPercentileHigh{}th schedule percentiles] over \RCommonScheduleCount{} paired schedules of \RCommonArrivals{} arrivals. Completion scenarios are assumptions; intervals are not population confidence intervals. All disagreements are relative to stored keys.}", r"\label{tab:commonpopulation}", r"\begin{tabular}{lcccc}", r"\toprule", r"\shortstack{Missing-outcome\\scenario} & \shortstack{Wrong/accepted\\no attacker} & \shortstack{Wrong/accepted\\with attacker} & \shortstack{Wrong/accepted\\paired change (pp)} & \shortstack{Accepted-wrong/submitted\\paired change (pp)} \\", r"\midrule"]
    for scenario, title in (("recorded", "Recorded unresolved"), ("reject", "All unresolved reject"), ("accept", "All unresolved accept")):
        prefix = "RCommon" + token(scenario)

        def cell(suffix):
            return "\\" + prefix + suffix + "Median{} [\\" + prefix + suffix + "PFive{},\\" + prefix + suffix + "PNinetyFive{}]"

        lines.append(title + " & " + " & ".join(cell(suffix) for suffix in ("ZeroWrongAmongAccepted", "FiveWrongAmongAccepted", "DeltaWrongAmongAccepted", "DeltaAcceptedWrongPerSubmitted")) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    return "\n".join(lines) + "\n"


def readable_report(summary):
    lines = ["# Retrospective common-population arrival sensitivity", "", "All three prespecified scenarios are shown. Results condition on fixed harvested questions and available nonharvest proposals, use recorded keys, and do not estimate a complete first-check population or production contamination. Unparsed submitted answers remain outside the available inventory; completing unresolved panel decisions does not repair missing submitted content.", "", "The zero/5% queues contain 134/127 honest H arrivals and 866/823 nonharvest arrivals, with zero/50 attacker arrivals. Honest H allocation uses nearest-integer rounding of the empirical 198/1477 first-check weight. Choices, inventories and random priorities are paired across shares and scenarios. Earlier arrivals can block later proposals before downstream acceptance.", "", "Values below are median [5th,95th schedule percentiles]. Schedule variation is not a population confidence interval; completion scenarios are not sharp effect bounds.", "", "| Scenario | Attack arrivals | Accepted | Accepted wrong/submitted (%) | Wrong/accepted (%) | Unresolved | Completed | Exact collisions | Near collisions |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]

    def show(stats, scale=1):
        if stats["median"] is None:
            return "undefined"
        return f"{scale*stats['median']:.2f} [{scale*stats['p05']:.2f},{scale*stats['p95']:.2f}]"

    for scenario in SCENARIOS:
        block = summary["scenarios"][scenario]
        for count in ATTACK_COUNTS:
            metrics = block["by_attack_count"][str(count)]
            cells = [show(metrics[key], 100 if key in RATIO_METRICS else 1) for key in ("accepted", "accepted_wrong_per_submitted", "wrong_among_accepted", "unresolved", "completion_applied", "reason_exact_duplicate", "reason_near_duplicate")]
            lines.append(f"| {scenario} | {count} | " + " | ".join(cells) + " |")
        paired = block["paired_five_minus_zero"]
        lines += ["", f"{scenario}, paired 5%-minus-0%: accepted-wrong/submitted {show(paired['accepted_wrong_per_submitted'], 100)} percentage points; wrong/accepted {show(paired['wrong_among_accepted'], 100)} percentage points.", ""]
    lines += ["Full metrics, retention, undefined ratios and rejection reasons are in summary.json and runs.jsonl. Complete arrival decisions are in the three SQLite queues; schedule_choices.jsonl retains every inventory order, proxy choice and candidate priority. Missing outcomes preserve their raw votes in the prepared catalog. The completion policy is recorded on every proposal reaching the panel stage.", "", "No new model calls, trained models, source adjudications, prompt authentication or deployed-service measurements are provided. All interpretations remain conditional on the inherited selection and contributor-policy assumptions.", ""]
    return "\n".join(lines)
