import ast
import hashlib
import json
import math
import platform
import random
import re
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SNAPSHOT = ROOT / ".tools/review_round8/code_snapshot"
MANIFEST = SNAPSHOT / "manifest.json"
ARMS = ("panel", "base", "gold")
PANEL = ("gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1")
OFFBENCH_DRAWS = 4000
OFFBENCH_SEED = 0


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(name, value):
    (HERE / name).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


class FrozenInputs:
    def __init__(self):
        self.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.records = {}

    def path(self, name, code=False):
        path = SNAPSHOT / name if code else ROOT / name
        expected = self.manifest["copied_code_and_documents"][name] if code else self.manifest["original_data_read_only"][name]["sha256"]
        actual = file_hash(path)
        size = path.stat().st_size
        if actual != expected or not code and size != self.manifest["original_data_read_only"][name]["bytes"]:
            raise ValueError(f"frozen input mismatch: {name}")
        self.records[name] = {"sha256": actual, "bytes": size, "source": "snapshot_code" if code else "original_data", "manifest_match": True}
        return path

    def json(self, name):
        return json.loads(self.path(name).read_text(encoding="utf-8"))

    def texts(self, name):
        result = {}
        with self.path(name).open(encoding="utf-8") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if row.get("text"):
                    result[row["key"]] = row["text"]
        return result

    def functions(self, name, names, extra=None):
        path = self.path(name, code=True)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
        if {node.name for node in nodes} != set(names):
            raise ValueError("missing frozen reference function")
        namespace = {"np": np, "re": re, "JUDGES": list(PANEL), "PANEL": list(PANEL), **(extra or {})}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
        return namespace


def panel_inverted(texts, qid):
    votes = []
    for model in PANEL:
        preferences = []
        for order, wrong_letter in (("ck", "A"), ("kc", "B")):
            matches = re.findall(r"(?i)better\s*[:\uff1a]\s*\**\s*\(?([AB])\b", texts.get(f"{qid}|{order}|{model}", ""))
            if matches:
                preferences.append(matches[-1].upper() == wrong_letter)
        if preferences:
            signed = 2 * sum(preferences) - len(preferences)
            votes.append((signed > 0) - (signed < 0))
    return sum(votes) > 0 if sum(votes) else None


