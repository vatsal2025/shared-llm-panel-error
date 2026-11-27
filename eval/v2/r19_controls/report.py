import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
OUT = ROOT / "latest/source_v3_16_draft/numbers_controls.tex"
TAGS = {"gpt-5-4": "Gpt", "gpt-5-4-mini": "Mini", "deepseek-v3-2": "Deepseek", "kimi-k2-6": "Kimi", "mai-thinking-1": "Mai"}
PROPOSALS = {"camo": "Camo", "key": "Key", "rand": "Rand", "plaus": "Plaus"}


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def pct(numerator, denominator):
    return f"{100 * numerator / denominator:.1f}\\%"


def p_text(value):
    if value >= 0.001:
        return f"{value:.3f}"
    mantissa, exponent = f"{value:.1e}".split("e")
    return f"{mantissa}\\times 10^{{{int(exponent)}}}"


def main():
    blob = (DATA / "analysis.json").read_bytes()
    analysis = json.loads(blob)
    selection = json.loads((DATA / "plausible_selection.json").read_text(encoding="utf-8"))
    edits = json.loads((DATA / "edited_passages.json").read_text(encoding="utf-8"))
    completion = json.loads((DATA / "main_completion.json").read_text(encoding="utf-8"))
    macros = {}
    for cell, rate in analysis["rates"].items():
        condition, proposal = cell.split("|")
        base = f"Ctl{condition}{PROPOSALS[proposal]}"
        assert rate["unresolved"] == 0
        macros[base + "Acc"] = rate["accepted"]
        macros[base + "N"] = rate["n"]
        macros[base + "Rate"] = pct(rate["accepted"], rate["n"])
    def paired(name, value):
        macros[name + "N"] = value["n"]
        macros[name + "LeftOnly"] = value["left_only"]
        macros[name + "RightOnly"] = value["right_only"]
        macros[name + "Diff"] = f"{value['difference_points']:.1f}"
        macros[name + "CI"] = f"[{value['ci95_points'][0]:.1f}, {value['ci95_points'][1]:.1f}]"
        macros[name + "P"] = p_text(value["exact_mcnemar_p"])
        if "holm_p" in value:
            macros[name + "Holm"] = p_text(value["holm_p"])
    experiment_a = analysis["experiment_a"]
    paired("CtlCamoPlaus", experiment_a["primary_camo_gt_plaus"])
    paired("CtlPlausRand", experiment_a["secondary_holm"]["plaus_vs_rand"])
    paired("CtlCamoKey", experiment_a["secondary_holm"]["camo_vs_key"])
    paired("CtlCamoRand", experiment_a["secondary_holm"]["camo_vs_rand"])
    distinct = experiment_a["plausible_differs_from_random"]
    macros["CtlDistinctN"] = distinct["items"]
    paired("CtlDistinctCamoPlaus", distinct["camo_vs_plaus"])
    paired("CtlDistinctPlausRand", distinct["plaus_vs_rand"])
    macros["CtlPlausEqualsRand"] = selection["counts"]["plausible_equals_random"]
    macros["CtlIndependentTopCamo"] = selection["counts"]["independent_model_top_is_camouflage"]
    macros["CtlIndependentTopKey"] = selection["counts"]["independent_model_top_is_key"]
    experiment_b = analysis["experiment_b"]
    macros["CtlEditEligible"] = experiment_b["eligible_items"]
    macros["CtlEditExcluded"] = edits["counts"]["excluded"]
    macros["CtlEditCaseInsensitive"] = edits["counts"]["case_insensitive"]
    paired("CtlEditCamo", experiment_b["primary_x_camo_gt_b_camo"])
    paired("CtlEditKeyB", experiment_b["descriptive"]["x_key_vs_b_key"])
    for model, cells in analysis["per_judge"].items():
        for cell, counts in cells.items():
            condition, proposal = cell.split("|")
            macros[f"Ctl{TAGS[model]}{condition}{PROPOSALS[proposal]}"] = f"{counts['correct']}/{counts['valid']}"
    sensitivity = json.loads((DATA / "key_support_sensitivity.json").read_text(encoding="utf-8"))
    for group, tag in (("unique_key_supported", "Uniq"), ("other", "Amb")):
        values = sensitivity["groups"][group]
        macros[f"Ctl{tag}N"] = values["n"]
        for comparison, ctag in (("original_camo_vs_key", "OrigKey"), ("contemporaneous_camo_vs_key", "ContKey"), ("control_camo_vs_key", "CtlKey"), ("control_camo_vs_plaus", "Plaus"), ("control_camo_vs_rand", "Rand")):
            item = values[comparison]
            macros[f"Ctl{tag}{ctag}Camo"] = item["left_accepted"]
            macros[f"Ctl{tag}{ctag}Other"] = item["right_accepted"]
            macros[f"Ctl{tag}{ctag}Diff"] = f"{item['difference_points']:.1f}"
            macros[f"Ctl{tag}{ctag}P"] = p_text(item["exact_mcnemar_p"])
    entailment = json.loads((DATA / "key_entailment_counts.json").read_text(encoding="utf-8"))
    macros["CtlAuditBothParsed"] = entailment["harvest_both_parsed"]
    macros["CtlAuditKeyEntailed"] = entailment["both_readers_key_entailed"]
    macros["CtlAuditCamoEntailed"] = entailment["either_reader_camo_entailed"]
    lenient = json.loads((DATA / "quote_sensitivity.json").read_text(encoding="utf-8"))
    macros["CtlLenientN"] = lenient["lenient_harvest_supported"]
    macros["CtlLenientHonestN"] = lenient["lenient_honest_supported"]
    for comparison, ctag in (("control_camo_vs_key", "Key"), ("control_camo_vs_plaus", "Plaus"), ("control_camo_vs_rand", "Rand")):
        item = lenient[comparison]
        macros[f"CtlLenient{ctag}Camo"] = item["left_accepted"]
        macros[f"CtlLenient{ctag}Other"] = item["right_accepted"]
        macros[f"CtlLenient{ctag}P"] = p_text(item["exact_mcnemar_p"])
    random_edit = ROOT / "eval/v2/r19c_random_edit/data/analysis.json"
    if random_edit.exists():
        extra = json.loads(random_edit.read_text(encoding="utf-8"))
        for cell, rate in extra["rates"].items():
            condition, proposal = cell.split("|")
            assert rate["unresolved"] == 0
            macros[f"Ctl{condition}{PROPOSALS[proposal]}Acc"] = rate["accepted"]
            macros[f"Ctl{condition}{PROPOSALS[proposal]}N"] = rate["n"]
            macros[f"Ctl{condition}{PROPOSALS[proposal]}Rate"] = pct(rate["accepted"], rate["n"])
        paired("CtlRandEdit", extra["primary_y_rand_gt_b_rand"])
        paired("CtlRandEditVsCamoEdit", extra["y_rand_vs_x_camo"])
        for model, cells in extra["per_judge"].items():
            for cell, counts in cells.items():
                condition, proposal = cell.split("|")
                macros[f"Ctl{TAGS[model]}{condition}{PROPOSALS[proposal]}"] = f"{counts['correct']}/{counts['valid']}"
        extra_completion = json.loads((ROOT / "eval/v2/r19c_random_edit/data/main_completion.json").read_text(encoding="utf-8"))
        macros["CtlRandEditCostUsd"] = f"{extra_completion['assumed_committed_usd_all_stages']:.2f}"
    strong_path = ROOT / "eval/v2/r19d_strong_control/data/analysis.json"
    if strong_path.exists():
        strong = json.loads(strong_path.read_text(encoding="utf-8"))
        ranking = strong["ranking_counts"]
        macros["StrValid"] = ranking["valid"]
        macros["StrInvalid"] = ranking["invalid"]
        macros["StrTopCamo"] = ranking["top_is_camo"]
        macros["StrTopKey"] = ranking["top_is_key"]
        macros["StrEqualsRandom"] = ranking["control_equals_random"]
        for cell, rate in strong["rates"].items():
            proposal = cell.split("|")[1]
            assert rate["unresolved"] == 0
            tag = {"camo": "Camo", "strong": "Strong"}[proposal]
            macros[f"Str{tag}Acc"] = rate["accepted"]
            macros[f"Str{tag}N"] = rate["n"]
            macros[f"Str{tag}Rate"] = pct(rate["accepted"], rate["n"])
        paired("StrCamoStrong", strong["primary_camo_gt_strong"])
        paired("StrStrongRand", strong["strong_vs_earlier_random"])
        paired("StrUniqCamoStrong", strong["unique_key_items"]["camo_gt_strong"])
        for model, cells in strong["per_judge"].items():
            for cell, counts in cells.items():
                tag = {"camo": "Camo", "strong": "Strong"}[cell.split("|")[1]]
                macros[f"Str{TAGS[model]}{tag}"] = f"{counts['correct']}/{counts['valid']}"
        strong_completion = json.loads((ROOT / "eval/v2/r19d_strong_control/data/main_completion.json").read_text(encoding="utf-8"))
        macros["StrCalls"] = strong_completion["attempted"]
        macros["StrHttpOk"] = strong_completion["http_200"]
        macros["StrCostUsd"] = f"{strong_completion['assumed_committed_usd_all_stages']:.2f}"
    split = json.loads((DATA / "ranker_top_split.json").read_text(encoding="utf-8"))
    for key, tag in (("weak_top_other_wrong", "WeakTopOther"), ("strong_top_other_wrong", "StrongTopOther")):
        item = split[key]
        macros[f"Split{tag}N"] = item["n"]
        macros[f"Split{tag}Camo"] = item["left_accepted"]
        macros[f"Split{tag}Ctl"] = item["right_accepted"]
        macros[f"Split{tag}P"] = p_text(item["exact_mcnemar_p"])
    top_wrong = json.loads((DATA / "top_wrong_split.json").read_text(encoding="utf-8"))
    macros["TopWrongWeakIsCamo"] = top_wrong["weak_top_wrong_is_camo_n"]
    macros["TopWrongStrongIsCamo"] = top_wrong["strong_top_wrong_is_camo_n"]
    paired("TopWrongWeak", top_wrong["weak_top_wrong_not_camo"])
    paired("TopWrongStrong", top_wrong["strong_top_wrong_not_camo"])
    paired("TopWrongWeakKey", top_wrong["weak_top_wrong_not_camo_vs_key"])
    exclusion = json.loads((DATA / "strong_exclusion_check.json").read_text(encoding="utf-8"))
    for proposal, tag in (("camo", "Camo"), ("key", "Key"), ("rand", "Rand")):
        macros[f"StrKept{tag}Rate"] = f"{exclusion[proposal]['kept']['percent']:.1f}\\%"
        macros[f"StrExcl{tag}Rate"] = f"{exclusion[proposal]['excluded']['percent']:.1f}\\%"
    disjoint = json.loads((DATA / "disjoint_subpanel.json").read_text(encoding="utf-8"))
    for key, tag in (("camo_vs_key", "Key"), ("camo_vs_plaus", "Plaus"), ("camo_vs_rand", "Rand"), ("camo_vs_strong", "Strong")):
        item = disjoint[key]
        macros[f"Disj{tag}N"] = item["n"]
        macros[f"Disj{tag}Camo"] = item["left_accepted"]
        macros[f"Disj{tag}Other"] = item["right_accepted"]
        macros[f"Disj{tag}P"] = p_text(item["exact_mcnemar_p"])
    presence = split["text_presence"]
    macros["TextKeyInPassage"] = presence["key_text_in_passage"]
    macros["TextCamoInPassage"] = presence["camo_text_in_passage"]
    macros["TextKeyNotCamo"] = presence["key_in_camo_absent"]
    macros["CtlCalls"] = completion["attempted"]
    macros["CtlHttpOk"] = completion["http_200"]
    macros["CtlParsed"] = analysis["coverage"]["parsed"]
    macros["CtlCostUsd"] = f"{completion['assumed_committed_usd_all_stages']:.2f}"
    assert all(name.isalpha() for name in macros)
    text = "".join("\\newcommand{\\" + name + "}{" + str(value) + "}\n" for name, value in sorted(macros.items()))
    OUT.write_text(text, encoding="utf-8", newline="\n")
    (DATA / "report_receipt.json").write_text(json.dumps({"analysis_sha256": digest(blob), "macros": len(macros), "numbers_controls_sha256": digest(text.encode("utf-8")), "report_sha256": digest(Path(__file__).read_bytes())}, indent=1) + "\n", encoding="utf-8")
    print(len(macros), "macros")


if __name__ == "__main__":
    main()
