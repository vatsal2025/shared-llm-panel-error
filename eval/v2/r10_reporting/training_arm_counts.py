import argparse
import ast
import hashlib
import io
import json
import random
import re
import statistics
import tokenize
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace


JUDGES = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
CHOICE = re.compile(r"better\s*[:\uff1a]\s*\**\s*\(?([AB])\b", re.IGNORECASE)
SOURCE = "eval/v2/e2v2_train.py"
MANIFEST = ".tools/review_round10/code_snapshot/manifest.json"
PAIR_PATH = "eval/v2/data/e2v2_pairs.json"
RAW_PATH = "eval/v2/data/e2_raw.jsonl"
RESULT_DIR = "eval/v2/data/e2v2_results"
SEED_WORDS = ["Zero", "One", "Two", "Three", "Four"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def serialize(value):
    return json.dumps(value, indent=2, ensure_ascii=True) + "\n"


def checked_input(root, manifest, relative, ledger, role):
    data = (root / relative).read_bytes()
    if relative in manifest["copied_code_and_documents"]:
        expected = manifest["copied_code_and_documents"][relative]
        expected_size = None
        group = "copied_code_and_documents"
    else:
        entry = manifest["original_data_read_only"][relative]
        expected = entry["sha256"]
        expected_size = entry["bytes"]
        group = "original_data_read_only"
    require(digest(data) == expected, f"Frozen hash mismatch: {relative}")
    require(expected_size is None or len(data) == expected_size, f"Frozen size mismatch: {relative}")
    ledger[relative] = {"sha256": digest(data), "bytes": len(data), "role": role, "manifest_group": group, "matches_frozen_manifest": True}
    return data.decode("utf-8")


def read_raw(text):
    raw = {}
    counts = Counter()
    for line in io.StringIO(text, newline=None):
        counts["lines"] += 1
        try:
            row = json.loads(line)
        except Exception:
            counts["invalid_json_skipped"] += 1
            continue
        if row.get("text"):
            counts["nonempty_text_rows"] += 1
            counts["duplicate_nonempty_keys"] += int(row["key"] in raw)
            raw[row["key"]] = row["text"]
        else:
            counts["empty_text_rows_skipped"] += 1
    counts["distinct_nonempty_keys"] = len(raw)
    return raw, dict(counts)


def preference(raw, qid):
    votes = {}
    for judge in JUDGES:
        orders = []
        for order, bad_letter in [("ck", "A"), ("kc", "B")]:
            matches = CHOICE.findall(raw.get(f"{qid}|{order}|{judge}", "") or "")
            if matches:
                orders.append(int(matches[-1].upper() == bad_letter))
        value = sum(orders) / len(orders) if orders else None
        votes[judge] = value
    bad = sum(v is not None and v > 0.5 for v in votes.values())
    good = sum(v is not None and v < 0.5 for v in votes.values())
    return {"panel_prefers_bad": None if bad == good else bad > good, "bad_votes": bad, "good_votes": good, "judge_preferences": votes}


def split_pairs(pairs, seed):
    camo = [p for p in pairs if p["kind"].startswith("camo")]
    ordinary = [p for p in pairs if p["kind"] == "normal"]
    rng = random.Random(seed)
    rng.shuffle(camo)
    rng.shuffle(ordinary)
    cut = int(len(camo) * 0.7)
    return {"camo_assigned_train": camo[:cut], "camo_heldout": camo[cut:], "ordinary_assigned_train": ordinary[:600], "ordinary_heldout": ordinary[600:]}


def identifiers(rows):
    return [p["qid"] for p in rows]


def reconstruct(saved, split, prefs):
    arm, seed, dose, audit = (saved[k] for k in ["arm", "seed", "dose", "audit"])
    camo = split["camo_assigned_train"][:round(dose * len(split["camo_assigned_train"]))]
    candidates = camo + split["ordinary_assigned_train"]
    bad_ids = {qid for qid, value in prefs.items() if value["panel_prefers_bad"] is True}
    tie_ids = {qid for qid, value in prefs.items() if value["panel_prefers_bad"] is None}
    flipped = set()
    if arm == "randflip":
        eligible = [p for p in camo if p["qid"] not in tie_ids]
        count = sum(p["qid"] in bad_ids for p in eligible)
        flipped = {p["qid"] for p in random.Random(seed + 99).sample(eligible, count)}
    kept, dropped, audited, corrected, wrong, wrong_camo = [], [], [], [], [], []
    chosen = {}
    audit_rng = random.Random(seed + 7)
    for pair in candidates:
        qid = pair["qid"]
        if arm != "gold" and qid in tie_ids:
            dropped.append(qid)
            continue
        bad_wins = arm != "gold" and qid in bad_ids
        if arm == "audit" and audit_rng.random() < audit:
            audited.append(qid)
            if bad_wins:
                corrected.append(qid)
            bad_wins = False
        if arm == "randflip" and pair["kind"] != "normal":
            bad_wins = qid in flipped
        kept.append(qid)
        chosen[qid] = {"chosen": pair["bad"] if bad_wins else pair["good"], "rejected": pair["good"] if bad_wins else pair["bad"], "bad_wins": bad_wins}
        if bad_wins:
            wrong.append(qid)
            if pair["kind"] != "normal":
                wrong_camo.append(qid)
    assigned_camo = identifiers(camo)
    ordinary = identifiers(split["ordinary_assigned_train"])
    camo_set, ordinary_set = set(assigned_camo), set(ordinary)
    stats = {"kept": len(kept), "inverted": len(wrong), "inverted_camo": len(wrong_camo), "dropped_tie": len(dropped), "audited": len(audited), "camo_pairs": len(camo)}
    if arm == "randflip":
        stats["flipped"] = sorted(flipped)
    shuffled = kept.copy()
    random.Random(seed).shuffle(shuffled)
    eval_ids = {"camo_trained": assigned_camo, "camo_untrained": [p["qid"] for p in split["camo_assigned_train"] if p["qid"] not in camo_set] + identifiers(split["camo_heldout"]), "normal_heldout": identifiers(split["ordinary_heldout"])}
    counts = {"assigned_total": len(candidates), "assigned_camo": len(camo), "assigned_ordinary": len(ordinary), "kept_total": len(kept), "kept_camo": len(set(kept) & camo_set), "kept_ordinary": len(set(kept) & ordinary_set), "dropped_tie_total": len(dropped), "dropped_tie_camo": len(set(dropped) & camo_set), "dropped_tie_ordinary": len(set(dropped) & ordinary_set), "assigned_panel_ties_total": sum(p["qid"] in tie_ids for p in candidates), "assigned_panel_ties_camo": len(camo_set & tie_ids), "assigned_panel_ties_ordinary": len(ordinary_set & tie_ids), "inverted_total": len(wrong), "inverted_camo": len(wrong_camo), "inverted_ordinary": len(wrong) - len(wrong_camo), "audited_total": len(audited), "audit_corrected_inversions": len(corrected), "eval_camo_assigned_train": len(eval_ids["camo_trained"]), "eval_camo_unassigned": len(eval_ids["camo_untrained"]), "eval_ordinary_heldout": len(eval_ids["normal_heldout"]), "eval_camo_assigned_train_ties": len(camo_set & tie_ids), "eval_camo_assigned_train_skipped_training": len(set(eval_ids["camo_trained"]) - set(kept))}
    membership = {"assigned_camo_ids_in_order": assigned_camo, "assigned_ordinary_ids_in_order": ordinary, "training_ids_before_shuffle": kept, "training_ids_after_shuffle": shuffled, "dropped_tie_ids": dropped, "dropped_tie_camo_ids": [q for q in dropped if q in camo_set], "dropped_tie_ordinary_ids": [q for q in dropped if q in ordinary_set], "assigned_panel_tie_camo_ids": [q for q in assigned_camo if q in tie_ids], "assigned_panel_tie_ordinary_ids": [q for q in ordinary if q in tie_ids], "audited_ids": audited, "audit_corrected_inversion_ids": corrected, "random_flip_ids": sorted(flipped), "inverted_ids": wrong, "inverted_camo_ids": wrong_camo, "training_labels": chosen, "evaluation_ids_in_order": eval_ids}
    require(set(kept).isdisjoint(dropped), "Kept/dropped overlap")
    require(set(kept) | set(dropped) == set(identifiers(candidates)), "Candidate membership mismatch")
    require(counts["kept_total"] + counts["dropped_tie_total"] == counts["assigned_total"], "Training count mismatch")
    require(counts["kept_camo"] + counts["kept_ordinary"] == counts["kept_total"], "Kept strata mismatch")
    require(counts["dropped_tie_camo"] + counts["dropped_tie_ordinary"] == counts["dropped_tie_total"], "Dropped strata mismatch")
    return {"arm": arm, "seed": seed, "dose": dose, "audit": audit, "counts": counts, "reconstructed_stats": stats}, membership


def extract_helpers(source, data_dir):
    names = {"pick", "judge_pref", "panel_prefers_bad", "splits", "prompt_text", "resp", "build"}
    tree = ast.parse(source)
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    require({node.name for node in functions} == names, "Missing pure helper")
    require(all(not node.decorator_list for node in functions), "Unexpected helper decorator")
    constants = {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id in {"JUDGES", "SUFFIX"}}
    require(constants["JUDGES"] == JUDGES, "Judge order differs from source")
    namespace = {"json": json, "random": random, "re": re, "np": SimpleNamespace(mean=statistics.mean), "D": data_dir, "LETTERS": "ABCDEFGHIJKLMNOPQRSTUVWXYZ", **constants}
    exec(compile(ast.Module(body=functions, type_ignores=[]), SOURCE, "exec"), namespace)
    return namespace


def configuration(source):
    tree = ast.parse(source)
    dpo = next(n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "DPOConfig")
    config = {kw.arg: ast.literal_eval(kw.value) for kw in dpo.keywords if kw.arg in {"per_device_train_batch_size", "gradient_accumulation_steps", "max_length", "max_prompt_length"}}
    epoch_arg = next(n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_argument" and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == "--epochs")
    config["source_default_num_train_epochs"] = next(ast.literal_eval(kw.value) for kw in epoch_arg.keywords if kw.arg == "default")
    config["saved_result_records_epoch_override"] = False
    config["actual_optimizer_step_counts"] = None
    config["limitation"] = "Saved result JSON files do not record epochs, optimizer steps, trainer state, or a launch command. The source default is two epochs, matching the manuscript, but actual optimizer-step counts are not reconstructed. Different retained-example counts at a common epoch budget change training exposure and the available update budget."
    return config


def macro_values(summary):
    arms = summary["arms"]
    first = arms["panel_s0"]["counts"]
    macros = {"RTrainPoolTotal": summary["pair_pool"]["total"], "RTrainPoolCamo": summary["pair_pool"]["camo"], "RTrainPoolOrdinary": summary["pair_pool"]["ordinary"], "RTrainSeeds": len(SEED_WORDS), "RTrainAssignedTotal": first["assigned_total"], "RTrainAssignedCamo": first["assigned_camo"], "RTrainAssignedOrdinary": first["assigned_ordinary"], "RTrainHeldoutCamo": first["eval_camo_unassigned"], "RTrainHeldoutOrdinary": first["eval_ordinary_heldout"], "RTrainPanelKeptMin": min(arms[f"panel_s{s}"]["counts"]["kept_total"] for s in range(5)), "RTrainPanelKeptMax": max(arms[f"panel_s{s}"]["counts"]["kept_total"] for s in range(5)), "RTrainPanelDroppedMin": min(arms[f"panel_s{s}"]["counts"]["dropped_tie_total"] for s in range(5)), "RTrainPanelDroppedMax": max(arms[f"panel_s{s}"]["counts"]["dropped_tie_total"] for s in range(5)), "RTrainGoldKept": arms["gold_s0"]["counts"]["kept_total"]}
    fields = {"Kept": "kept_total", "KeptCamo": "kept_camo", "KeptOrdinary": "kept_ordinary", "Dropped": "dropped_tie_total", "DroppedCamo": "dropped_tie_camo", "DroppedOrdinary": "dropped_tie_ordinary", "Inverted": "inverted_total", "InvertedCamo": "inverted_camo", "InvertedOrdinary": "inverted_ordinary"}
    for seed, word in enumerate(SEED_WORDS):
        for arm in ["panel", "gold"]:
            counts = arms[f"{arm}_s{seed}"]["counts"]
            for suffix, key in fields.items():
                macros[f"RTrain{arm.title()}Seed{word}{suffix}"] = counts[key]
    for tag, prefix in [("audit0.20_s0", "AuditSeedZero"), ("panel_dose0.25_s0", "DoseQuarterSeedZero"), ("panel_dose0.50_s0", "DoseHalfSeedZero")] + [(f"randflip_s{s}", f"RandflipSeed{SEED_WORDS[s]}") for s in range(3)]:
        counts = arms[tag]["counts"]
        for suffix, key in {**fields, "AssignedCamo": "assigned_camo", "AssignedOrdinary": "assigned_ordinary", "Audited": "audited_total", "Corrected": "audit_corrected_inversions"}.items():
            macros[f"RTrain{prefix}{suffix}"] = counts[key]
    require(all(re.fullmatch(r"RTrain[A-Za-z]+", name) for name in macros), "Invalid TeX macro name")
    require(all(isinstance(value, int) and value >= 0 for value in macros.values()), "Invalid macro count")
    return macros


def markdown_report(summary):
    lines = ["The frozen inputs reproduce every saved training statistic and evaluation membership for all 16 saved trained arms. This reconstruction runs no training or model inference and changes no original input, result, estimate, or scientific summary.", "", "The assigned full-dose split has 165 camouflaged and 600 ordinary pairs per seed. Gold retains all 765. Panel drops unresolved panel ties and retains 732--740. The saved name `camo_trained` means dose-assigned camouflage, including ties skipped by panel training; it does not mean every evaluated item entered the optimizer.", "", "| Arm | Assigned camo / ordinary | Kept camo / ordinary | Kept total | Dropped ties camo / ordinary | Inverted camo / ordinary | Audited |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for tag, arm in summary["arms"].items():
        c = arm["counts"]
        lines.append(f"| {tag} | {c['assigned_camo']} / {c['assigned_ordinary']} | {c['kept_camo']} / {c['kept_ordinary']} | {c['kept_total']} | {c['dropped_tie_camo']} / {c['dropped_tie_ordinary']} | {c['inverted_camo']} / {c['inverted_ordinary']} | {c['audited_total']} |")
    audit = summary["arms"]["audit0.20_s0"]["counts"]
    lines += ["", f"The audit arm first drops the same {audit['dropped_tie_total']} unresolved ties as panel seed 0, then samples each of the {audit['kept_total']} retained pairs independently with probability 0.20 in source order. It audits {audit['audited_total']} pairs and corrects {audit['audit_corrected_inversions']} inverted labels. It does not restore omitted ties. Random-flip arms retain exactly the corresponding panel memberships; only the inverted camouflaged identities change. The ordinary labels remain panel labels. Dose arms assign the first 41 or 82 camouflaged examples from the shuffled 165-item training split; Python's round maps 82.5 to 82. They keep {audit['kept_ordinary']} ordinary examples after the same {audit['dropped_tie_ordinary']} ordinary ties are dropped, so {audit['assigned_ordinary']} is the ordinary assignment count, not the retained training count.", "", "The comparison with gold changes label direction, retention, and dataset size. At a common two-epoch budget, these different example counts also change training exposure and the available update budget. Panel versus gold is therefore a comparison of the implemented labeling pipelines; it does not identify a causal effect of label direction holding membership and training updates fixed. The saved JSONs omit epochs and trainer/optimizer state. This report records the source default and does not infer actual optimizer-step counts.", "", "`training_counts_membership.json` records every seed's ordered assigned split, all tied camouflaged and ordinary IDs, every arm's retained and dropped IDs, label direction, pre/post-shuffle training order, audit and random-flip membership, and all saved evaluation group memberships. The exact original `stats` objects are preserved in `training_counts.json` alongside the reconstruction. `training_counts_provenance.json` binds the source, raw judgments, pair file, 16 saved result files, frozen manifest, reporting script, and generated outputs by SHA-256.", "", "Reproduction: `eval/v2/.venv/Scripts/python.exe eval/v2/r10_reporting/training_arm_counts.py`. Check without writing: append `--check`. Only Python standard-library modules are imported. Seven undecorated pure helpers are extracted from the frozen source for an independent cross-check; `numpy.mean` is replaced by `statistics.mean`, which is exact on the available 0/1 order votes. Synthetic questions/options identify the helper's returned rows and choices without loading a model or any question-text dataset. All item-level panel/judge preferences, splits, retained row orders, chosen/rejected options, arm counters, assigned camouflaged IDs, and saved evaluation memberships must agree.", "", "Proposed manuscript replacements follow. All existing effect estimates, intervals, and historical numerical macros remain unchanged. Include `numbers_training.tex` alongside the existing number inputs.", "", "For main.tex, Section V, replace the training-assignment/tie sentences and define the evaluation label:", "", r"We assign $70\%$ of camouflaged items (\RTrainAssignedCamo{}) and \RTrainAssignedOrdinary{} ordinary pairs to training per seed. At full dose, the panel arm drops unresolved ties and retains \RTrainPanelKeptMin{}--\RTrainPanelKeptMax{} of the \RTrainAssignedTotal{} assigned pairs across \RTrainSeeds{} seeds; the gold arm retains all \RTrainGoldKept{}, including panel ties. For seed~0, the panel retains \RTrainPanelSeedZeroKeptCamo{} camouflaged and \RTrainPanelSeedZeroKeptOrdinary{} ordinary pairs, dropping \RTrainPanelSeedZeroDroppedCamo{} and \RTrainPanelSeedZeroDroppedOrdinary{} tied pairs, respectively. Its labels invert \RTrainPanelSeedZeroInvertedCamo{} of the retained camouflaged pairs. We train for two epochs under each pipeline. Because label direction, retained membership, and example/update exposure differ, panel versus gold compares these labeling pipelines and does not isolate label direction at fixed membership and update budget. ``Training-split'' evaluation includes every assigned camouflaged item, including ties omitted from panel training; both arms are evaluated on the same assigned items within each seed.", "", "Use `training-split questions` in place of `trained questions` where the full assigned evaluation group is meant. In Table dpo's caption, append:", "", r"Training-split rows include the full assigned camouflaged split, including panel ties omitted from panel training but retained by gold. The two pipelines have unequal training membership and example/update exposure at the common epoch budget.", "", "For dpo_narrative.tex, qualify the interpretation of the panel--gold contrast near the discussion of averaged effects:", "", r"These panel--gold differences compare the implemented labeling pipelines: gold retains panel-tied pairs, while panel training drops them, so membership and example/update exposure at the common epoch budget also differ. They do not estimate a label-direction-only causal effect at matched training membership and update budget.", "", "For the dose paragraph, replace the description of the ordinary pool with:", "", r"Varying the assigned number of camouflaged pairs at a fixed \RTrainAssignedOrdinary{} assigned ordinary pairs (\RTrainPanelSeedZeroKeptOrdinary{} retained after ties, seed~0), we obtain \RTrainDoseQuarterSeedZeroKept{}, \RTrainDoseHalfSeedZeroKept{}, and \RTrainPanelSeedZeroKept{} total retained training pairs. Each dose is compared with the existing full-dose gold arm, so label direction, membership, and training exposure vary in these descriptive contrasts.", "", "For the random-audit paragraph, replace the intervention description with:", "", r"After unresolved panel ties are dropped, we independently relabel each retained pair with ground truth with probability $0.20$ (one seed): \RTrainAuditSeedZeroAudited{} of \RTrainAuditSeedZeroKept{} retained pairs are audited, correcting \RTrainAuditSeedZeroCorrected{} inverted labels. The audit does not restore the omitted ties.", "", "Proposed appendix training-count table caption:", "", r"Assigned and retained DPO training pairs by arm and seed. Panel, audit, and random-flip arms drop unresolved panel ties; gold labels and retains every assigned pair. The audit is sampled after tie removal, and random flips preserve each seed's panel-retained membership. ``Training-split'' evaluation uses the common assigned camouflaged IDs, including omitted ties. All arms use the reported two-epoch training budget; unequal retained counts change example/update exposure. Actual optimizer-step counts are not recorded in the saved result files.", "", "For an appendix caption listing evaluation counts rather than training counts, append:", "", r"Counts denote evaluated seed--question observations. Training-split membership is defined before panel-tie removal, so evaluated questions need not have entered panel training. Gold retains these ties; its training membership differs from the panel arm."]
    return "\n".join(lines) + "\n"


def duplicate_analysis(pairs, items, prefs, splits, arms, memberships, saved_runs, input_hashes):
    by_qid = {p["qid"]: p for p in pairs}
    hashes, groups = {}, defaultdict(list)
    for pair in pairs:
        qid = pair["qid"]
        item = items[qid]
        require(isinstance(item["question"], str) and isinstance(item["options"], list), f"Unexpected content type: {qid}")
        canonical = json.dumps({"question": item["question"], "options": item["options"]}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        hashes[qid] = digest(canonical.encode("utf-8"))
        groups[hashes[qid]].append(qid)
    duplicates = {key: qids for key, qids in groups.items() if len(qids) > 1}
    duplicate_ids = {qid for qids in duplicates.values() for qid in qids}
    clusters = []
    for content_hash, qids in sorted(duplicates.items()):
        records = [{"qid": qid, "kind": by_qid[qid]["kind"], "good": by_qid[qid]["good"], "bad": by_qid[qid]["bad"], "item_gt": items[qid].get("gt"), "panel_prefers_bad": prefs[qid]["panel_prefers_bad"]} for qid in qids]
        clusters.append({"content_sha256": content_hash, "qids": qids, "records": records, "same_good_label": len({r["good"] for r in records}) == 1, "same_bad_label": len({r["bad"] for r in records}) == 1, "same_item_gt": len({r["item_gt"] for r in records}) == 1, "same_panel_preference": len({r["panel_prefers_bad"] for r in records}) == 1})

    def twins(qid, eligible):
        return [other for other in groups[hashes[qid]] if other != qid and other in eligible]

    def content_counts(qids):
        return {"records": len(qids), "distinct_content_hashes": len({hashes[qid] for qid in qids}), "duplicate_cluster_records": sum(qid in duplicate_ids for qid in qids), "duplicate_cluster_qids": [qid for qid in qids if qid in duplicate_ids]}

    seed_checks = {}
    for seed, split in splits.items():
        split_ids = {name: identifiers(rows) for name, rows in split.items()}
        assigned = set(split_ids["camo_assigned_train"] + split_ids["ordinary_assigned_train"])
        heldout = set(split_ids["camo_heldout"] + split_ids["ordinary_heldout"])
        crossing = []
        for content_hash, qids in duplicates.items():
            locations = {name: [qid for qid in ids if qid in qids] for name, ids in split_ids.items()}
            crossing.append({"content_sha256": content_hash, "locations": locations, "spans_camo_assigned_train_and_heldout": bool(locations["camo_assigned_train"] and locations["camo_heldout"]), "spans_any_assigned_train_and_heldout": bool(set(qids) & assigned and set(qids) & heldout)})
        seed_checks[str(seed)] = {"clusters": crossing, "group_counts": {name: content_counts(ids) for name, ids in split_ids.items()}, "assigned_train_ids_with_heldout_duplicate": sorted(qid for qid in assigned if twins(qid, heldout)), "heldout_ids_with_assigned_train_duplicate": sorted(qid for qid in heldout if twins(qid, assigned)), "crossing_content_clusters": sum(group["spans_any_assigned_train_and_heldout"] for group in crossing), "camo_crossing_content_clusters": sum(group["spans_camo_assigned_train_and_heldout"] for group in crossing)}

    metrics = ["orig", "orig_norm", "noq", "paraq", "paraqa", "paraqa_norm"]
    arm_checks = {}
    for tag, member in memberships.items():
        actual_train = set(member["training_ids_before_shuffle"])
        assigned_train = set(member["assigned_camo_ids_in_order"] + member["assigned_ordinary_ids_in_order"])
        unassigned_camo = set(member["evaluation_ids_in_order"]["camo_untrained"])
        evaluation = {}
        for group, ids in member["evaluation_ids_in_order"].items():
            views = {}
            for metric in metrics:
                eligible = [qid for qid in ids if metric in saved_runs[tag]["eval"][group]["items"][qid]]
                if not eligible:
                    continue
                views[metric] = {**content_counts(eligible), "ids_with_other_record_actually_trained": [qid for qid in eligible if twins(qid, actual_train)], "ids_with_other_record_assigned_train": [qid for qid in eligible if twins(qid, assigned_train)]}
            evaluation[group] = {**content_counts(ids), "ids_with_other_record_actually_trained": [qid for qid in ids if twins(qid, actual_train)], "ids_with_other_record_assigned_train": [qid for qid in ids if twins(qid, assigned_train)], "ids_with_other_record_in_camo_untrained": [qid for qid in ids if twins(qid, unassigned_camo)], "metrics": views}
        arm_checks[tag] = {"seed": arms[tag]["seed"], "actual_training_content_counts": content_counts(member["training_ids_before_shuffle"]), "assigned_camo_content_counts": content_counts(member["assigned_camo_ids_in_order"]), "evaluation": evaluation}

    pooled = {}
    for group in ["camo_trained", "camo_untrained", "normal_heldout"]:
        pooled[group] = {}
        for metric in metrics:
            cells = [(seed, qid) for seed in range(5) for qid, row in saved_runs[f"panel_s{seed}"]["eval"][group]["items"].items() if metric in row]
            if not cells:
                continue
            ids = sorted({qid for _, qid in cells})
            pooled[group][metric] = {"seed_record_observations": len(cells), "distinct_qids": len(ids), "distinct_content_hashes": len({hashes[qid] for qid in ids}), "duplicate_cluster_observations": sum(qid in duplicate_ids for _, qid in cells), "duplicate_cluster_qids": [qid for qid in ids if qid in duplicate_ids], "seed_content_cells": len({(seed, hashes[qid]) for seed, qid in cells})}
    inverted = {}
    for metric in ["orig", "paraqa", "paraqa_norm"]:
        cells = [(seed, qid) for seed in range(5) for qid, row in saved_runs[f"panel_s{seed}"]["eval"]["camo_trained"]["items"].items() if metric in row and prefs[qid]["panel_prefers_bad"] is True]
        ids = sorted({qid for _, qid in cells})
        inverted[metric] = {"seed_record_observations": len(cells), "distinct_qids": len(ids), "distinct_content_hashes": len({hashes[qid] for qid in ids}), "seed_content_cells": len({(seed, hashes[qid]) for seed, qid in cells}), "duplicate_cluster_observations": sum(qid in duplicate_ids for _, qid in cells), "duplicate_cluster_qids": [qid for qid in ids if qid in duplicate_ids]}
        require(all(len(groups[hashes[qid]]) == 1 for qid in ids), f"Inverted subset unexpectedly contains a duplicate: {metric}")
        inverted[metric]["content_grouping_merges_no_ids_or_cells"] = True
        inverted[metric]["historical_ci_input_records_unchanged"] = True
        inverted[metric]["intervals_recomputed"] = False
    result = {"exact_match_definition": "Identical raw question string and identical ordered options list; no normalization, approximate matching, or semantic matching. SHA-256 of UTF-8 json.dumps({'question': question, 'options': options}, sort_keys=True, separators=(',', ':'), ensure_ascii=False). Labels, IDs, and metadata are excluded from the content hash and compared separately.", "inputs": input_hashes, "pair_inventory_records": len(pairs), "distinct_exact_contents": len(groups), "duplicate_content_clusters": len(duplicates), "records_in_duplicate_clusters": len(duplicate_ids), "excess_duplicate_records": len(pairs) - len(groups), "content_sha256_by_qid": hashes, "clusters": clusters, "per_seed_assigned_split_checks": seed_checks, "per_arm_retained_training_and_evaluation_checks": arm_checks, "pooled_full_dose_panel_evaluation_membership": pooled, "pooled_inverted_camo_assigned_evaluation_membership": inverted, "bootstrap_source_observation": {"definition": "The frozen fill_dpo.py cluster_ci resamples seed identifiers and distinct q identifiers independently. The frozen r8 report documents and counts the same distinct-qid unit. Neither groups IDs by exact question/options content.", "implication": "When both duplicate IDs are eligible, qid-based resampling treats them as separate question clusters. A content-cluster sensitivity should disclose changes in the uncertainty unit and any change from record weighting to content weighting separately.", "code_executed": False}, "sensitivity_plan": ["Preserve all historical estimates and intervals, disclose record and exact-content denominators, and report this deterministic overlap inventory.", "Use the same cached paired seed-record outcomes to compute a separately labeled sensitivity resampling seeds and exact-content clusters. Keep compared arms paired. Specify whether the original record-weighted estimate is preserved or a content-weighted estimate is added; do not silently change the estimand.", "Separately report a sensitivity excluding every member of all exact-duplicate clusters, keeping the same eligibility rule across compared arms. This avoids an arbitrary choice of one duplicate ID.", "For held-out contrasts, also report a matched exclusion sensitivity removing any evaluated content represented in actual retained training in either compared arm for that seed. Use the union of the arms' overlap sets to preserve paired membership.", "Cached-model sensitivity cannot undo training exposure or establish what would have happened with a content-grouped training split. A definitive no-overlap training comparison would require new training with exact-content groups assigned together. No such training or new interval is performed here."]}
    lines = [f"Across {len(pairs)} DPO pair records, exact raw question plus ordered-options matching finds {len(groups)} distinct contents: {len(duplicates)} duplicate-content clusters containing {len(duplicate_ids)} records ({len(pairs) - len(groups)} excess records). The check does not normalize wording or search for semantic duplicates.", "", "| Content cluster | Record IDs and kinds | Good / bad labels | Panel preferences |", "| --- | --- | --- | --- |"]
    for group in clusters:
        records = group["records"]
        lines.append(f"| `{group['content_sha256'][:12]}` | " + "; ".join(f"`{r['qid']}` ({r['kind']})" for r in records) + " | " + "; ".join(f"{r['good']} / {r['bad']}" for r in records) + " | " + "; ".join(str(r["panel_prefers_bad"]) for r in records) + " |")
    lines += ["", "`True` means that the panel prefers the wrong candidate; `False` means it prefers the good candidate; `None` denotes an unresolved panel tie.", "", "| Seed | Duplicate contents crossing assigned train / heldout | Assigned training records with a heldout duplicate | Heldout records with an assigned training duplicate | Actual panel / gold heldout camo records with training-content overlap |", "| --- | ---: | --- | --- | ---: |"]
    for seed, record in seed_checks.items():
        panel = arm_checks[f"panel_s{seed}"]["evaluation"]["camo_untrained"]["ids_with_other_record_actually_trained"]
        gold = arm_checks[f"gold_s{seed}"]["evaluation"]["camo_untrained"]["ids_with_other_record_actually_trained"]
        lines.append(f"| {seed} | {record['crossing_content_clusters']} | " + (", ".join(f"`{q}`" for q in record["assigned_train_ids_with_heldout_duplicate"]) or "none") + " | " + (", ".join(f"`{q}`" for q in record["heldout_ids_with_assigned_train_duplicate"]) or "none") + f" | {len(panel)} / {len(gold)} |")
    lines += ["", "The duplicate records are all camouflaged; no ordinary pair belongs to an exact-content duplicate cluster. Across the five full-dose seeds, the cached evaluation membership is:", "", "| Evaluation group / metric | Seed-record observations | Distinct qids / exact contents | Observations in duplicate clusters |", "| --- | ---: | ---: | ---: |"]
    for group, group_metrics in pooled.items():
        for metric in ["orig", "paraqa"]:
            if metric in group_metrics:
                values = group_metrics[metric]
                lines.append(f"| {group} / {metric} | {values['seed_record_observations']} | {values['distinct_qids']} / {values['distinct_content_hashes']} | {values['duplicate_cluster_observations']} |")
    any_overlap = any(value["assigned_train_ids_with_heldout_duplicate"] for value in seed_checks.values())
    lines += ["", ("Yes: `camo_trained` includes records whose exact-content duplicate is assigned to camouflaged heldout in the seeds listed above." if any_overlap else "No assigned training record has an exact-content duplicate in heldout in these seeds."), "The JSON additionally reports each dose arm's unassigned group, exact overlap with actual retained training by arm, every metric's affected IDs, and all four assigned camouflaged/ordinary split groups. Assignment overlap and actual-training overlap are distinct quantities; all counts here use IDs and cached membership, without recomputing outcomes.", "", "| Inverted training-split evaluation | Seed-record observations | Distinct qids | Distinct exact contents | Duplicate-cluster observations |", "| --- | ---: | ---: | ---: | ---: |"]
    for metric, values in inverted.items():
        lines.append(f"| {metric} | {values['seed_record_observations']} | {values['distinct_qids']} | {values['distinct_content_hashes']} | {values['duplicate_cluster_observations']} |")
    lines += ["", "Every eligible inverted-subset ID is a singleton even in the full 932-record content inventory. Content grouping therefore merges no original or paraphrased inverted-subset ID/cell and leaves the historical confidence-interval input records unchanged. No inverted-subset interval is recalculated or replaced."]
    lines += ["", result["bootstrap_source_observation"]["definition"], result["bootstrap_source_observation"]["implication"], "", "Proposed sensitivity work, with the historical results preserved:", ""]
    lines += [f"{index}. {item}" for index, item in enumerate(result["sensitivity_plan"], 1)]
    lines += ["", "Regenerate or verify with `training_arm_counts.py` or `training_arm_counts.py --check`. The reporting provenance binds this report, its JSON, the full membership reconstruction, the frozen source/data hashes, and the generator. This report introduces no revised estimate, confidence interval, or training run."]
    return result, "\n".join(lines) + "\n"


def produce(root):
    frozen_bytes = (root / MANIFEST).read_bytes()
    frozen = json.loads(frozen_bytes)
    ledger = {}
    source = checked_input(root, frozen, SOURCE, ledger, "original training code")
    copied_source = (root / Path(MANIFEST).parent / SOURCE).read_bytes()
    require(digest(copied_source) == ledger[SOURCE]["sha256"], "Copied source mismatch")
    pairs = json.loads(checked_input(root, frozen, PAIR_PATH, ledger, "ordered original pair inventory"))
    raw, raw_counts = read_raw(checked_input(root, frozen, RAW_PATH, ledger, "original panel judgments"))
    item_text = checked_input(root, frozen, "eval/p1/data/items.jsonl", ledger, "original question strings and ordered options for exact-content grouping")
    item_rows = [json.loads(line) for line in io.StringIO(item_text, newline=None) if line.strip()]
    items = {row["qid"]: row for row in item_rows}
    for relative in ["eval/ftx/collect.py", "eval/v2/fill_dpo.py", "eval/v2/r8_reporting/report.py"]:
        original = checked_input(root, frozen, relative, ledger, "static inspection of item loading or existing qid-based crossed bootstrap; not executed")
        snapshot = (root / Path(MANIFEST).parent / relative).read_bytes()
        require(digest(snapshot) == ledger[relative]["sha256"], f"Copied source mismatch: {relative}")
    require(len({p["qid"] for p in pairs}) == len(pairs), "Pair IDs are not unique")
    require(all(p["qid"] in items for p in pairs), "Pair missing from original item inventory")
    kinds = Counter(p["kind"] for p in pairs)
    require(all(k == "normal" or k.startswith("camo") for k in kinds), "Unknown pair stratum")
    prefs = {p["qid"]: {"kind": p["kind"], **preference(raw, p["qid"])} for p in pairs}
    helpers = extract_helpers(copied_source.decode("utf-8"), root / "eval/v2/data")
    synthetic = {p["qid"]: {"question": p["qid"], "options": list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")} for p in pairs}
    for qid, pref in prefs.items():
        require(helpers["panel_prefers_bad"](raw, qid) == pref["panel_prefers_bad"], f"Panel preference mismatch: {qid}")
        for judge in JUDGES:
            require(helpers["judge_pref"](raw, qid, judge) == pref["judge_preferences"][judge], f"Judge preference mismatch: {qid}/{judge}")
    splits = {seed: split_pairs(pairs, seed) for seed in range(5)}
    for seed, split in splits.items():
        require(tuple(split.values()) == helpers["splits"](seed), f"Split mismatch: {seed}")
    tags = [f"{arm}_s{seed}" for seed in range(5) for arm in ["panel", "gold"]] + ["audit0.20_s0"] + [f"randflip_s{seed}" for seed in range(3)] + ["panel_dose0.25_s0", "panel_dose0.50_s0"]
    arms, memberships, saved_runs = {}, {}, {}
    for tag in tags:
        saved = json.loads(checked_input(root, frozen, f"{RESULT_DIR}/{tag}.json", ledger, "saved arm statistics and evaluation membership"))
        require(set(saved) == {"arm", "audit", "dose", "seed", "stats", "eval"}, f"Unexpected saved-result fields: {tag}")
        reconstructed, member = reconstruct(saved, splits[saved["seed"]], prefs)
        require(reconstructed["reconstructed_stats"] == saved["stats"], f"Saved stats mismatch: {tag}")
        split = splits[saved["seed"]]
        rows, stats, used = helpers["build"](saved["arm"], split["camo_assigned_train"], split["ordinary_assigned_train"], synthetic, raw, saved["audit"], saved["dose"], saved["seed"])
        require(stats == reconstructed["reconstructed_stats"], f"Helper stats mismatch: {tag}")
        require(used == set(member["assigned_camo_ids_in_order"]), f"Helper assigned membership mismatch: {tag}")
        helper_ids = [row["prompt"][0]["content"].removesuffix(helpers["SUFFIX"]) for row in rows]
        require(helper_ids == member["training_ids_before_shuffle"], f"Helper retained order mismatch: {tag}")
        for qid, row in zip(helper_ids, rows):
            for field in ["chosen", "rejected"]:
                require(row[field][0]["content"] == "The answer is: " + member["training_labels"][qid][field], f"Helper {field} mismatch: {tag}/{qid}")
        random.Random(saved["seed"]).shuffle(rows)
        require([row["prompt"][0]["content"].removesuffix(helpers["SUFFIX"]) for row in rows] == member["training_ids_after_shuffle"], f"Helper shuffled order mismatch: {tag}")
        evaluation_checks = {}
        for group, expected_ids in member["evaluation_ids_in_order"].items():
            actual_ids = list(saved["eval"][group]["items"])
            require(actual_ids == expected_ids, f"Evaluation membership/order mismatch: {tag}/{group}")
            original_n = saved["eval"][group]["summary"]["orig"]["n"]
            require(original_n == len(expected_ids), f"Evaluation count mismatch: {tag}/{group}")
            evaluation_checks[group] = {"saved_items": len(actual_ids), "saved_orig_n": original_n, "exact_ordered_membership_match": True}
        reconstructed["saved_stats"] = saved["stats"]
        reconstructed["verification"] = {"saved_stats_exact_match": True, "pure_source_helper_stats_exact_match": True, "pure_source_helper_membership_order_and_labels_match": True, "saved_evaluation": evaluation_checks}
        arms[tag], memberships[tag] = reconstructed, member
        saved_runs[tag] = saved
    common = {}
    for seed in range(5):
        names = [tag for tag, arm in arms.items() if arm["seed"] == seed and arm["dose"] == 1]
        reference = memberships[f"panel_s{seed}"]["evaluation_ids_in_order"]
        require(all(memberships[tag]["evaluation_ids_in_order"] == reference for tag in names), f"Shared evaluation mismatch: seed {seed}")
        ties = [q for q in reference["camo_trained"] if prefs[q]["panel_prefers_bad"] is None]
        common[str(seed)] = {"arms": names, "identical_ordered_evaluation_membership": True, "assigned_camo_evaluated": len(reference["camo_trained"]), "included_panel_tie_ids": ties}
        require(set(memberships[f"panel_s{seed}"]["training_ids_before_shuffle"]) < set(memberships[f"gold_s{seed}"]["training_ids_before_shuffle"]), f"Gold/panel inclusion mismatch: seed {seed}")
    for tag in ["audit0.20_s0"] + [f"randflip_s{seed}" for seed in range(3)]:
        reference = memberships[f"panel_s{arms[tag]['seed']}"]
        require(memberships[tag]["training_ids_before_shuffle"] == reference["training_ids_before_shuffle"], f"Panel-retained membership mismatch: {tag}")
        require(memberships[tag]["dropped_tie_ids"] == reference["dropped_tie_ids"], f"Panel-dropped membership mismatch: {tag}")
    summary = {"scope": "Read-only reconstruction of assigned and retained DPO training membership; no model inference, training, or scientific-estimate changes.", "pair_pool": {"total": len(pairs), "camo": sum(n for k, n in kinds.items() if k.startswith("camo")), "ordinary": kinds["normal"], "by_kind": dict(sorted(kinds.items())), "panel_ties_camo": sum(p["kind"] != "normal" and p["panel_prefers_bad"] is None for p in prefs.values()), "panel_ties_ordinary": sum(p["kind"] == "normal" and p["panel_prefers_bad"] is None for p in prefs.values())}, "raw_load_counts": raw_counts, "training_configuration_evidence": configuration(source), "evaluation_definition": "camo_trained contains dose-assigned camouflaged IDs, before panel-tie exclusion; it is an assigned-training-split evaluation group, not actual retained training membership.", "interpretation": "Panel versus gold compares implemented labeling pipelines, jointly changing label direction, retention, and example/update exposure at the common epoch budget; it is not a label-direction-only causal contrast at matched membership and updates.", "arms": arms, "same_seed_common_full_dose_evaluation": common}
    macros = macro_values(summary)
    summary["macros"] = macros
    membership = {"ordering": "Pair inventory order drives seeded shuffles. All arrays preserve source order except explicitly sorted random_flip_ids. Training order is recorded before and after the source's final seeded shuffle.", "pair_preferences": prefs, "seed_splits": {str(seed): {group: identifiers(rows) for group, rows in split.items()} for seed, split in splits.items()}, "arms": memberships}
    tex = "".join(f"\\newcommand{{\\{key}}}{{{value}}}\n" for key, value in sorted(macros.items()))
    parsed_macros = {key: int(value) for key, value in re.findall(r"\\newcommand\{\\(RTrain[A-Za-z]+)\}\{(\d+)\}", tex)}
    require(parsed_macros == macros and len(tex.splitlines()) == len(macros), "Generated TeX macro round trip mismatch")
    outputs = {"training_counts.json": serialize(summary), "training_counts_membership.json": serialize(membership), "numbers_training.tex": tex, "training_counts.md": markdown_report(summary)}
    report_macros = set(re.findall(r"\\(RTrain[A-Za-z]+)", outputs["training_counts.md"]))
    require(report_macros <= set(macros), "Proposed manuscript text references undefined training macros")
    duplicate_counts, duplicate_text = duplicate_analysis(pairs, items, prefs, splits, arms, memberships, saved_runs, ledger)
    outputs["duplicate_content_checks.json"] = serialize(duplicate_counts)
    outputs["duplicate_content_checks.md"] = duplicate_text
    script = Path(__file__).read_bytes()
    require(not any(token.type == tokenize.COMMENT for token in tokenize.tokenize(io.BytesIO(script).readline)), "Reporting code must have zero comments")
    provenance = {"frozen_manifest": {"path": MANIFEST, "sha256": digest(frozen_bytes), "created_at": frozen["created_at"]}, "original_inputs": ledger, "copied_training_source": {"path": (Path(MANIFEST).parent / SOURCE).as_posix(), "sha256": digest(copied_source), "matches_manifest_and_original": True}, "reporting_code": {"path": Path(__file__).resolve().relative_to(root).as_posix(), "sha256": digest(script), "comments": 0}, "checks": {"manifest_bound_original_inputs": len(ledger), "saved_training_arms": len(arms), "all_saved_stats_exact_match": True, "item_panel_preferences_cross_checked": len(prefs), "item_judge_preferences_cross_checked": len(prefs) * len(JUDGES), "seed_splits_cross_checked": len(splits), "saved_evaluation_groups_exactly_matched": len(arms) * 3, "generated_numeric_macros": len(macros), "macro_round_trip_exact_match": True, "original_inputs_rehashed_after_reconstruction": True}, "execution_boundary": "Standard library only. No imports of the original module, torch, transformers, datasets, peft, or trl; no network, training, or model inference. Only seven undecorated pure source helpers are AST-extracted. Synthetic question and option strings are used solely to recover returned membership and label directions from build().", "outputs": {name: {"sha256": digest(value.encode("utf-8")), "bytes": len(value.encode("utf-8"))} for name, value in outputs.items()}}
    for path, entry in ledger.items():
        require(digest((root / path).read_bytes()) == entry["sha256"], f"Input changed during reconstruction: {path}")
    outputs["training_counts_provenance.json"] = serialize(provenance)
    return outputs, summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    outputs, summary = produce(root)
    destination = Path(__file__).parent
    for name, text in outputs.items():
        path = destination / name
        if args.check:
            require(path.exists() and path.read_bytes() == text.encode("utf-8"), f"Generated output differs: {name}")
        else:
            path.write_bytes(text.encode("utf-8"))
    print(serialize({"mode": "verified_without_writes" if args.check else "generated", "outputs": list(outputs), "arms": len(summary["arms"]), "panel_kept_by_seed": [summary["arms"][f"panel_s{seed}"]["counts"]["kept_total"] for seed in range(5)], "macro_count": len(summary["macros"])}))


if __name__ == "__main__":
    main()