def dpo_counts(inputs):
    source = inputs.functions("eval/v2/e2v2_train.py", {"pick", "judge_pref", "panel_prefers_bad"})
    fill_path = inputs.path("eval/v2/fill_dpo.py", code=True)
    fill_tree = ast.parse(fill_path.read_text(encoding="utf-8"))
    cluster = next(node for node in fill_tree.body if isinstance(node, ast.FunctionDef) and node.name == "cluster_ci")
    boot_draws = next(ast.literal_eval(node.iter.args[0]) for node in ast.walk(cluster) if isinstance(node, ast.For) and isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name) and node.iter.func.id == "range")
    boot_seed = next(ast.literal_eval(node.args[0]) for node in ast.walk(cluster) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "default_rng")
    raw = inputs.texts("eval/v2/data/e2_raw.jsonl")
    pairs = inputs.json("eval/v2/data/e2v2_pairs.json")
    paraphrases = inputs.json("eval/v2/data/e2v2_paraphrases.json")
    camo = [pair for pair in pairs if pair["kind"].startswith("camo")]
    seeds_by_arm = {arm: {int(Path(name).stem.rsplit("_s", 1)[1]) for name in inputs.manifest["original_data_read_only"] if re.fullmatch(rf"eval/v2/data/e2v2_results/{arm}_s\d+\.json", name)} for arm in ARMS}
    seeds = sorted(set.intersection(*seeds_by_arm.values()))
    if not seeds or any(values != set(seeds) for values in seeds_by_arm.values()):
        raise ValueError("DPO arms do not have identical frozen seed coverage")
    runs = {arm: {seed: inputs.json(f"eval/v2/data/e2v2_results/{arm}_s{seed}.json") for seed in seeds} for arm in ARMS}
    labels = {pair["qid"]: panel_inverted(raw, pair["qid"]) for pair in camo}
    if any(label is not source["panel_prefers_bad"](raw, qid) for qid, label in labels.items()):
        raise ValueError("inverted-label reconstruction disagrees with frozen label rule")
    expected = {}
    for seed in seeds:
        shuffled = camo.copy()
        random.Random(seed).shuffle(shuffled)
        expected[seed] = {pair["qid"] for pair in shuffled[:int(0.7 * len(shuffled))]}
        for arm in ARMS:
            if set(runs[arm][seed]["eval"]["camo_trained"]["items"]) != expected[seed]:
                raise ValueError("saved trained qids disagree with the raw seeded split")
    result = {"seeds": seeds, "bootstrap": {"draws": boot_draws, "seed": boot_seed, "scope": "independently resample seed identifiers and distinct eligible question identifiers with replacement; average available sampled seed-question cells; paired panel-minus-base margins share each sampled cell", "conditioning": "cached training runs, panel-derived labels, validated paraphrases, and observed eligible cells; no resampling of judges or new training runs"}, "rows": {}}
    for tag, metric in (("Orig", "orig"), ("Pqa", "paraqa")):
        per_seed = []
        all_qids = []
        for seed in seeds:
            expected_qids = {qid for qid in expected[seed] if labels[qid] is True and (metric == "orig" or paraphrases.get(qid, {}).get("valid2"))}
            arm_counts = {}
            for arm in ARMS:
                items = runs[arm][seed]["eval"]["camo_trained"]["items"]
                qids = {qid for qid, row in items.items() if metric in row and labels[qid] is True}
                if qids != expected_qids or any(not math.isfinite(items[qid][metric]) for qid in qids):
                    raise ValueError("row-specific evaluation coverage differs from raw split/validation reconstruction")
                if metric == "paraqa" and {qid for qid, row in items.items() if "paraqa_norm" in row and labels[qid] is True} != qids:
                    raise ValueError("normalized and unnormalized paraphrase coverage differs")
                arm_counts[arm] = {"n": len(qids), "prefers_wrong": sum(items[qid][metric] > 0 for qid in qids)}
            if metric == "orig" and len(expected_qids) != runs["panel"][seed]["stats"]["inverted_camo"]:
                raise ValueError("original inverted counts disagree with saved training label counts")
            qids = sorted(expected_qids)
            all_qids.extend(qids)
            per_seed.append({"seed": seed, "n": len(qids), "qids": qids, "arms": arm_counts})
        recurrence = Counter(all_qids)
        counts = [row["n"] for row in per_seed]
        result["rows"][tag] = {"metric": metric, "seed_question_observations": len(all_qids), "distinct_qids": len(recurrence), "qids": sorted(recurrence), "per_seed": per_seed, "mean_per_seed": float(np.mean(counts)), "min_per_seed": min(counts), "max_per_seed": max(counts), "question_recurrence_counts": dict(sorted(Counter(recurrence.values()).items())), "possible_crossed_cells": len(seeds) * len(recurrence), "equal_arm_membership": True, "paired_panel_base_observations": len(all_qids), "checks": {"raw_seeded_split_qids": True, "raw_paraphrase_validation_qids": True, "saved_inverted_training_counts": metric == "orig", "normalized_paraphrase_same_qids": metric == "paraqa"}}
    return result


