# Reproduce the v3.11 common-population cached replay

This separate supplement contains the completed retrospective arrival sensitivity in `eval/v2/r12_ingestion/`. It keeps the fixed observed nonharvest and harvested-question mixture, named-proxy choices, paired arrival schedules and three missing-panel-outcome scenarios. Every arrival is processed again through duplicate, overlap and panel rules. The scenarios preserve recorded votes and complete unresolved proposal outcomes consistently; their results are not asserted sharp bounds on ratios or paired effects.

Extract `paper_v3_9_extensions.zip` into an empty directory, then extract `paper_v3_11_replay.zip` into that directory. The replay overlay supplies 35 scientific payloads: nine study code/document files, six prepared files, eleven saved output files, four unchanged original inputs absent from the base archive, a portable independent checker and its three saved verification artifacts, and this document. Its 22 other original dependencies come from the base archive. The separate v3.10 resource and v3.11 benchmark-population reporting overlays are not dependencies of this replay.

Use Python with NumPy. The exact Python, NumPy, SQLite and platform versions used for the isolated reproduction are recorded in the embedded `replay_overlay_manifest.json` and adjacent verification receipt. No model credentials, network calls, inference or training are needed. From the extracted root, run each command once with fresh destinations:

```text
python -B eval/v2/r12_ingestion/run.py prepare --root . --output-dir reproduced_prepared
python -B eval/v2/r12_ingestion/run.py study --root . --input-dir reproduced_prepared --output-dir reproduced_data
```

Compare every file in `reproduced_prepared` with the six saved files under `eval/v2/r12_ingestion/prepared/`, and every file in `reproduced_data` with the eleven saved files under `eval/v2/r12_ingestion/data/`. The manifest lists each SHA-256. This includes all three SQLite databases, the complete schedule and per-run records, all reported summaries/macros, and `SUCCESS.json`. Existing successful or partial output directories are refused; retain any failure for diagnosis rather than replacing seeds or overwriting the run.

The preparation binds 26 original source/data files and the six executed code/plan files. Of these original inputs, 25 are direct members of the frozen scientific input/code manifest. `eval/ftx/scoring.py` is instead bound through that manifest's preserved v3.9 archive and its exact payload index; it is not a direct member of the frozen copied/raw lists. The new overlay records both routes explicitly. Four original files not present in the base archive are included unchanged: `eval/v2/r6_offbench/judge.py`, `data/freeze_verification.json`, `data/item_funnel.csv` and `data/panel_completion.json`. Original collector and judge source is read only as data or for literal constants, not executed. The supplement preserves all nine study code/document files without modification.

The independent standard-library checker can inspect the saved execution without importing the study engine or reporting module:

```text
python -B .tools/v311_common_population_checks/verify_outcomes.py --root . --prepared-dir eval/v2/r12_ingestion/prepared --data-dir eval/v2/r12_ingestion/data --output-dir independently_checked_replay
```

Its bundled receipt covers all 600 queues and 600,000 decisions, all 100 paired schedules and reported quantities. The checker verifies source hashes and prepared evidence; it does not parse every original model response again or certify factual reference keys. A newly generated checker receipt contains its execution time and is therefore not expected to be byte-identical to the saved receipt.

The packaging verification records one isolated preparation followed by one isolated fixed-seed replay. All seventeen generated files were required to match the saved outputs byte for byte, including SQLite files, before the archive could be finalized. This demonstrates reproduction on the recorded environment; SQLite serialization and floating-point reporting may differ across library versions. The receipt preserves command logs, exact versions, unchanged inputs/payloads, archive CRC and payload hashes. The earlier v3.9, v3.10 and population-reporting reproductions were not repeated.

The sampled source frame and observed inventories remain fixed. The empirical mixture does not establish a production arrival distribution; the original missing submissions remain unavailable. Schedule percentiles are conditional finite-schedule summaries, not population confidence intervals. Human factual adjudication, production deployment, new model queries and new training are outside this supplement.
