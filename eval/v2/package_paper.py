import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "latest/source_v3"
INPUT = re.compile(r"\\input\s*\{([^}]+)\}")
BIBLIOGRAPHY = re.compile(r"\\bibliography\s*\{([^}]+)\}")
GRAPHICS = re.compile(r"\\includegraphics\*?\s*(?:\[[^\]]*\]\s*)?\{([^}]+)\}")
COMMAND = re.compile(r"\\([A-Za-z]+)(?:\{\})?")
DEFINITION = re.compile(r"\\newcommand\*?\s*\{\s*\\([A-Za-z]+)\s*\}")
NUMERIC = re.compile(r"(?:R[A-Z]|Rf[A-Z]|Ka[A-Z]|Ob[A-Z]|Df[A-Z]|Ingest[A-Z]|[DPQGSX][A-Z])[A-Za-z]*\Z")


def escaped(text, index):
    count = 0
    while index > 0 and text[index - 1] == "\\":
        count += 1
        index -= 1
    return count % 2 == 1


def active_tex(text):
    chars = list(text)
    index = 0
    while index < len(text):
        if text[index] == "%" and not escaped(text, index):
            while index < len(text) and text[index] not in "\r\n":
                chars[index] = " "
                index += 1
        else:
            index += 1
    return "".join(chars)


def substitute(pattern, replace, text):
    chunks = []
    position = 0
    for match in pattern.finditer(active_tex(text)):
        chunks.extend((text[position:match.start()], replace(match)))
        position = match.end()
    chunks.append(text[position:])
    return "".join(chunks)


def paper_path(source, name, suffix=None):
    name = name.strip()
    if suffix and not name.endswith(suffix):
        name += suffix
    path = (source / name).resolve()
    if not path.is_relative_to(source.resolve()):
        raise ValueError("Paper input escapes source directory")
    return path


def graphic_path(source, name):
    path = paper_path(source, name)
    candidates = [path] if path.suffix else [path.with_suffix(ext) for ext in (".pdf", ".png", ".jpg", ".jpeg", ".eps")]
    for candidate in candidates:
        if candidate.is_file():
            return paper_path(source, str(candidate.relative_to(source.resolve())))
    raise FileNotFoundError(f"MISSING FIG {name}")


def inputs(source=None):
    source = SOURCE if source is None else source
    files = {}
    visiting = []

    def visit(name):
        path = paper_path(source, name, ".tex")
        if path in visiting:
            raise ValueError("Cyclic paper input: " + " -> ".join(p.name for p in [*visiting, path]))
        if path in files:
            return
        visiting.append(path)
        files[path] = path.read_bytes()
        text = active_tex(files[path].decode("utf-8"))
        for child in INPUT.findall(text):
            visit(child)
        for group in BIBLIOGRAPHY.findall(text):
            for child in group.split(","):
                bibliography = paper_path(source, child, ".bib")
                files[bibliography] = bibliography.read_bytes()
        for child in GRAPHICS.findall(text):
            figure = graphic_path(source, child)
            files[figure] = figure.read_bytes()
        visiting.pop()

    visit("main.tex")
    return files


def declarations(text):
    active = active_tex(text)
    pattern = re.compile(DEFINITION.pattern + r"\s*(?:\[(\d+)\]\s*)?\{")
    position = 0
    while match := pattern.search(active, position):
        depth = 1
        end = match.end()
        while end < len(active) and depth:
            if active[end] in "{}" and not escaped(active, end):
                depth += 1 if active[end] == "{" else -1
            end += 1
        if depth:
            raise ValueError(f"Unclosed macro definition: {match[1]}")
        yield match[1], text[match.end():end - 1], int(match[2] or 0), match.start(), end
        position = end


def numeric_macros(texts):
    macros = {}
    for path, text in texts.items():
        for name, body, arguments, *_ in declarations(text):
            if not path.name.startswith("numbers") and not NUMERIC.fullmatch(name):
                continue
            if arguments:
                raise ValueError(f"Numeric macro requires arguments: {name}")
            if name in macros:
                raise ValueError(f"Duplicate numeric macro: {name}")
            macros[name] = body
    return macros


