import argparse
import hashlib
import importlib
import importlib.util
import io
import json
import os
import platform
import runpy
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INDEX = "latest/paper_v3_9_extensions_contents.json"
MARKER = ".r10_offline_workspace.json"
STAGES = ("r9_replay", "r9_reporting", "r9_evidence", "r10_training", "r10_sensitivity", "r10_dose", "r10_detectors", "r10_settings")
sys.dont_write_bytecode = True
WORKER = False
ADAPTATIONS = []
WRITE_EVENTS = set()


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def member(root, relative):
    if "\\" in relative or Path(relative).is_absolute():
        raise ValueError("Unsafe bundle-relative path")
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Bundle member leaves its root")
    return path


def guard(event, args):
    if event.startswith("socket.") and event not in ("socket.__new__", "socket.gethostname"):
        raise RuntimeError("Offline reproduction blocks network and DNS operations")
    if WORKER and event in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn"):
        raise RuntimeError("Offline workers cannot launch external programs")
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.fsdecode(args[0])).resolve()
        if path.name.lower() in (".env", ".endpoints", "credentials.json", "endpoints.json", "secrets.json"):
            raise RuntimeError("Offline reproduction does not read credential or endpoint configuration")
        mode = args[1]
        flags = args[2]
        writing = (isinstance(mode, str) and any(flag in mode for flag in "wax+")) or (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC))
        if WORKER and writing:
            if not path.is_relative_to(ROOT):
                raise RuntimeError("Worker write leaves its isolated copy: " + str(path))
            WRITE_EVENTS.add(path.relative_to(ROOT).as_posix())
    if WORKER and event in ("os.remove", "os.rmdir", "os.mkdir", "os.rename"):
        paths = args[:2] if event == "os.rename" else args[:1]
        for value in paths:
            if isinstance(value, (str, bytes, os.PathLike)) and not Path(os.fsdecode(value)).resolve().is_relative_to(ROOT):
                raise RuntimeError("Worker filesystem mutation leaves its isolated copy")


sys.addaudithook(guard)


def verify(root, emit=True):
    manifest = read(root / INDEX)
    for name, expected in manifest["files"].items():
        path = member(root, name)
        if not path.is_file() or path.stat().st_size != expected["bytes"] or sha(path) != expected["sha256"]:
            raise ValueError("Bundle member differs: " + name)
    for relative in ("eval/v2/r9_ingestion/data/queue.sqlite3", "eval/v2/r9_evidence/data/collection.sqlite3"):
        path = root / relative
        connection = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
        try:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Database integrity failure: " + relative)
        finally:
            connection.close()
    if (root / "eval/v2/r9_evidence/data/collection.lock").exists():
        raise ValueError("An active collection lock is incompatible with this offline bundle")
    result = {"verified_payload_files": len(manifest["files"]), "referenced_r10_original_inputs": len(manifest["r10_declared_inputs"]), "snapshot_raw_entries_not_required": manifest["unbundled_review10_raw_entries"], "sqlite_integrity": "ok", "scope": "Every payload file's size/SHA-256 and both current SQLite databases; no reanalysis, inference, or historical method certification", "network_enabled": False}
    if emit:
        print(json.dumps(result, indent=2))
    return manifest