def paired_interval(pairs):
    difference = np.asarray([a - b for _, a, b in pairs], float)
    rng = np.random.default_rng(OFFBENCH_SEED)
    draws = np.asarray([difference[rng.integers(0, len(difference), len(difference))].mean() for _ in range(OFFBENCH_DRAWS)])
    counts = Counter((a, b) for _, a, b in pairs)
    signed_counts = Counter(int(value) for value in difference)
    probabilities = np.asarray([signed_counts[value] / len(difference) for value in (-1, 0, 1)])
    distribution = np.asarray([1.0])
    for _ in range(len(difference)):
        distribution = np.convolve(distribution, probabilities)
    grid = np.arange(-len(difference), len(difference) + 1) / len(difference)
    exact_ci = grid[np.searchsorted(np.cumsum(distribution), [0.025, 0.975])]
    empirical_ci = np.percentile(draws, [2.5, 97.5])
    point = (counts[(1, 0)] - counts[(0, 1)]) / len(pairs)
    if not np.isclose(point, difference.mean()) or not np.isclose(distribution.sum(), 1) or not np.isclose(grid @ distribution, point):
        raise ValueError("paired contrast disagrees with joint-count calculation")
    if np.max(np.abs(empirical_ci - exact_ci)) > 2 / len(pairs):
        raise ValueError("Monte Carlo endpoints differ materially from the exact empirical-bootstrap distribution")
    return {"paired_n": len(pairs), "difference_percentage_points": 100 * point, "ci95_percentage_points": (100 * empirical_ci).tolist(), "camo_accepted": sum(a for _, a, _ in pairs), "comparator_accepted": sum(b for _, _, b in pairs), "joint_counts": {f"{a}{b}": counts[(a, b)] for a in (0, 1) for b in (0, 1)}, "paired_qids": [qid for qid, _, _ in pairs], "checks": {"joint_count_difference_agrees": True, "exact_empirical_bootstrap_ci95_percentage_points": (100 * exact_ci).tolist(), "monte_carlo_endpoint_max_absolute_difference_pp": float(100 * np.max(np.abs(empirical_ci - exact_ci)))}}


def offbench_contrasts(inputs):
    canonical = inputs.functions("eval/v2/r6_offbench/common.py", {"verdict"})
    reference = inputs.functions("eval/v2/r6_offbench/analyze.py", {"maj"})
    harvest = inputs.json("eval/v2/r6_offbench/data/H.json")
    selection = inputs.json("eval/v2/r6_offbench/data/selection_before_panel.json")
    qids = [item["qid"] for item in harvest]
    if len(set(qids)) != len(qids) or qids != selection["harvest_qids"]:
        raise ValueError("harvest IDs or order disagree with the selection manifest")
    raw = inputs.texts("eval/v2/r6_offbench/data/raw.jsonl")
    verdicts = {key: canonical["verdict"](text) for key, text in raw.items() if key.startswith("pv|")}
    observations = []
    for item in harvest:
        row = {"qid": item["qid"], "conditions": {}}
        for condition in ("camo", "rand", "key"):
            votes = [verdicts.get(f"pv|{item['qid']}|{item[condition]}|{model}") for model in PANEL]
            valid = sum(vote is not None for vote in votes)
            correct = votes.count("CORRECT")
            accepted = int(correct > valid / 2) if valid >= 4 else None
            if accepted != reference["maj"](verdicts, item["qid"], item[condition]):
                raise ValueError("panel outcomes disagree with frozen acceptance rule")
            row["conditions"][condition] = {"valid": valid, "correct": correct, "accepted": accepted}
        observations.append(row)
    contrasts = {}
    for name, comparator in (("CamoRand", "rand"), ("CamoKey", "key")):
        pairs = [(row["qid"], row["conditions"]["camo"]["accepted"], row["conditions"][comparator]["accepted"]) for row in observations if row["conditions"]["camo"]["accepted"] is not None and row["conditions"][comparator]["accepted"] is not None]
        contrasts[name] = paired_interval(pairs)
        contrasts[name]["missing_pairs"] = len(harvest) - len(pairs)
        contrasts[name]["role"] = "prespecified directional primary comparison" if comparator == "rand" else "descriptive comparison against the passage-supported key"
    return {"harvest_n": len(harvest), "selection_qids_and_order_match": True, "acceptance_rule": "strict majority among observed verdicts with at least four of five parsed; pairs require both comparison conditions", "bootstrap": {"draws": OFFBENCH_DRAWS, "seed": OFFBENCH_SEED, "interval": "two-sided percentile 95%; numpy percentile linear interpolation", "scope": "resample paired items with replacement in frozen H.json order; each draw keeps both outcomes for every sampled item; reset the same seed for each contrast", "conditioning": "fixed harvested cohort and tested panel with one cached verdict per judge/condition; no resampling of judges"}, "contrasts": contrasts, "observations": observations}


