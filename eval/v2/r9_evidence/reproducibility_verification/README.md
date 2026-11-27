# Operational verification artifacts

This directory contains receipts from outcome-blind author verification and executable synthetic checks for the pre-audit operational repair. No test sends a model request. The tests use temporary SQLite ledgers and mock HTTP responses. They leave the live collector, ledger, requests, and archived receipts unchanged.

From the supplement/repository root, after installing `eval/v2/r9_requirements.txt`, run:

```text
python -B eval/v2/r9_evidence/reproducibility_verification/check_operational_repair.py
```

The suite also runs the experiment's existing collector/analysis tests. It therefore needs the complete r9 extension and original frozen input files at their declared relative paths. The repository packaging procedure supplies these alongside this directory.

The final raw-response arithmetic/provenance checker is separate and makes no model calls:

```text
python -B eval/v2/r9_evidence/reproducibility_verification/check_final_arithmetic.py
```

It validates all panels, source-reader mappings, paired contrasts, exact tests, bootstraps, missingness bounds, Holm adjustments, final reporting macros, supplementary exact marginal intervals, and accounting from the closed ledger. It prints results without overwriting archived receipts unless an explicit `--output-dir` is supplied. `FINAL_VERIFICATION.md`, `final_arithmetic_receipt.json`, and `final_execution_receipt.json` record the completed author verification.

`synthetic_receipt.json` records defects reproduced against the original pilot/main collector. `proposal_test_receipt.json` and `proposal_tests.txt` record the 24 tests passed before migration. The portable suite additionally checks the clarified source-subset rule. `main_closure_receipt.json` records the final usage/inventory-only check showing that the identified defects did not activate in pilot/main. `migration_verification_receipt.json` independently verifies unchanged pilot/main rows and original configuration after migration.

`collect_proposed.py` and `migrate_after_main.py` are exact archived repair artifacts, retained so their hashes match the execution binding. The migration was a one-time author operation before audit admission; do not run this archived script against the published study. The portable suite imports it only to test a temporary synthetic workspace. The authoritative executed collectors are the current `../collect.py` and the preserved `../data/execution_history/collect_pilot_main.py`.

`analyzer_adjustment.patch` records the exact stage-binding/provenance repair applied by the root author after migration. The original protocol and the separate pre-audit source-rule clarification remain in the parent experiment directory. The operational chronology is in `OPERATIONAL_VERIFICATION.md`.
