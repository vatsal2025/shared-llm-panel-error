from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MANIFEST = ROOT / ".tools/review_round9/code_snapshot/manifest.json"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
PROXIES = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
INPUTS = {}


def read(name):
    expected = json.loads(MANIFEST.read_text(encoding="utf-8"))["original_data_read_only"][name]
    raw = (ROOT / name).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == expected["sha256"] and len(raw) == expected["bytes"], name
    INPUTS[name] = digest
    return raw.decode("utf-8-sig")


def rows(name):
    return [json.loads(line) for line in read(name).splitlines() if line.strip()]


def verdicts(name):
    result = {}
    for row in rows(name):
        if row.get("text"):
            matches = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", row["text"])
            result[row["key"]] = matches[-1].upper() if matches else None
    return result


def majority(values, prefix, suffix):
    votes = [values.get(f"{prefix}|{suffix}|{model}") for model in PANEL]
    valid = [vote for vote in votes if vote is not None]
    return float(valid.count("CORRECT") > len(valid) / 2) if len(valid) >= 4 else None


def decomposition():
    exclusions = set(json.loads(read("eval/v2/data/key_check.json"))["exclude"])
    harvest = [item for item in json.loads(read("eval/v2/data/e7_items.json")) if item["qid"] not in exclusions]
    core = [item for item in json.loads(read("eval/camo/data/items.json")) if item["qid"] not in exclusions]
    selected_v = verdicts("eval/v2/data/e7_raw.jsonl")
    core_v = verdicts("eval/camo/data/raw.jsonl")
    ordinary_v = verdicts("eval/v2/data/e11_raw.jsonl")
    ordinary_rows = json.loads(read("eval/v2/data/e11_honest.json"))
    answers = defaultdict(dict)
    for filename in ("cot__fast", "cot__phi"):
        for row in rows(f"eval/p1/data/raw/{filename}.jsonl"):
            answers[row["qid"]][row["model"]] = row.get("ans")
    ordinary = {}
    for item in ordinary_rows:
        accepted = majority(ordinary_v, "hon", item["qid"])
        if accepted is not None:
            assert item["qid"] not in ordinary
            ordinary[item["qid"]] = float(item["wrong"]) * accepted
    random_outcomes = {}
    for items, votes in ((core, core_v), (harvest, selected_v)):
        for item in items:
            accepted = majority(votes, item["qid"], "rand")
            if accepted is not None:
                assert item["qid"] not in random_outcomes
                random_outcomes[item["qid"]] = accepted
    selected = {}
    for item in harvest:
        qid = item["qid"]
        accepted = {condition: majority(selected_v, qid, condition) for condition in ("camo", "rand", "key")}
        assert accepted["camo"] is not None
        known, imputed = 0.0, 0
        for model in PROXIES:
            answer = answers[qid][model]
            assert answer in "ABCD"
            if answer == item["key"]:
                continue
            if answer == item["camo"]:
                known += accepted["camo"]
            elif answer == item.get("rand") and accepted["rand"] is not None:
                known += accepted["rand"]
            else:
                imputed += 1
        selected[qid] = (known / 4, imputed / 4, accepted["camo"])
    ids = sorted(set(ordinary) | set(selected) | set(random_outcomes))
    index = {qid: i for i, qid in enumerate(ids)}
    ordinary_ids = np.array([index[qid] for qid in ordinary])
    selected_ids = np.array([index[qid] for qid in selected])
    random_ids = np.array([index[qid] for qid in random_outcomes])
    oo = np.array(list(ordinary.values()))
    ss = np.array(list(selected.values()))
    rr = np.array(list(random_outcomes.values()))
    strata = defaultdict(list)
    for qid in ids:
        strata[(qid in ordinary, qid in selected, qid in random_outcomes)].append(index[qid])

    def estimate(weights):
        baseline = np.average(oo, weights=weights[ordinary_ids])
        random_rate = np.average(rr, weights=weights[random_ids])
        known, imputed, attack = np.average(ss, axis=0, weights=weights[selected_ids])
        same = known + imputed * random_rate
        difference = attack - baseline
        return (same - baseline) / difference if difference else np.nan

    point = estimate(np.ones(len(ids)))
    rng = np.random.default_rng(20261019)
    draws = []
    for _ in range(10000):
        weights = np.zeros(len(ids), dtype=int)
        for group in strata.values():
            sampled = rng.choice(group, len(group), replace=True)
            weights += np.bincount(sampled, minlength=len(ids))
        draws.append(estimate(weights))
    draws = np.array(draws)
    valid = np.isfinite(draws)
    interval = np.percentile(draws[valid], [2.5, 97.5]).tolist()
    baseline = float(oo.mean())
    random_rate = float(rr.mean())
    known, unknown, attack = ss.mean(axis=0)
    completion = [(known + unknown * value - baseline) / (attack - baseline) for value in (0, 1)]
    assert len(selected) == 117 and len(ordinary) == 1476
    assert int(oo.sum()) == 48 and int(ss[:, 2].sum()) == 84
    assert int(round(ss[:, 1].sum() * 4)) == 6
    return {
        "point": float(point), "choice_share_bootstrap_ci": interval,
        "remaining_share": float(1 - point), "remaining_share_bootstrap_ci": [1 - interval[1], 1 - interval[0]],
        "choice_share_missing_alternative_completion_bounds": [float(value) for value in completion],
        "same_question_accepted_wrong_completion_bounds": [float(known), float(known + unknown)],
        "same_question_accepted_wrong_plugin": float(known + unknown * random_rate),
        "ordinary_baseline": baseline, "attack_rate": float(attack), "random_imputation_rate": random_rate,
        "selected_questions": len(selected), "ordinary_questions": len(ordinary), "random_proposal_questions": len(random_outcomes),
        "imputed_proxy_responses": int(round(ss[:, 1].sum() * 4)), "selected_proxy_responses": len(selected) * 4,
        "membership_stratum_sizes": {str(key): len(group) for key, group in strata.items()},
        "bootstrap_draws": len(draws), "bootstrap_seed": 20261019, "undefined_draws": int((~valid).sum()),
        "method": "Joint question bootstrap stratified by membership in ordinary, harvested, and random-proposal samples. Shared question weights propagate dependence across samples; all four proxy answers and all panel conditions remain together. The random imputation rate is re-estimated in every replicate.",
        "limits": "Descriptive uncertainty conditional on observed cohorts, fixed models and recorded verdicts. This plug-in algebra is not causal mediation, random assignment of question selection, or key validation. Deterministic missing-alternative completion bounds hold all observed rates fixed and are separate from bootstrap uncertainty.",
    }, draws


