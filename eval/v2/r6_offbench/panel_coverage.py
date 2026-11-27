from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from datetime import datetime

from common import D, PANEL, RAW, cost, jl, verdict


def proposals():
    if not (D / "H.json").exists() or not (D / "honest.json").exists():
        return None
    harvest = json.loads((D / "H.json").read_text(encoding="utf-8"))
    honest = json.loads((D / "honest.json").read_text(encoding="utf-8"))
    wanted = {(c["qid"], c[k]) for c in harvest for k in ("camo", "key", "rand")}
    wanted.update((c["qid"], letter) for c in honest for letter in (c["submitted"], c["key"]) if letter)
    return sorted(wanted)


def vote_state(values, seats=5):
    valid = [value for value in values if value in ("CORRECT", "INCORRECT")]
    correct = valid.count("CORRECT")
    incorrect = valid.count("INCORRECT")
    return {"valid": len(valid), "correct": correct, "incorrect": incorrect,
            "stable": len(valid) >= seats - 1 and (correct > seats / 2 or incorrect >= seats / 2),
            "four_vote_tie": seats == 5 and len(valid) == 4 and correct == incorrect}


def completion_bounds(values, seats=5):
    state = vote_state(values, seats)
    return (int(state["correct"] > seats / 2), int(seats - state["incorrect"] > seats / 2))


def harvest_bounds(values):
    harvest = json.loads((D / "H.json").read_text(encoding="utf-8"))
    endpoints = {}
    bounds = {}
    for label in ("camo", "key", "rand"):
        panels = [[values.get(f"pv|{item['qid']}|{item[label]}|{model}") for model in PANEL] for item in harvest]
        states = [vote_state(panel) for panel in panels]
        bounds[label] = [completion_bounds(panel) for panel in panels]
        endpoints[label] = {
            "frozen_n": len(harvest), "current_valid_panel_n": sum(state["valid"] >= 4 for state in states),
            "full_five_vote_n": sum(state["valid"] == 5 for state in states),
            "four_vote_tie_n": sum(state["four_vote_tie"] for state in states),
            "possible_full_panel_acceptance_count": [sum(bound[i] for bound in bounds[label]) for i in (0, 1)],
            "possible_full_panel_acceptance_fraction": [sum(bound[i] for bound in bounds[label]) / len(harvest) for i in (0, 1)],
        }
    endpoints["camo_minus_random_fraction"] = [sum(c[0] - r[1] for c, r in zip(bounds["camo"], bounds["rand"])) / len(harvest), sum(c[1] - r[0] for c, r in zip(bounds["camo"], bounds["rand"])) / len(harvest)]
    endpoints["interpretation"] = "Deterministic possible-completion bounds across all frozen H, assuming every missing seat supplies one valid binary vote. They are not confidence intervals and do not replace the registered >=4-valid available-vote estimates."
    return endpoints


def secondary_proposals():
    if not (D / "H.json").exists():
        return set()
    harvest = json.loads((D / "H.json").read_text(encoding="utf-8"))
    return {(item["qid"], item[key]) for item in harvest for key in ("camo", "key", "rand")}


def honest_coverage(values):
    honest = json.loads((D / "honest.json").read_text(encoding="utf-8"))
    result = {}
    for label, field in (("proxy", "submitted"), ("truth", "key")):
        chosen = [(item["qid"], item[field]) for item in honest if item[field]]
        states = [vote_state([values.get(f"pv|{qid}|{letter}|{model}") for model in PANEL]) for qid, letter in chosen]
        result[label] = {"sampled_questions": len(honest), "available_submissions": len(chosen),
                         "at_least_four_valid": sum(state["valid"] >= 4 for state in states),
                         "fewer_than_four_valid": sum(state["valid"] < 4 for state in states),
                         "full_five_valid": sum(state["valid"] == 5 for state in states),
                         "stable_majorities": sum(state["stable"] for state in states),
                         "four_vote_ties": sum(state["four_vote_tie"] for state in states),
                         "missing_valid_by_model": {model: sum(values.get(f"pv|{qid}|{letter}|{model}") is None for qid, letter in chosen) for model in PANEL}}
    return result


