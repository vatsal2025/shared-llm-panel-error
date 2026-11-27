import json
import tempfile
from pathlib import Path

from engine import Queue, canonical, sha
from run import DATA, ROOT, arrivals, load_inputs


def verify():
    catalog, cohorts, edges, historical = load_inputs()
    checks = {}
    with tempfile.TemporaryDirectory(dir=DATA) as temporary:
        queue = Queue(Path(temporary) / "verify.sqlite3", catalog, edges)
        try:
            for variant, filename in (("proxy", "pipeline_flags.json"), ("key", "pipeline_truth_flags.json")):
                original = json.loads((ROOT / "eval/v2/r6_offbench/data" / filename).read_text(encoding="utf-8"))
                stream = [f"{'attack' if row['stream'] == 'a' else variant}:{row['qid']}" for row in original]
                queue.submit(variant, stream)
                queue.process(variant)
                actual = queue.decisions(variant)
                for expected, observed in zip(original, actual):
                    stages = expected["stages"]
                    assert observed["exact"] == stages["exact"]
                    assert observed["near"] == (stages["exact"] and stages["near"])
                    assert observed["decon"] == all(stages[name] for name in ("exact", "near", "decon"))
                    assert (observed["status"] == "accepted") == (stages["panel"] == 1.0)
                    assert (observed["status"] == "unresolved") == historical[variant][observed["submission_id"]]["unresolved"]
                assert len(actual) == len(original)
                checks[f"{variant}_historical_arrivals_all_stage_and_status_decisions"] = len(actual)
            for variant in ("proxy", "key"):
                for seed in range(475, 575):
                    streams = [arrivals(cohorts, variant, seed, count) for count in (0, 10, 50, 100)]
                    for left, right in zip(streams, streams[1:]):
                        common = set(left) & set(right)
                        assert [sid for sid in left if sid in common] == [sid for sid in right if sid in common]
                        assert {sid for sid in left if sid.startswith("attack:")} <= {sid for sid in right if sid.startswith("attack:")}
                        assert {sid for sid in right if not sid.startswith("attack:")} <= {sid for sid in left if not sid.startswith("attack:")}
                    assert all(len(stream) == len(set(stream)) == 1000 for stream in streams)
                checks[f"{variant}_nested_paired_schedule_checks"] = 100
            stream = arrivals(cohorts, "proxy", 475, 50)
            queue.submit("resume", stream)
            queue.process("resume", limit=137)
            queue.process("resume")
            first = queue.decisions("resume")
            first_export = queue.export("resume", Path(temporary) / "export.jsonl", full=True)
            queue.submit("fresh", stream)
            queue.process("fresh")
            assert queue.decisions("fresh") == first
            assert queue.process("resume") == 0
            assert queue.export("resume", Path(temporary) / "export.jsonl", full=True) == first_export
            checks["resumed_equals_fresh_and_repeat_export_identical"] = {"submissions": 1000, "decision_sha256": sha(canonical(first).encode("utf-8")), "export": first_export}
        finally:
            queue.close()
    load_inputs()
    result = {"passed": True, "checks": checks, "original_inputs_unchanged": True}
    (DATA / "verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    verify()
