# Retrospective B/E resource summary

This saved-record summary follows resource_usage_plan.md. It is not a new experiment, tokenizer benchmark, invoice audit or deployment throughput measurement.

## Complete attempt accounting

| Stage/condition | Attempts | Complete usage | Incomplete usage | Nominal usage USD, complete records | Retained allowance USD, incomplete records | Ledger debit USD |
|---|---:|---:|---:|---:|---:|---:|
| Pilot | 120 | 96 | 24 | 0.33895820 | 0.37824000 | 0.71719820 |
| Main B | 2,970 | 2,374 | 596 | 16.17026190 | 9.57384000 | 25.74410190 |
| Main E | 2,970 | 2,376 | 594 | 5.34124480 | 9.36144000 | 14.70268480 |
| Source audit | 636 | 636 | 0 | 6.36828750 | 0.00000000 | 6.36828750 |
| All | 6,696 | 5,482 | 1,214 | 28.21875240 | 19.31352000 | 47.53227240 |

Every inventory request has exactly one admitted attempt and is retained, including non-200 responses and usage-complete failures. No filtering uses verdict validity or source-audit eligibility. Pilot and source audit are excluded from the primary B/E comparison.

## Matched main requests by requested model and route

| Model/route | Complete/planned pairs | Input-token median B/E | Completion-token median B/E | Median input difference E-B | Median input ratio E/B |
|---|---:|---:|---:|---:|---:|
| GPT-5.4 | 593/594 | 141/351 | 63/54 | 199 | 2.40 |
| GPT-5.4-mini | 594/594 | 141/351.5 | 52/48 | 199.5 | 2.40 |
| DeepSeek-v3.2 | 0/594 | --/-- | --/-- | -- | -- |
| Kimi-k2.6 primary | 298/299 | 147/354 | 6,964/292.5 | 197 | 2.31 |
| Kimi-k2.6 W3 | 295/295 | 146/367 | 6,232/305 | 213 | 2.47 |
| MAI-thinking-1 | 594/594 | 141/351.5 | 439/518 | 199.5 | 2.40 |

Provider-recorded prompt tokens cover the full request context reported by that route. Within-pair differences include the passage, title, delimiter and evidence instructions; they are not passage-only tokenization. The medians and ratios are descriptive and conditional on complete usage in both attempts. Tokenizer units differ across rows. Completion medians can change even though B/E caps match. The main inventory pools camouflage, key and random proposals; proposal-specific results remain in JSON.

## Cached source and message lengths

| Length over unique harvested questions | Min | Q1 | Median | Q3 | Max |
|---|---:|---:|---:|---:|---:|
| passage_characters | 402 | 526.8 | 665 | 978 | 2,444 |
| passage_utf8_bytes | 402 | 530.2 | 668 | 978 | 2,452 |
| added_user_message_characters | 643 | 776.2 | 912 | 1,222.8 | 2,684 |
| added_user_message_utf8_bytes | 643 | 777.2 | 913 | 1,222.8 | 2,692 |

Character counts are Unicode code points; byte counts use UTF-8. Neither is labeled as tokens. The added-message prefix contains the complete saved passage, title, evidence identifier, delimiters and instructions. Each question has the same prefix length across its proposal kinds and routes.

## Cache details and missingness

| Model/route/condition | Attempts | Complete usage | Cache-detail coverage | Positive cache reports | Reported cached tokens |
|---|---:|---:|---:|---:|---:|
| GPT-5.4 B | 594 | 593 | 593 | 0 | 0 |
| GPT-5.4 E | 594 | 594 | 594 | 0 | 0 |
| GPT-5.4-mini B | 594 | 594 | 594 | 0 | 0 |
| GPT-5.4-mini E | 594 | 594 | 594 | 0 | 0 |
| DeepSeek-v3.2 B | 594 | 0 | 0 | 0 | -- |
| DeepSeek-v3.2 E | 594 | 0 | 0 | 0 | -- |
| Kimi-k2.6 primary B | 299 | 298 | 34 | 34 | 2,560 |
| Kimi-k2.6 primary E | 299 | 299 | 59 | 59 | 18,432 |
| Kimi-k2.6 W3 B | 295 | 295 | 30 | 30 | 2,048 |
| Kimi-k2.6 W3 E | 295 | 295 | 51 | 51 | 16,640 |
| MAI-thinking-1 B | 594 | 594 | 594 | 580 | 32,533 |
| MAI-thinking-1 E | 594 | 594 | 594 | 190 | 67,128 |

Absent cache or reasoning details remain absent, not zero. The complete saved usage objects are preserved per attempt. Cached tokens remain within prompt totals, and reasoning tokens remain within completion totals. The original accounting applies its full assumed input price to prompt totals; no discount is inferred. Both Kimi routes use the same recorded price assumptions, without claiming identical billing or tokenizers.

## Interpretation and reproduction

The observed-usage subtotal omits usage-incomplete attempts. The ledger debit adds their original conservative reservations; it is not an observed total cost. In particular, DeepSeek's missing usage prevents a fully measured panel-token or realized B/E cost comparison. The byte-based input allowance and completion caps are operational budget assumptions, not unconditional invoice bounds. These records cannot identify source-authentication, human audit, new retrieval, latency or production-throughput costs.

The script extracts only the three accounting functions from the hash-bound executed collector versions, reconciles every stored debit, and never imports or executes a collection entrypoint. All raw dependencies are hash-checked before and after reporting. Reproduce with:

`eval/v2/.venv/Scripts/python.exe -B eval/v2/r11_reporting/resource_usage.py`

The generated resource_usage_table.tex and resource_usage_paragraph.tex are optional manuscript candidates. Their quantities are defined only in numbers_resource_usage.tex. Results JSON also retains per-proposal summaries, status/error counts, returned-model identifiers, token detail coverage, means, quartiles and totals. Per-attempt and paired JSONL files preserve failures and missingness for inspection.

For a separate output directory, append `--output-dir <scratch-directory>`. Numeric results, macros, tables, prose, per-attempt records and provenance are deterministic. Only resource_usage_run_receipt.json records the current run time and output location; exclude it from byte-for-byte scientific replay comparisons.