def resolve_numeric(macros):
    resolved = {}
    visiting = []

    def resolve(name):
        if name in visiting:
            raise ValueError("Cyclic numeric macro: " + " -> ".join([*visiting, name]))
        if name not in macros:
            raise ValueError(f"Undefined numeric macro: {name}")
        if name not in resolved:
            visiting.append(name)

            def replace(match):
                other = match[1]
                return resolve(other) if other in macros or NUMERIC.fullmatch(other) else match[0]

            resolved[name] = substitute(COMMAND, replace, macros[name])
            visiting.pop()
        return resolved[name]

    for name in macros:
        resolve(name)
    return resolved


def expanded(files, source=None):
    source = SOURCE if source is None else source
    texts = {path: content.decode("utf-8") for path, content in files.items() if path.suffix == ".tex"}
    macros = resolve_numeric(numeric_macros(texts))
    visiting = []

    def flatten(name):
        path = paper_path(source, name, ".tex")
        if path.name.startswith("numbers"):
            return ""
        if path in visiting:
            raise ValueError("Cyclic paper input: " + " -> ".join(p.name for p in [*visiting, path]))
        visiting.append(path)
        text = texts[path]
        spans = [(start, end) for macro, _, _, start, end in declarations(text) if macro in macros]
        for start, end in reversed(spans):
            text = text[:start] + text[end:]
        text = substitute(INPUT, lambda match: flatten(match[1]), text)
        visiting.pop()
        return text

    text = flatten("main.tex")

    def replace(match):
        name = match[1]
        if name not in macros and NUMERIC.fullmatch(name):
            raise ValueError(f"Undefined numeric macro: {name}")
        return macros.get(name, match[0])

    return substitute(COMMAND, replace, text)


