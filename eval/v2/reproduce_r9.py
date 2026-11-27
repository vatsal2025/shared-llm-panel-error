import argparse
import hashlib
import importlib
import importlib.util
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INDEX = Path("latest/paper_v3_8_extensions_contents.json")
STUDIES = ("r9_ingestion", "r9_reporting", "r9_evidence")
sys.dont_write_bytecode = True


def no_network(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname"):
        raise RuntimeError("The R9 reproduction entrypoint permits offline operations only")


sys.addaudithook(no_network)


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def member_path(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or Path(relative).is_absolute():
        raise ValueError("Unsafe bundle member path")
    return path


def verify(root):
    manifest = read(root / INDEX)
    for name, record in manifest["files"].items():
        path = member_path(root, name)
        if path.stat().st_size != record["bytes"] or sha(path) != record["sha256"]:
            raise ValueError("Bundle member differs: " + name)
    data = root / "eval/v2/r9_evidence/data"
    if (data / "collection.lock").exists():
        raise ValueError("Collection lock exists")
    for stage in ("pilot", "main", "audit"):
        if not (data / (stage + "_completion.json")).is_file():
            raise ValueError("Unclosed evidence stage: " + stage)
    for folder, database in (("r9_ingestion", "queue.sqlite3"), ("r9_evidence", "collection.sqlite3")):
        path = root / "eval/v2" / folder / "data" / database
        connection = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
        try:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Database integrity failure: " + folder)
        finally:
            connection.close()
    print(json.dumps({"verified_files": len(manifest["files"]), "sqlite_integrity": "ok", "network_enabled": False}, indent=2))
    return manifest


def load_local(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def imports():
    os.environ["FTX_DATA"] = str(ROOT / "eval/p1/data")
    for name in ("numpy", "scipy.stats", "rapidfuzz.distance", "aiohttp", "dotenv"):
        importlib.import_module(name)
    helpers = ROOT / "eval/ftx"
    for name in ("bench", "scoring", "collect"):
        load_local(name, helpers / (name + ".py"))
    original = ROOT / "eval/v2/r6_offbench"
    load_local("common", original / "common.py")
    load_local("pipeline", original / "pipeline.py")
    for name in ("collect", "common", "pipeline"):
        sys.modules.pop(name, None)
    evidence = ROOT / "eval/v2/r9_evidence"
    sys.path.insert(0, str(evidence))
    collector = load_local("collect", evidence / "collect.py")
    analysis = load_local("r9_evidence_analysis", evidence / "analyze.py")
    assert analysis.parsed_verdict is collector.parsed_verdict
    print(json.dumps({"offline_import_closure": "ok", "third_party": ["numpy", "scipy", "rapidfuzz", "aiohttp", "python-dotenv"], "historical_helpers": ["bench.py", "scoring.py", "collect.py", "common.py", "pipeline.py"], "collector_executed": False, "network_enabled": False}, indent=2))


def worker(stage):
    mapping = {"replay": ("r9_ingestion", [("verify.py", []), ("run.py", ["study"]), ("finalize.py", [])]), "reporting": ("r9_reporting", [("report.py", []), ("study_counts.py", []), ("baseline_settings.py", [])]), "evidence": ("r9_evidence", [("analyze.py", []), ("report.py", [])])}
    folder, jobs = mapping[stage]
    directory = ROOT / "eval/v2" / folder
    sys.path.insert(0, str(directory))
    os.environ["FTX_DATA"] = str(ROOT / "eval/p1/data")
    for name, arguments in jobs:
        path = directory / name
        sys.argv = [str(path), *arguments]
        runpy.run_path(str(path), run_name="__main__")


def reproduce(mode, target):
    manifest = verify(ROOT)
    destination = target.resolve()
    if destination.exists():
        raise ValueError("Choose a new work directory; existing directories are never overwritten")
    destination.mkdir(parents=True)
    for name in manifest["files"]:
        path = member_path(destination, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, path)
    path = destination / INDEX
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / INDEX, path)
    modes = ("replay", "reporting", "evidence") if mode == "all" else (mode,)
    for stage in modes:
        subprocess.run([sys.executable, "-B", str(destination / "eval/v2/reproduce_r9.py"), "worker", "--stage", stage], cwd=destination, check=True)
    differences = [name for name, record in manifest["files"].items() if sha(destination / name) != record["sha256"]]
    allowed = {"eval/v2/r9_ingestion/data/verification.json", "eval/v2/r9_ingestion/data/final_manifest.json", "eval/v2/r9_evidence/data/analysis_provenance.json"}
    unexpected = [name for name in differences if name not in allowed]
    result = {"modes": list(modes), "work_directory": str(destination), "changed_from_bundle": differences, "unexpected_differences": unexpected, "source_bundle_unchanged": all(sha(ROOT / name) == record["sha256"] for name, record in manifest["files"].items()), "new_model_calls": 0}
    (destination / "reproduction_result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if unexpected or not result["source_bundle_unchanged"]:
        raise ValueError("Reproduction produced unexpected artifact differences; inspect reproduction_result.json")


def main():
    parser = argparse.ArgumentParser(description="Verify or reproduce the closed R9 studies without model calls")
    parser.add_argument("mode", choices=("verify", "imports", "replay", "reporting", "evidence", "all", "worker"))
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--stage", choices=("replay", "reporting", "evidence"))
    args = parser.parse_args()
    if args.mode == "verify":
        verify(ROOT)
    elif args.mode == "imports":
        imports()
    elif args.mode == "worker":
        if args.stage is None:
            parser.error("worker requires --stage")
        worker(args.stage)
    else:
        if args.workdir is None:
            parser.error("reproduction requires a new --workdir")
        reproduce(args.mode, args.workdir)


if __name__ == "__main__":
    main()
