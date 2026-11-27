# Reproduce the v3.10 resource-reporting addition

The v3.10 reporting supplement adds the retrospective bare-versus-passage resource summary to the unchanged v3.9 scientific bundle. It does not contain new model responses or rerun training, inference, collection, or the eight previously verified scientific stages.

Extract `paper_v3_9_extensions.zip` into an empty working directory, then extract `paper_v3_10_reporting.zip` into that same directory. The latter adds `eval/v2/r11_reporting/` and this document. It preserves all original scientific files. The supplement's embedded manifest binds every reporting payload and every original dependency to the v3.9 archive hash.

From that working directory, use Python 3.11 or a compatible version with the standard library:

```text
python -B eval/v2/r11_reporting/resource_usage.py --output-dir reproduced_resource_usage
```

No additional package installation, model credentials, tokenizer service or network access is required. The script opens the original SQLite ledger read-only, checks prepared-input and stage-code hashes, and extracts only the original accounting functions. It writes the reconstructed report, macros, request-level records, paired summaries and provenance into the specified output directory.

Compare every output listed in `eval/v2/r11_reporting/resource_usage_provenance.json`, plus that provenance file itself, with the saved files. They are deterministic on the verified Windows/Python execution. `resource_usage_run_receipt.json` intentionally records the new execution's time and output location and is not a byte-equality target. Cross-platform serialization has not been independently certified.

The analysis retains every attempted request, including failures and incomplete usage. B/E token comparisons use matched complete-usage pairs within a requested model and route; they do not assume a common tokenizer. DeepSeek's missing usage remains missing. Cost subtotals use the original full input/output price assumptions without an inferred cache discount. Adding retained reservations produces the ledger's bookkeeping debit, not an observed invoice or an unconditional billing bound. Pilot and source-audit records remain separate from the main B/E comparison.

The local supplement verification stages only the hash-bound dependencies needed by this calculation, runs the reporting script once into a separate output directory, and compares the deterministic outputs. The original v3.9 bundle's completed eight-stage verification remains separately preserved. Author-review responses and reviewer ratings are not part of this scientific supplement.
