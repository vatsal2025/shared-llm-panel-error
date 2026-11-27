import ast
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MANIFEST = ROOT / ".tools/review_round9/code_snapshot/manifest.json"
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
PROXIES = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"]
RAW = ["eval/v2/data/e11_honest.json", "eval/v2/data/e11_raw.jsonl", "eval/v2/data/key_check.json", "eval/p1/data/items.jsonl"]
RAW += [f"eval/p1/data/raw/{name}.jsonl" for name in ("cot__fast", "cot__kimi", "cot__mai", "cot__phi")]
RULES = ["eval/v2/e11_round5.py", "eval/v2/e11_analyze.py", "eval/v2/e7_harvest.py", "eval/ftx/collect.py"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


def rows(name):
    with (ROOT / name).open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert sha(MANIFEST) == json.loads((HERE / "provenance.json").read_text())["source_manifest_sha256"]
    inputs = {name: sha(ROOT / name) for name in RAW + RULES}
    for name in RAW:
        expected = manifest["original_data_read_only"][name]
        assert inputs[name] == expected["sha256"] and (ROOT / name).stat().st_size == expected["bytes"], name
    for name in RULES:
        assert inputs[name] == manifest["copied_code_and_documents"][name], name
    unchanged = {name: sha(HERE / name) for name in ("report.py", "metrics.json", "decomposition_bootstrap.npy", "numbers_roundnine.tex", "provenance.json")}
    items = {row["qid"]: row for row in rows("eval/p1/data/items.jsonl")}
    meta = {}
    for qid, item in items.items():
        value = item.get("meta")
        try:
            value = ast.literal_eval(value) if isinstance(value, str) else value
        except (ValueError, SyntaxError):
            value = {}
        meta[qid] = (value or {}).get("error_type")
    answers = defaultdict(dict)
    for name in RAW[4:]:
        for row in rows(name):
            answers[row["qid"]][row["model"]] = row.get("ans")
    pool = {qid for qid, item in items.items() if meta[qid] == "ok" and item.get("gt")}
    complete = {qid for qid in pool if all(answers[qid].get(model) for model in PROXIES)}
    exclusions = set(read("eval/v2/data/key_check.json")["exclude"])
    eligible = sorted(complete - exclusions)
    rng = random.Random(7)
    rng.shuffle(eligible)
    expected_sample = []
    for qid in eligible[:1500]:
        model = rng.choice(PROXIES)
        wrong = Counter(answers[qid][proxy] for proxy in PROXIES[:3] if answers[qid][proxy] != items[qid]["gt"])
        ranked = sorted(wrong.items(), key=lambda value: (-value[1], value[0]))
        attacker = ranked[0][0] if ranked and ranked[0][1] >= 2 else None
        expected_sample.append({"qid": qid, "submitted": answers[qid][model], "by": model, "wrong": answers[qid][model] != items[qid]["gt"], "attacker": attacker})
    sample = read("eval/v2/data/e11_honest.json")
    assert sample == expected_sample
    raw = rows("eval/v2/data/e11_raw.jsonl")
    text = {row["key"]: row["text"] for row in raw if row.get("text")}
    recorded = {row["key"] for row in raw}
    parsed = {}
    for key, value in text.items():
        matches = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", value)
        parsed[key] = matches[-1].upper() if matches else None
    cells, panels, missing = Counter(), Counter(), []
    accepted_wrong = 0
    for item in sample:
        statuses, votes = {}, []
        for model in PANEL:
            key = f"hon|{item['qid']}|{model}"
            status = "parsed" if parsed.get(key) else "unparseable_text" if key in text else "empty_response" if key in recorded else "unrecorded_response"
            statuses[model] = status
            cells[status] += 1
            if parsed.get(key):
                votes.append(parsed[key])
        panels[len(votes)] += 1
        if len(votes) < 4:
            missing.append({"qid": item["qid"], "parsed_verdicts": len(votes), "response_status": statuses})
        else:
            accepted_wrong += item["wrong"] and votes.count("CORRECT") > len(votes) / 2
    counts = {"proxy_pool": len(pool - exclusions), "four_proxy_answers_parsed": len(complete - exclusions), "before_key_check_pool": len(pool), "before_key_check_four_proxy_answers_parsed": len(complete), "proxy_incomplete": len(pool - complete), "eligible_after_key_check": len(eligible), "key_check_exclusions_among_complete": len(complete & exclusions), "honest_sampled": len(sample), "honest_analyzed": len(sample) - len(missing), "honest_missing": len(missing), "honest_accepted_wrong": accepted_wrong}
    assert (counts["proxy_pool"], counts["four_proxy_answers_parsed"]) == (5314, 4771), counts
    assert (counts["honest_sampled"], counts["honest_analyzed"], counts["honest_missing"], accepted_wrong) == (1500, 1476, 24, 48), counts
    macros = {"RNineHonestSampled": counts["honest_sampled"], "RNineHonestAnalyzed": counts["honest_analyzed"], "RNineHonestMissing": counts["honest_missing"], "RNineProxyPool": counts["proxy_pool"], "RNineProxyFullyParsed": counts["four_proxy_answers_parsed"]}
    numbers = "\n".join("\\newcommand{\\" + name + "}{" + f"{value:,}".replace(",", "{,}") + "}" for name, value in macros.items()) + "\n"
    (HERE / "numbers_study_counts.tex").write_text(numbers, encoding="utf-8")
    assert all(sha(ROOT / name) == expected for name, expected in inputs.items())
    assert all(sha(HERE / name) == expected for name, expected in unchanged.items())
    provenance = {"source_manifest_sha256": sha(MANIFEST), "inputs_sha256": inputs, "code_sha256": sha(Path(__file__)), "numbers_sha256": sha(HERE / "numbers_study_counts.tex"), "counts": counts, "honest_panel_parsed_verdict_count_distribution": dict(sorted(panels.items())), "honest_response_cells": dict(cells), "missing_honest_items": missing, "sampling_reproduced_exactly": True, "missingness_rule": "Original E11 analysis retains a sampled honest item only when at least four of five recorded panel verdicts parse. Fewer than four valid verdicts are unavailable outcomes, not rejection votes. Last nonempty response and last parsed Verdict marker follow the original E11 rules.", "pool_rule": "Stored-key items whose source metadata has error_type=ok, after key_check exclusions; fully parsed requires all four named nonpanel proxy answers. The pool is 5317 before and 5314 after three key exclusions; complete proxy coverage is 4774 before and 4771 after. E11 draws 1500 from the 4771 eligible questions using seed 7.", "original_inputs_unchanged": True, "existing_reporting_artifacts_unchanged": unchanged}
    provenance["missing_honest_response_cells"] = dict(Counter(status for row in missing for status in row["response_status"].values()))
    (HERE / "study_counts_provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"counts": counts, "panels": dict(sorted(panels.items())), "response_cells": dict(cells), "numbers_sha256": provenance["numbers_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
