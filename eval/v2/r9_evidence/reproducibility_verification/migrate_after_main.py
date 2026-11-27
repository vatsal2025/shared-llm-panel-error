import argparse
import datetime
import hashlib
import json
import os
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def inspect(root):
    evidence = root / "eval/v2/r9_evidence"
    data = evidence / "data"
    proposal = read(HERE / "proposal_manifest.json")
    old_code = (evidence / "collect.py").read_bytes()
    new_code = (HERE / "collect_proposed.py").read_bytes()
    if digest(old_code) != proposal["original_collector_sha256"] or digest(new_code) != proposal["proposed_collector_sha256"]:
        raise ValueError("Collector code differs from reviewed proposal")
    compile(new_code, str(evidence / "collect.py"), "exec")
    rules = (evidence / "source_audit_rules.md").read_bytes()
    if digest(rules) != proposal["source_audit_rules_sha256"]:
        raise ValueError("Source audit clarification differs from reviewed proposal")
    if (data / "execution_history").exists():
        raise ValueError("An execution-history directory already exists; migration is one-time")
    if (data / "audit_completion.json").exists():
        raise ValueError("Audit completion already exists")
    manifest = read(data / "prepared_manifest.json")
    for section, folder in (("original_inputs", root), ("prepared_files", data)):
        for name, expected in manifest[section].items():
            if digest((folder / name).read_bytes()) != expected:
                raise ValueError("Prepared artifact changed: " + name)
    for name, key in (("protocol.md", "protocol_sha256"), ("prepare.py", "preparation_code_sha256")):
        if digest((evidence / name).read_bytes()) != manifest[key]:
            raise ValueError("Prepared code/protocol changed: " + name)
    database = data / "collection.sqlite3"
    connection = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)
    try:
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Ledger integrity check failed")
        metadata = {key: json.loads(value) for key, value in connection.execute("SELECT key,value FROM metadata")}
        rows = connection.execute("SELECT * FROM requests ORDER BY id").fetchall()
        if connection.execute("SELECT COUNT(*) FROM requests WHERE stage='audit'").fetchone()[0] or "start:audit" in metadata:
            raise ValueError("Audit was already started or admitted")
        if connection.execute("SELECT COUNT(*) FROM requests WHERE finished IS NULL").fetchone()[0]:
            raise ValueError("Attempted requests have not reached a terminal state")
        if "stage_collector_sha256" in metadata or "preaudit_operational_amendment" in metadata:
            raise ValueError("Execution was already migrated")
        config = metadata["execution_config"]
        if config["collector_sha256"] != proposal["original_collector_sha256"]:
            raise ValueError("Original collector does not match execution configuration")
        if config["prepared_manifest_sha256"] != digest((data / "prepared_manifest.json").read_bytes()):
            raise ValueError("Prepared manifest differs from original execution configuration")
        if metadata["caps_sha256"] != digest((data / "caps.json").read_bytes()):
            raise ValueError("Frozen caps changed")
        for stage in ("pilot", "main"):
            completion = read(data / (stage + "_completion.json"))
            attempted = connection.execute("SELECT COUNT(*) FROM requests WHERE stage=?", (stage,)).fetchone()[0]
            if completion["started_at"] != metadata["start:" + stage] or completion["deadline"] != metadata["start:" + stage] + config["seconds"][stage]:
                raise ValueError("Closed stage deadline or start changed")
            if completion["attempted"] != attempted or completion["inventory"] != manifest["counts"][stage] or completion["not_admitted"] != completion["inventory"] - attempted:
                raise ValueError("Closed stage attempt accounting is inconsistent")
        sequence = connection.execute("SELECT model,http_status,error FROM requests ORDER BY finished").fetchall()
        counts = {}
        for model, status, error in sequence:
            failed = status != 200 or error not in (None, "empty_content")
            counts[model] = counts.get(model, 0) + 1 if failed else 0
            if counts[model] >= 8:
                raise ValueError("A model failure stop was triggered during prior stages; review before migration")
    finally:
        connection.close()
    return {"proposal": proposal, "old_code": old_code, "new_code": new_code, "rules": rules, "metadata": metadata, "request_rows_sha256": digest(encode(rows).encode("utf-8")), "request_count": len(rows), "closed_ledger": database.read_bytes()}

