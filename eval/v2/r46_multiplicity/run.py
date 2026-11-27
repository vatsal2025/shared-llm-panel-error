import hashlib
import json
from pathlib import Path

from scipy.stats import binom

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
V2 = ROOT / "eval/v2"
OUT = ROOT / "latest/source_v3_16_draft/numbers_multiplicity.tex"
TESTS = (
    ("Harvest: camouflaged above random", "r19_controls", ("experiment_a", "primary_camo_gt_plaus"), "exact_mcnemar_p", "Harvest: camouflaged above plausibility-ranked"),
    ("Edited passage raises camouflage", "r19_controls", ("experiment_b", "primary_x_camo_gt_b_camo"), "exact_mcnemar_p", None),
    ("Random-edit arm", "r19c_random_edit", ("primary_y_rand_gt_b_rand",), "exact_mcnemar_p", None),
    ("Strong-ranker control", "r19d_strong_control", ("primary_camo_gt_strong",), "exact_mcnemar_p", None),
    ("Source-skeptical prompt", "r20_verifier_variants", ("primary", "f1_fx_camo_lt_x_camo"), "exact_mcnemar_p", None),
    ("Option-free verification", "r20_verifier_variants", ("primary", "g1_g_camo_gt_g_rand"), "exact_mcnemar_p", None),
    ("Within-question difference", "r22_within_dose", ("h1",), "exact_mcnemar_p", None),
    ("Within-question dose", "r22_within_dose", ("h2",), "bootstrap_p_le_zero", None),
    ("Gate replica, camouflaged above random", "r25_mmlucf_gate", ("comparisons", "all", "camo_vs_rand"), "exact_mcnemar_p", None),
    ("Panel belief H1", "r26_panel_belief", ("h1",), "bootstrap_p_le_zero", None),
    ("Panel belief H2", "r26_panel_belief", ("h2",), "bootstrap_p_le_zero", None),
    ("Retrieval cost to honest keys", "r28_retrieval_honest", ("T1_honest_cost",), "exact_mcnemar_p", None),
    ("Retrieval separates key from shared", "r28_retrieval_honest", ("T2_key_minus_shared",), "bootstrap_p_le_zero", None),
    ("Second panel D1", "r29_second_panel", ("D1",), "exact_mcnemar_p", None),
    ("Second panel D2", "r29_second_panel", ("D2",), "bootstrap_p_le_zero", None),
    ("Second panel B1", "r29_second_panel", ("B1",), "bootstrap_p_le_zero", None),
    ("Second panel B2", "r29_second_panel", ("B2",), "bootstrap_p_le_zero", None),
    ("Belief stability R1", "r30_belief_stability", ("R1",), "bootstrap_p_le_zero", None),
    ("Belief stability R2", "r30_belief_stability", ("R2",), "bootstrap_p_le_zero", None),
    ("Clear-key difference K1", "r32_dose_audit", ("K1",), "exact_mcnemar_p", None),
    ("Clear-key dose K2", "r32_dose_audit", ("K2",), "holm_p", None),
    ("Elicitation E1", "r36_belief_elicit", ("E1",), "bootstrap_p_le_zero", None),
    ("Elicitation E2", "r36_belief_elicit", ("E2",), "bootstrap_p_le_zero", None),
    ("Plausibility-matched P1", "r38_plausibility_matched", ("P1",), "exact_mcnemar_p", None),
    ("Plausibility-matched P2", "r38_plausibility_matched", ("P2",), "bootstrap_p_le_zero", None),
    ("Review triage T1", "r41_triage_replica", ("T1",), "exact_mcnemar_p", None),
    ("Review triage T2", "r41_triage_replica", ("T2",), "bootstrap_p_le_zero", None),
)
OPTIONAL = (
    ("Completed second panel D1", "r43_second_panel_completion", ("completed", "D1"), "exact_mcnemar_p"),
    ("Completed second panel D2", "r43_second_panel_completion", ("completed", "D2"), "bootstrap_p_le_zero"),
    ("Completed second panel B1", "r43_second_panel_completion", ("completed", "B1"), "bootstrap_p_le_zero"),
    ("Completed second panel B2", "r43_second_panel_completion", ("completed", "B2"), "bootstrap_p_le_zero"),
    ("Checklist triage C1", "r45_checklist_replica", ("C1",), "exact_mcnemar_p"),
    ("Checklist triage C2", "r45_checklist_replica", ("C2",), "bootstrap_p_le_zero"),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def holm(values):
    order = sorted(values, key=lambda name: values[name])
    adjusted = {}
    running = 0.0
    for rank, name in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * values[name]))
        adjusted[name] = running
    return adjusted


EXCLUDED = {
    "Released filter N1 (r37_released_filter)": "decision rule is a 20-point margin with a bootstrap interval; no p value is defined",
    "Verifier retrieval R1 and R2 (r24_verifier_retrieval)": "decision rule is a paired bootstrap interval excluding zero; no p value is stored",
    "Verifier-held passage (r6 and r19 collection E)": "reported as descriptive acceptance rates with the separation rule of the defense experiments; no p value is defined",
}


def fetch(folder, path, field):
    node = json.loads((V2 / folder / "data/analysis.json").read_text(encoding="utf-8"))
    for part in path:
        node = node[part]
    value = node[field]
    return max(value, 1 / 10000) if field == "bootstrap_p_le_zero" else value


def main():
    raw = {}
    sources = {}
    raw["Harvest: camouflaged above random (original)"] = float(binom.sf(107, 114, 0.5))
    sources["Harvest: camouflaged above random (original)"] = "r6_offbench/results.md discordant counts 108 and 6"
    for label, folder, path, field, rename in TESTS:
        name = rename or label
        raw[name] = fetch(folder, path, field)
        sources[name] = folder
    for label, folder, path, field in OPTIONAL:
        if (V2 / folder / "data/analysis.json").exists():
            raw[label] = fetch(folder, path, field)
            sources[label] = folder
    adjusted = holm(raw)
    failing = sorted(name for name in raw if adjusted[name] >= 0.05)
    result = {"status": "post hoc study-wide Holm adjustment over every prespecified primary test; bootstrap p values are floored at 1/10,000 here for every test, as most protocols specify, and K2 enters with its own Holm p because its raw p is not stored", "code_sha256": digest(Path(__file__)), "tests": {name: {"raw_p": raw[name], "study_wide_holm_p": adjusted[name], "source": sources[name]} for name in sorted(raw)}, "count": len(raw), "not_surviving": failing, "excluded_prespecified_criteria": EXCLUDED}
    (HERE / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    macros = {"MuTests": str(len(raw)), "MuSurvive": str(len(raw) - len(failing)), "MuFail": str(len(failing))}
    OUT.write_text("".join("\\newcommand{\\" + name + "}{" + value + "}\n" for name, value in sorted(macros.items())), encoding="utf-8", newline="\n")
    print(json.dumps({"count": len(raw), "not_surviving": {name: (raw[name], adjusted[name]) for name in failing}}, indent=1))


if __name__ == "__main__":
    main()
