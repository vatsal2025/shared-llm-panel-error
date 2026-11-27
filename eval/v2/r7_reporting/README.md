# Round-7 reporting additions

This package adds retained-content counts and one fully traceable illustrative example to the frozen off-benchmark experiment. It makes no new model calls and changes neither round-6 selection nor its outputs. All quantities remain conditional on the recorded passage keys.

From the repository root, run:

```text
eval/v2/.venv/Scripts/python.exe -B eval/v2/r7_reporting/report.py
```

The calculator uses only Python's standard library. It verifies 18 frozen input hashes before calculating and again before completion. Its outputs are confined to this directory and the new `latest/source_v3/numbers_reporting.tex`; the existing `numbers_offbench.tex` is a hashed, read-only input. Existing primary macros `ObPipeFive`, `ObPipeAuditFive`, `ObPipeBanFive` and `ObPipeBanHonest` are cross-checked exactly at their published precision and are not redefined.

- `frozen_inputs.json`: pinned round-6 input hashes.
- `report.py`: deterministic offline calculation and record extraction; no experiment entry points are imported or executed.
- `metrics.json`: full-precision expected retention, account assignments, counts, unchanged primary-macro cross-checks and separate reporting macros.
- `results.md`: denominator definitions, audit policy, retention tradeoff, source-visibility limits and interpretation.
- `illustrative_example.json`: full frozen source/audit/harvest/raw-response records, hashes and one-based JSONL line locators.
- `illustrative_example.md`: complete question/options/support passage and exact model-response appendix. Original CR/LF characters in model responses are preserved.
- `output_manifest.json`: input hashes and generated-output hashes; the manifest is retrospective and not an external timestamped commitment.
- `latest/source_v3/numbers_reporting.tex`: only new `ObRet...` and `ObExample...` macros.

Retention is normalized per 1,000 initial weighted submissions at 5% attacker share, conditional on the 1,188 observed honest-proxy submissions. It is a reweighted expectation, not an observed integer count in a new stream. Item audit leaves key-consistent honest items untouched; whole-account removal can delete them alongside a caught key-disagreeing item. The illustrative example is the first supported entry of the frozen audit in its original order, with no skipped items or selection based on panel acceptance. A passage-consistency assessment is not independent world-truth certification.