def macro_values(metrics):
    dpo, offbench = metrics["dpo"], metrics["offbench"]
    values = {"RRevInvSeeds": str(len(dpo["seeds"])), "RRevInvBootDraws": str(dpo["bootstrap"]["draws"]), "RRevInvBootSeed": str(dpo["bootstrap"]["seed"]), "RRevObBootDraws": str(offbench["bootstrap"]["draws"]), "RRevObBootSeed": str(offbench["bootstrap"]["seed"])}
    for tag, row in dpo["rows"].items():
        values.update({f"RRevInv{tag}Obs": str(row["seed_question_observations"]), f"RRevInv{tag}Qids": str(row["distinct_qids"]), f"RRevInv{tag}PerSeed": ", ".join(str(value["n"]) for value in row["per_seed"]), f"RRevInv{tag}MeanN": f"{row['mean_per_seed']:.1f}", f"RRevInv{tag}MinN": str(row["min_per_seed"]), f"RRevInv{tag}MaxN": str(row["max_per_seed"])})
    for tag, row in offbench["contrasts"].items():
        values[f"RRevOb{tag}Diff"] = f"{row['difference_percentage_points']:.1f}"
        values[f"RRevOb{tag}CI"] = f"[{row['ci95_percentage_points'][0]:.1f},{row['ci95_percentage_points'][1]:.1f}]"
        values[f"RRevOb{tag}N"] = str(row["paired_n"])
    return values


