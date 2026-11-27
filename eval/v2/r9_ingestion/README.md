# Executable ingestion replay

This local research testbed processes actual submission queues using frozen questions, benchmark-filter results and five-model responses. It makes no network requests. It is a cached-response execution and arrival-order sensitivity study, not a deployed-service attack or a test of evidence-bearing verification.

The recorded [analysis plan](analysis_plan.md) fixes 100 schedules and four attacker shares for each of two honest-submission variants. [Results](results.md) report reference-key disagreement and retention. The median change at 5% attacker share is 3.8 percentage points for honest proxy users. Schedule percentiles describe this finite inventory; they are not population confidence intervals.

Run from the repository root with the existing evaluation environment:

```powershell
eval/v2/.venv/Scripts/python.exe eval/v2/r9_ingestion/verify.py
eval/v2/.venv/Scripts/python.exe eval/v2/r9_ingestion/run.py replay --variant proxy --seed 475 --attack-count 50 --full
eval/v2/.venv/Scripts/python.exe eval/v2/r9_ingestion/run.py study
eval/v2/.venv/Scripts/python.exe eval/v2/r9_ingestion/finalize.py
```

The full replay command exports retained question/answer records, source hashes and response identities. The study stores all 800,000 arrivals and decisions in `data/queue.sqlite3`, and produces 800 compact accepted-record exports linked to `data/catalog.json`. The database is about 180 MB; compact exports are supplemental execution artifacts, not necessary to typeset the paper. Repeating a completed run recomputes and verifies the saved decisions; it does not duplicate arrivals or model requests. Changing a run's arrivals, prepared inputs, bound execution code or existing export is rejected. A pending queue resumes using its saved deterministic prefix.

`prepare_portable.py` prepares a clean output directory from the original frozen data and refuses to overwrite an existing input manifest. It needs NumPy, RapidFuzz and the inherited evaluation environment (including aiohttp for imported historical helpers); no client is instantiated. On another platform, replace the Python executable in the commands with that environment's interpreter. The portable preparation wrapper supplies the inherited helpers' import path. `run.py` needs NumPy; `engine.py` itself uses only the standard library. A clean preparation requires the original raw artifacts named in `data/input_manifest.json`.

From this directory, `../.venv/Scripts/python.exe -m unittest test_engine.py` checks missing votes, tied panels, order dependence, persistent index semantics, conflicting resubmissions, partial processing, repeat exports and exclusion of reference-key flags from admission. `verify.py` additionally reproduces all 2,784 historical per-stage decisions, checks all 100 nested schedules per variant and compares resumed with fresh execution on actual data. `finalize.py` validates database integrity and every export against its accepted queue, then produces manuscript macros and an artifact manifest.

Exact-unique records enter the exact index before near-duplicate filtering. Near-unique records enter the near index before benchmark and panel checks. Therefore later rejected or unresolved records can still suppress duplicates, matching the historical pipeline. Every unobserved scientific verdict stays missing; insufficient votes exclude a submission from export with an unresolved status. Synthetic account IDs are metadata only; this extension applies no account penalties or retrospective remediation. Historical prompt hashes are reconstructed, since the original response records did not authenticate request bytes. Source hashes establish byte identity, not factual truth or historical Wikipedia revision provenance.