def load_local(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def imports():
    for name in ("numpy", "scipy", "sklearn", "rapidfuzz", "aiohttp", "dotenv"):
        importlib.import_module(name)
    original = load_local("closed_r9_reproduction", ROOT / "eval/v2/reproduce_r9.py")
    original.imports()
    print(json.dumps({"r10_analysis_dependencies": "ok", "python": platform.python_version(), "inference_modules_imported": False, "network_enabled": False}))


def install_serialization(manifest):
    original = Path.write_text
    evidence = "eval/v2/r9_evidence/data/reporting_provenance.json"
    ingestion = "eval/v2/r9_ingestion/data/final_manifest.json"
    expected_evidence = read(ROOT / evidence)
    expected_ingestion = read(ROOT / ingestion)

    def write_text(path, data, encoding=None, errors=None, newline=None):
        resolved = path.resolve()
        relative = resolved.relative_to(ROOT).as_posix() if resolved.is_relative_to(ROOT) else ""
        if relative == evidence:
            value = json.loads(data)
            outputs = value["outputs"]
            normalized = {key.replace("\\", "/"): digest for key, digest in outputs.items()}
            expected_keys = list(expected_evidence["outputs"])
            if set(normalized) != {key.replace("\\", "/") for key in expected_keys}:
                raise ValueError("Unexpected evidence provenance output fields")
            value["outputs"] = {key: normalized[key.replace("\\", "/")] for key in expected_keys}
            adapted = json.dumps(value, indent=2) + "\n"
            if adapted != data:
                ADAPTATIONS.append({"path": relative, "rule": "preserve frozen spelling and order of the three evidence output-path keys"})
            data = adapted
        if relative == ingestion:
            value = json.loads(data)
            keys = list(expected_ingestion["source_files"])
            if set(value["source_files"]) != set(keys):
                raise ValueError("Unexpected ingestion source-file inventory")
            value["source_files"] = {key: value["source_files"][key] for key in keys}
            adapted = json.dumps(value, indent=2) + "\n"
            if adapted != data:
                ADAPTATIONS.append({"path": relative, "rule": "preserve frozen source_files object key order"})
            data = adapted
        record = manifest["files"].get(relative)
        if newline is None and record and record.get("text_newline") in ("CRLF", "LF"):
            newline = "\r\n" if record["text_newline"] == "CRLF" else "\n"
            ADAPTATIONS.append({"path": relative, "rule": "preserve frozen " + record["text_newline"] + " text serialization"})
        return original(path, data, encoding=encoding, errors=errors, newline=newline)

    Path.write_text = write_text


def worker(stage):
    global WORKER
    marker = read(ROOT / MARKER)
    if marker["index_sha256"] != sha(ROOT / INDEX) or Path(marker["source_root"]).resolve() == ROOT:
        raise ValueError("Worker requires a valid isolated-copy marker")
    if "#" in str(ROOT) or "?" in str(ROOT):
        raise ValueError("Historical SQLite URI code requires paths without # or ?")
    manifest = read(ROOT / INDEX)
    temporary = ROOT / ".offline_tmp"
    temporary.mkdir(exist_ok=True)
    os.environ.update({"FTX_DATA": str(ROOT / "eval/p1/data"), "TMP": str(temporary), "TEMP": str(temporary), "TMPDIR": str(temporary), "PYTHONDONTWRITEBYTECODE": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    install_serialization(manifest)
    platform.uname()
    WORKER = True
    if stage.startswith("r9_"):
        original = load_local("closed_r9_reproduction", ROOT / "eval/v2/reproduce_r9.py")
        original.worker(stage.removeprefix("r9_"))
    else:
        filename = {"r10_training": "training_arm_counts.py", "r10_sensitivity": "training_dependence_sensitivity.py", "r10_dose": "dose_sensitivity.py", "r10_detectors": "detector_intervals.py", "r10_settings": "reporting_settings.py"}[stage]
        directory = ROOT / "eval/v2/r10_reporting"
        sys.path.insert(0, str(directory))
        path = directory / filename
        sys.argv = [str(path)]
        runpy.run_path(str(path), run_name="__main__")
    receipt = {"stage": stage, "writes_opened": sorted(WRITE_EVENTS), "serialization_rules_applied": ADAPTATIONS, "network_enabled": False, "inference_training_or_collection_invoked": False}
    (ROOT / (".offline_" + stage + ".json")).write_bytes((json.dumps(receipt, indent=2) + "\n").encode("utf-8"))


def reproduce(mode, destination):
    manifest = verify(ROOT)
    destination = destination.resolve()
    if destination.exists() or destination.is_relative_to(ROOT) or ROOT.is_relative_to(destination):
        raise ValueError("Choose a new work directory outside the source bundle tree; existing directories are never overwritten")
    if any(character in str(destination) for character in "#?"):
        raise ValueError("Historical SQLite URI code requires a work path without # or ?")
    destination.mkdir(parents=True)
    for name in manifest["files"]:
        target = member(destination, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    target = destination / INDEX
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / INDEX, target)
    (destination / MARKER).write_text(json.dumps({"source_root": str(ROOT), "index_sha256": sha(ROOT / INDEX)}, indent=2) + "\n", encoding="utf-8")
    selected = STAGES if mode == "all" else tuple(stage for stage in STAGES if stage.startswith(mode + "_"))
    logs = destination / ".offline_logs"
    logs.mkdir()
    completed = []
    failure = None
    for stage in selected:
        print("Offline reproduction: " + stage, flush=True)
        with (logs / (stage + ".log")).open("wb") as stream:
            result = subprocess.run([sys.executable, "-B", str(destination / "eval/v2/reproduce_r10.py"), "worker", "--stage", stage], cwd=destination, stdout=stream, stderr=subprocess.STDOUT, check=False)
        if result.returncode:
            failure = {"stage": stage, "exit_code": result.returncode, "log": str(logs / (stage + ".log"))}
            break
        completed.append(stage)
    changed = [name for name, record in manifest["files"].items() if not (destination / name).is_file() or sha(destination / name) != record["sha256"]]
    source_changed = [name for name, record in manifest["files"].items() if sha(ROOT / name) != record["sha256"]]
    expected_new = {INDEX, MARKER, "reproduction_result.json", *(".offline_" + stage + ".json" for stage in selected)}
    unexpected_new = [path.relative_to(destination).as_posix() for path in destination.rglob("*") if path.is_file() and path.relative_to(destination).as_posix() not in manifest["files"] and path.relative_to(destination).as_posix() not in expected_new and not path.relative_to(destination).as_posix().startswith(".offline_logs/")]
    report = {"requested_mode": mode, "completed_stages": completed, "failure": failure, "payload_files_compared": len(manifest["files"]), "changed_from_bundle": changed, "unexpected_new_files": unexpected_new, "source_payload_changed": source_changed, "source_index_unchanged": sha(ROOT / INDEX) == sha(destination / INDEX), "strict_byte_comparison_passed": not changed, "inference_training_collection_or_network_calls": 0, "stage_receipts": {stage: read(destination / (".offline_" + stage + ".json")) for stage in completed}, "limitation": "Exact numerical and provenance bytes require the pinned dependencies and recorded Python version; no numerical tolerances or blanket provenance exemptions are applied."}
    (destination / "reproduction_result.json").write_bytes((json.dumps(report, indent=2) + "\n").encode("utf-8"))
    print(json.dumps({key: value for key, value in report.items() if key != "stage_receipts"}, indent=2))
    if failure or changed or source_changed or unexpected_new or not report["source_index_unchanged"]:
        raise ValueError("Offline reproduction did not match; inspect the isolated reproduction_result.json and logs")


def main():
    parser = argparse.ArgumentParser(description="Portable saved-output-only R9/R10 analysis reproduction")
    parser.add_argument("mode", choices=("verify", "imports", "r9", "r10", "all", "worker"))
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--stage", choices=STAGES)
    args = parser.parse_args()
    if args.mode == "verify":
        verify(ROOT)
    elif args.mode == "imports":
        imports()
    elif args.mode == "worker":
        if args.stage is None:
            parser.error("worker requires --stage and an isolated-copy marker")
        worker(args.stage)
    else:
        if args.workdir is None:
            parser.error("reproduction requires a new --workdir")
        reproduce(args.mode, args.workdir)


if __name__ == "__main__":
    main()
