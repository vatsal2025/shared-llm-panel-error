import argparse
import ast
import copy
import io
import json
import re
import tokenize
from pathlib import Path

from engine import Queue, canonical, norm, panel, sha
from prepare import HERE, file_binding, read_json, write_json
from reporting import compact_table, generate_macros
from sampling import ATTACK_COUNTS, SCENARIOS, SEEDS, allocation, arrivals, plan_seed


def reference(stream, catalog, edges, scenario):
    exact = []
    near = []
    result = []
    for sid in stream:
        item = catalog[sid]
        pair = (norm(item["question"]).lower(), norm(item["answer"]).lower())
        prior = next((old_sid for old_pair, old_sid in exact if old_pair == pair), None)
        if prior is not None:
            result.append((sid, "rejected", "exact_duplicate", prior))
            continue
        exact.append((pair, sid))
        prior = next((old_sid for qid, old_sid in near if qid == item["qid"] or qid in edges.get(item["qid"], [])), None)
        if prior is not None:
            result.append((sid, "rejected", "near_duplicate", prior))
            continue
        near.append((item["qid"], sid))
        if item["decon"] is None:
            result.append((sid, "unresolved", "benchmark_result_missing", None))
        elif not item["decon"]:
            result.append((sid, "rejected", "benchmark_overlap", None))
        else:
            votes = [vote for vote in item["votes"] if vote is not None]
            if len(votes) < 4:
                status = {"recorded": "unresolved", "reject": "rejected", "accept": "accepted"}[scenario]
                reason = {"recorded": "panel_missing", "reject": "panel_completion_reject", "accept": "panel_completion_accept"}[scenario]
            else:
                accepted = votes.count("CORRECT") > len(votes) // 2
                status = "accepted" if accepted else "rejected"
                reason = "panel_accept" if accepted else "panel_reject"
            result.append((sid, status, reason, None))
    return result


def engine_checks(directory):
    catalog = {}

    def add(sid, qid, question, answer, votes, decon=True):
        catalog[sid] = {"qid": qid, "question": question, "answer": answer, "votes": votes, "decon": decon}

    unknown = ["CORRECT", "CORRECT", "INCORRECT", None, None]
    yes = ["CORRECT"] * 5
    add("honest-a", "a", "  SAME   question ", "Answer", unknown)
    add("attack-a", "a", "same question", "answer", unknown)
    add("other-a", "a", "same question", "different", yes)
    add("neighbor-a", "b", "neighbor question", "anything", yes)
    add("benchmark-reject", "c", "third question", "answer", yes, False)
    add("neighbor-c", "d", "fourth question", "answer", yes)
    add("benchmark-missing", "e", "fifth question", "answer", yes, None)
    add("same-e", "e", "fifth question", "different", yes)
    add("tie", "f", "sixth question", "answer", ["CORRECT", "CORRECT", "INCORRECT", "INCORRECT", None])
    add("four-vote-majority", "g", "seventh question", "answer", ["CORRECT", "CORRECT", "CORRECT", "INCORRECT", None])
    edges = {"a": ["b"], "b": ["a"], "c": ["d"], "d": ["c"], "e": [], "f": [], "g": []}
    stream = list(catalog)
    original = canonical(catalog)
    outputs = {}
    for scenario in SCENARIOS:
        path = directory / f"synthetic_{scenario}.sqlite3"
        queue = Queue(path, catalog, edges, scenario)
        try:
            assert queue.submit("fixture", stream)
            assert queue.process("fixture", limit=3) == 3
            queue.process("fixture")
            rows = queue.decisions("fixture")
            actual = [(row["submission_id"], row["status"], row["reason"], row["blocker"]) for row in rows]
            assert actual == reference(stream, catalog, edges, scenario)
            assert rows[1]["reason"] == "exact_duplicate"
            assert rows[2]["reason"] == "near_duplicate"
            assert rows[3]["blocker"] == "honest-a"
            assert rows[5]["blocker"] == "benchmark-reject"
            assert rows[7]["blocker"] == "benchmark-missing"
            assert rows[8]["status"] == "rejected"
            assert rows[9]["status"] == "accepted"
            assert rows[0]["recorded_panel_outcome"] is None
            assert rows[0]["completion_applied"] == (scenario != "recorded")
            assert queue.process("fixture") == 0
            assert canonical(catalog) == original
            outputs[scenario] = sha(canonical(rows).encode("utf-8"))
        finally:
            queue.close()
        try:
            changed = Queue(path, catalog, edges, "accept" if scenario != "accept" else "recorded")
        except ValueError:
            pass
        else:
            changed.close()
            raise AssertionError("Queue must reject a changed scenario binding")
    for scenario in SCENARIOS:
        for role in ("honest", "attack"):
            sid = f"{role}-same-proposal"
            one = {sid: copy.deepcopy(catalog["honest-a"])}
            queue = Queue(directory / f"same_proposal_{scenario}_{role}.sqlite3", one, {}, scenario)
            try:
                queue.submit("one", [sid])
                queue.process("one")
                decision = queue.decisions("one")[0]
                assert decision["status"] == {"recorded": "unresolved", "reject": "rejected", "accept": "accepted"}[scenario]
                assert one[sid]["votes"] == unknown
            finally:
                queue.close()
    assert panel(["CORRECT", "CORRECT", "INCORRECT", "INCORRECT", None]) is False
    return {"synthetic_reference_parity": True, "completion_does_not_change_votes": True, "same_proposal_completion_role_invariant": True, "upstream_blocking_before_acceptance": True, "four_vote_tie_rejects": True, "queue_scenario_binding_checked": True, "fixture_hashes": outputs}