def migrate(root=ROOT, apply=False):
    root = root.resolve()
    evidence = root / "eval/v2/r9_evidence"
    data = evidence / "data"
    if root not in data.resolve().parents:
        raise ValueError("Target is outside the intended workspace")
    lock_path = data / "collection.lock"
    if not apply:
        if lock_path.exists():
            raise ValueError("Collection lock exists; main must close before migration")
        state = inspect(root)
        return {"ready": True, "applied": False, "closed_requests": state["request_count"], "original_collector_sha256": state["proposal"]["original_collector_sha256"], "proposed_collector_sha256": state["proposal"]["proposed_collector_sha256"]}
    lock = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    os.write(lock, str(os.getpid()).encode())
    os.close(lock)
    changed_code = False
    connection = None
    state = None
    try:
        state = inspect(root)
        archive = data / "execution_history"
        archive.mkdir()
        preserved = {"collect_pilot_main.py": state["old_code"], "collection_after_main.sqlite3": state["closed_ledger"], "main_completion.json": (data / "main_completion.json").read_bytes(), "source_audit_rules.md": state["rules"]}
        for name, blob in preserved.items():
            with (archive / name).open("xb") as handle:
                handle.write(blob)
                handle.flush()
                os.fsync(handle.fileno())
        stage_bindings = {"pilot": state["proposal"]["original_collector_sha256"], "main": state["proposal"]["original_collector_sha256"], "audit": state["proposal"]["proposed_collector_sha256"]}
        binding = {"recorded_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "purpose": "Pre-audit operational corrections; no model outcomes inspected", "original_execution_config": state["metadata"]["execution_config"], "stage_collector_sha256": stage_bindings, "preserved_files": {name: digest(blob) for name, blob in preserved.items()}, "prepared_manifest_sha256": state["metadata"]["execution_config"]["prepared_manifest_sha256"], "caps_sha256": state["metadata"]["caps_sha256"], "source_audit_rules_sha256": digest(state["rules"]), "closed_request_rows_sha256": state["request_rows_sha256"], "closed_request_count": state["request_count"], "migration_code_sha256": digest(Path(__file__).read_bytes()), "changes": ["Conservative debit for inconsistent/excess reported usage, including reasoning inconsistency", "Persistent per-model transport failure stop", "HTTP-200 body transport failure counts as transport failure", "Audit source clarification hash bound before any audit admission"], "unchanged": ["All prepared requests and selections", "Original execution_config", "Existing request rows", "Aggregate USD 100 assumed-price allowance", "Stored stage starts and deadlines", "Caps, model routes, concurrency and one physical attempt per request"]}
        binding_path = archive / "preaudit_binding.json"
        with binding_path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(binding, indent=2, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        amendment = {"binding_file": "execution_history/preaudit_binding.json", "binding_sha256": digest(binding_path.read_bytes())}
        connection = sqlite3.connect(data / "collection.sqlite3")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute("BEGIN IMMEDIATE")
        observed_metadata = {key: json.loads(value) for key, value in connection.execute("SELECT key,value FROM metadata")}
        observed_rows = connection.execute("SELECT * FROM requests ORDER BY id").fetchall()
        if observed_metadata != state["metadata"] or digest(encode(observed_rows).encode("utf-8")) != state["request_rows_sha256"]:
            raise ValueError("Ledger changed after closure inspection")
        connection.execute("INSERT INTO metadata VALUES (?,?)", ("stage_collector_sha256", encode(stage_bindings)))
        connection.execute("INSERT INTO metadata VALUES (?,?)", ("preaudit_operational_amendment", encode(amendment)))
        temporary = evidence / ".collect_preaudit.tmp"
        with temporary.open("xb") as handle:
            handle.write(state["new_code"])
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, evidence / "collect.py")
        changed_code = True
        connection.commit()
        observed_metadata = {key: json.loads(value) for key, value in connection.execute("SELECT key,value FROM metadata")}
        for key in ("stage_collector_sha256", "preaudit_operational_amendment"):
            observed_metadata.pop(key)
        observed_rows = connection.execute("SELECT * FROM requests ORDER BY id").fetchall()
        if observed_metadata != state["metadata"] or digest(encode(observed_rows).encode("utf-8")) != state["request_rows_sha256"]:
            raise ValueError("Post-migration state differs beyond the two new binding records")
        return {"ready": True, "applied": True, "closed_requests": state["request_count"], "original_execution_config_unchanged": True, "all_existing_metadata_unchanged": True, "request_rows_unchanged": True, "binding_file": str(binding_path), "binding_sha256": amendment["binding_sha256"], "stage_collector_sha256": stage_bindings, "source_audit_rules_sha256": binding["source_audit_rules_sha256"], "closed_ledger_sha256": binding["preserved_files"]["collection_after_main.sqlite3"]}
    except BaseException:
        if connection is not None and connection.in_transaction:
            connection.rollback()
            if changed_code and state is not None:
                (evidence / "collect.py").write_bytes(state["old_code"])
        raise
    finally:
        if connection is not None:
            connection.close()
        lock_path.unlink()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    print(json.dumps(migrate(apply=args.apply), indent=2))
