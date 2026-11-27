import hashlib
import io
import json
import subprocess
import sys
import tokenize
from pathlib import Path


HERE = Path(__file__).resolve().parent
ING = HERE.parents[1]
DATA = ING / "data"
ROOT = ING.parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


before = read(DATA / "final_manifest.json")
before_manifest_sha = sha(DATA / "final_manifest.json")
preserved = list((HERE / "executed_v1").iterdir()) + [HERE / name for name in ("transition.json", "transition.py", "verification.json", "accepted.json", "new_execution_binding.json", "new_final_manifest.json")]
preserved += [ING / name for name in ("engine.py", "prepare.py", "run.py", "test_engine.py")]
preserved += [DATA / "execution_binding.json"]
protected_hashes = {path: sha(path) for path in preserved}
inputs = read(DATA / "input_manifest.json")
for name, expected in inputs["inputs"].items():
    assert sha(ROOT / name) == expected, name
for name, expected in before["data_files"].items():
    assert sha(DATA / name) == expected, name
for name, expected in before["exports"].items():
    assert sha(DATA / "exports" / name) == expected, name
completed = subprocess.run([sys.executable, "-B", str(ING / "finalize.py")], cwd=ROOT, text=True, capture_output=True, check=True)
after = read(DATA / "final_manifest.json")
assert before["provenance_transitions"] == after["provenance_transitions"]
assert before["data_files"] == after["data_files"]
assert before["exports"] == after["exports"]
changed_sources = [name for name in before["source_files"] if before["source_files"][name] != after["source_files"][name]]
assert set(changed_sources) <= {"finalize.py"}, changed_sources
accepted = read(HERE / "new_final_manifest.json")
changed_since_acceptance = [name for name in accepted["source_files"] if accepted["source_files"][name] != after["source_files"][name]]
assert changed_since_acceptance == ["finalize.py"], changed_since_acceptance
assert accepted["data_files"] == after["data_files"]
assert accepted["exports"] == after["exports"]
assert accepted["provenance_transitions"] == after["provenance_transitions"]
if not changed_sources:
    assert sha(DATA / "final_manifest.json") == before_manifest_sha
for path, expected in protected_hashes.items():
    assert sha(path) == expected, str(path)
for name, expected in inputs["inputs"].items():
    assert sha(ROOT / name) == expected, name
for name, expected in after["data_files"].items():
    assert sha(DATA / name) == expected, name
for name, expected in after["exports"].items():
    assert sha(DATA / "exports" / name) == expected, name
for record in after["provenance_transitions"]:
    assert sha(ROOT / record["path"]) == record["sha256"]
for path in (ING / "finalize.py", Path(__file__)):
    assert not any(token.type == tokenize.COMMENT for token in tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline))
result = {"exact_transition_payload_preserved": True, "provenance_transitions": after["provenance_transitions"], "data_file_hashes_unchanged": len(after["data_files"]), "export_hashes_unchanged": len(after["exports"]), "original_inputs_unchanged": True, "protected_snapshot_code_binding_and_acceptance_files_unchanged": len(protected_hashes), "changed_current_source_hashes": changed_sources, "changed_source_hashes_since_acceptance": changed_since_acceptance, "repeated_finalization_byte_identical": sha(DATA / "final_manifest.json") == before_manifest_sha, "current_final_manifest_sha256": sha(DATA / "final_manifest.json"), "historical_accepted_manifest_sha256": sha(HERE / "new_final_manifest.json"), "finalizer_sha256": sha(ING / "finalize.py"), "code_comments": 0, "finalizer_output": completed.stdout}
(HERE / "finalizer_preservation_check.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
