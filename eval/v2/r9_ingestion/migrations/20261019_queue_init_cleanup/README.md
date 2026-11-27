# Queue constructor resource correction

Accepted on 2026-10-19 after verification. `Queue.__init__` now closes its SQLite connection before re-raising an initialization exception. This corrects the handle leak identified in `.tools/verify_r9_additions/report.md` without changing admission, scheduling, summary, or export behavior.

Before editing either the engine or its tests, `transition.py snapshot` copied the exact executed `engine.py`, `prepare.py`, `run.py`, and `test_engine.py`, plus the prior `execution_binding.json` and `final_manifest.json`, into `executed_v1/`. Its manifest records original paths, sizes, and SHA-256 values. Snapshot files and their manifest have read-only attributes and are never overwritten by the migration.

The new regression test uses real SQLite connections for both input-binding mismatch and incompatible-schema failures. It checks that the connection is closed immediately, then renames the database without garbage collection. Both subcases failed against the old engine. All 10 engine tests pass against the fixed engine. The engine AST outside `Queue.__init__` is unchanged; `prepare.py` and `run.py` remain byte-identical.

`transition.py verify-and-accept` verified the original input and artifact hashes, then replayed all 800 existing queues on a byte-identical scratch copy of the saved database. Every run had 1,000 arrivals, `submit` recognized the existing schedule, and `process` reproduced the saved decisions with zero updates. All 800,000 decisions and all 669,833 retained records matched; every newly produced export was byte-identical to its saved export. The replayed database copy also remained byte-identical. Original data, saved decisions, schedules, scientific outputs, and `data/verification.json` retained their prior hashes.

Only after these checks passed did the migration replace the live execution binding and regenerate the live final manifest. The new final manifest preserves the prior scientific artifact hashes and adds `provenance_transitions`, linking the immutable transition record. It does not erase the old binding or final manifest, which remain in `executed_v1/`.

Authoritative records:

- `executed_v1/snapshot_manifest.json`: the executed version and exact prior provenance.
- `verification.json`: test output and hashes for all replayed queues and exports.
- `transition.json`: old/new code and binding hashes, prior final-manifest hash, verification hash, migration-code hash, and the acceptance condition.
- `new_execution_binding.json` and `new_final_manifest.json`: immutable copies of the accepted files.
- `accepted.json`: acceptance time, transition hash, and file hashes at migration acceptance.

Modified live files are `engine.py`, `test_engine.py`, `finalize.py`, `data/execution_binding.json`, and `data/final_manifest.json`. Everything else added for this correction is under this versioned migration directory. No reporting or evidence artifacts were changed. All new or modified Python code contains zero comments.

The migration is intentionally one-time and rejects a second acceptance. `finalize.py` now automatically preserves the current manifest's exact `provenance_transitions` payload whenever it regenerates the manifest. The historical accepted manifest copy remains immutable; the current manifest additionally records the updated finalizer's source hash. Ordinary `run.py` execution remains compatible with the accepted binding schema. `finalizer_preservation_check.json` records verification that regeneration retained the transition payload and all scientific hashes without changing the executed-code snapshots or accepted binding.
