# Assigned-question reporting repair

Status: proposed analysis awaiting independent preflight and execution authorization. No effect summaries or bootstrap draws have been generated. Feasibility preparation has been run into an author-side scratch directory; it only inventories hash-verified saved observations.

Read `analysis_plan.md` for the exact target, retrospective status, branch-policy definition, historical transport assumptions, finite-cache completion interpretation, joint resampling, and exclusions. `input_bindings.json` binds twelve raw files and five historical source texts against the frozen review snapshot. Two historical result files have separate explicitly labeled local bindings; they are not snapshot members or raw evidence.

The implementation imports no original collectors or analyses. `records.py` verifies all bindings before parsing raw inputs, reads original sources as AST/text, and reconstructs question/option/slot records. `prepare.py` emits deterministic records and coverage inventories, distinguishing the scheduled-plus-auxiliary union from the retained analysis union. `analyze.py` contains the proposed estimator and requires an explicit execution flag. It will produce one joint content-cluster bootstrap, historical and finite-cache scenarios, complete assigned/chosen burden and mixture comparisons, audit summaries, and provenance. Output directories must be empty or absent.

The empirical historical scenario, empirical-single affine sensitivities, and fully fixed two-parameter surface have distinct identities. Numerical historical source anchors are reconstructed and held fixed in the surface. The plan specifies finite and extended-real percentile handling, with undefined inputs distinguished from undefined interpolation between opposite infinities.

`display_manifest.json` declares all planned parameter, grid, comparison and audit displays. `reporting.py` generates their point/median/interval macros and structured bindings to exact output files, row selectors, fields and formatting transforms. It resolves every binding against the written records, including within-branch envelopes, zero-attacker-share composition and audit intervals. Synthetic fixtures exercise this interface without reading the raw study inputs or generating bootstrap draws.

Preparation after preflight, with a portable input root:

```text
python eval/v2/r13_reporting/prepare.py --input-root INPUT_ROOT --output-dir PREPARED_DIR
```

The following is a proposed execution command, not evidence it has run:

```text
python eval/v2/r13_reporting/analyze.py --input-root INPUT_ROOT --prepared-dir PREPARED_DIR --output-dir OUTPUT_DIR --execute
```

Python, NumPy and SciPy versions are recorded in execution provenance. The hash-bound input root preserves repository-relative paths. Generated macro bindings identify every published value's result field. The original selected-distractor and single-proxy means are not presented as direct measurements of the specified assigned policy. No model calls, inference, training, network requests or original-analysis execution occur here.