def main():
    result, draws = decomposition()
    metrics = {"decomposition": result}
    (HERE / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    np.save(HERE / "decomposition_bootstrap.npy", draws)
    names = {
        "RNineChoiceShare": f"{result['point'] * 100:.0f}\\%",
        "RNineChoiceCI": f"[{result['choice_share_bootstrap_ci'][0] * 100:.1f},{result['choice_share_bootstrap_ci'][1] * 100:.1f}]",
        "RNineRemainingCI": f"[{result['remaining_share_bootstrap_ci'][0] * 100:.1f},{result['remaining_share_bootstrap_ci'][1] * 100:.1f}]",
        "RNineChoiceCompletionLo": f"{result['choice_share_missing_alternative_completion_bounds'][0] * 100:.1f}\\%",
        "RNineChoiceCompletionHi": f"{result['choice_share_missing_alternative_completion_bounds'][1] * 100:.1f}\\%",
        "RNineImputed": str(result["imputed_proxy_responses"]), "RNineProxyResponses": str(result["selected_proxy_responses"]),
        "RNineBootstrapDraws": f"{result['bootstrap_draws']:,}".replace(",", "{,}"), "RNineBootstrapSeed": str(result["bootstrap_seed"]),
    }
    (HERE / "numbers_roundnine.tex").write_text("\n".join("\\newcommand{\\" + name + "}{" + value + "}" for name, value in names.items()) + "\n", encoding="utf-8")
    assert all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest for name, digest in INPUTS.items())
    provenance = {"source_manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(), "inputs": INPUTS, "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "original_inputs_unchanged": True}
    (HERE / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
