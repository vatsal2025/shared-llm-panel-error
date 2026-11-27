from __future__ import annotations

import argparse
import ast
import hashlib
import importlib
import io
import json
import os
import shutil
import sqlite3
import stat
import sys
import tempfile
import tokenize
import unittest
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
ING = HERE.parents[1]
DATA = ING / "data"
ROOT = ING.parents[2]
SNAPSHOT = HERE / "executed_v1"
SOURCES = ("engine.py", "prepare.py", "run.py", "test_engine.py")


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode("utf-8")


def frozen_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)
    path.chmod(stat.S_IREAD)


def verify_originals():
    inputs = read(DATA / "input_manifest.json")
    for name, expected in inputs["inputs"].items():
        assert sha(ROOT / name) == expected, name
    for name, expected in inputs["outputs"].items():
        assert sha(DATA / name) == expected, name


def verify_final(final, changed=()):
    for name, expected in final["data_files"].items():
        assert sha(DATA / name) == expected, name
    for name, expected in final["exports"].items():
        assert sha(DATA / "exports" / name) == expected, name
    for name, expected in final["source_files"].items():
        if name not in changed:
            assert sha(ING / name) == expected, name


def snapshot():
    if SNAPSHOT.exists():
        raise ValueError("The executed-code snapshot already exists")
    prior = read(DATA / "final_manifest.json")
    binding = read(DATA / "execution_binding.json")
    verify_originals()
    verify_final(prior)
    for name, expected in binding["code_sha256"].items():
        assert sha(ING / name) == expected, name
    assert sha(DATA / "input_manifest.json") == binding["input_manifest_sha256"]
    files = {name: ING / name for name in SOURCES}
    files.update({name: DATA / name for name in ("execution_binding.json", "final_manifest.json")})
    record = {"version": "executed_v1", "captured_at_utc": datetime.now(timezone.utc).isoformat(), "purpose": "Preserve the exact executed code and pre-transition provenance before a constructor resource-lifecycle correction", "files": {}}
    for name, path in files.items():
        content = path.read_bytes()
        frozen_write(SNAPSHOT / name, content)
        record["files"][name] = {"original_path": path.relative_to(ROOT).as_posix(), "sha256": sha(path), "bytes": len(content)}
    frozen_write(SNAPSHOT / "snapshot_manifest.json", encode(record))
    print(json.dumps({"snapshot": str(SNAPSHOT), "snapshot_manifest_sha256": sha(SNAPSHOT / "snapshot_manifest.json"), "preserved_files": list(files)}, indent=2))


def checked_snapshot():
    record = read(SNAPSHOT / "snapshot_manifest.json")
    for name, info in record["files"].items():
        assert sha(SNAPSHOT / name) == info["sha256"]
        assert (SNAPSHOT / name).stat().st_size == info["bytes"]
    return record


def check_limited_change():
    before = ast.parse((SNAPSHOT / "engine.py").read_text(encoding="utf-8"))
    after = ast.parse((ING / "engine.py").read_text(encoding="utf-8"))
    for tree in (before, after):
        queue = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Queue")
        queue.body = [node for node in queue.body if not isinstance(node, ast.FunctionDef) or node.name != "__init__"]
    assert ast.dump(before) == ast.dump(after), "Engine changes extend beyond Queue.__init__"
    for name in ("prepare.py", "run.py"):
        assert (ING / name).read_bytes() == (SNAPSHOT / name).read_bytes(), name
    for path in (ING / "engine.py", ING / "test_engine.py", Path(__file__)):
        assert not any(token.type == tokenize.COMMENT for token in tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline)), str(path)


