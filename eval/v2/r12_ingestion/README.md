# Common-population cached arrival sensitivity

This retrospective extension uses the frozen r6_offbench records and r9_ingestion graph. It creates a separate proposal catalog and recomputes actual arrival decisions under the plan in `analysis_plan.md`. Original files remain read-only.

The copied `engine.py` retains the original duplicate-indexing and panel rules. `engine_original.diff` records its changes: an immutable scenario binding and explicit completion of unresolved proposal outcomes, preserving recorded votes and recorded panel outcomes. No individual vote is fabricated. `prepare.py` extracts only literal model/prompt constants from the original source, not its executable collection code.

From the repository or extracted artifact root, prepare and check a fresh destination:

```text
eval/v2/.venv/Scripts/python.exe -B eval/v2/r12_ingestion/run.py prepare --root . --output-dir eval/v2/r12_ingestion/prepared
eval/v2/.venv/Scripts/python.exe -B eval/v2/r12_ingestion/check_preflight.py --prepared-dir eval/v2/r12_ingestion/prepared --output-dir .tools/v311_common_population_checks/preflight_01
```

The outcome study follows the recorded code/plan preflight:

```text
eval/v2/.venv/Scripts/python.exe -B eval/v2/r12_ingestion/run.py study --root . --input-dir eval/v2/r12_ingestion/prepared --output-dir eval/v2/r12_ingestion/data
```

Both commands require fresh output directories. Preparation binds original inputs and code before deriving the catalog. The study verifies the binding before and after execution and writes `SUCCESS.json` only after all fixed schedules and outputs complete. Existing output directories are refused, including successful or partial runs; there is no automatic retry or replacement seed path. Offline reproduction can use an arbitrary scratch `--output-dir` with the unchanged `--input-dir`.

`schedule_choices.jsonl` saves every seed's complete shuffled inventories, named-proxy choices and candidate priorities. Each `queue_<scenario>.sqlite3` stores every run, arrival rank, submission ID and final decision; `runs.jsonl` binds arrival and decision sequences and contains all per-schedule metrics. The prepared catalog contains the full proposals, original votes and response provenance. `summary.json`, `numbers_common_population.tex`, `common_population_table.tex` and `report.md` report all three scenarios without selecting one after observing results. SQLite byte hashes are recorded; cross-version SQLite byte identity is not a claim about cross-version numerical reproducibility.

The original near graph retains its entire 1,398-question universe, including the 12 nonharvest questions without available chosen answers. Those missing submissions are not repaired by completing missing panel outcomes. The empirical H/nonharvest mixture, frozen contributor policy, source/reference validity and inherited prompt-authentication limitations remain part of the interpretation.