def source_manifest(files, source=None):
    source = SOURCE if source is None else source
    return {str(path.relative_to(source.resolve())).replace("\\", "/"): hashlib.sha256(content).hexdigest() for path, content in files.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--review", type=Path)
    args = parser.parse_args()
    files = inputs()
    manifest = source_manifest(files)
    if args.review:
        destination = args.review.resolve()
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "manuscript.tex").write_text(expanded(files), encoding="utf-8")
        for path, content in files.items():
            if path.suffix != ".tex":
                target = destination / path.relative_to(SOURCE.resolve())
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        (destination / "source_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"Frozen review manuscript and {len(files)} source hashes at {destination}")
        return
    output = ROOT / "latest/paper_v3_overleaf.zip"
    pdf = ROOT / ".tools/latex-build/main.pdf"
    build_path = pdf.with_name("build_manifest.json")
    if not pdf.is_file() or not build_path.is_file():
        raise ValueError("Compile with build_paper.py before packaging")
    build_record = json.loads(build_path.read_text(encoding="utf-8"))
    pdf_content = pdf.read_bytes()
    if build_record["source_sha256"] != manifest or build_record["pdf_sha256"] != hashlib.sha256(pdf_content).hexdigest():
        raise ValueError("Compiled PDF does not match current sources; rerun build_paper.py")
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, content in files.items():
            archive.writestr(str(path.relative_to(SOURCE)).replace("\\", "/"), content)
        archive.writestr("source_manifest.json", json.dumps(manifest, indent=2) + "\n")
        archive.writestr("build_manifest.json", json.dumps(build_record, indent=2) + "\n")
        supplements = {"eval/v2/DATA_NOTICE.md": "audit/DATA_NOTICE.md"}
        supplement_aliases = []
        for name in ("audit_table.csv", "rule.md", "implementation_note.md", "collection_note.md", "qualitative_note.md", "results.md"):
            supplements["eval/v2/key_audit/" + name] = "audit/" + name
        supplements["eval/v2/key_audit/data/results.json"] = "audit/keyaudit_results.json"
        for name in ("audit_review.json", "audit_assessment.json", "harvest_summary.json", "analysis_snapshot.json", "freeze_verification.json", "source_validation.json", "benchmark_manifest.json", "cost_summary.json", "stopping_policy.json", "panel_stop.json", "panel_completion.json", "usage_coverage.json", "final_artifact_manifest.json", "pipeline_completion_sensitivity.json", "pipeline_bootstrap_missing.json"):
            supplements["eval/v2/r6_offbench/data/" + name] = "audit/offbench/" + name
        for folder, names in (("r6_offbench", ("prereg.md", "results.md")), ("r6_defense", ("prereg.md", "results.md", "item_results.csv", "analysis_manifest.json"))):
            for name in names:
                supplements["eval/v2/" + folder + "/" + name] = "audit/" + folder + "/" + name
        for name in ("README.md", "results.md", "frozen_inputs.json", "metrics.json", "illustrative_example.json", "illustrative_example.md", "output_manifest.json", "figure_input_hashes.json", "figure_results.json"):
            supplements["eval/v2/r7_reporting/" + name] = "audit/r7_reporting/" + name
        for name in ("report.py", "results.md", "metrics.json", "provenance.json", "numbers_reporting.tex"):
            supplements["eval/v2/r8_reporting/" + name] = "audit/r8_reporting/" + name
        supplements["eval/v2/panel_size_coverage.json"] = "audit/panel_size_coverage.json"
        supplements["eval/v2/r6a_stats_results.json"] = "audit/retest_results.json"
        supplements["eval/v2/r6a_stats_results.md"] = "audit/retest_results.md"
        required_additions = {
            "r9_reporting": ("report.py", "metrics.json", "provenance.json", "numbers_roundnine.tex", "study_counts.py", "numbers_study_counts.tex", "study_counts_provenance.json", "baseline_settings.py", "numbers_baseline_settings.tex", "baseline_settings_provenance.json"),
            "r9_ingestion": ("README.md", "analysis_plan.md", "results.md", "engine.py", "run.py", "finalize.py", "verify.py", "numbers_ingestion.tex", "data/input_manifest.json", "data/summary.json", "data/verification.json", "data/final_manifest.json", "data/execution_binding.json", "migrations/20261019_queue_init_cleanup/README.md", "migrations/20261019_queue_init_cleanup/accepted.json", "migrations/20261019_queue_init_cleanup/transition.json"),
            "r9_evidence": ("protocol.md", "protocol_initial_precollection.md", "source_audit_rules.md", "reproducibility_verification/OPERATIONAL_VERIFICATION.md", "results.md", "prepare.py", "collect.py", "analyze.py", "report.py", "numbers_source.tex", "data/prepared_manifest.json", "data/pilot_completion.json", "data/main_completion.json", "data/audit_completion.json", "data/caps.json", "data/metrics.json", "data/source_audit.json", "data/panel_votes.json", "data/analysis_provenance.json", "data/reporting_provenance.json", "data/reporting_summary.json", "data/execution_history/preaudit_binding.json"),
        }
        if any(path.name == "numbers_detector_intervals.tex" for path in files):
            required_additions["r10_reporting"] = (
                "detector_intervals.py", "detector_resampling_plan.md", "detector_content_cluster_amendment.md", "detector_whitebox_replication_plan.md", "detector_input_binding.json", "detector_intervals_results.json", "detector_output_manifest.json", "detector_interpretation.md", "numbers_detector_intervals.tex",
                "reporting_settings.py", "numbers_reporting_settings.tex", "reporting_settings_provenance.json",
                "training_arm_counts.py", "training_counts.json", "training_counts.md", "training_counts_provenance.json", "duplicate_content_checks.json", "duplicate_content_checks.md", "numbers_training.tex",
                "training_dependence_sensitivity.py", "training_content_method.md", "training_leakage_method.md", "training_content_intervals.md", "training_leakage_sensitivity.md", "training_sensitivity_provenance.json", "numbers_training_sensitivity.tex",
                "dose_sensitivity.py", "dose_method.md", "dose_results.md", "dose_provenance.json", "numbers_dose_sensitivity.tex",
                "whitebox_replication/protocol.md", "whitebox_replication/replicate.py", "whitebox_replication/execution_plan.json", "whitebox_replication/completion.json", "whitebox_replication/independent_verification.json",
                "verification/detector_verification_report.md", "verification/detector_verification_receipt.json", "verification/training_settings_verification_report.md", "verification/training_settings_verification_receipt.json",
            )
            for name in ("R10_REPRODUCIBILITY.md", "reproduce_r10.py", "r10_requirements.txt"):
                source_name = "eval/v2/" + name
                if not (ROOT / source_name).is_file():
                    raise ValueError("Missing reporting reproduction entrypoint: " + source_name)
                supplements[source_name] = "audit/" + name
            for name in ("verify_r10_dose.py", "r10_dose_verification.md", "r10_dose_verification.json"):
                source_name = ".tools/" + name
                if not (ROOT / source_name).is_file():
                    raise ValueError("Missing independent dose verification: " + source_name)
                supplements[source_name] = "audit/r10_reporting/verification/" + name
        if any(path.name == "numbers_resource_usage.tex" for path in files):
            reporting_manifest = json.loads((ROOT / "latest/paper_v3_10_reporting_manifest.json").read_text(encoding="utf-8"))
            reporting_verification = json.loads((ROOT / "latest/paper_v3_10_reporting_verification.json").read_text(encoding="utf-8"))
            if reporting_verification.get("new_reporting_replay_passed") is not True or reporting_verification.get("deterministic_outputs_byte_identical") is not True:
                raise ValueError("Resource-reporting replay has not passed")
            if reporting_manifest["archive_sha256"] != reporting_verification["archive_sha256"]:
                raise ValueError("Resource-reporting archive binding differs")
            for source_name, expected in reporting_manifest["payloads_sha256"].items():
                if hashlib.sha256((ROOT / source_name).read_bytes()).hexdigest() != expected:
                    raise ValueError("Resource-reporting payload changed: " + source_name)
                supplements[source_name] = "audit/" + Path(source_name).relative_to("eval/v2").as_posix()
            supplements["latest/paper_v3_10_reporting_manifest.json"] = "audit/r11_reporting/overlay_manifest.json"
            supplements["latest/paper_v3_10_reporting_verification.json"] = "audit/r11_reporting/overlay_verification.json"
        if any(path.name == "numbers_benchmark_population.tex" for path in files):
            reporting_manifest = json.loads((ROOT / "latest/paper_v3_11_reporting_manifest.json").read_text(encoding="utf-8"))
            reporting_verification = json.loads((ROOT / "latest/paper_v3_11_reporting_verification.json").read_text(encoding="utf-8"))
            if reporting_verification.get("new_reporting_replay_passed") is not True or reporting_verification.get("deterministic_outputs_byte_identical") is not True:
                raise ValueError("Benchmark-population replay has not passed")
            if reporting_manifest["archive_sha256"] != reporting_verification["archive_sha256"]:
                raise ValueError("Benchmark-population archive binding differs")
            for source_name, expected in reporting_manifest["payloads_sha256"].items():
                if hashlib.sha256((ROOT / source_name).read_bytes()).hexdigest() != expected:
                    raise ValueError("Benchmark-population payload changed: " + source_name)
                supplements[source_name] = "audit/" + Path(source_name).relative_to("eval/v2").as_posix()
            supplements["latest/paper_v3_11_reporting_manifest.json"] = "audit/r12_reporting/overlay_manifest.json"
            supplements["latest/paper_v3_11_reporting_verification.json"] = "audit/r12_reporting/overlay_verification.json"
        if any(path.name == "numbers_common_population.tex" for path in files):
            replay_manifest = json.loads((ROOT / "latest/paper_v3_11_replay_manifest.json").read_text(encoding="utf-8"))
            replay_verification = json.loads((ROOT / "latest/paper_v3_11_replay_verification.json").read_text(encoding="utf-8"))
            if replay_verification.get("new_replay_passed") is not True or replay_verification.get("deterministic_outputs_byte_identical") is not True:
                raise ValueError("Harvest-inclusive replay reproduction has not passed")
            if replay_manifest["archive_sha256"] != replay_verification["archive_sha256"]:
                raise ValueError("Harvest-inclusive replay archive binding differs")
            separate_replay_payloads = {
                "eval/v2/r12_ingestion/data/queue_accept.sqlite3",
                "eval/v2/r12_ingestion/data/queue_recorded.sqlite3",
                "eval/v2/r12_ingestion/data/queue_reject.sqlite3",
                "eval/v2/r12_ingestion/data/runs.jsonl",
                "eval/v2/r12_ingestion/data/schedule_choices.jsonl",
                "eval/v2/r12_ingestion/prepared/catalog.json",
            }
            for source_name, expected in replay_manifest["payloads_sha256"].items():
                if hashlib.sha256((ROOT / source_name).read_bytes()).hexdigest() != expected:
                    raise ValueError("Harvest-inclusive replay payload changed: " + source_name)
                if source_name in separate_replay_payloads:
                    continue
                if source_name.startswith("eval/v2/"):
                    supplements[source_name] = "audit/" + Path(source_name).relative_to("eval/v2").as_posix()
                elif source_name.startswith(".tools/v311_common_population_checks/"):
                    supplements[source_name] = "audit/r12_ingestion/verification/" + Path(source_name).name
                else:
                    raise ValueError("Unexpected replay supplement path: " + source_name)
            supplements["latest/paper_v3_11_replay_manifest.json"] = "audit/r12_ingestion/overlay_manifest.json"
            supplements["latest/paper_v3_11_replay_verification.json"] = "audit/r12_ingestion/overlay_verification.json"
        if any(path.name == "numbers_assigned.tex" for path in files):
            assigned_manifest = json.loads((ROOT / "latest/paper_v3_12_reporting_manifest.json").read_text(encoding="utf-8"))
            assigned_verification = json.loads((ROOT / "latest/paper_v3_12_reporting_verification.json").read_text(encoding="utf-8"))
            if assigned_verification.get("status") != "pass" or assigned_verification.get("deterministic_outputs_byte_identical") is not True:
                raise ValueError("Assigned-policy isolated reproduction has not passed")
            if assigned_manifest["archive_binding"]["sha256"] != assigned_verification["archive_sha256"]:
                raise ValueError("Assigned-policy archive binding differs")
            if hashlib.sha256((ROOT / assigned_manifest["archive"]).read_bytes()).hexdigest() != assigned_verification["archive_sha256"]:
                raise ValueError("Assigned-policy archive changed")
            separate_assigned_data = {"cluster_weights.npy", "bootstrap_components.jsonl", "cluster_membership.jsonl", "cluster_components.jsonl"}
            for source_name, expected in assigned_manifest["payloads"].items():
                payload = ROOT / source_name
                if payload.stat().st_size != expected["bytes"] or hashlib.sha256(payload.read_bytes()).hexdigest() != expected["sha256"]:
                    raise ValueError("Assigned-policy payload changed: " + source_name)
                if source_name.startswith("eval/v2/r13_reporting/prepared/") and Path(source_name).name not in {"inventory.json", "protocol_inventory.json", "preparation_manifest.json"}:
                    continue
                if source_name.startswith("eval/v2/r13_reporting/data/") and Path(source_name).name in separate_assigned_data:
                    continue
                if source_name.startswith("eval/"):
                    supplements[source_name] = "audit/r13_reporting/reproduction/" + source_name
                elif source_name.startswith(".tools/v312_"):
                    supplements[source_name] = "audit/r13_reporting/verification/" + source_name.removeprefix(".tools/")
                elif source_name == ".tools/execute_v312_assigned_once.py":
                    supplements[source_name] = "audit/r13_reporting/verification/execute_v312_assigned_once.py"
                else:
                    raise ValueError("Unexpected assigned-policy supplement path: " + source_name)
            supplements["latest/paper_v3_12_reporting_manifest.json"] = "audit/r13_reporting/overlay_manifest.json"
            supplements["latest/paper_v3_12_reporting_verification.json"] = "audit/r13_reporting/overlay_verification.json"
        if any(path.name == "numbers_descriptive.tex" for path in files):
            descriptive_manifest = json.loads((ROOT / "latest/paper_v3_13_reporting_manifest.json").read_text(encoding="utf-8"))
            descriptive_verification = json.loads((ROOT / "latest/paper_v3_13_reporting_verification.json").read_text(encoding="utf-8"))
            if descriptive_verification.get("status") != "pass" or descriptive_verification.get("deterministic_outputs_byte_identical") is not True:
                raise ValueError("Descriptive reporting isolated reproduction has not passed")
            if descriptive_manifest["archive_binding"]["sha256"] != descriptive_verification["archive_sha256"]:
                raise ValueError("Descriptive reporting archive binding differs")
            if hashlib.sha256((ROOT / descriptive_manifest["archive"]).read_bytes()).hexdigest() != descriptive_verification["archive_sha256"]:
                raise ValueError("Descriptive reporting archive changed")
            for source_name, expected in descriptive_manifest["payloads"].items():
                payload = (ROOT / source_name).resolve()
                if not payload.is_relative_to(ROOT.resolve()):
                    raise ValueError("Descriptive reporting payload escapes workspace")
                if payload.stat().st_size != expected["bytes"] or hashlib.sha256(payload.read_bytes()).hexdigest() != expected["sha256"]:
                    raise ValueError("Descriptive reporting payload changed: " + source_name)
                if source_name.startswith("eval/") or source_name.startswith(".tools/"):
                    supplements[source_name] = "audit/r14_reporting/reproduction/" + source_name
                else:
                    raise ValueError("Unexpected descriptive reporting supplement path: " + source_name)
            supplements["latest/paper_v3_13_reporting_manifest.json"] = "audit/r14_reporting/overlay_manifest.json"
            supplements["latest/paper_v3_13_reporting_verification.json"] = "audit/r14_reporting/overlay_verification.json"
        if any(path.name == "numbers_secondary_content.tex" for path in files):
            secondary_manifest = json.loads((ROOT / "latest/paper_v3_14_reporting_manifest.json").read_text(encoding="utf-8"))
            secondary_verification = json.loads((ROOT / "latest/paper_v3_14_reporting_verification.json").read_text(encoding="utf-8"))
            if secondary_verification.get("status") != "pass" or secondary_verification.get("deterministic_outputs_byte_identical") is not True:
                raise ValueError("Secondary reporting isolated reproduction has not passed")
            if secondary_manifest["archive_binding"]["sha256"] != secondary_verification["archive_sha256"]:
                raise ValueError("Secondary reporting archive binding differs")
            if hashlib.sha256((ROOT / secondary_manifest["archive"]).read_bytes()).hexdigest() != secondary_verification["archive_sha256"]:
                raise ValueError("Secondary reporting archive changed")
            for source_name, expected in secondary_manifest["payloads"].items():
                payload = (ROOT / source_name).resolve()
                if not payload.is_relative_to(ROOT.resolve()):
                    raise ValueError("Secondary reporting payload escapes workspace")
                if payload.stat().st_size != expected["bytes"] or hashlib.sha256(payload.read_bytes()).hexdigest() != expected["sha256"]:
                    raise ValueError("Secondary reporting payload changed: " + source_name)
                if source_name.startswith("eval/") or source_name.startswith(".tools/"):
                    target_name = "audit/r15_reporting/reproduction/" + source_name
                    if source_name in supplements and supplements[source_name] != target_name:
                        supplement_aliases.append((source_name, target_name))
                    else:
                        supplements[source_name] = target_name
                else:
                    raise ValueError("Unexpected secondary reporting supplement path: " + source_name)
            supplements["latest/paper_v3_14_reporting_manifest.json"] = "audit/r15_reporting/overlay_manifest.json"
            supplements["latest/paper_v3_14_reporting_verification.json"] = "audit/r15_reporting/overlay_verification.json"
        for folder, names in required_additions.items():
            for name in names:
                source_name = "eval/v2/" + folder + "/" + name
                if not (ROOT / source_name).is_file():
                    raise ValueError("Missing required new-study supplement: " + source_name)
                supplements[source_name] = "audit/" + folder + "/" + name
        for name in ("FINAL_VERIFICATION.md", "final_arithmetic_receipt.json", "final_execution_receipt.json"):
            source_name = "eval/v2/r9_evidence/reproducibility_verification/" + name
            if not (ROOT / source_name).is_file():
                raise ValueError("Missing independent source-study verification: " + source_name)
            supplements[source_name] = "audit/r9_evidence/reproducibility_verification/" + name
        supplements["eval/v2/R9_REPRODUCIBILITY.md"] = "audit/R9_REPRODUCIBILITY.md"
        supplement_hashes = {}
        for source_name, target_name in [*supplements.items(), *supplement_aliases]:
            supplement = ROOT / source_name
            if supplement.is_file():
                content = supplement.read_bytes()
                digest = hashlib.sha256(content).hexdigest()
                if target_name in supplement_hashes:
                    if supplement_hashes[target_name] != digest:
                        raise ValueError("Conflicting supplement destination: " + target_name)
                    continue
                archive.writestr(target_name, content)
                supplement_hashes[target_name] = digest
        archive.writestr("audit/artifact_manifest.json", json.dumps(supplement_hashes, indent=2) + "\n")
    (ROOT / "latest/paper_v3.pdf").write_bytes(pdf_content)
    print(f"Packaged {len(files)} current source files into {output}")


if __name__ == "__main__":
    main()
