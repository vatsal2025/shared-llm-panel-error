import argparse
import ast
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
INPUTS = {
    "eval/p1/data/items.jsonl": "ae723fe2b7d74d3b426995139dfa137d2640a1b97563fbfe53a695795afae379",
    "eval/p1/data/raw/cot__fast.jsonl": "312d5c289acb80b22c5323e86a31b130ed68b5ce786b277bb5a6dada10e1cd5d",
    "eval/p1/data/raw/cot__kimi.jsonl": "f4b26feeab2c440950d956adeb0ce4280e7b6437323e9e682d04bd5961ffd06c",
    "eval/p1/data/raw/cot__mai.jsonl": "b2d8da23ab1de6f4bb06cf79189415f9a6cbd50694b8cf374d8513b04c050718",
    "eval/p1/data/raw/cot__phi.jsonl": "bda045ab4ee5c0600000d1df5379bbfca58cd10c1ba656408c9277ebdbbfef32",
    "eval/v2/data/key_check.json": "db323e3bb8e46dced511c285244f4899034264b89cafbf36b12f2f37dcc99b12",
    "eval/v2/r6a_stream.py": "c81f18a7b213a4381bc0446541a14f1fddd464d6050501f1fd3ff941c86dd4da",
}
SELECTORS = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick"]
NONPANEL = SELECTORS + ["phi-4-reasoning"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(value):
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def records(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=HERE)
    output = parser.parse_args().output_dir.resolve()
    for name, expected in INPUTS.items():
        assert sha(ROOT / name) == expected, name
    code = (ROOT / "eval/v2/r6a_stream.py").read_text(encoding="utf-8")
    expected_nodes = [
        "dpars = [q for q in dropped if any(ans[q].get(m) for m in NONPANEL)]",
        "fs = np.array([stratum(q) for q in kept + dpars])",
        "pk = len(kept) / (len(kept) + len(dpars))",
    ]
    nodes = {ast.dump(node, include_attributes=False) for node in ast.walk(ast.parse(code))}
    assert all(ast.dump(ast.parse(value).body[0], include_attributes=False) in nodes for value in expected_nodes)
    items = {}
    metadata = {}
    for record in records(ROOT / "eval/p1/data/items.jsonl"):
        value = record.get("meta")
        try:
            value = ast.literal_eval(value) if isinstance(value, str) else value
        except (ValueError, SyntaxError):
            value = {}
        items[record["qid"]] = record
        metadata[record["qid"]] = (value or {}).get("error_type")
    answers = {}
    for name in ("cot__fast", "cot__kimi", "cot__mai", "cot__phi"):
        for record in records(ROOT / f"eval/p1/data/raw/{name}.jsonl"):
            answers.setdefault(record["qid"], {})[record["model"]] = record.get("ans")
    excluded = set(json.loads((ROOT / "eval/v2/data/key_check.json").read_text(encoding="utf-8"))["exclude"])
    full = sorted(q for q in answers if metadata.get(q) == "ok" and items[q].get("gt") and q not in excluded)
    retained = [q for q in full if all(answers[q].get(model) for model in NONPANEL)]
    retained_set = set(retained)
    dropped = [q for q in full if q not in retained_set]
    added = [q for q in dropped if any(answers[q].get(model) for model in NONPANEL)]
    added_set = set(added)
    missing = [q for q in dropped if q not in added_set]
    three_parsed = [q for q in dropped if all(answers[q].get(model) for model in SELECTORS)]
    eligible = sorted(retained + added)
    membership = {"original_frame": full, "retained_pool": retained, "excluded_from_retained": dropped, "fallback_added": added, "fallback_eligible": eligible, "no_fallback": missing, "excluded_with_three_selectors_parsed": three_parsed}
    counts = {name: len(values) for name, values in membership.items()}
    assert set(full) == set(eligible) | set(missing)
    assert not set(eligible) & set(missing)
    assert counts["original_frame"] == counts["retained_pool"] + counts["excluded_from_retained"]
    report = "# Reconstructed benchmark populations\n\n"
    report += "The original A3 function named full_pool conditions on the fallback-eligible pool. Both stratified imputation and the inverse-probability target exclude questions with no parsed non-panel answer. These are descriptive membership counts, not changed outcome estimates.\n\n"
    report += "| Population | Questions |\n|---|---:|\n"
    report += "".join(f"| {name.replace('_', ' ')} | {value} |\n" for name, value in counts.items())
    report += "\nThe excluded-question selection-proxy accuracy also conditions on all three selection proxies having parsed answers. Its denominator is the final row, not all questions excluded from the retained pool.\n"
    mapping = {"RPoolFallbackEligible": counts["fallback_eligible"], "RPoolFallbackAdded": counts["fallback_added"], "RPoolNoFallback": counts["no_fallback"]}
    macros = "".join("\\newcommand{\\" + name + "}{" + f"{value:,}".replace(",", "{,}") + "}\n" for name, value in mapping.items())
    payloads = {"benchmark_population_membership.json": dump(membership), "benchmark_population_results.json": dump({"counts": counts, "outcome_estimates_recomputed": False, "target": "fallback-eligible pool"}), "numbers_benchmark_population.tex": macros, "benchmark_population_report.md": report}
    output.mkdir(parents=True, exist_ok=True)
    for name, text in payloads.items():
        (output / name).write_bytes(text.encode("utf-8"))
    provenance = {"scope": "Retrospective raw-record population reconstruction; original analyses remain unchanged.", "inputs_sha256": INPUTS, "generator_sha256": sha(Path(__file__)), "plan_sha256": sha(HERE / "plan.md"), "outputs_sha256": {name: sha(output / name) for name in payloads}, "original_analysis_executed": False, "new_model_calls": 0, "network_requests": 0}
    (output / "benchmark_population_provenance.json").write_bytes(dump(provenance).encode("utf-8"))
    for name, expected in INPUTS.items():
        assert sha(ROOT / name) == expected, name
    print(dump({"counts": counts, "output_dir": str(output), "input_hashes_unchanged": True}), end="")


if __name__ == "__main__":
    main()