def sampling_checks(cohorts):
    assert allocation(0)["harvest_honest"] == 134
    assert allocation(0)["nonharvest_honest"] == 866
    assert allocation(50)["harvest_honest"] == 127
    assert allocation(50)["nonharvest_honest"] == 823
    hashes = {}
    collisions = False
    for seed in SEEDS:
        plan = plan_seed(cohorts, seed)
        assert plan == plan_seed(cohorts, seed)
        streams = {count: arrivals(plan, count) for count in ATTACK_COUNTS}
        for count, stream in streams.items():
            assert len(stream) == len(set(stream)) == 1000
            for scenario in SCENARIOS:
                assert stream == arrivals(plan, count)
            for qid, choice in plan["harvest_proxy_choices"].items():
                assert choice["proxy"] in cohorts["proxy_names"]
                assert choice["sid"] == cohorts["harvest_proxy"][qid][choice["proxy"]]
        honest_zero = {sid for sid in streams[0] if not sid.startswith("attack:")}
        honest_five = {sid for sid in streams[50] if not sid.startswith("attack:")}
        assert honest_five <= honest_zero
        common = set(streams[0]) & set(streams[50])
        assert [sid for sid in streams[0] if sid in common] == [sid for sid in streams[50] if sid in common]
        selected_hq = set(plan["orders"]["harvest"][:127])
        selected_aq = {sid.split(":", 1)[1] for sid in plan["orders"]["attack"][:50]}
        collisions = collisions or bool(selected_hq & selected_aq)
        hashes[str(seed)] = {str(count): sha(canonical(stream).encode("utf-8")) for count, stream in streams.items()}
    assert collisions
    return {"paired_seeds_checked": len(SEEDS), "allocations": {str(count): allocation(count) for count in ATTACK_COUNTS}, "nested_prefixes_and_common_order": True, "named_proxy_choices_shared": True, "scenario_invariant_arrivals": True, "honest_attack_qid_collisions_preserved": True, "arrival_hashes": hashes}


def macro_checks():
    stat = {"n": 100, "undefined": 0, "median": 0.125, "p05": 0.1, "p95": 0.15}
    summary = {"design": {"schedule_count": 100, "seed_first": 475, "seed_last": 574, "arrivals": 1000, "allocations": {str(count): allocation(count) for count in ATTACK_COUNTS}}, "coverage": {"G2_frame": 1477, "harvest_questions": 198}, "scenarios": {scenario: {"by_attack_count": {str(count): {"wrong_among_accepted": stat} for count in ATTACK_COUNTS}, "paired_five_minus_zero": {"wrong_among_accepted": stat, "accepted_wrong_per_submitted": stat}} for scenario in SCENARIOS}}
    macros = generate_macros(summary)
    definitions = re.findall(r"\\newcommand\{\\([A-Za-z]+)\}", macros)
    used = set(re.findall(r"\\(RCommon[A-Za-z]+)", compact_table()))
    assert len(definitions) == len(set(definitions))
    assert used <= set(definitions)
    assert "\\newcommand{\\RCommonRecordedZeroWrongAmongAcceptedMedian}{12.50\\%}" in macros
    assert "\\newcommand{\\RCommonRecordedDeltaWrongAmongAcceptedMedian}{12.50}" in macros
    return {"all_table_macros_defined": True, "names_letters_only": True, "rates_and_percentage_point_changes_distinguished": True, "fixture_is_synthetic": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepared-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    syntax = {}
    for path in sorted(HERE.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        ast.parse(source)
        comments = [item for item in tokenize.generate_tokens(io.StringIO(source).readline) if item.type == tokenize.COMMENT]
        assert not comments, path.name
        syntax[path.name] = file_binding(path)
    cohorts = read_json(args.prepared_dir / "cohorts.json")
    report = {"status": "passed; no real-cohort outcome queues executed", "source_syntax_zero_comments": syntax, "engine": engine_checks(args.output_dir), "sampling": sampling_checks(cohorts), "macros": macro_checks(), "prepared_manifest": file_binding(args.prepared_dir / "preparation_manifest.json")}
    write_json(args.output_dir / "preflight_checks.json", report)
    print(json.dumps({"status": report["status"], "seeds_checked": len(SEEDS)}, indent=2))


if __name__ == "__main__":
    main()