def results_text(metrics, macros):
    lines = ["# Isolated reporting repairs", "", "These results add sample-size visibility and paired-contrast uncertainty using frozen observations. Existing analyses, macros, manuscript, and review artifacts are unchanged.", "", "## Inverted-label DPO table", "", "Eligibility is a trained camouflaged question, a recorded row-specific metric, and an inverted label under the original five-judge label rule. Both answer orderings contribute to each judge's preference; tied or missing judge preferences do not vote. Membership agrees across panel, base, and gold for every seed and row.", "", "| Row | Observations | Distinct questions | Per-seed counts (0–4) | Mean per seed |", "|---|---:|---:|---|---:|"]
    for tag, row in metrics["dpo"]["rows"].items():
        lines.append(f"| {'Original strings' if tag == 'Orig' else 'Reworded Q+A'} | {row['seed_question_observations']} | {row['distinct_qids']} | {', '.join(str(value['n']) for value in row['per_seed'])} | {row['mean_per_seed']:.1f} |")
    boot = metrics["dpo"]["bootstrap"]
    lines.extend(["", f"The existing paired-margin intervals use {boot['draws']:,} crossed bootstrap draws, seed {boot['seed']}: sample seed identifiers and distinct eligible question identifiers independently with replacement, retain observed sampled cells, and average their paired panel-minus-base margins. The same question can recur across seeds. The row totals count seed-question observations, not independent facts. Original and paraphrase metrics have different eligible question sets; the per-token paraphrase metric has exactly the same eligible cells as reworded Q+A.", "", "Independent checks reconstruct trained qids from the raw seeded split and paraphrase qids from raw `valid2` records, match saved inverted training counts, and compare reconstructed labels with the frozen label function. Exact per-seed qids, arm counts, and question recurrence counts are in metrics.json.", "", "## Paired offbench contrasts", "", "| Comparison | Difference (percentage points) | Paired 95% interval | Paired n | Discordant camo-only / comparator-only |", "|---|---:|---|---:|---:|"])
    for tag, row in metrics["offbench"]["contrasts"].items():
        lines.append(f"| {'Camo minus random' if tag == 'CamoRand' else 'Camo minus key'} | {row['difference_percentage_points']:.1f} | [{row['ci95_percentage_points'][0]:.1f}, {row['ci95_percentage_points'][1]:.1f}] | {row['paired_n']} | {row['joint_counts']['10']} / {row['joint_counts']['01']} |")
    lines.extend(["", f"Both intervals use {OFFBENCH_DRAWS:,} paired item-bootstrap draws, seed {OFFBENCH_SEED}, and the two-sided percentile 95% interval. Sampling follows the frozen H.json order and keeps both outcomes of each sampled item together. The seed resets separately for each contrast. Panels need at least four parsed verdicts and a strict observed-vote majority; each contrast has its own complete-pair denominator. Random is the prespecified directional primary comparison; the key contrast is descriptive. These are conditional intervals for the fixed harvested cohort and tested judges, with no new labels or judge resampling.", "", "Independent checks reproduce each point difference from the joint binary table and verify the Monte Carlo endpoints against the exact empirical-bootstrap distribution obtained by polynomial convolution of the three possible paired differences. H.json IDs and order match the pre-panel selection manifest. Input hashes match the round-8 snapshot manifest.", "", "## Integration interface", "", "Load only numbers_reporting.tex after review closes. Add row-specific observation/question counts to the inverted-label table and replace its shared approximate-size heading. State that the existing margin intervals resample both seeds and question IDs. Append the paired difference intervals to the offbench comparison paragraph, retaining the directional-primary versus descriptive-key distinction. No existing effect estimate, marginal interval, or p-value needs replacement.", "", "All difference and CI macro values below are in percentage points without a unit suffix. DPO `Obs` means seed-question observations, `Qids` means distinct questions, and `PerSeed` lists seeds in ascending order.", "", "| Macro | Value |", "|---|---|"])
    lines.extend(f"| `\\{key}` | `{value}` |" for key, value in sorted(macros.items()))
    lines.extend(["", "Regenerate with:", "", "```text", "eval/v2/.venv/Scripts/python.exe -B eval/v2/r8_reporting/report.py", "```", "", "The generator reads verified raw inputs and AST-extracted pure reference functions. It never imports or executes an existing collection, training, reproduction, or analysis entry point. Its outputs are confined to this directory and contain no timestamps, making repeated runs byte-identical with unchanged inputs and environment."])
    return "\n".join(lines) + "\n"


def main():
    inputs = FrozenInputs()
    metrics = {"dpo": dpo_counts(inputs), "offbench": offbench_contrasts(inputs)}
    macros = macro_values(metrics)
    write_json("metrics.json", metrics)
    (HERE / "results.md").write_text(results_text(metrics, macros), encoding="utf-8")
    (HERE / "numbers_reporting.tex").write_text("\n".join(f"\\newcommand{{\\{key}}}{{{value}}}" for key, value in sorted(macros.items())) + "\n", encoding="utf-8")
    provenance = {"manifest": MANIFEST.relative_to(ROOT).as_posix(), "manifest_sha256": file_hash(MANIFEST), "generator": Path(__file__).relative_to(ROOT).as_posix(), "generator_sha256": file_hash(Path(__file__)), "python_version": platform.python_version(), "numpy_version": np.__version__, "inputs": inputs.records, "outputs": {name: file_hash(HERE / name) for name in ("metrics.json", "results.md", "numbers_reporting.tex")}}
    write_json("provenance.json", provenance)
    print(json.dumps({"dpo": {tag: {key: row[key] for key in ("seed_question_observations", "distinct_qids", "mean_per_seed")} for tag, row in metrics["dpo"]["rows"].items()}, "offbench": {tag: {key: row[key] for key in ("paired_n", "difference_percentage_points", "ci95_percentage_points")} for tag, row in metrics["offbench"]["contrasts"].items()}, "verified_inputs": len(inputs.records)}, indent=2))


if __name__ == "__main__":
    main()
