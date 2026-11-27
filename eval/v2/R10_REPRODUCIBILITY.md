# Offline v3.9 extension bundle

`latest/paper_v3_9_extensions.zip` contains the preserved v3.8 R9 ingestion, reporting, and evidence studies plus the complete R10 reporting extension. It retains repository-relative paths, exact required raw inputs, saved DPO outcomes, whitebox probability vectors, method plans, execution snapshots, provenance, and existing independent verification scripts and receipts. The original v3.8 archive and executed analysis scripts remain unchanged.

The bundle includes only inputs referenced by these analyses and their verification receipts. The complete frozen review manifests are retained as provenance; their additional historical entries do not require every historical dataset to be present. The internal `latest/paper_v3_9_extensions_contents.json` lists every payload file, SHA-256, size, text newline convention, and referenced R10 input. The separate archive manifest binds that index, the ZIP, and the successful preflight. Credentials, endpoint configuration, private provider endpoints, environments, model weights, and unrelated review reports are excluded.

Use Python 3.13.4 and the versions in `eval/v2/r10_requirements.txt` for strict numerical/provenance-byte reproduction. On a disconnected machine, stage compatible wheels and their transitive dependencies in advance, then use:

```text
python -m pip install --no-index --find-links /path/to/wheels -r eval/v2/r10_requirements.txt
```

The entrypoint never installs packages or downloads files. NumPy, SciPy, scikit-learn, and RapidFuzz support the offline calculations. aiohttp and python-dotenv satisfy historical parser imports; no collector program is invoked. PyTorch, transformers, GPU access, model files, and service credentials are unnecessary. The retained `whitebox_replication/replicate.py` records the executed inference procedure but is never imported or executed by reproduction; the 932 saved probability vectors are used directly.

From the extracted root:

```text
python -B eval/v2/reproduce_r10.py imports
python -B eval/v2/reproduce_r10.py verify
python -B eval/v2/reproduce_r10.py all --workdir ../v39_reproduced
```

`imports` checks the numerical dependencies and historical offline parser/helper import closure. `verify` checks the size and SHA-256 of every listed payload and runs read-only integrity checks on the two current SQLite databases. It does not recompute estimates, validate unbundled historical files, authenticate keys or source truth, rerun the independent statistical audits, or certify the original model execution. Existing deeper verification receipts are supplied separately and are themselves hash-bound payload files.

`all` copies the verified payload into a new sibling work directory, then executes eight stages in fresh processes: R9 ingestion verification/replay/finalization; R9 attribution/count/settings reporting; R9 evidence analysis/reporting; R10 training-membership reconstruction; R10 training-dependence and overlap sensitivities; R10 dose sensitivity; R10 detector intervals from cached records and probabilities; and R10 reporting settings. Use `r9` or `r10` instead of `all` for one group. Existing work directories and work paths inside the source tree are refused. Avoid `#` and `?` in work paths because the historical SQLite URI constructors do not escape them. Spaces and ordinary Windows paths are supported.

Every analysis worker blocks network/DNS activity and subprocess launches, refuses credential/endpoint configuration reads, confines Python filesystem writes to the isolated copy, disables bytecode, and places temporary files inside that copy. Before enabling the worker filesystem/subprocess guard, it caches Python's standard-library platform metadata; on Windows this can invoke the local operating-system version command. Network access remains blocked during that setup. These audit hooks enforce the supplied Python workflow; they are not an operating-system sandbox for arbitrary untrusted native code. The original extracted payload remains unchanged. The internal `worker` command requires the marker created in a new isolated copy and is not a public analysis command.

The runner compares every payload file in the completed copy byte for byte with the frozen expected hash, including inputs and scientific outputs, and reports unexpected new files. There are no numerical tolerances or blanket provenance exemptions. All original R9 outputs, the raw records and SQLite databases, and R10 saved-probability inputs must remain byte-identical. `reproduction_result.json`, `.offline_logs`, and per-stage receipts describe completion, file comparisons, and any serialization adaptation. An unsuccessful stage or any unexplained difference fails the command and preserves its logs for inspection.

Portability handling is limited to output representation. The runner uses each frozen output's newline convention when an unchanged historical script calls `Path.write_text`. It preserves the spelling and order of the three output-path keys in R9 evidence reporting provenance and the frozen `source_files` key order in the R9 ingestion final manifest. These transformations preserve values and field inventories and occur before downstream hash calculations. All underlying scripts and scientific calculations remain unchanged. Platform/library-dependent numerical or environment differences still fail strict comparisons. Integration was tested on Windows with the recorded dependency versions; a second operating system was not available, so the explicit cross-platform adapters do not constitute a Linux/macOS execution certification.

The author-side process first stages the complete content and runs the same offline integration before constructing the archive once:

```text
python -B .tools/package_v39_extensions.py --stage .tools/v39_bundle_stage
python -B .tools/v39_bundle_integration.py --root .tools/v39_bundle_stage --workdir .tools/v39_bundle_preflight_work --receipt .tools/v39_bundle_preflight.json
python -B .tools/package_v39_extensions.py --build --preflight .tools/v39_bundle_preflight.json
python -B .tools/v39_bundle_integration.py --archive latest/paper_v3_9_extensions.zip --root .tools/v39_bundle_extracted --workdir .tools/v39_bundle_extracted_work --receipt .tools/v39_bundle_extracted_verification.json
```

Packaging requires the preserved v3.8 archive/receipt locally to carry forward its embedded index and verify its payload. It rechecks existing study bindings and closed evidence stages, scans payloads for credentials/private endpoints, verifies ZIP CRCs and every member hash, and rechecks source bytes afterward. It refuses existing v3.9 archive outputs. The analysis bundle is self-contained for the documented reproduction commands; rebuilding the distribution itself additionally requires the author-side prior archive. Packaging and reproduction make no training, inference, collection, API, or download requests.
