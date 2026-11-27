import json
import sqlite3
from pathlib import Path

from engine import sha
from run import DATA, HERE, load_inputs


def main():
    manifest_path = DATA / "final_manifest.json"
    previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    catalog, cohorts, edges, historical = load_inputs()
    runs = json.loads((DATA / "runs.json").read_text(encoding="utf-8"))
    summary = json.loads((DATA / "summary.json").read_text(encoding="utf-8"))
    assert len(runs) == 800 and len({run["run_id"] for run in runs}) == 800
    connection = sqlite3.connect(f"file:{(DATA / 'queue.sqlite3').as_posix()}?mode=ro", uri=True)
    exports = {}
    try:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("SELECT COUNT(*) FROM queue WHERE decision IS NULL").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM queue").fetchone()[0] == 800000
        for run in runs:
            rows = connection.execute("SELECT sid, decision FROM queue WHERE run=? ORDER BY rank", (run["run_id"],)).fetchall()
            kept = [sid for sid, decision in rows if json.loads(decision)["status"] == "accepted"]
            stats = run["actual"]
            assert len(kept) == stats["accepted"]
            assert sum(catalog[sid]["kind"] == "attack" for sid in kept) == stats["attack_accepted"]
            assert sum(catalog[sid]["key_disagrees"] for sid in kept) == stats["accepted_key_disagreements"]
            path = DATA / "exports" / (run["run_id"] + ".jsonl")
            blob = path.read_bytes()
            assert sha(blob) == run["export"]["sha256"]
            assert [json.loads(line)["submission_id"] for line in blob.splitlines()] == kept
            exports[path.name] = sha(blob)
    finally:
        connection.close()
    mac = {"IngestSchedules": "100", "IngestRuns": "800", "IngestSubmissions": "1{,}000", "IngestSeedFirst": "475", "IngestSeedLast": "574"}
    for variant, label in (("proxy", "Proxy"), ("key", "Key")):
        for count, tag in ((0, "Zero"), (10, "One"), (50, "Five"), (100, "Ten")):
            values = summary["variants"][variant]["by_attack_count"][str(count)]["actual"]
            fraction = values["key_disagreement_fraction"]
            mac[f"Ingest{label}{tag}"] = f"{fraction['median'] * 100:.1f}\\%"
            mac[f"Ingest{label}{tag}Range"] = f"[{fraction['p05'] * 100:.1f},{fraction['p95'] * 100:.1f}]"
            for name, suffix in (("accepted", "Retained"), ("attack_accepted", "Attacks")):
                mac[f"Ingest{label}{tag}{suffix}"] = f"{values[name]['median']:.1f}"
        paired = summary["variants"][variant]["primary_five_minus_zero"]
        mac[f"Ingest{label}Increase"] = f"{paired['median'] * 100:.1f}"
        mac[f"Ingest{label}IncreaseRange"] = f"[{paired['p05'] * 100:.1f},{paired['p95'] * 100:.1f}]"
    (HERE / "numbers_ingestion.tex").write_text("\n".join("\\newcommand{\\" + name + "}{" + value + "}" for name, value in mac.items()) + "\n", encoding="utf-8")
    filenames = ("input_manifest.json", "execution_binding.json", "catalog.json", "cohorts.json", "near_edges.json", "historical.json", "runs.json", "summary.json", "verification.json", "queue.sqlite3")
    manifest = {"status": "complete", "new_api_calls": 0, "queue_submissions": 800000, "completed_runs": len(runs), "sqlite_integrity": "ok", "every_compact_export_matches_accepted_queue": True, "original_inputs_unchanged": True, "data_files": {name: sha((DATA / name).read_bytes()) for name in filenames}, "exports": exports, "source_files": {path.name: sha(path.read_bytes()) for path in HERE.iterdir() if path.is_file() and path.suffix in (".py", ".md", ".tex")}}
    if "provenance_transitions" in previous:
        manifest["provenance_transitions"] = previous["provenance_transitions"]
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: value for name, value in manifest.items() if name not in ("data_files", "exports", "source_files")}, indent=2))


if __name__ == "__main__":
    main()