def transition():
    if (HERE / "transition.json").exists():
        raise ValueError("This one-time binding transition has already been recorded")
    snapshot_record = checked_snapshot()
    prior_final = read(SNAPSHOT / "final_manifest.json")
    prior_binding = read(SNAPSHOT / "execution_binding.json")
    assert (DATA / "execution_binding.json").read_bytes() == (SNAPSHOT / "execution_binding.json").read_bytes()
    assert (DATA / "final_manifest.json").read_bytes() == (SNAPSHOT / "final_manifest.json").read_bytes()
    verify_originals()
    verify_final(prior_final, changed=("engine.py", "test_engine.py"))
    check_limited_change()
    sys.path.insert(0, str(ING))
    engine = importlib.import_module("engine")
    run = importlib.import_module("run")
    tests = unittest.defaultTestLoader.loadTestsFromName("test_engine")
    test_log = io.StringIO()
    test_result = unittest.TextTestRunner(stream=test_log, verbosity=2).run(tests)
    if not test_result.wasSuccessful():
        raise AssertionError(test_log.getvalue())
    catalog, cohorts, edges, historical = run.load_inputs()
    runs = read(DATA / "runs.json")
    assert len(runs) == 800
    copied_database_sha = None
    verified = []
    with tempfile.TemporaryDirectory(prefix="replay_", dir=HERE) as temp:
        scratch = Path(temp)
        copied = scratch / "queue.sqlite3"
        shutil.copyfile(DATA / "queue.sqlite3", copied)
        copied_database_sha = sha(copied)
        assert copied_database_sha == prior_final["data_files"]["queue.sqlite3"]
        queue = engine.Queue(copied, catalog, edges)
        try:
            assert queue.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert queue.db.execute("SELECT COUNT(*), COUNT(decision) FROM queue").fetchone() == (800000, 800000)
            for saved in runs:
                rid = saved["run_id"]
                arrivals = run.arrivals(cohorts, saved["variant"], saved["seed"], saved["attack_count"])
                assert engine.sha(engine.canonical(arrivals).encode("utf-8")) == saved["arrival_sha256"]
                assert queue.submit(rid, arrivals) is False
                assert queue.process(rid) == 0
                rows = queue.decisions(rid)
                assert len(rows) == 1000
                assert engine.sha(engine.canonical(rows).encode("utf-8")) == saved["decision_sha256"]
                destination = scratch / (rid + ".jsonl")
                output = queue.export(rid, destination)
                assert output == saved["export"]
                assert destination.read_bytes() == (DATA / "exports" / destination.name).read_bytes()
                verified.append({"run_id": rid, "decision_sha256": saved["decision_sha256"], "export_sha256": output["sha256"], "accepted": output["accepted"]})
                if len(verified) % 100 == 0:
                    print(f"Verified {len(verified)}/800 existing saved queues and byte-identical exports", flush=True)
        finally:
            queue.close()
        assert sha(copied) == copied_database_sha, "Replay modified the copied database"
    verify_originals()
    verify_final(prior_final, changed=("engine.py", "test_engine.py"))
    assert (DATA / "execution_binding.json").read_bytes() == (SNAPSHOT / "execution_binding.json").read_bytes()
    assert (DATA / "final_manifest.json").read_bytes() == (SNAPSHOT / "final_manifest.json").read_bytes()
    new_binding = {"code_sha256": {name: sha(ING / name) for name in ("engine.py", "prepare.py", "run.py")}, "input_manifest_sha256": sha(DATA / "input_manifest.json")}
    verification = {"verified_at_utc": datetime.now(timezone.utc).isoformat(), "unit_tests_run": test_result.testsRun, "unit_tests_passed": True, "test_output": test_log.getvalue(), "saved_queues_replayed": len(verified), "saved_decisions_verified": 800000, "accepted_export_records_verified": sum(row["accepted"] for row in verified), "all_exports_byte_identical": True, "replayed_copy_database_byte_identical": True, "original_database_sha256": copied_database_sha, "original_inputs_scientific_outputs_schedules_and_prior_verification_unchanged": True, "engine_changes_confined_to_constructor": True, "prepare_and_run_byte_identical": True, "code_comments": 0, "runs": verified}
    frozen_write(HERE / "verification.json", encode(verification))
    frozen_write(HERE / "new_execution_binding.json", encode(new_binding))
    record = {"transition_id": "20261019_queue_init_cleanup", "reason": "Close the SQLite connection when Queue initialization raises, including an input-binding mismatch; no filter, replay, schedule, summary or export semantics changed", "snapshot": (SNAPSHOT / "snapshot_manifest.json").relative_to(ROOT).as_posix(), "snapshot_manifest_sha256": sha(SNAPSHOT / "snapshot_manifest.json"), "old_execution_binding_sha256": snapshot_record["files"]["execution_binding.json"]["sha256"], "new_execution_binding_sha256": sha(HERE / "new_execution_binding.json"), "old_final_manifest_sha256": snapshot_record["files"]["final_manifest.json"]["sha256"], "old_code_sha256": prior_binding["code_sha256"], "new_code_sha256": new_binding["code_sha256"], "old_test_engine_sha256": snapshot_record["files"]["test_engine.py"]["sha256"], "new_test_engine_sha256": sha(ING / "test_engine.py"), "verification": (HERE / "verification.json").relative_to(ROOT).as_posix(), "verification_sha256": sha(HERE / "verification.json"), "migration_code_sha256": sha(Path(__file__)), "binding_acceptance_condition": "All unit tests pass, all 800 existing queues reproduce every saved decision, all 800 exports are byte-identical, and original artifacts remain unchanged"}
    frozen_write(HERE / "transition.json", encode(record))
    updated = json.loads(json.dumps(prior_final))
    updated["data_files"]["execution_binding.json"] = record["new_execution_binding_sha256"]
    updated["source_files"]["engine.py"] = new_binding["code_sha256"]["engine.py"]
    updated["source_files"]["test_engine.py"] = record["new_test_engine_sha256"]
    updated["provenance_transitions"] = [{"path": (HERE / "transition.json").relative_to(ROOT).as_posix(), "sha256": sha(HERE / "transition.json")}]
    frozen_write(HERE / "new_final_manifest.json", encode(updated))
    binding_temp = HERE / "binding.pending"
    final_temp = HERE / "final_manifest.pending"
    binding_temp.write_bytes((HERE / "new_execution_binding.json").read_bytes())
    final_temp.write_bytes((HERE / "new_final_manifest.json").read_bytes())
    os.replace(binding_temp, DATA / "execution_binding.json")
    os.replace(final_temp, DATA / "final_manifest.json")
    assert read(DATA / "execution_binding.json") == new_binding
    verify_final(updated)
    checked_snapshot()
    accepted = {"accepted_at_utc": datetime.now(timezone.utc).isoformat(), "transition_sha256": sha(HERE / "transition.json"), "execution_binding_sha256": sha(DATA / "execution_binding.json"), "final_manifest_sha256": sha(DATA / "final_manifest.json"), "all_post_acceptance_hash_checks_passed": True}
    frozen_write(HERE / "accepted.json", encode(accepted))
    print(json.dumps({**accepted, "unit_tests_run": test_result.testsRun, "saved_queues_replayed": len(verified), "accepted_export_records_verified": verification["accepted_export_records_verified"]}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("snapshot", "verify-and-accept"))
    args = parser.parse_args()
    snapshot() if args.operation == "snapshot" else transition()
