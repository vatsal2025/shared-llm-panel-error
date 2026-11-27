# Reproduce the assigned-question reporting analysis

This document describes the prepared v3.12 reporting overlay. Release remains conditional on successful scientific preflight, completion of the original analysis, independent reconstruction and the separate isolated reproduction. The adjacent final archive manifest and verification receipt, when available, record whether those steps passed. This document by itself is not execution evidence.

The overlay `paper_v3_12_reporting.zip` uses original saved observations from the preserved `paper_v3_9_extensions.zip`. It contains the final approved `eval/v2/r13_reporting/` implementation, analysis plan, input and display bindings, prepared question/option/panel records, result records, generated macros, original execution receipts and independent verification. The source frame and recorded outcomes remain fixed. No model credentials, downloads, network calls, inference or training are required.

The original-input inventory contains twelve raw files, five historical source texts and two historical result files. Fourteen inputs match exact member hashes in the base archive. Five absent original files travel unchanged in this overlay: `eval/camo/run.py`, `eval/v2/e10_round4.py`, `eval/v2/r6a_stream.py`, `eval/v2/r6a_stream_results.json` and `eval/v2/r6a_stream_results.md`. Original collector/analysis sources are read as AST or text and are not executed. The two historical result files retain separate local bindings and are not represented as raw observations or frozen scientific snapshot members. The embedded manifest records each route and exact SHA-256.

Obtain the two archives and the final overlay SHA-256 from their published manifest. Use the recorded Python, NumPy and SciPy versions for strict reproduction; their values are in the embedded manifest and study `provenance.json`. No installation command is part of this reproduction.

Use a trusted copy of `.tools/v312_package_prepare/extract_overlay.py` and its adjacent `overlay_support.py`. Verify their hashes against the published payload manifest before execution. From the directory holding those trusted helper files, run this once, substituting the published archive hash and local archive paths:

```text
python -B extract_overlay.py --base PATH/paper_v3_9_extensions.zip --overlay PATH/paper_v3_12_reporting.zip --overlay-sha256 PUBLISHED_OVERLAY_SHA256 --destination reporting_reproduction --receipt-dir reporting_extraction_receipts
```

Both destination directories must be absent. The helper checks both archive hashes and every selected member before creating the extraction destination. It extracts exactly the needed base dependencies and overlay payloads, with path containment, no symlinks and no overwrite. It retains a success or failure receipt. A generic full-base extraction is unnecessary and may introduce unrelated files.

From the extracted `reporting_reproduction` root, the scientific commands are:

```text
python -B eval/v2/r13_reporting/prepare.py --input-root . --output-dir reproduced_prepared
python -B eval/v2/r13_reporting/analyze.py --input-root . --prepared-dir reproduced_prepared --output-dir reproduced_data --execute
```

Run preparation once and verify every `reproduced_prepared` file against the exact file set, SHA-256 and byte sizes in `deterministic_reproduction_targets.prepared` before running analysis once. Verify every `reproduced_data` file against `deterministic_reproduction_targets.data`. The saved counterparts are in `eval/v2/r13_reporting/prepared/` and `eval/v2/r13_reporting/data/`. Require exact inventory and byte equality, including cluster weights, per-draw components, scenario and audit records, all generated macro bindings, deterministic `provenance.json` and `SUCCESS.json`. The final packaging verification records these comparisons from one isolated execution, using the bundled runtime guard. It also records unchanged original/staged inputs and exact archive payload hashes.

Use fresh output directories. Preserve literal command arguments, standard output/error logs, exit status and SHA-256 hashes in a separate command receipt directory. Wall-clock timing and local paths belong in those execution records, outside the deterministic study files. No scientific provenance fields are normalized away. Stop at any failure or mismatch and retain all partial artifacts and logs; do not overwrite results, replace the seed or retry automatically. Cross-version floating-point differences are a possible reproduction failure and must be reported, rather than hidden with a tolerance or a substituted output.

The bundled independent verification receipt binds the same final code, original inputs, prepared artifacts and results. Its accompanying verifier sources and explicitly listed supporting evidence reconstruct records, linked cluster components, saved bootstrap weights, derived quantities, audits and macro selectors without importing the author analysis/reporting code or generating new bootstrap draws. Read that receipt's scope and findings separately from the byte-reproduction receipt.

The historical transport scenarios, fixed-parameter sensitivities and finite-cache completions have distinct interpretations in `analysis_plan.md`. Cached lower and upper completions are deterministic endpoints conditional on the declared finite target and response rules. Their separate bootstrap percentiles describe empirical record variation and do not establish a confidence interval for a partially observed policy effect. Cross-cohort content linkage is preserved by the released common cluster weights. Missing outcomes, transport assumptions, factual key validity, omitted honest panels and new-provider behavior remain outside those percentile summaries.
