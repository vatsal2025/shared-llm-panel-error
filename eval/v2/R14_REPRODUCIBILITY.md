# Reproduce the descriptive reporting supplement

The `paper_v3_13_reporting.zip` overlay reproduces saved-record descriptive core frequencies, panel-answer coverage, and three-way MT-Bench/AlpacaEval preference outcomes. It uses the preserved `paper_v3_9_extensions.zip` as its base. The adjacent final manifest and verification receipt identify the checked archive, exact inputs, and byte-comparison result. This guide is not itself execution evidence.

Use Python 3.13 and its standard library; the recorded run uses Python 3.13.4. No dependency installation, credentials, network access, model calls, training, new inference, or random draws are needed. Historical source files are included for frozen hash checks and interpretation; their entry points are not executed.

The base archive SHA-256 is `a940c49fddefff55e333f2e8c87c8215c77219efcf8a5868a21f007e372aea67`. Nine exact base members are required. Five further frozen inputs are supplied in the overlay: `.tools/review_round14/code_snapshot/manifest.json`, `eval/v2/clean.py`, `eval/v2/data/e5v2_raw.jsonl`, `eval/v2/e5v2_analyze.py`, and `eval/v2/e5v2_judges.py`. The reporter, input bindings, every file named by its proposal freeze, and the proposal freeze itself are also included. Thus the extracted dependency closure supports the unmodified reporting command without access to the original workspace.

Obtain trusted copies of `.tools/v313_reporting_package/extract_overlay.py` and `overlay_support.py`, and verify their hashes against `payloads` in the published manifest before running them. With both archives available locally, run once, substituting the published overlay archive hash and local paths:

```text
python -B extract_overlay.py --base PATH/paper_v3_9_extensions.zip --overlay PATH/paper_v3_13_reporting.zip --overlay-sha256 PUBLISHED_OVERLAY_SHA256 --destination reporting_reproduction --receipt reporting_extraction_receipt.json
```

Both destination and receipt must be absent. Extraction verifies both archives, the exact overlay inventory, and every selected base/payload member before creating the destination. It extracts only required members, rejects unsafe paths and symlinks, and preserves existing destinations and failure evidence.

From the extracted root, run the new reporter once into a fresh alternate output directory:

```text
python -B eval/v2/r14_reporting/descriptive_reporting.py report --output-dir reproduced_reporting
```

For the same write/network/process guard used by the isolated verification, pass an absolute new output path:

```text
python -I -B .tools/v313_reporting_package/isolated_entry.py --write-root ABSOLUTE_REPRODUCTION_ROOT/reproduced_reporting -- eval/v2/r14_reporting/descriptive_reporting.py report --output-dir ABSOLUTE_REPRODUCTION_ROOT/reproduced_reporting
```

These are alternative ways to launch the same single reporting execution. The guarded entry permits only this reporter, blocks network and child-process audit events, and confines Python writes to the new report directory. Bytecode creation is disabled.

Require exactly `descriptive_results.json`, `descriptive_report.md`, and `descriptive_macros.tex`. Compare each file byte for byte with its saved counterpart under `eval/v2/r14_reporting/output/`, and check its SHA-256 and size against `deterministic_reproduction_targets` in the manifest. Recheck all `payloads` and `base_dependencies` after execution. Retain the literal command, Python version, standard output/error, exit status, and comparison receipt outside the scientific output directory. Stop on any error or mismatch; preserve partial artifacts and do not retry automatically or overwrite outputs.

The reporting code keeps original/pre-exclusion and retained core populations distinct from the historical eligible reference. Saved panel-answer availability is reported separately from agreement. It preserves the historical preference parsers, available-order means, judge abstentions, panel ties, and full camouflage-item denominators. The eligible reference has less complete answer coverage than either core population. Its historical drawing script and sampling mechanism are unavailable, so these frequencies do not validate random sampling or representativeness. Three-way directional preference counts do not establish indifference or practical equivalence.

The included author-side numerical preflight and original reporting execution receipt have separate scopes from the isolated byte-reproduction receipt. Packaging does not rerun those checks, earlier analyses, collectors, or prior reproduction packages.
