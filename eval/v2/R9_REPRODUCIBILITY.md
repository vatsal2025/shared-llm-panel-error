# R9 reproducibility bundle

The local `latest/paper_v3_8_extensions.zip` contains the complete `r9_ingestion`, `r9_reporting`, and `r9_evidence` code/data trees, including SQLite databases, accepted-record exports, executed-code snapshots, migrations, and operational verification records. It retains repository-relative paths. It also includes the exact original inputs declared by these studies, the frozen review-9 input manifest required by the reporting scripts, and the historical helper files needed for offline imports. It excludes credentials, `.env`/`.endpoints` configuration, private provider endpoints, Python environments, caches, locks, and temporary SQLite files. Nothing is published automatically.

`latest/paper_v3_8_extensions_manifest.json` records the archive SHA-256, size, complete payload inventory, CRC verification, and before/after integrity checks. Inside the archive, `latest/paper_v3_8_extensions_contents.json` records every payload file's SHA-256 and size. The frozen review manifest contains additional historical entries; only the original inputs actually required by the bundled studies are included.

Use Python 3.13 for the closest match to the recorded environment. Install `eval/v2/r9_requirements.txt` in a separate environment before analysis. For a disconnected machine, stage compatible wheels and their transitive dependencies, then install with:

```text
python -m pip install --no-index --find-links /path/to/wheels -r eval/v2/r9_requirements.txt
```

The reduced dependency set is NumPy, SciPy, RapidFuzz, aiohttp, and python-dotenv. The last two are needed because the evidence analyzer imports parsing and provenance helpers from its collector module; importing those helpers does not execute collection. Historical preparation imports `common.py` → `collect.py`/`scoring.py` → `bench.py`; the bundle includes all five helper files. Dataset download and mathematical-answer grading dependencies are imported only by unused historical paths and are unnecessary for the supplied offline commands. Prepared inputs are already supplied and hash-bound.

From the extracted repository root, check dependencies and verify all bundled bytes and both current databases without changing study files:

```text
python -B eval/v2/reproduce_r9.py imports
python -B eval/v2/reproduce_r9.py verify
```

Reproduce results in a new working directory; an existing directory is refused. The entrypoint copies the bundle before running any script that writes outputs. It rejects socket connections and DNS requests. `all` runs the cached ingestion checks/replay/finalization, the attribution and cohort-count calculations, and the evidence analysis/reporting. It never invokes a collector or a one-time migration:

```text
python -B eval/v2/reproduce_r9.py all --workdir ../r9_reproduced
```

Use `replay`, `reporting`, or `evidence` instead of `all` for one component. The resulting `reproduction_result.json` lists differences from the bundled files and checks that the source bundle stayed unchanged. Under the pinned environment, scientific outputs should reproduce exactly; unexpected differences fail the command and remain available for inspection. Provenance-only differences are listed separately. Existing ingestion provenance transitions are preserved by finalization. Historical accepted manifests and executed-code snapshots retain their original bytes.

The ingestion study reuses frozen responses and recomputes actual arrival-order decisions; rerunning it makes no model requests. The evidence analyzer reuses the closed ledger of the already collected pilot, main, and audit stages. New evidence collection is a distinct paid experiment requiring separately authorized credentials, endpoint configuration, caps, and protocol decisions. No command above loads credentials or calls `collect.py` as a program. The internal `worker` mode is used by the entrypoint in its new copy; use the documented public modes on the extracted bundle.

The author-side packaging command is:

```text
python -B .tools/package_v38_extensions.py --build
```

Run it only after the evidence studies are closed and analyzed, and after authorization to produce the final local bundle. The script refuses an active collection lock, unfinished ledger rows, missing pilot/main/audit completion files, missing analysis/reporting outputs, mismatched provenance, sensitive content, or existing bundle outputs. It holds the collector's exclusive lock while packaging, verifies all ZIP member hashes and CRCs, then rechecks source hashes and inventories before accepting the archive. It does not modify or terminalize interrupted requests. An interruption requiring closure must be resolved explicitly before packaging. The source ledger, raw inputs, scientific outputs, and historical snapshots are never rewritten by packaging.

The evidence gate checks the versioned collector binding: the current audit code and audit-completion hash, the preserved original pilot/main collector and ledger, unchanged original execution configuration/caps and completed request rows, and the hashed pre-audit amendment recorded before audit admission. It also requires the analysis provenance to match those same stage bindings. `.tools/test_package_v38_bindings.py` exercises these checks against the immutable closed ledger with a synthetic completion record; running that helper test does not certify that live collection has finished.