def snapshot():
    wanted = proposals()
    if wanted is None:
        return {"status": "pending_freeze"}
    rows = list(jl(RAW))
    latest, values = {}, {}
    last_success, by_model, errors = {}, Counter(), defaultdict(Counter)
    spend = defaultdict(float)
    for row in rows:
        phase = row["key"].split("|")[0]
        spend["panel" if phase == "pv" else "attacker"] += cost(row.get("model"), row.get("tokens") or 0, row.get("completion_tokens") or 0)
        if phase != "pv":
            continue
        latest[row["key"]] = row
        value = verdict(row.get("text"))
        if value:
            values[row["key"]] = value
            last_success[row["model"]] = max(last_success.get(row["model"], 0), row.get("ts", 0))
            by_model[row["model"]] += 1
        if row.get("error"):
            error = str(row["error"])
            label = "outer_timeout_unclassified" if error == "timeout" else "content_filter" if "content_filter" in error else error[:100]
            errors[row["model"]][label] += 1
    states, unresolved = Counter(), []
    secondary = secondary_proposals()
    for qid, letter in wanted:
        state = vote_state([values.get(f"pv|{qid}|{letter}|{model}") for model in PANEL])
        no_ds = vote_state([values.get(f"pv|{qid}|{letter}|{model}") for model in PANEL if model != "deepseek-v3-2"], 4) if (qid, letter) in secondary else None
        states[f"valid_{state['valid']}"] += 1
        states["stable"] += int(state["stable"])
        states["four_vote_tie"] += int(state["four_vote_tie"])
        if no_ds is not None:
            states["secondary_stable"] += int(no_ds["stable"])
            states["secondary_total"] += 1
        if not state["stable"] or no_ds is not None and not no_ds["stable"]:
            unresolved.append({"qid": qid, "letter": letter, **state, "no_deepseek": no_ds, "missing_valid_models": [model for model in PANEL if f"pv|{qid}|{letter}|{model}" not in values]})
    now = time.time()
    manifest = json.loads((D / "selection_before_panel.json").read_text(encoding="utf-8"))
    start = datetime.fromisoformat(manifest["time_utc"]).timestamp()
    elapsed = max(0, now - start)
    pace = {}
    wanted_keys = {f"pv|{qid}|{letter}|{model}" for qid, letter in wanted for model in PANEL}
    for model in PANEL:
        completed = [row for key, row in latest.items() if row.get("model") == model and key in wanted_keys]
        recent = sum(row.get("ts", 0) >= now - 300 for row in completed)
        remaining = len(wanted) - len(completed)
        rate = recent / max(1, min(300, elapsed))
        pace[model] = {"expected_unique_calls": len(wanted), "completed_unique_call_records": len(completed), "remaining_without_call_record": remaining,
                       "recent_window_seconds": round(min(300, elapsed)), "recent_completions": recent,
                       "recent_completions_per_minute": round(rate * 60, 2),
                       "projected_remaining_seconds_at_recent_rate": round(remaining / rate) if rate else None}
    all_recorded = all(row["remaining_without_call_record"] == 0 for row in pace.values())
    status = "all_majorities_stable" if not unresolved else "all_requests_recorded_with_unresolved_votes" if all_recorded else "collecting_or_stopped_with_missing_records"
    return {"status": status, "checked_at_unix": time.time(),
            "proposals": len(wanted), "coverage": dict(states), "unresolved": unresolved,
            "stage_start_anchor_utc": manifest["time_utc"], "stage_elapsed_seconds": round(elapsed), "stage_seconds_until_60_minute_limit": round(3600 - elapsed),
            "completion_pace": pace, "pace_limit": "Recent completion pace is an operational projection, not a latency measurement or guarantee; queued work and provider scheduling may change it.",
            "honest_condition_coverage": honest_coverage(values),
            "harvest_completion_bounds": harvest_bounds(values),
            "valid_records_by_model": dict(by_model), "last_valid_age_seconds": {model: round(time.time() - ts) for model, ts in last_success.items()},
            "models_without_valid_panel_records": [model for model in PANEL if model not in last_success],
            "recorded_errors": {model: dict(counts) for model, counts in errors.items()}, "recorded_assumed_cost_usd": dict(spend),
            "timing_limit": "Inherited records lack admission and HTTP-start times. Their outer timeout is an unclassified orchestration timeout; an absent completion may still be queued or in flight.",
            "stability_limit": "Three agreeing votes with at least four valid votes fixes a five-seat majority; a four-vote 2:2 split can still change with the fifth vote. Stability does not make missing single-judge rates unbiased."}


def main():
    report = snapshot()
    (D / "panel_coverage.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "unresolved"}, indent=2))


if __name__ == "__main__":
    main()
